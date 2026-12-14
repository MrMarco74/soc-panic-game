<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/game_engine.py
 *
 * Each public method here is a single request/response cycle: load state
 * via repositories, mutate in-memory arrays, save explicitly, return a
 * result array. There is no ORM dirty-tracking — every mutation that
 * needs to persist is followed by an explicit Repository::save() call.
 */
final class GameEngine
{
    public const ERR_GAME_STATE_NOT_FOUND = 'Game state not found';
    public const ERR_CARD_NOT_IN_HAND = 'Karte nicht in der Hand';

    private PDO $pdo;

    public function __construct(PDO $pdo)
    {
        $this->pdo = $pdo;
    }

    public static function baseRole(string $role): string
    {
        if ($role === 'APT_LLM') {
            return 'APT';
        }
        if ($role === 'SOC_LLM') {
            return 'SOC';
        }
        return $role;
    }

    // ── Setup ─────────────────────────────────────────────────

    public function setupGame(string $roomId): array
    {
        $players = PlayerRepository::findByRoomId($this->pdo, $roomId);

        $gs = [
            'id' => Uuid::v4(),
            'room_id' => $roomId,
            'round_number' => 1,
            'phase' => 'SETUP',
            'max_rounds' => Config::MAX_ROUNDS,
            'cost_multiplier' => 1.0,
            'synergy_chain' => [],
            'apt_target_stage' => 0,
            'stats' => ['cards_played_soc' => 0, 'cards_played_apt' => 0, 'counters_used' => 0],
            'version' => 1,
        ];
        GameStateRepository::insert($this->pdo, $gs);

        $this->createDecks($gs['id']);

        foreach ($players as $player) {
            if (in_array($player['role'], ['APT', 'LLM', 'APT_LLM'], true)) {
                $startingPoints = Config::APT_STARTING_POINTS * 2;
            } elseif (in_array($player['role'], ['GM', 'CYREM', 'SPECTATOR'], true)) {
                $startingPoints = 0;
            } else {
                $startingPoints = Config::SOC_STARTING_POINTS;
            }

            PlayerGameStateRepository::insert($this->pdo, [
                'id' => Uuid::v4(),
                'game_state_id' => $gs['id'],
                'player_id' => $player['id'],
                'points' => $startingPoints,
                'hand' => [],
                'played_cards' => [],
                'active_effects' => [],
            ]);
        }

        $this->dealInitialCards($gs, $players);

        $this->addLog($gs['id'], 'system', 'Spiel gestartet', ['SOC', 'APT', 'GM', 'CYREM', 'SPECTATOR', 'LLM', 'SOC_LLM', 'APT_LLM']);

        $this->runBotTurns($gs['id']);

        return GameStateRepository::find($this->pdo, $gs['id']);
    }

    private function createDecks(string $gameStateId): void
    {
        $categories = ['APT_TARGETS', 'APT_TOOLS', 'EVENT', 'MANAGEMENT', 'DEFENSE', 'INSIDER', 'TOOL'];
        foreach ($categories as $cat) {
            $cardIds = CardRepository::idsByCategory($this->pdo, $cat);
            shuffle($cardIds);
            DeckRepository::insert($this->pdo, [
                'id' => Uuid::v4(),
                'game_state_id' => $gameStateId,
                'category' => $cat,
                'card_ids' => $cardIds,
            ]);
        }
    }

    private function dealInitialCards(array $gs, array $players): void
    {
        $aptPlayer = null;
        foreach ($players as $p) {
            if (self::baseRole($p['role']) === 'APT') {
                $aptPlayer = $p;
                break;
            }
        }
        $socPlayers = array_values(array_filter($players, fn($p) => self::baseRole($p['role']) === 'SOC'));

        if ($aptPlayer) {
            $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], 'APT_TARGETS');
            $targetChoices = [];
            $n = min(3, count($deck['card_ids']));
            for ($i = 0; $i < $n; $i++) {
                [$cardId, $deck] = DeckRepository::drawFrom($deck);
                $card = CardRepository::find($this->pdo, $cardId);
                if ($card) {
                    $targetChoices[] = [
                        'id' => $card['id'],
                        'title' => $card['title'],
                        'text' => $card['text'],
                        'footer' => $card['footer'],
                    ];
                }
            }
            DeckRepository::save($this->pdo, $deck);

            $gsFull = GameStateRepository::find($this->pdo, $gs['id']);
            $gsFull['apt_target_choices'] = $targetChoices;
            GameStateRepository::save($this->pdo, $gsFull);

            $this->addLog($gs['id'], 'apt', 'APT wählt sein Ziel (Start mit leerem Deck)', ['APT', 'GM']);
        }

        if ($socPlayers) {
            $this->addLog($gs['id'], 'soc', 'SOC-Team bereitet sich vor (Start mit leerem Deck)', ['SOC', 'GM']);
        }
    }

    public function aptChooseTarget(string $gameStateId, string $playerId, string $targetCardId): void
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }

        $choices = $gs['apt_target_choices'] ?? [];
        $chosen = null;
        foreach ($choices as $c) {
            if ((string)$c['id'] === (string)$targetCardId) {
                $chosen = $c;
                break;
            }
        }
        if (!$chosen) {
            throw new RuntimeException("Invalid target choice: {$targetCardId}");
        }

        $gs['apt_target_card_id'] = $targetCardId;
        $gs['apt_target_stage'] = 0;
        $gs['apt_target_choices'] = null;
        $gs['phase'] = 'BUDGET';

        $allPgs = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        foreach ($allPgs as $p) {
            $p['phase_ready'] = false;
            PlayerGameStateRepository::save($this->pdo, $p);
        }

        $stats = $gs['stats'];
        $stats['buys_this_round'] = [];
        $gs['stats'] = $stats;

        $this->addLog($gs['id'], 'apt', 'APT hat ein Ziel gewählt', ['APT', 'GM']);
        $this->startBudgetPhase($gs);
        GameStateRepository::save($this->pdo, $gs);

        $this->runBotTurns($gs['id']);
    }

    private function addLog(string $gameStateId, string $entryType, string $message, array $visibleTo): void
    {
        GameLogRepository::add($this->pdo, $gameStateId, $entryType, $message, $visibleTo);
    }

    // ── Phase advancement ────────────────────────────────────────

    public function advancePhase(string $gameStateId, ?string $playerId = null, bool $force = false): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId, true);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }

        $phaseOrder = ['BUDGET', 'EVENT', 'ACTION', 'CLEANUP'];
        $currentIdx = array_search($gs['phase'], $phaseOrder, true);
        if ($currentIdx === false) {
            throw new RuntimeException("Cannot advance from phase {$gs['phase']}");
        }

        $allPgs = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        if (!$force && $playerId) {
            foreach ($allPgs as &$p) {
                if ($p['player_id'] === $playerId) {
                    $p['phase_ready'] = true;
                    PlayerGameStateRepository::save($this->pdo, $p);
                    break;
                }
            }
            unset($p);
        }

        $activePgs = array_values(array_filter($allPgs, function ($p) {
            return in_array(self::baseRole($p['role']), ['SOC', 'APT'], true) || $p['switched_to_apt'];
        }));
        $activePgs = array_values(array_filter($activePgs, fn($p) => !in_array($p['role'], ['GM', 'CYREM'], true)));

        if ($gs['phase'] === 'ACTION' && !$force) {
            $result = $this->handleActionPhaseAdvance($gs, $allPgs, $activePgs, $playerId);
        } else {
            $result = $this->handleStandardPhaseAdvance($gs, $allPgs, $activePgs, $currentIdx, $phaseOrder, $force);
        }

        if (!empty($result['advanced'])) {
            $this->runBotTurns($gs['id']);
        }

        return $result;
    }

    private function handleActionPhaseAdvance(array $gs, array $allPgs, array $activePgs, ?string $playerId): array
    {
        $stats = $gs['stats'];
        $subPhase = $stats['sub_phase'] ?? 'a';

        if ($subPhase === 'a') {
            return $this->advanceSubphaseA($gs, $allPgs, $activePgs, $stats);
        }
        if ($subPhase === 'b') {
            return $this->advanceSubphaseB($gs, $allPgs, $activePgs, $playerId);
        }
        if ($subPhase === 'c') {
            return $this->advanceSubphaseC($gs, $allPgs, $activePgs);
        }

        return ['phase' => $gs['phase'], 'sub_phase' => $subPhase, 'advanced' => false];
    }

    private function advanceSubphaseA(array $gs, array $allPgs, array $activePgs, array $stats): array
    {
        $socPlayers = array_values(array_filter($activePgs, fn($p) => in_array($p['role'], ['SOC', 'SOC_LLM'], true)));
        $allReady = true;
        foreach ($socPlayers as $p) {
            if (!$p['phase_ready']) {
                $allReady = false;
                break;
            }
        }
        if ($allReady) {
            $stats['sub_phase'] = 'b';
            $gs['stats'] = $stats;
            foreach ($allPgs as $p) {
                $p['phase_ready'] = false;
                PlayerGameStateRepository::save($this->pdo, $p);
            }
            GameStateRepository::save($this->pdo, $gs);
            $this->addLog($gs['id'], 'system', 'Phase 3b: APT ist am Zug.', ['SOC', 'APT', 'GM', 'CYREM']);
            return ['phase' => $gs['phase'], 'sub_phase' => 'b', 'advanced' => true];
        }
        return ['phase' => $gs['phase'], 'sub_phase' => 'a', 'advanced' => false];
    }

    private function advanceSubphaseB(array $gs, array $allPgs, array $activePgs, ?string $playerId): array
    {
        if ($playerId) {
            $player = PlayerRepository::find($this->pdo, $playerId);
            $isApt = in_array($player['role'], ['APT', 'APT_LLM'], true);
            if (!$isApt) {
                foreach ($activePgs as $p) {
                    if ($p['player_id'] === $playerId && $p['switched_to_apt']) {
                        $isApt = true;
                        break;
                    }
                }
            }
            if (!$isApt) {
                foreach ($allPgs as $p) {
                    if ($p['player_id'] === $playerId) {
                        $p['phase_ready'] = false;
                        PlayerGameStateRepository::save($this->pdo, $p);
                        break;
                    }
                }
                return ['phase' => $gs['phase'], 'sub_phase' => 'b', 'advanced' => false];
            }
        }

        $aptPlayers = array_values(array_filter(
            $activePgs,
            fn($p) => in_array($p['role'], ['APT', 'APT_LLM'], true) || $p['switched_to_apt']
        ));
        $allReady = true;
        foreach ($aptPlayers as $p) {
            if (!$p['phase_ready']) {
                $allReady = false;
                break;
            }
        }
        if ($allReady) {
            // Phase 3c wurde bisher nur nach einem APT-Kartenspiel erreicht
            // (handleAptSubphaseAdvance). Passt der APT, ging es direkt nach
            // CLEANUP — verdeckte Karten konnten nie aktiviert werden und
            // wurden zu Beginn der naechsten ACTION-Phase geloescht. Deshalb
            // bekommt das SOC hier einmal pro Runde ein Aktivierungsfenster.
            $stats = $gs['stats'];
            $hasFacedown = false;
            foreach (($stats['facedown_cards'] ?? []) as $cards) {
                if (!empty($cards)) {
                    $hasFacedown = true;
                    break;
                }
            }
            if ($hasFacedown && empty($stats['final_activation_done'])) {
                $stats['final_activation_done'] = true;
                $stats['sub_phase'] = 'c';
                $gs['stats'] = $stats;
                foreach ($allPgs as $p) {
                    $p['phase_ready'] = false;
                    PlayerGameStateRepository::save($this->pdo, $p);
                }
                $this->addLog(
                    $gs['id'], 'system',
                    'Phase 3c: SOC kann verdeckte Karten aktivieren.',
                    ['SOC', 'APT', 'GM', 'CYREM']
                );
                GameStateRepository::save($this->pdo, $gs);
                return ['phase' => $gs['phase'], 'sub_phase' => 'c', 'advanced' => true];
            }

            foreach ($allPgs as $p) {
                $p['phase_ready'] = false;
                PlayerGameStateRepository::save($this->pdo, $p);
            }
            $gs['phase'] = 'CLEANUP';
            $this->startPhase($gs);
            GameStateRepository::save($this->pdo, $gs);
            return ['phase' => $gs['phase'], 'advanced' => true];
        }
        return ['phase' => $gs['phase'], 'sub_phase' => 'b', 'advanced' => false];
    }

    private function advanceSubphaseC(array $gs, array $allPgs, array $activePgs): array
    {
        $socPlayers = array_values(array_filter($activePgs, fn($p) => in_array($p['role'], ['SOC', 'SOC_LLM'], true)));
        $allReady = true;
        foreach ($socPlayers as $p) {
            if (!$p['phase_ready']) {
                $allReady = false;
                break;
            }
        }
        if ($allReady) {
            $this->resolveActionSubphaseD($gs, $allPgs);
            return ['phase' => $gs['phase'], 'sub_phase' => 'b', 'advanced' => true];
        }
        return ['phase' => $gs['phase'], 'sub_phase' => 'c', 'advanced' => false];
    }

    private function handleStandardPhaseAdvance(
        array $gs,
        array $allPgs,
        array $activePgs,
        int $currentIdx,
        array $phaseOrder,
        bool $force
    ): array {
        if (!$force) {
            $allReady = true;
            foreach ($activePgs as $p) {
                if (!$p['phase_ready']) {
                    $allReady = false;
                    break;
                }
            }
            if (!$allReady) {
                return ['phase' => $gs['phase'], 'advanced' => false];
            }
        }

        if ($gs['phase'] === 'CLEANUP') {
            $this->checkCleanupHandLimits($activePgs);
        }

        foreach ($allPgs as $p) {
            $p['phase_ready'] = false;
            PlayerGameStateRepository::save($this->pdo, $p);
        }

        $nextIdx = $currentIdx + 1;
        if ($nextIdx >= count($phaseOrder)) {
            $this->endRound($gs);
        } else {
            if ($gs['phase'] === 'EVENT') {
                $stats = $gs['stats'];
                unset($stats['current_event_card']);
                $gs['stats'] = $stats;
            }
            $gs['phase'] = $phaseOrder[$nextIdx];
            $this->startPhase($gs);
        }

        GameStateRepository::save($this->pdo, $gs);
        return ['phase' => $gs['phase'], 'advanced' => true];
    }

    private function checkCleanupHandLimits(array $activePgs): void
    {
        foreach ($activePgs as $p) {
            if (count($p['hand']) > Config::HAND_LIMIT) {
                throw new RuntimeException(
                    "{$p['name']} hat noch " . count($p['hand']) . " Karten (max " . Config::HAND_LIMIT . "). Bitte zuerst abwerfen."
                );
            }
        }
    }

    private function startPhase(array &$gs): void
    {
        if ($gs['phase'] === 'BUDGET') {
            $this->startBudgetPhase($gs);
        } elseif ($gs['phase'] === 'EVENT') {
            $this->startEventPhase($gs);
        } elseif ($gs['phase'] === 'ACTION') {
            $stats = $gs['stats'];
            $stats['sub_phase'] = 'a';
            $stats['facedown_cards'] = [];
            $stats['final_activation_done'] = false;
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'system', 'Phase 3a: SOC bereitet sich vor (Karten verdeckt legen)', ['SOC', 'APT', 'GM', 'CYREM']);
        } elseif ($gs['phase'] === 'CLEANUP') {
            $this->startCleanupPhase($gs);
        }
    }

    private function startBudgetPhase(array &$gs): void
    {
        // Persist immediately: refillHand() below re-fetches game state by
        // id, and would otherwise see whatever phase/stats were last saved
        // rather than the caller's in-flight mutations (e.g. phase=BUDGET
        // set just before this call) — there's no shared identity map with
        // the caller's local $gs the way SQLAlchemy's session gives the
        // Python original for free.
        GameStateRepository::save($this->pdo, $gs);

        $playerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $stats = $gs['stats'];
        $incomeBreakdown = [];

        foreach ($playerStates as $pgs) {
            [$total, $sources, $roleKey] = $this->calculatePlayerIncome($pgs);
            if (!$roleKey) {
                continue;
            }
            $pgs['points'] += $total;
            PlayerGameStateRepository::save($this->pdo, $pgs);
            $incomeBreakdown[$roleKey] = $sources;

            $logRole = mb_strtolower($roleKey);
            $vis = $roleKey === 'SOC' ? ['SOC', 'GM', 'CYREM'] : ['APT', 'GM', 'CYREM'];
            $detail = implode(', ', array_map(fn($s) => "{$s['label']}: +{$s['amount']}", $sources));
            $this->addLog($gs['id'], $logRole, "{$pgs['name']} erhält +{$total} Einkommen ({$detail})", $vis);
        }

        $stats['income_breakdown'] = $incomeBreakdown;
        $stats['stage_advanced_this_round'] = false;
        $stats['free_cards_played_soc'] = 0;
        $stats['free_cards_played_apt'] = 0;
        $gs['stats'] = $stats;
        $this->addLog($gs['id'], 'system', "Runde {$gs['round_number']} – Budget-Phase", ['SOC', 'APT', 'GM', 'CYREM']);

        foreach ($playerStates as $pgs) {
            $this->refillHand($gs['id'], $pgs['player_id'], 5);
        }
    }

    /** @return array{0:int,1:array<int,array{label:string,amount:int}>,2:string} */
    private function calculatePlayerIncome(array $pgs): array
    {
        $isSoc = self::baseRole($pgs['role']) === 'SOC' && !$pgs['switched_to_apt'];
        $isApt = self::baseRole($pgs['role']) === 'APT' || $pgs['switched_to_apt'];
        if (!$isSoc && !$isApt) {
            return [0, [], ''];
        }

        $roleKey = $isSoc ? 'SOC' : 'APT';
        $baseIncome = $isSoc ? Config::SOC_INCOME : Config::APT_INCOME;
        $sources = [['label' => 'Basis-Einkommen', 'amount' => $baseIncome]];

        foreach ($pgs['active_effects'] as $eff) {
            $effText = implode(' ', $eff['text'] ?? []);
            if (preg_match('/\+(\d+)\s+Punkte?\s+pro\s+Runde/u', $effText, $m)) {
                $sources[] = ['label' => $eff['title'] ?? 'Karte', 'amount' => (int)$m[1]];
            }
        }

        $total = array_sum(array_column($sources, 'amount'));
        return [$total, $sources, $roleKey];
    }

    private function startEventPhase(array &$gs): void
    {
        $categories = ['EVENT', 'INSIDER', 'MANAGEMENT'];
        $category = $categories[array_rand($categories)];
        $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $category);
        if (!$deck['card_ids']) {
            $deck = $this->recyclePlayedCards($gs, $deck, $category);
        }

        if ($deck['card_ids']) {
            [$cardId, $deck] = DeckRepository::drawFrom($deck);
            DeckRepository::save($this->pdo, $deck);
            $card = CardRepository::find($this->pdo, $cardId);
            if ($card) {
                $cardItem = CardRepository::toHandItem($card);
                $stats = $gs['stats'];
                $stats['current_event_card'] = $cardItem;
                $gs['stats'] = $stats;

                $this->addLog($gs['id'], 'system', "Zufälliges Ereignis ({$category}): \"{$card['title']}\"", ['SOC', 'APT', 'GM', 'CYREM']);

                if ($card['dice_effect']) {
                    $this->setupEventDiceRoll($gs, $cardItem);
                } else {
                    $this->applyEventPhaseCard($gs, $cardItem);
                }
            }
        }
    }

    private function setupEventDiceRoll(array $gs, array $cardItem): void
    {
        $allStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $eligible = array_values(array_filter($allStates, fn($p) => in_array(self::baseRole($p['role']), ['SOC', 'APT'], true)));
        $roller = $eligible ? $eligible[array_rand($eligible)] : null;

        PendingActionRepository::insert($this->pdo, $gs['id'], 'dice_roll', [
            'card' => $cardItem,
            'played_by' => $roller ? $roller['player_id'] : null,
            'is_event_phase' => true,
        ]);
        $rollerName = $roller ? $roller['name'] : '';
        $this->addLog($gs['id'], 'system', "Würfelwurf erforderlich! {$rollerName} ist am Zug.", ['SOC', 'APT', 'GM', 'CYREM']);
    }

    private function applyEventPhaseCard(array &$gs, array $card): void
    {
        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);
        $stats = $gs['stats'];

        foreach ($effectsParsed as $effect) {
            if ($effect['type'] === 'point_change') {
                $this->applyPointChange($gs, null, $effect);
            } elseif ($effect['type'] === 'cost_multiplier') {
                $gs['cost_multiplier'] = max(0.1, $gs['cost_multiplier'] * $effect['factor']);
            } elseif ($effect['type'] === 'skip_turn') {
                $stats['skip_turn'] = $effect['target'];
            } elseif ($effect['type'] === 'draw_card') {
                $allStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
                $eligible = array_values(array_filter($allStates, fn($p) => in_array(self::baseRole($p['role']), ['SOC', 'APT'], true)));
                if ($eligible) {
                    $targetPgs = $eligible[array_rand($eligible)];
                    $this->applyDrawCard($gs, $targetPgs, $effect['count'], $effect['from_category']);
                }
            }
        }

        $gs['stats'] = $stats;

        $cost = $card['cost'] ?? 0;
        if ($cost > 0) {
            $this->addLog($gs['id'], 'system', "Ereignis-Effekt: SOC verliert {$cost} Punkte", ['SOC', 'APT', 'GM', 'CYREM']);
        } elseif ($cost < 0) {
            $this->addLog($gs['id'], 'system', 'Ereignis-Effekt: SOC gewinnt ' . abs($cost) . ' Punkte', ['SOC', 'APT', 'GM', 'CYREM']);
        }
    }

    private function startCleanupPhase(array &$gs): void
    {
        $gs['cost_multiplier'] = 1.0;
        $gs['synergy_chain'] = [];

        $stats = $gs['stats'];
        unset($stats['skip_turn'], $stats['extra_play'], $stats['damage_bonus']);
        $gs['stats'] = $stats;

        PendingActionRepository::resolveAllForGameState($this->pdo, $gs['id']);

        $this->addLog($gs['id'], 'system', 'Cleanup-Phase gestartet', ['SOC', 'APT', 'GM', 'CYREM']);
    }

    private function endRound(array &$gs): void
    {
        $stats = $gs['stats'];
        if (!empty($stats['stage_advanced_this_round'])) {
            $stats['apt_stalled_rounds'] = 0;
        } else {
            $stats['apt_stalled_rounds'] = ($stats['apt_stalled_rounds'] ?? 0) + 1;
        }
        $gs['stats'] = $stats;

        $playerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $targetCard = $gs['apt_target_card_id'] ? CardRepository::find($this->pdo, $gs['apt_target_card_id']) : null;
        $decks = DeckRepository::counts($this->pdo, $gs['id']);
        $win = WinChecker::checkWin($gs, $playerStates, $targetCard, null, $decks);

        if ($win) {
            $this->applyInsiderPenalties($gs, $playerStates);
            $gs['phase'] = 'GAME_OVER';
            $gs['winner'] = $win[0];
            $gs['win_reason'] = $win[1];
            $this->addLog($gs['id'], 'system', "Spiel beendet! {$win[0]} gewinnt ({$win[1]})", ['SOC', 'APT', 'GM', 'CYREM']);
            return;
        }

        if ($gs['round_number'] >= $gs['max_rounds']) {
            $this->applyInsiderPenalties($gs, $playerStates);
            $playerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
            $win = WinChecker::checkWin($gs, $playerStates, $targetCard, null, $decks);
            $gs['phase'] = 'GAME_OVER';
            if ($win) {
                $gs['winner'] = $win[0];
                $gs['win_reason'] = $win[1];
            } else {
                $gs['winner'] = 'SOC';
                $gs['win_reason'] = 'survived_all_rounds';
            }
            $this->addLog($gs['id'], 'system', "Spiel beendet! {$gs['winner']} gewinnt ({$gs['win_reason']})", ['SOC', 'APT', 'GM', 'CYREM']);
            return;
        }

        $gs['round_number'] += 1;
        $gs['phase'] = 'BUDGET';
        $gs['cost_multiplier'] = 1.0;
        $gs['synergy_chain'] = [];
        $this->startBudgetPhase($gs);
    }

    private function resolveActionSubphaseD(array &$gs, ?array $allPgs = null): void
    {
        $stats = $gs['stats'];
        $lastPaId = $stats['last_attack_pa'] ?? null;

        if ($lastPaId) {
            $pa = PendingActionRepository::find($this->pdo, $lastPaId);
            if ($pa && !$pa['resolved']) {
                PendingActionRepository::markResolved($this->pdo, $pa['id']);
                $this->resolveDeferredPaEffects($gs, $pa);
            }
        }

        $this->addLog($gs['id'], 'system', 'Angriff-Sequenz abgeschlossen.', ['SOC', 'APT', 'GM', 'CYREM']);

        $stats['sub_phase'] = 'b';
        $stats['last_attack_pa'] = null;
        $gs['stats'] = $stats;
        GameStateRepository::save($this->pdo, $gs);

        if ($allPgs === null) {
            $allPgs = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        }
        foreach ($allPgs as $p) {
            $p['phase_ready'] = false;
            PlayerGameStateRepository::save($this->pdo, $p);
        }
    }

    // ── Shop ──────────────────────────────────────────────────

    public function buyCard(string $gameStateId, string $playerId, string $category): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }
        if (!in_array($gs['phase'], ['BUDGET', 'SHOP'], true)) {
            throw new RuntimeException('Kartenkauf nur in der BUDGET- oder SHOP-Phase möglich');
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        if (!$player) {
            throw new RuntimeException('Player not found');
        }

        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);
        $this->validateShopAccess($player['role'], $pgs['switched_to_apt'], $category);

        if (count($pgs['hand']) >= Config::HAND_LIMIT) {
            throw new RuntimeException('Hand voll! Du hast bereits ' . count($pgs['hand']) . ' Karten (Max: ' . Config::HAND_LIMIT . '). Spiele oder wirf Karten ab.');
        }

        // Das Kauflimit galt bisher nur fuer den Bot, der sich selbst
        // beschraenkte — menschliche Spieler konnten unbegrenzt kaufen.
        $bereitsGekauft = $gs['stats']['buys_this_round'][$playerId] ?? 0;
        if ($bereitsGekauft >= Config::MAX_BUYS_PER_ROUND) {
            throw new RuntimeException(
                'Kauflimit erreicht! Maximal ' . Config::MAX_BUYS_PER_ROUND . ' Karten pro Runde.'
            );
        }

        $costs = ['DEFENSE' => 10, 'TOOL' => 15, 'MANAGEMENT' => 20, 'APT_TOOLS' => 10, 'INSIDER' => 20];
        $baseCost = $costs[$category] ?? 0;
        $actualCost = (int)round($baseCost * $gs['cost_multiplier']);

        if ($pgs['points'] < $actualCost) {
            throw new RuntimeException("Nicht genug Budget! Du brauchst {$actualCost} Punkte.");
        }

        $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $category);
        if (!$deck['card_ids']) {
            $deck = $this->recyclePlayedCards($gs, $deck, $category);
            if (!$deck['card_ids']) {
                throw new RuntimeException("Stapel {$category} ist leer – keine Karten mehr verfügbar");
            }
        }

        [$cardId, $deck] = DeckRepository::drawFrom($deck);
        DeckRepository::save($this->pdo, $deck);

        $card = CardRepository::find($this->pdo, $cardId);
        if (!$card) {
            throw new RuntimeException('Card not found in DB');
        }

        $pgs['points'] -= $actualCost;
        $handItem = CardRepository::toHandItem($card);
        $pgs['hand'][] = $handItem;

        $baseRole = self::baseRole($player['role']);
        $logRole = $pgs['switched_to_apt'] ? 'apt' : mb_strtolower($baseRole);
        if ($baseRole === 'GM') {
            $logTargets = ['SOC', 'APT', 'GM', 'CYREM'];
        } elseif ($baseRole === 'SOC') {
            $logTargets = ['SOC', 'GM'];
        } else {
            $logTargets = ['APT', 'GM'];
        }
        $this->addLog($gs['id'], $logRole, "{$player['name']} kauft 1x {$category}", $logTargets);

        $stats = $gs['stats'];
        $buys = $stats['buys_this_round'] ?? [];
        $buys[$playerId] = ($buys[$playerId] ?? 0) + 1;
        $stats['buys_this_round'] = $buys;
        $gs['stats'] = $stats;

        $cardResult = $handItem;
        PlayerGameStateRepository::save($this->pdo, $pgs);
        $allPlayerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);

        $targetCard = $gs['apt_target_card_id'] ? CardRepository::find($this->pdo, $gs['apt_target_card_id']) : null;
        $decks = DeckRepository::counts($this->pdo, $gs['id']);
        $win = WinChecker::checkWin($gs, $allPlayerStates, $targetCard, null, $decks);
        if ($win) {
            $gs['phase'] = 'GAME_OVER';
            $gs['winner'] = $win[0];
            $gs['win_reason'] = $win[1];
            $cardResult['game_over'] = ['winner' => $win[0], 'reason' => $win[1]];
        }

        GameStateRepository::save($this->pdo, $gs);
        return $cardResult;
    }

    private function validateShopAccess(string $role, bool $switchedToApt, string $category): void
    {
        $effectiveRole = $switchedToApt ? 'APT' : self::baseRole($role);
        $socCategories = ['DEFENSE', 'TOOL', 'MANAGEMENT'];
        $aptCategories = ['APT_TOOLS', 'INSIDER'];

        if ($effectiveRole === 'SOC' && !in_array($category, $socCategories, true)) {
            throw new RuntimeException("SOC kann keine {$category}-Karten kaufen");
        }
        if ($effectiveRole === 'APT' && !in_array($category, $aptCategories, true)) {
            throw new RuntimeException("APT kann keine {$category}-Karten kaufen");
        }
        if (in_array($effectiveRole, ['GM', 'CYREM'], true)) {
            throw new RuntimeException('Beobachter können keine Karten kaufen');
        }
    }

    // ── Playing cards ─────────────────────────────────────────

    public function playCard(string $gameStateId, string $playerId, string $cardInstanceId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }
        if ($gs['phase'] !== 'ACTION') {
            throw new RuntimeException('Karten können nur in der Action-Phase gespielt werden');
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);
        $this->validatePlayRequirements($gs, $player, $pgs);

        [$cardInHand, $cardIndex] = $this->findCardInHand($pgs, $cardInstanceId);
        if (($cardInHand['category'] ?? null) === 'APT_TARGETS') {
            throw new RuntimeException('Zielkarten können nicht gespielt werden');
        }

        $actualCost = $this->calculateAndPayCost($gs, $pgs, $cardInHand);
        if ($actualCost === 0) {
            $this->enforceFreeCardLimit($gs, $player, $pgs);
        }

        $hand = $pgs['hand'];
        unset($hand[$cardIndex]);
        $pgs['hand'] = array_values($hand);
        $pgs['played_cards'][] = $cardInHand;

        $category = $cardInHand['category'] ?? '';
        $result = ['card' => $cardInHand, 'effects' => []];

        if ($category === 'APT_TOOLS') {
            if ($this->handleAptToolAutoreveal($gs, $cardInHand)) {
                PlayerGameStateRepository::save($this->pdo, $pgs);
                GameStateRepository::save($this->pdo, $gs);
                return $result;
            }
            $result = $this->playAptTool($gs, $pgs, $player, $cardInHand);
            $this->handleAptSubphaseAdvance($gs, $player, $result);
        } elseif ($category === 'EVENT') {
            $result = $this->playEvent($gs, $pgs, $player, $cardInHand);
        } elseif ($category === 'DEFENSE') {
            $result = $this->playDefense($gs, $pgs, $player, $cardInHand);
        } elseif ($category === 'MANAGEMENT') {
            $result = $this->playManagement($gs, $pgs, $player, $cardInHand);
        } elseif ($category === 'INSIDER') {
            $result = $this->playInsider($gs, $pgs, $player, $cardInHand);
        } elseif ($category === 'TOOL') {
            $result = $this->playTool($gs, $pgs, $player, $cardInHand);
        } else {
            $this->addLog($gs['id'], 'system', "{$player['name']} spielt {$cardInHand['title']}", ['SOC', 'APT', 'GM']);
        }

        $actorRole = (self::baseRole($player['role']) === 'APT' || $pgs['switched_to_apt']) ? 'APT' : 'SOC';
        $result['is_hostile'] = $this->isActionHostile($cardInHand, $actorRole);

        $this->updateCardsPlayedStats($gs, $player, $pgs);

        PlayerGameStateRepository::save($this->pdo, $pgs);
        $this->checkWinAfterPlay($gs, $player, $pgs, $result);

        GameStateRepository::save($this->pdo, $gs);
        return $result;
    }

    private function isActionHostile(array $card, string $actorRole): bool
    {
        $category = $card['category'] ?? '';
        if ($actorRole === 'APT' && $category === 'APT_TOOLS') {
            return true;
        }
        if ($actorRole === 'SOC') {
            foreach ($card['effects'] ?? [] as $e) {
                if (($e['target'] ?? null) === 'APT' || in_array($e['type'] ?? '', ['reveal', 'negate_next', 'skip_turn', 'discard', 'remove_card'], true)) {
                    return true;
                }
            }
            if (str_contains($card['footer'] ?? '', 'Konter:')) {
                return true;
            }
        }
        return false;
    }

    private function validatePlayRequirements(array $gs, array $player, array $pgs): void
    {
        $stats = $gs['stats'];
        $isApt = self::baseRole($player['role']) === 'APT' || $pgs['switched_to_apt'];

        $skipTarget = $stats['skip_turn'] ?? null;
        if ($skipTarget === 'SOC' && !$isApt) {
            throw new RuntimeException('SOC muss diese Runde aussetzen!');
        }
        if ($skipTarget === 'APT' && $isApt) {
            throw new RuntimeException('APT muss diese Runde aussetzen!');
        }

        $subPhase = $stats['sub_phase'] ?? 'a';
        if ($subPhase === 'a') {
            if (!$isApt) {
                throw new RuntimeException('In Phase 3a musst du deine Karten verdeckt legen.');
            }
            throw new RuntimeException('In Phase 3a legt SOC verdeckt. Bitte warten.');
        }
        if ($subPhase === 'b' && !$isApt) {
            throw new RuntimeException('In Phase 3b ist nur APT am Zug.');
        }
        if ($subPhase === 'c' && $isApt) {
            throw new RuntimeException('In Phase 3c reagiert SOC.');
        }
    }

    private function handleAptToolAutoreveal(array &$gs, array $card): bool
    {
        $stats = $gs['stats'];
        $fdMap = $stats['facedown_cards'] ?? [];
        $counterName = CounterSystem::parseCounterFromFooter($card['footer'] ?? null);
        if (!$counterName) {
            return false;
        }

        foreach ($fdMap as $pid => $facedownCards) {
            $matchingCard = CounterSystem::findCounterCard($facedownCards, $counterName);
            if ($matchingCard) {
                $fdMap[$pid] = array_values(array_filter(
                    $facedownCards,
                    fn($c) => ($c['instance_id'] ?? null) !== ($matchingCard['instance_id'] ?? null)
                ));
                if (!$fdMap[$pid]) {
                    unset($fdMap[$pid]);
                }
                $stats['facedown_cards'] = $fdMap;
                $gs['stats'] = $stats;
                $this->addLog(
                    $gs['id'], 'system',
                    "AUTOREVEAL: '{$matchingCard['title']}' wurde aufgedeckt! APT-Angriff '{$card['title']}' neutralisiert.",
                    ['SOC', 'APT', 'GM', 'CYREM']
                );
                return true;
            }
        }
        return false;
    }

    private function handleAptSubphaseAdvance(array &$gs, array $player, array $result): void
    {
        $stats = $gs['stats'];
        if (($stats['sub_phase'] ?? null) === 'b') {
            if (($stats['extra_play'] ?? null) === $player['id']) {
                unset($stats['extra_play']);
                $gs['stats'] = $stats;
                $this->addLog($gs['id'], 'system', "{$player['name']} hat einen Extrazug!", ['SOC', 'APT', 'GM', 'CYREM']);
            } else {
                $stats['sub_phase'] = 'c';
                $stats['last_attack_pa'] = $result['pa_id'] ?? null;
                $gs['stats'] = $stats;
                foreach (PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']) as $p) {
                    $p['phase_ready'] = false;
                    PlayerGameStateRepository::save($this->pdo, $p);
                }
                $this->addLog($gs['id'], 'system', 'Phase 3c: SOC am Zug (Reaktion)', ['SOC', 'APT', 'GM', 'CYREM']);
            }
        }
    }

    private function updateCardsPlayedStats(array &$gs, array $player, array $pgs): void
    {
        $stats = $gs['stats'];
        $roleKey = (self::baseRole($player['role']) === 'APT' || $pgs['switched_to_apt']) ? 'cards_played_apt' : 'cards_played_soc';
        $stats[$roleKey] = ($stats[$roleKey] ?? 0) + 1;
        $gs['stats'] = $stats;
    }

    private function checkWinAfterPlay(array &$gs, array $player, array $pgs, array &$result): void
    {
        $playerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $targetCard = $gs['apt_target_card_id'] ? CardRepository::find($this->pdo, $gs['apt_target_card_id']) : null;
        $activeRole = (self::baseRole($player['role']) === 'APT' || $pgs['switched_to_apt']) ? 'APT' : 'SOC';
        $decks = DeckRepository::counts($this->pdo, $gs['id']);
        $win = WinChecker::checkWin($gs, $playerStates, $targetCard, $activeRole, $decks);
        if ($win) {
            $gs['phase'] = 'GAME_OVER';
            $gs['winner'] = $win[0];
            $gs['win_reason'] = $win[1];
            $result['game_over'] = ['winner' => $win[0], 'reason' => $win[1]];
        }
    }

    private function findCardInHand(array $pgs, string $cardInstanceId): array
    {
        foreach ($pgs['hand'] as $i => $c) {
            if (($c['instance_id'] ?? null) === $cardInstanceId) {
                return [$c, $i];
            }
        }
        throw new RuntimeException(self::ERR_CARD_NOT_IN_HAND);
    }

    private function calculateAndPayCost(array $gs, array &$pgs, array $card): int
    {
        $baseCost = $card['cost'] ?? 0;
        $actualCost = (int)($baseCost * $gs['cost_multiplier']);
        if ($pgs['points'] < $actualCost) {
            throw new RuntimeException("Nicht genug Punkte ({$pgs['points']} < {$actualCost})");
        }
        $pgs['points'] -= $actualCost;
        return $actualCost;
    }

    private function enforceFreeCardLimit(array &$gs, array $player, array $pgs): void
    {
        $isAptSide = $player['role'] === 'APT' || $pgs['switched_to_apt'];
        $sideKey = $isAptSide ? 'free_cards_played_apt' : 'free_cards_played_soc';
        $stats = $gs['stats'];
        $playedCount = $stats[$sideKey] ?? 0;
        if ($playedCount >= 2) {
            throw new RuntimeException('Limit erreicht: Nur 2 kostenlose Karten pro Runde erlaubt.');
        }
        $stats[$sideKey] = $playedCount + 1;
        $gs['stats'] = $stats;
    }

    // ── APT tools ─────────────────────────────────────────────

    private function playAptTool(array &$gs, array &$pgs, array $player, array $card): array
    {
        $toolClass = $card['tool_class'] ?? null;
        $requiresStage = $card['requires_target_stage'] ?? 0;
        if ($gs['apt_target_stage'] < $requiresStage) {
            throw new RuntimeException("Benötigt Stage {$requiresStage}, aktuelle Stage: {$gs['apt_target_stage']}");
        }

        $defenseResult = $this->checkAptToolDefenses($gs, $card);
        if ($defenseResult) {
            return $defenseResult;
        }

        $targetStage = $this->calculatePotentialStageAdvance($gs, $toolClass);
        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);

        [$damageTotal, $otherEffects] = $this->splitAptToolEffects($effectsParsed);
        $damageTotal = $this->applyAptDamageDefenses($gs, $damageTotal);

        $resultEffectsLog = [];
        if ($damageTotal > 0) {
            foreach (PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']) as $socPgs) {
                $socPgs['points'] = max(0, $socPgs['points'] - $damageTotal);
                PlayerGameStateRepository::save($this->pdo, $socPgs);
            }
            $resultEffectsLog[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => -$damageTotal];
        }

        $otherResults = $this->applyAptOtherEffects($gs, $pgs, $player, $otherEffects);
        array_push($resultEffectsLog, ...$otherResults);

        $synergyBonus = $this->handleAptToolSynergy($gs, $pgs, $toolClass);

        // createCounterWindow may, when no counter is possible, call advanceStage()
        // internally — which reloads game state fresh from the DB. Persist our
        // in-memory mutations first so that reload sees them, then re-sync
        // afterwards to pick up whatever advanceStage() changed (apt_target_stage,
        // stats, the acting player's points).
        PlayerGameStateRepository::save($this->pdo, $pgs);
        GameStateRepository::save($this->pdo, $gs);
        $this->createCounterWindow($gs, $card, $player, $targetStage);
        $gs = GameStateRepository::find($this->pdo, $gs['id']);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $pgs['player_id']);

        $this->addLog($gs['id'], 'apt', "APT spielt \"{$card['title']}\" – SOC verliert {$damageTotal} Punkte", ['SOC', 'APT', 'GM', 'CYREM']);

        if ($synergyBonus) {
            $resultEffectsLog[] = ['type' => 'synergy_bonus', 'amount' => $synergyBonus];
        }
        if ($targetStage !== null) {
            $resultEffectsLog[] = ['type' => 'potential_stage_advance', 'stage' => $targetStage];
        }

        return ['card' => $card, 'effects' => $resultEffectsLog];
    }

    private function checkAptToolDefenses(array &$gs, array $card): ?array
    {
        $stats = $gs['stats'];
        if (array_key_exists('prevent_card_type', $stats)) {
            $prevent = $stats['prevent_card_type'];
            if ($prevent === 'APT_TOOLS') {
                unset($stats['prevent_card_type']);
                $gs['stats'] = $stats;
                $this->addLog($gs['id'], 'defense', "APT-Tool \"{$card['title']}\" wurde durch aktive Verteidigung verhindert!", ['SOC', 'APT', 'GM', 'CYREM']);
                return ['card' => $card, 'effects' => [['type' => 'prevented']]];
            }
            // prevent_card_type targets a different card type — leave it in stats for later.
        }

        if (array_key_exists('negate_next', $stats)) {
            $negate = $stats['negate_next'];
            if ($negate === 'APT_TOOLS' || $negate === null) {
                unset($stats['negate_next']);
                $gs['stats'] = $stats;
                $this->addLog($gs['id'], 'defense', "APT-Tool \"{$card['title']}\" wurde durch Negation aufgehoben!", ['SOC', 'APT', 'GM', 'CYREM']);
                return ['card' => $card, 'effects' => [['type' => 'negated']]];
            }
            // negate_next targets a different card type — leave it in stats for later.
        }
        return null;
    }

    private function calculatePotentialStageAdvance(array $gs, ?string $toolClass): ?int
    {
        $current = $gs['apt_target_stage'];
        if ($toolClass === 'RECON' && $current === 0) {
            return 1;
        }
        if ($toolClass === 'LATERAL' && $current === 1) {
            return 2;
        }
        if ($toolClass === 'IMPACT' && $current >= 2) {
            return $current + 1;
        }
        return null;
    }

    /** @return array{0:int,1:array<int,array<string,mixed>>} */
    private function splitAptToolEffects(array $effects): array
    {
        $damage = 0;
        $others = [];
        foreach ($effects as $e) {
            if ($e['type'] === 'point_change' && $e['target'] === 'SOC' && $e['amount'] < 0) {
                $damage += abs($e['amount']);
            } else {
                $others[] = $e;
            }
        }
        return [$damage, $others];
    }

    private function applyAptDamageDefenses(array &$gs, int $damage): int
    {
        if ($damage <= 0) {
            return 0;
        }
        $stats = $gs['stats'];
        if (!empty($stats['damage_immune'])) {
            unset($stats['damage_immune']);
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'defense', 'Schadensimmunität aktiv – kein Punktverlust!', ['SOC', 'APT', 'GM', 'CYREM']);
            return 0;
        }

        $reduction = $stats['damage_reduction'] ?? 0;
        if ($reduction > 0) {
            unset($stats['damage_reduction']);
            $damage = max(0, $damage - $reduction);
            $this->addLog($gs['id'], 'defense', "Schadensreduktion: -{$reduction} Punkte Schaden", ['SOC', 'APT', 'GM', 'CYREM']);
        }

        $reductionPct = $stats['damage_reduction_pct'] ?? 0;
        if ($reductionPct > 0) {
            unset($stats['damage_reduction_pct']);
            $damage = (int)($damage * (100 - $reductionPct) / 100);
        }

        $gs['stats'] = $stats;
        return $damage;
    }

    /** @return array<int,array<string,mixed>> */
    private function applyAptOtherEffects(array &$gs, array &$pgs, array $player, array $effects): array
    {
        $results = [];
        foreach ($effects as $effect) {
            if ($effect['type'] === 'point_change') {
                $this->applyPointChange($gs, $pgs, $effect);
                $results[] = ['type' => 'point_change', 'target' => $effect['target'], 'amount' => $effect['amount']];
            } elseif ($effect['type'] === 'draw_card') {
                array_push($results, ...$this->applyDrawCard($gs, $pgs, $effect['count'], $effect['from_category']));
            } elseif ($effect['type'] === 'reveal') {
                $this->applyReveal($gs, $player);
                $results[] = ['type' => 'reveal', 'target' => $effect['target']];
            } elseif ($effect['type'] === 'extra_play') {
                $stats = $gs['stats'];
                $stats['extra_play'] = $player['id'];
                $gs['stats'] = $stats;
                $results[] = ['type' => 'extra_play', 'target' => $effect['target']];
            } elseif ($effect['type'] === 'discard') {
                $this->applyForcedDiscard($gs, $effect);
                $results[] = ['type' => 'discard', 'target' => $effect['target'], 'card_type' => $effect['card_type']];
            }
        }
        return $results;
    }

    private function handleAptToolSynergy(array &$gs, array &$pgs, ?string $toolClass): int
    {
        if (!$toolClass) {
            return 0;
        }
        $chain = $gs['synergy_chain'];
        $chain[] = $toolClass;
        $gs['synergy_chain'] = $chain;
        if ($this->checkSynergyComplete($chain)) {
            $bonus = Config::SYNERGY_BONUS;
            $pgs['points'] += $bonus;
            $gs['synergy_chain'] = [];
            $this->addLog($gs['id'], 'apt', "Synergie-Kette komplett! APT erhält +{$bonus} Bonus", ['SOC', 'APT', 'GM', 'CYREM']);
            return $bonus;
        }
        return 0;
    }

    private static function checkSynergyComplete(array $chain): bool
    {
        $target = ['RECON', 'LATERAL', 'IMPACT'];
        $idx = 0;
        foreach ($chain as $tc) {
            if ($idx < count($target) && $tc === $target[$idx]) {
                $idx++;
            }
        }
        return $idx === count($target);
    }

    // ── Generic effect application ───────────────────────────

    /** @return array<int,array<string,mixed>> */
    private function applyDrawCard(array &$gs, array &$pgs, int $count, ?string $categoryOverride = null): array
    {
        $player = PlayerRepository::find($this->pdo, $pgs['player_id']);
        if (!$player) {
            return [];
        }

        $targetCategory = $categoryOverride
            ?? ((self::baseRole($player['role']) === 'SOC' && !$pgs['switched_to_apt']) ? 'TOOL' : 'APT_TOOLS');
        $drawnCards = $this->performDraws($gs, $pgs, $count, $targetCategory);

        if ($drawnCards) {
            $roleName = ($player['role'] === 'APT' || $pgs['switched_to_apt']) ? 'apt' : 'soc';
            $this->addLog(
                $gs['id'], $roleName,
                "{$player['name']} zieht " . count($drawnCards) . " Karte(n) aus dem {$targetCategory}-Stapel",
                ['SOC', 'APT', 'GM', 'CYREM']
            );
        }

        return [['type' => 'draw_card', 'count' => count($drawnCards), 'category' => $targetCategory]];
    }

    /** @return array<int,array<string,mixed>> */
    private function performDraws(array &$gs, array &$pgs, int $count, string $category): array
    {
        $drawn = [];
        try {
            $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $category);
            if (!$deck) {
                return [];
            }
            for ($i = 0; $i < $count; $i++) {
                if (!$deck['card_ids']) {
                    $deck = $this->recyclePlayedCards($gs, $deck, $category);
                }
                if ($deck['card_ids']) {
                    [$cardId, $deck] = DeckRepository::drawFrom($deck);
                    $card = CardRepository::find($this->pdo, $cardId);
                    if ($card) {
                        $handItem = CardRepository::toHandItem($card);
                        $pgs['hand'][] = $handItem;
                        $drawn[] = $handItem;
                    }
                }
            }
            DeckRepository::save($this->pdo, $deck);
        } catch (RuntimeException) {
            // mirrors the Python try/except ValueError: pass
        }
        return $drawn;
    }

    /** @return array<int,array<string,mixed>> */
    private function applyParsedEffects(array &$gs, array &$pgs, array $player, array $effectsParsed): array
    {
        $resultEffects = [];
        $stats = $gs['stats'];
        foreach ($effectsParsed as $effect) {
            $handled = $this->applyEffectGroupBasic($gs, $pgs, $player, $effect, $stats, $resultEffects);
            if (!$handled) {
                $this->applyEffectGroupAdvanced($gs, $effect, $stats, $resultEffects);
            }
        }
        $gs['stats'] = $stats;
        return $resultEffects;
    }

    private function applyEffectGroupBasic(array &$gs, array &$pgs, array $player, array $effect, array &$stats, array &$resultEffects): bool
    {
        switch ($effect['type']) {
            case 'point_change':
                $this->applyPointChange($gs, $pgs, $effect);
                $resultEffects[] = ['type' => 'point_change', 'target' => $effect['target'], 'amount' => $effect['amount']];
                return true;
            case 'cost_multiplier':
                $gs['cost_multiplier'] = max(0.1, $gs['cost_multiplier'] * $effect['factor']);
                $resultEffects[] = ['type' => 'cost_multiplier', 'factor' => $effect['factor']];
                return true;
            case 'skip_turn':
                $stats['skip_turn'] = $effect['target'];
                $resultEffects[] = ['type' => 'skip_turn', 'target' => $effect['target']];
                return true;
            case 'draw_card':
                array_push($resultEffects, ...$this->applyDrawCard($gs, $pgs, $effect['count'], $effect['from_category']));
                return true;
            case 'reveal':
                $this->applyReveal($gs, $player);
                $resultEffects[] = ['type' => 'reveal', 'target' => $effect['target']];
                return true;
            case 'extra_play':
                $stats['extra_play'] = $player['id'];
                $resultEffects[] = ['type' => 'extra_play', 'target' => $effect['target']];
                return true;
            case 'discard':
                $resultEffects[] = ['type' => 'discard', 'target' => $effect['target'], 'card_type' => $effect['card_type']];
                $this->applyForcedDiscard($gs, $effect);
                return true;
            case 'point_steal':
                $this->applyPointSteal($gs, $pgs, $effect['amount']);
                $resultEffects[] = ['type' => 'point_steal', 'amount' => $effect['amount']];
                return true;
            case 'insurance':
                $this->applyInsurance($gs, $pgs, $effect['recovery_amount'], $stats);
                $resultEffects[] = ['type' => 'insurance', 'recovery_amount' => $effect['recovery_amount']];
                return true;
            case 'steal_card':
                $this->applyStealCard($gs, $pgs);
                $resultEffects[] = ['type' => 'steal_card'];
                return true;
            case 'stage_advance':
                $this->applyStageAdvance($gs, $pgs, $effect['amount'], $stats);
                $resultEffects[] = ['type' => 'stage_advance', 'amount' => $effect['amount']];
                return true;
            case 'win_game':
                $this->applyWinGame($gs, $pgs, $player);
                $resultEffects[] = ['type' => 'win_game'];
                return true;
            default:
                return false;
        }
    }

    private function applyEffectGroupAdvanced(array &$gs, array $effect, array &$stats, array &$resultEffects): bool
    {
        switch ($effect['type']) {
            case 'remove_card':
                $removed = $this->applyRemoveCard($gs, $effect['card_type'], $effect['count']);
                $resultEffects[] = ['type' => 'remove_card', 'card_type' => $effect['card_type'], 'removed' => $removed];
                return true;
            case 'damage_bonus':
                $stats['damage_bonus'] = $effect['amount'];
                $resultEffects[] = ['type' => 'damage_bonus', 'amount' => $effect['amount']];
                return true;
            case 'negate_next':
                $stats['negate_next'] = $effect['card_type'];
                $resultEffects[] = ['type' => 'negate_next', 'card_type' => $effect['card_type']];
                return true;
            case 'damage_reduction':
                if ($effect['ongoing']) {
                    $stats['damage_reduction_ongoing'] = $effect['amount'];
                } elseif ($effect['percent'] > 0) {
                    $stats['damage_reduction_pct'] = $effect['percent'];
                } else {
                    $stats['damage_reduction'] = ($stats['damage_reduction'] ?? 0) + $effect['amount'];
                }
                $resultEffects[] = ['type' => 'damage_reduction', 'amount' => $effect['amount'], 'percent' => $effect['percent']];
                return true;
            case 'damage_immunity':
                $stats['damage_immune'] = true;
                $resultEffects[] = ['type' => 'damage_immunity'];
                return true;
            case 'prevent_card':
                $stats['prevent_card_type'] = $effect['card_type'];
                $resultEffects[] = ['type' => 'prevent_card', 'card_type' => $effect['card_type']];
                return true;
            case 'peek':
                $peekResult = $this->applyPeekDeck($gs, $effect['deck']);
                $resultEffects[] = ['type' => 'peek', 'deck' => $effect['deck'], 'card' => $peekResult];
                return true;
            default:
                return false;
        }
    }

    // ── Per-category card play ───────────────────────────────

    private function playEvent(array &$gs, array &$pgs, array $player, array $card): array
    {
        $stats = $gs['stats'];
        $negate = $stats['negate_next'] ?? null;
        if ($negate !== null && in_array($negate, ['EVENT', null], true)) {
            unset($stats['negate_next']);
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'system', "Event \"{$card['title']}\" wurde durch Negation aufgehoben!", ['SOC', 'APT', 'GM', 'CYREM']);
            return ['card' => $card, 'effects' => [['type' => 'negated']]];
        }

        $cost = $card['cost'] ?? 0;
        $ongoingRed = $stats['damage_reduction_ongoing'] ?? 0;
        if ($ongoingRed > 0 && $cost > 0) {
            $cost = max(0, $cost - $ongoingRed);
        }

        if (!empty($card['dice_effect'])) {
            $paId = PendingActionRepository::insert($this->pdo, $gs['id'], 'dice_roll', [
                'card' => $card,
                'played_by' => $player['id'],
                'base_cost' => $cost,
            ]);
            $this->addLog($gs['id'], 'system', "{$player['name']} spielt \"{$card['title']}\" – Würfel wird benötigt", ['SOC', 'APT', 'GM', 'CYREM']);
            return ['card' => $card, 'effects' => [['type' => 'dice_needed']], 'pending_dice' => true, 'dice_player_id' => $player['id'], 'pa_id' => $paId];
        }

        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);
        $resultEffects = $this->applyParsedEffects($gs, $pgs, $player, $effectsParsed);

        $this->addLog($gs['id'], $player['role'] === 'APT' ? 'apt' : 'soc', "{$player['name']} spielt \"{$card['title']}\"", ['SOC', 'APT', 'GM', 'CYREM']);
        return ['card' => $card, 'effects' => $resultEffects];
    }

    /**
     * @param bool $costSettled Ob der Punktebetrag der Karte beim Ausspielen
     *                          bereits verrechnet wurde. Bei verdeckt gelegten
     *                          Punktegewinn-Karten ist das NICHT der Fall — dort
     *                          faellt der Gewinn erst bei der Aktivierung an,
     *                          sonst koennte der Gegner am Punktestand ablesen,
     *                          was verdeckt liegt.
     */
    private function playDefense(array &$gs, array &$pgs, array $player, array $card, bool $costSettled = true, bool $logPlay = true): array
    {
        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);

        $cardCost = abs($card['cost'] ?? 0);
        $costEffectSkipped = false;
        $filteredEffects = [];
        foreach ($effectsParsed as $effect) {
            if (
                $costSettled
                && !$costEffectSkipped
                && $effect['type'] === 'point_change'
                && $effect['target'] === 'SOC'
                && $effect['amount'] === $cardCost
                && $cardCost > 0
            ) {
                $costEffectSkipped = true;
                continue;
            }
            $filteredEffects[] = $effect;
        }

        $resultEffects = $this->applyParsedEffects($gs, $pgs, $player, $filteredEffects);

        // Beim Aktivieren einer verdeckten Karte protokolliert
        // activateFacedownCard bereits — sonst stuende dieselbe Karte zweimal
        // im Rundenbericht.
        if ($logPlay) {
            $this->addLog($gs['id'], 'soc', "{$player['name']} spielt \"{$card['title']}\"", ['SOC', 'GM', 'CYREM']);
        }
        return ['card' => $card, 'effects' => $resultEffects];
    }

    private function playManagement(array &$gs, array &$pgs, array $player, array $card): array
    {
        $stats = $gs['stats'];
        $negate = $stats['negate_next'] ?? null;
        if ($negate !== null && in_array($negate, ['MANAGEMENT', null], true)) {
            unset($stats['negate_next']);
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'system', "Management-Karte \"{$card['title']}\" wurde durch Negation aufgehoben!", ['SOC', 'APT', 'GM', 'CYREM']);
            return ['card' => $card, 'effects' => [['type' => 'negated']]];
        }

        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);
        $resultEffects = $this->applyParsedEffects($gs, $pgs, $player, $effectsParsed);

        $logRole = ($player['role'] === 'APT' || $pgs['switched_to_apt']) ? 'apt' : 'soc';
        $this->addLog($gs['id'], $logRole, "{$player['name']} spielt \"{$card['title']}\"", ['SOC', 'APT', 'GM', 'CYREM']);
        return ['card' => $card, 'effects' => $resultEffects];
    }

    private function playInsider(array &$gs, array &$pgs, array $player, array $card): array
    {
        $stats = $gs['stats'];
        $prevent = $stats['prevent_card_type'] ?? null;
        if ($prevent === 'INSIDER') {
            unset($stats['prevent_card_type']);
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'system', "Insider-Karte \"{$card['title']}\" wurde durch aktive Verteidigung verhindert!", ['SOC', 'APT', 'GM', 'CYREM']);
            return ['card' => $card, 'effects' => [['type' => 'prevented']], 'insider_triggered' => false];
        }

        $negate = $stats['negate_next'] ?? null;
        if ($negate !== null && in_array($negate, ['INSIDER', null], true)) {
            unset($stats['negate_next']);
            $gs['stats'] = $stats;
            $this->addLog($gs['id'], 'system', "Insider-Karte \"{$card['title']}\" wurde durch Negation aufgehoben!", ['SOC', 'APT', 'GM', 'CYREM']);
            return ['card' => $card, 'effects' => [['type' => 'negated']], 'insider_triggered' => false];
        }

        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);
        $resultEffects = $this->applyParsedEffects($gs, $pgs, $player, $effectsParsed);

        $isSoc = self::baseRole($player['role']) === 'SOC' && !$pgs['switched_to_apt'];

        if ($isSoc) {
            $pgs['insider_triggered'] = true;
            $pgs['switched_to_apt'] = true;
            $pgs['hand'] = [];
            $this->addLog($gs['id'], 'system', "INSIDER! {$player['name']} wechselt auf die APT-Seite!", ['SOC', 'APT', 'GM', 'CYREM']);
        } else {
            $this->addLog($gs['id'], 'apt', "{$player['name']} spielt Insider-Karte \"{$card['title']}\"", ['APT', 'GM']);
        }

        $this->createCounterWindow($gs, $card, $player);

        return ['card' => $card, 'effects' => $resultEffects, 'insider_triggered' => $isSoc];
    }

    private function playTool(array &$gs, array &$pgs, array $player, array $card, bool $logPlay = true): array
    {
        $activeEffects = $pgs['active_effects'];
        $activeEffects[] = ['card_id' => $card['id'], 'title' => $card['title'], 'text' => $card['text'] ?? []];
        $pgs['active_effects'] = $activeEffects;

        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], null, $card['effects'] ?? null);
        $resultEffects = $this->applyParsedEffects($gs, $pgs, $player, $effectsParsed);

        if ($logPlay) {
            $this->addLog($gs['id'], 'soc', "{$player['name']} setzt \"{$card['title']}\" ein", ['SOC', 'GM']);
        }
        return ['card' => $card, 'effects' => $resultEffects];
    }

    // ── Facedown cards & emergency credit ────────────────────

    public function activateFacedownCard(string $gameStateId, string $playerId, string $cardInstanceId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if ($gs['phase'] !== 'ACTION' || ($gs['stats']['sub_phase'] ?? null) !== 'c') {
            throw new RuntimeException('Karten aktivieren nur in Phase 3c möglich');
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        $stats = $gs['stats'];
        $fd = $stats['facedown_cards'] ?? [];
        $pFd = $fd[$playerId] ?? [];

        $cardToActivate = null;
        foreach ($pFd as $i => $c) {
            if (($c['instance_id'] ?? null) === $cardInstanceId) {
                $cardToActivate = $c;
                unset($pFd[$i]);
                $pFd = array_values($pFd);
                break;
            }
        }

        if (!$cardToActivate) {
            throw new RuntimeException('Karte nicht unter den verdeckten Karten gefunden');
        }

        $fd[$playerId] = $pFd;
        $stats['facedown_cards'] = $fd;
        $gs['stats'] = $stats;

        $pgs['played_cards'][] = $cardToActivate;

        $cat = $cardToActivate['category'] ?? null;
        $result = ['card' => $cardToActivate, 'effects' => []];
        if ($cat === 'DEFENSE') {
            // Beim verdeckten Ablegen wurden nur echte Kosten (> 0) abgezogen.
            // Punktegewinn-Karten (negative Kosten) sind dort unberuehrt
            // geblieben und muessen ihren Effekt jetzt bekommen.
            $costSettled = ($cardToActivate['cost'] ?? 0) > 0;
            $result = $this->playDefense($gs, $pgs, $player, $cardToActivate, $costSettled, false);
        } elseif ($cat === 'TOOL') {
            $result = $this->playTool($gs, $pgs, $player, $cardToActivate, false);
        }

        $this->addLog($gs['id'], 'soc', "SOC aktiviert verdeckte Karte: {$cardToActivate['title']}", ['SOC', 'APT', 'GM', 'CYREM']);

        $result['is_hostile'] = $this->isActionHostile($cardToActivate, 'SOC');

        PlayerGameStateRepository::save($this->pdo, $pgs);
        $this->checkWinAfterPlay($gs, $player, $pgs, $result);

        GameStateRepository::save($this->pdo, $gs);
        return $result;
    }

    public function playCardFacedown(string $gameStateId, string $playerId, string $cardInstanceId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if ($gs['phase'] !== 'ACTION' || ($gs['stats']['sub_phase'] ?? null) !== 'a') {
            throw new RuntimeException('Verdecktes Legen nur in Phase 3a möglich');
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        if (self::baseRole($player['role']) !== 'SOC') {
            throw new RuntimeException('Nur SOC kann Karten verdeckt legen');
        }

        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        [$cardInHand, $cardIndex] = $this->findCardInHand($pgs, $cardInstanceId);

        if (!in_array($cardInHand['category'] ?? null, ['TOOL', 'DEFENSE'], true)) {
            throw new RuntimeException('Nur TOOL- oder DEFENSE-Karten dürfen verdeckt gelegt werden!');
        }

        // Negative Kosten sind bei diesen Karten der Punktegewinn. Der darf beim
        // verdeckten Ablegen NICHT gutgeschrieben werden — sonst verraet der
        // Punktestand sofort, welche Karte dort liegt. Er faellt erst bei der
        // Aktivierung in Phase 3c an (siehe activateFacedownCard/playDefense).
        $baseCost = $cardInHand['cost'] ?? 0;
        $cost = $baseCost > 0 ? (int)($baseCost * $gs['cost_multiplier']) : 0;

        if ($pgs['points'] < $cost) {
            throw new RuntimeException("Nicht genug Punkte ({$pgs['points']}/{$cost})");
        }
        $pgs['points'] -= $cost;

        $hand = $pgs['hand'];
        unset($hand[$cardIndex]);
        $pgs['hand'] = array_values($hand);

        $stats = $gs['stats'];
        $fd = $stats['facedown_cards'] ?? [];
        $pFd = $fd[$playerId] ?? [];
        $pFd[] = $cardInHand;
        $fd[$playerId] = $pFd;
        $stats['facedown_cards'] = $fd;
        $gs['stats'] = $stats;

        $this->addLog($gs['id'], 'soc', "{$player['name']} hat eine Karte verdeckt gelegt.", ['SOC', 'GM', 'CYREM']);
        $this->addLog($gs['id'], 'system', 'SOC hat eine Karte verdeckt gelegt.', ['APT']);

        PlayerGameStateRepository::save($this->pdo, $pgs);
        GameStateRepository::save($this->pdo, $gs);
        return ['success' => true];
    }

    public function useEmergencyCredit(string $gameStateId, string $playerId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        if ($player['role'] !== 'SOC') {
            throw new RuntimeException('Notfall-Kreditlinie ist nur für SOC verfügbar.');
        }

        $stats = $gs['stats'];
        $usedPlayers = $stats['emergency_credit_used'] ?? [];
        if (in_array($playerId, $usedPlayers, true)) {
            throw new RuntimeException('Kreditlinie bereits in diesem Spiel genutzt.');
        }

        $pgs['points'] = 40;

        $originalCount = count($pgs['hand']);
        if ($originalCount > 1) {
            $pgs['hand'] = [$pgs['hand'][0]];
        }

        $usedPlayers[] = $playerId;
        $stats['emergency_credit_used'] = $usedPlayers;
        $gs['stats'] = $stats;

        $discardedCount = $originalCount > 1 ? $originalCount - 1 : 0;
        $this->addLog(
            $gs['id'], 'soc',
            "{$player['name']} nutzt die Notfall-Kreditlinie: Punkte auf 40 zurückgesetzt, {$discardedCount} Karten abgeworfen.",
            ['SOC', 'APT', 'GM', 'CYREM']
        );

        PlayerGameStateRepository::save($this->pdo, $pgs);
        GameStateRepository::save($this->pdo, $gs);
        return ['points' => $pgs['points'], 'hand_size' => count($pgs['hand'])];
    }

    // ── Stage advance & counters ──────────────────────────────

    public function advanceStage(string $gameStateId, string $playerId, ?int $targetStage = null): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        if (!in_array($player['role'], ['APT', 'APT_LLM'], true) && !$pgs['switched_to_apt']) {
            throw new RuntimeException('Nur APT kann Stages erhöhen');
        }
        if (!$gs['apt_target_card_id']) {
            throw new RuntimeException('Kein Ziel gewählt');
        }

        $targetCard = CardRepository::find($this->pdo, $gs['apt_target_card_id']);
        $stages = WinChecker::parseStagesFromCard($targetCard['text'] ?? []);
        $ptsPerStage = WinChecker::parsePointsPerStage($targetCard['footer'] ?? null);

        $maxStage = $stages ? max(array_column($stages, 'index')) : 0;

        $stats = $gs['stats'];
        if (!empty($stats['stage_advanced_this_round'])) {
            throw new RuntimeException('Nur eine Stage-Erhöhung pro Runde erlaubt.');
        }

        $newStage = $targetStage ?? $gs['apt_target_stage'] + 1;

        if ($newStage > $maxStage) {
            throw new RuntimeException('Bereits auf maximaler Stage');
        }
        if ($newStage <= $gs['apt_target_stage']) {
            throw new RuntimeException('Kann nicht zurückgehen');
        }

        $this->validateStageSkip($gs['apt_target_stage'], $newStage, $stages);

        $gs['apt_target_stage'] = $newStage;
        $stats['stage_advanced_this_round'] = true;
        $gs['stats'] = $stats;

        $stageName = "Stage {$newStage}";
        foreach ($stages as $s) {
            if ($s['index'] === $newStage) {
                $stageName = $s['name'];
                break;
            }
        }

        $this->addLog($gs['id'], 'system', "APT erreicht {$stageName}! (+{$ptsPerStage} Punkte)", ['SOC', 'APT', 'GM', 'CYREM']);

        $pgs['points'] += $ptsPerStage;
        PlayerGameStateRepository::save($this->pdo, $pgs);

        $playerStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $decks = DeckRepository::counts($this->pdo, $gs['id']);
        $win = WinChecker::checkWin($gs, $playerStates, $targetCard, 'APT', $decks);
        $result = ['new_stage' => $newStage, 'stage_name' => $stageName, 'points_earned' => $ptsPerStage];
        if ($win) {
            $gs['phase'] = 'GAME_OVER';
            $gs['winner'] = $win[0];
            $gs['win_reason'] = $win[1];
            $result['game_over'] = ['winner' => $win[0], 'reason' => $win[1]];
        }

        GameStateRepository::save($this->pdo, $gs);
        return $result;
    }

    private function validateStageSkip(int $currentStage, int $newStage, array $stages): void
    {
        for ($idx = $currentStage + 1; $idx < $newStage; $idx++) {
            foreach ($stages as $s) {
                if ($s['index'] === $idx && !$s['optional']) {
                    throw new RuntimeException("Stage {$idx} ist nicht optional und kann nicht übersprungen werden");
                }
            }
        }
    }

    public function attemptCounter(string $gameStateId, string $playerId, string $cardInstanceId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);
        $player = PlayerRepository::find($this->pdo, $playerId);

        $pa = PendingActionRepository::findLatestUnresolvedByType($this->pdo, $gs['id'], 'counter_window');
        if (!$pa) {
            throw new RuntimeException('Keine aktive Konter-Möglichkeit');
        }

        $counterName = $pa['data']['counter_name'] ?? '';

        $cardInHand = null;
        $cardIndex = -1;
        foreach ($pgs['hand'] as $i => $c) {
            if (($c['instance_id'] ?? null) === $cardInstanceId) {
                $cardInHand = $c;
                $cardIndex = $i;
                break;
            }
        }

        if (!$cardInHand) {
            throw new RuntimeException(self::ERR_CARD_NOT_IN_HAND);
        }

        if (!CounterSystem::canCounter([$cardInHand], $counterName)) {
            throw new RuntimeException("Diese Karte ist kein gültiger Konter für '{$counterName}'");
        }

        $hand = $pgs['hand'];
        unset($hand[$cardIndex]);
        $pgs['hand'] = array_values($hand);

        PendingActionRepository::markResolved($this->pdo, $pa['id']);

        $originalCard = $pa['data']['card'] ?? [];
        $originalCost = abs($originalCard['cost'] ?? 0);
        if ($originalCost > 0) {
            foreach (PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']) as $socPgs) {
                $socPgs['points'] += $originalCost;
                PlayerGameStateRepository::save($this->pdo, $socPgs);
            }
        }

        $stats = $gs['stats'];
        $stats['counters_used'] = ($stats['counters_used'] ?? 0) + 1;
        $gs['stats'] = $stats;

        $this->addLog($gs['id'], 'soc', "{$player['name']} kontert mit \"{$cardInHand['title']}\"! Effekt negiert.", ['SOC', 'APT', 'GM', 'CYREM']);

        PlayerGameStateRepository::save($this->pdo, $pgs);
        GameStateRepository::save($this->pdo, $gs);
        return ['countered' => true, 'counter_card' => $cardInHand];
    }

    public function declineCounter(string $gameStateId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);

        $pa = PendingActionRepository::findLatestUnresolvedByType($this->pdo, $gs['id'], 'counter_window');
        if ($pa) {
            PendingActionRepository::markResolved($this->pdo, $pa['id']);
            $this->resolveDeferredPaEffects($gs, $pa);
        }

        GameStateRepository::save($this->pdo, $gs);
        return ['declined' => true];
    }

    // ── Dice ──────────────────────────────────────────────────

    public function resolveDice(string $gameStateId, ?int $roll = null, ?string $playerId = null): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            throw new RuntimeException(self::ERR_GAME_STATE_NOT_FOUND);
        }

        $pa = $this->getPendingDiceRoll($gs, $playerId);
        if ($roll === null) {
            $roll = Dice::rollD6();
        }

        $card = $pa['data']['card'] ?? [];
        $diceResult = Dice::resolveEventDice($card['dice_effect'] ?? [], $roll);
        PendingActionRepository::markResolved($this->pdo, $pa['id']);

        if (!empty($pa['data']['is_event_phase'])) {
            $this->applyDiceEventBaseEffects($gs, $pa, $card);
        } else {
            $this->applyDiceBaseCost($gs, $pa['data']['base_cost'] ?? 0);
        }

        $this->applyDicePointsToTargets($gs, $pa, $diceResult);
        $this->addLog($gs['id'], 'system', "Würfelergebnis: {$roll} – {$diceResult['effect_text']}", ['SOC', 'APT', 'GM', 'CYREM']);

        $this->checkPostDiceWinAndCleanup($gs, $pa, $diceResult);

        GameStateRepository::save($this->pdo, $gs);
        return $diceResult;
    }

    private function getPendingDiceRoll(array $gs, ?string $playerId): array
    {
        $pa = PendingActionRepository::findLatestUnresolvedByType($this->pdo, $gs['id'], 'dice_roll');
        if (!$pa) {
            throw new RuntimeException('Kein ausstehender Würfelwurf');
        }
        $playedBy = $pa['data']['played_by'] ?? null;
        if ($playerId && $playedBy && $playerId !== $playedBy) {
            throw new RuntimeException('Nur der aktive Spieler kann würfeln');
        }
        return $pa;
    }

    private function applyDiceEventBaseEffects(array &$gs, array $pa, array $card): void
    {
        $effectsParsed = EffectParser::parseCardEffects($card['text'] ?? [], $card['cost'] ?? null, $card['effects'] ?? null);
        foreach ($effectsParsed as $effect) {
            if ($effect['type'] === 'point_change') {
                $this->applyDicePointChangeEffect($gs, $pa, $effect);
            } elseif ($effect['type'] === 'skip_turn') {
                $stats = $gs['stats'];
                $stats['skip_turn'] = $effect['target'];
                $gs['stats'] = $stats;
            } elseif ($effect['type'] === 'draw_card') {
                $this->applyDiceDrawCardEffect($gs, $pa, $effect);
            }
        }
    }

    private function applyDiceDrawCardEffect(array &$gs, array $pa, array $effect): void
    {
        $playedById = $pa['data']['played_by'] ?? null;
        $targetPgs = $playedById ? PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playedById) : null;
        if (!$targetPgs) {
            $allStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
            $eligible = array_values(array_filter($allStates, fn($p) => in_array(self::baseRole($p['role']), ['SOC', 'APT'], true)));
            if ($eligible) {
                $targetPgs = $eligible[array_rand($eligible)];
            }
        }
        if ($targetPgs) {
            $this->applyDrawCard($gs, $targetPgs, $effect['count'], $effect['from_category']);
        }
    }

    private function applyDicePointChangeEffect(array &$gs, array $pa, array $effect): void
    {
        $targetStates = [];
        if ($effect['target'] === 'SOC') {
            $targetStates = PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']);
        } elseif ($effect['target'] === 'APT') {
            $targetStates = PlayerGameStateRepository::findAptStates($this->pdo, $gs['id']);
        } elseif ($effect['target'] === 'ACTIVE') {
            $playedById = $pa['data']['played_by'] ?? null;
            if ($playedById) {
                $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playedById);
                if ($pgs) {
                    $targetStates = [$pgs];
                }
            }
        }

        foreach ($targetStates as $pgs) {
            $pgs['points'] = max(0, $pgs['points'] + $effect['amount']);
            PlayerGameStateRepository::save($this->pdo, $pgs);
            $role = $pgs['role'] ?? $effect['target'];
            $verb = $effect['amount'] >= 0 ? 'erhält' : 'verliert';
            $this->addLog($gs['id'], mb_strtolower($role), "{$role} {$verb} " . abs($effect['amount']) . ' Punkte (Basis-Ereignis)', ['SOC', 'APT', 'GM']);
        }
    }

    private function applyDiceBaseCost(array &$gs, int $baseCost): void
    {
        if ($baseCost === 0) {
            return;
        }
        foreach (PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']) as $socPgs) {
            $socPgs['points'] = $baseCost > 0 ? max(0, $socPgs['points'] - $baseCost) : $socPgs['points'] + abs($baseCost);
            PlayerGameStateRepository::save($this->pdo, $socPgs);
        }
    }

    private function applyDicePointsToTargets(array &$gs, array $pa, array $diceResult): void
    {
        if ($diceResult['points'] === 0) {
            return;
        }
        $target = $diceResult['target'];
        if ($target === 'SOC') {
            foreach (PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']) as $pgs) {
                $pgs['points'] += $diceResult['points'];
                PlayerGameStateRepository::save($this->pdo, $pgs);
            }
        } elseif ($target === 'APT') {
            foreach (PlayerGameStateRepository::findAptStates($this->pdo, $gs['id']) as $pgs) {
                $pgs['points'] += $diceResult['points'];
                PlayerGameStateRepository::save($this->pdo, $pgs);
            }
        } elseif ($target === 'ACTIVE') {
            $playedById = $pa['data']['played_by'] ?? null;
            if ($playedById) {
                $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playedById);
                if ($pgs) {
                    $pgs['points'] += $diceResult['points'];
                    PlayerGameStateRepository::save($this->pdo, $pgs);
                }
            }
        }
    }

    private function checkPostDiceWinAndCleanup(array &$gs, array $pa, array &$diceResult): void
    {
        $allStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $targetCard = $gs['apt_target_card_id'] ? CardRepository::find($this->pdo, $gs['apt_target_card_id']) : null;
        $decks = DeckRepository::counts($this->pdo, $gs['id']);
        $win = WinChecker::checkWin($gs, $allStates, $targetCard, null, $decks);

        // Die Ereigniskarte wird BEWUSST nicht hier geloescht. Sie verschwand
        // sonst in dem Moment, in dem der Wuerfelwurf aufgeloest ist — faellt
        // der Wurf dem Gegner zu (beim Bot binnen Sekunden), bekam der eigene
        // Spieler die Karte nie zu sehen und musste im Log nachlesen, was
        // passiert ist. Das Aufraeumen passiert beim Verlassen der
        // EVENT-Phase (siehe advancePhase).

        if ($win) {
            $gs['phase'] = 'GAME_OVER';
            $gs['winner'] = $win[0];
            $gs['win_reason'] = $win[1];
            $diceResult['game_over'] = ['winner' => $win[0], 'reason' => $win[1]];
        }
    }

    public function discardCards(string $gameStateId, string $playerId, array $cardInstanceIds): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        $newHand = array_values(array_filter(
            $pgs['hand'],
            fn($c) => !in_array($c['instance_id'] ?? null, $cardInstanceIds, true)
        ));
        $discarded = count($pgs['hand']) - count($newHand);
        $pgs['hand'] = $newHand;

        if (count($pgs['hand']) > Config::HAND_LIMIT) {
            throw new RuntimeException('Noch ' . count($pgs['hand']) . ' Karten – Limit ist ' . Config::HAND_LIMIT);
        }

        $player = PlayerRepository::find($this->pdo, $playerId);
        $this->addLog($gs['id'], 'system', "{$player['name']} wirft {$discarded} Karten ab", ['GM']);

        PlayerGameStateRepository::save($this->pdo, $pgs);
        return ['hand_size' => count($pgs['hand']), 'discarded' => $discarded];
    }

    // ── Misc effect helpers ───────────────────────────────────

    private function applyPeekDeck(array $gs, string $deckName): ?array
    {
        $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $deckName);
        if ($deck && $deck['card_ids']) {
            $card = CardRepository::find($this->pdo, $deck['card_ids'][0]);
            if ($card) {
                return CardRepository::toHandItem($card);
            }
        }
        return null;
    }

    private function applyRemoveCard(array &$gs, ?string $cardType, int $count): int
    {
        if (!$cardType) {
            return 0;
        }
        $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $cardType);
        if (!$deck) {
            return 0;
        }
        $removed = 0;
        $remaining = $deck['card_ids'];
        for ($i = 0; $i < min($count, count($remaining)); $i++) {
            if ($remaining) {
                unset($remaining[array_rand($remaining)]);
                $remaining = array_values($remaining);
                $removed++;
            }
        }
        $deck['card_ids'] = $remaining;
        DeckRepository::save($this->pdo, $deck);
        if ($removed) {
            $this->addLog($gs['id'], 'system', "{$removed} Karte(n) aus dem {$cardType}-Stapel dauerhaft entfernt", ['SOC', 'APT', 'GM', 'CYREM']);
        }
        return $removed;
    }

    private function applyForcedDiscard(array $gs, array $effect): void
    {
        $targetStates = $effect['target'] === 'SOC'
            ? PlayerGameStateRepository::findSocStates($this->pdo, $gs['id'])
            : PlayerGameStateRepository::findAptStates($this->pdo, $gs['id']);

        foreach ($targetStates as $targetPgs) {
            $this->discardFromSinglePlayer($gs, $targetPgs, $effect['count'], $effect['card_type']);
        }
    }

    private function discardFromSinglePlayer(array $gs, array $pgs, int $count, ?string $cardType): void
    {
        $discarded = 0;
        $newHand = [];
        foreach ($pgs['hand'] as $c) {
            if ($discarded < $count && (!$cardType || ($c['category'] ?? null) === $cardType)) {
                $discarded++;
            } else {
                $newHand[] = $c;
            }
        }
        if ($discarded > 0) {
            $pgs['hand'] = $newHand;
            PlayerGameStateRepository::save($this->pdo, $pgs);
            $this->addLog($gs['id'], 'system', "{$pgs['name']} muss {$discarded} " . ($cardType ?? '') . "-Karte(n) abwerfen", ['SOC', 'APT', 'GM', 'CYREM']);
        }
    }

    private function applyReveal(array $gs, array $player): void
    {
        $isSoc = self::baseRole($player['role']) === 'SOC';
        $opponentStates = $isSoc
            ? PlayerGameStateRepository::findAptStates($this->pdo, $gs['id'])
            : PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']);

        foreach ($opponentStates as $oppPgs) {
            $played = $oppPgs['played_cards'];
            if ($played) {
                $lastCard = $played[count($played) - 1];
                $this->addLog($gs['id'], 'system', "Aufgedeckt: {$lastCard['title']} ({$lastCard['category']})", ['SOC', 'APT', 'GM', 'CYREM']);
                return;
            }
            $handSize = count($oppPgs['hand']);
            $this->addLog($gs['id'], 'system', "{$oppPgs['name']} hat {$handSize} Karte(n) auf der Hand.", $isSoc ? ['SOC', 'GM'] : ['APT', 'GM']);
        }
    }

    private function createCounterWindow(array $gs, array $card, array $player, ?int $targetStage = null): void
    {
        $counterName = CounterSystem::parseCounterFromFooter($card['footer'] ?? null);

        if ($counterName) {
            $timeoutSeconds = Config::COUNTER_WINDOW_MS / 1000;
            $paData = ['card' => $card, 'counter_name' => $counterName, 'played_by' => $player['id']];
            if ($targetStage !== null) {
                $paData['target_stage'] = $targetStage;
            }
            $expiresAt = (new DateTimeImmutable('now', new DateTimeZone('UTC')))
                ->modify("+{$timeoutSeconds} seconds")
                ->format('Y-m-d H:i:s');
            PendingActionRepository::insert($this->pdo, $gs['id'], 'counter_window', $paData, $expiresAt);
        } elseif ($targetStage !== null) {
            $this->advanceStage($gs['id'], $player['id'], $targetStage);
            $this->addLog(
                $gs['id'], 'system',
                "Stage-Aufstieg abgeschlossen! (durch {$card['tool_class']}-Karte)",
                ['SOC', 'APT', 'GM', 'CYREM']
            );
        }
    }

    public function resolveExpiredCounters(string $gameStateId): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        if (!$gs) {
            return [];
        }
        $expired = PendingActionRepository::findExpired($this->pdo, $gameStateId, 'counter_window');
        $resolved = [];
        foreach ($expired as $pa) {
            PendingActionRepository::markResolved($this->pdo, $pa['id']);
            $this->resolveDeferredPaEffects($gs, $pa);
            $resolved[] = ['action_id' => $pa['id'], 'card' => $pa['data']['card'] ?? []];
        }
        return $resolved;
    }

    private function resolveDeferredPaEffects(array $gs, array $pa): void
    {
        $targetStage = $pa['data']['target_stage'] ?? null;
        $playedBy = $pa['data']['played_by'] ?? null;
        if ($targetStage !== null && $playedBy) {
            try {
                $this->advanceStage($gs['id'], $playedBy, $targetStage);
                $this->addLog(
                    $gs['id'], 'system',
                    "Stage-Aufstieg abgeschlossen! (durch {$pa['data']['card']['tool_class']}-Karte)",
                    ['SOC', 'APT', 'GM', 'CYREM']
                );
            } catch (RuntimeException) {
                // mirrors Python's `except ValueError: pass`
            }
        }
    }

    private function recyclePlayedCards(array $gs, array $deck, string $category): array
    {
        $allStates = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $recycled = [];
        foreach ($allStates as $pgs) {
            $remaining = [];
            foreach ($pgs['played_cards'] as $card) {
                if (($card['category'] ?? null) === $category && !empty($card['id'])) {
                    $recycled[] = $card['id'];
                } else {
                    $remaining[] = $card;
                }
            }
            $pgs['played_cards'] = $remaining;
            PlayerGameStateRepository::save($this->pdo, $pgs);
        }

        if ($recycled) {
            shuffle($recycled);
            $deck['card_ids'] = $recycled;
            $this->addLog($gs['id'], 'system', "Stapel {$category} wurde neu gemischt (" . count($recycled) . ' Karten)', ['SOC', 'APT', 'GM', 'CYREM']);
        }
        return $deck;
    }

    private function applyInsiderPenalties(array $gs, array $playerStates): void
    {
        foreach ($playerStates as $pgs) {
            if (empty($pgs['insider_card_id']) || $pgs['insider_triggered']) {
                continue;
            }
            $insiderCard = CardRepository::find($this->pdo, $pgs['insider_card_id']);
            if (!$insiderCard) {
                continue;
            }
            $penalty = abs($insiderCard['cost'] ?? 0);
            if ($penalty > 0) {
                $pgs['points'] -= $penalty;
                PlayerGameStateRepository::save($this->pdo, $pgs);
                $this->addLog($gs['id'], 'system', "{$pgs['name']}: Insider-Karte nicht gespielt – {$penalty} Punkte Abzug", ['SOC', 'APT', 'GM', 'CYREM']);
            }
        }
    }

    private function applyPointChange(array &$gs, ?array $triggeringPgs, array $effect): void
    {
        if ($effect['target'] === 'SOC') {
            $this->applyPointsToRole($gs, 'SOC', $effect['amount']);
        } elseif ($effect['target'] === 'APT') {
            $this->applyPointsToRole($gs, 'APT', $effect['amount']);
        } elseif ($effect['target'] === 'ACTIVE') {
            if ($triggeringPgs) {
                $triggeringPgs['points'] += $effect['amount'];
                PlayerGameStateRepository::save($this->pdo, $triggeringPgs);
            }
        } elseif ($effect['target'] === 'OPPONENT') {
            $this->applyPointsToOpponent($gs, $triggeringPgs, $effect['amount']);
        }
    }

    private function applyPointsToRole(array $gs, string $role, int $amount): void
    {
        $states = self::baseRole($role) === 'SOC'
            ? PlayerGameStateRepository::findSocStates($this->pdo, $gs['id'])
            : PlayerGameStateRepository::findAptStates($this->pdo, $gs['id']);
        foreach ($states as $pg) {
            $pg['points'] += $amount;
            PlayerGameStateRepository::save($this->pdo, $pg);
        }
    }

    private function applyPointsToOpponent(array $gs, ?array $triggeringPgs, int $amount): void
    {
        if (!$triggeringPgs) {
            return;
        }
        $player = PlayerRepository::find($this->pdo, $triggeringPgs['player_id']);
        $oppRole = (self::baseRole($player['role']) === 'SOC' && !$triggeringPgs['switched_to_apt']) ? 'APT' : 'SOC';
        $this->applyPointsToRole($gs, $oppRole, $amount);
    }

    /** Steals `amount` points from the opponent role and credits them to the playing player. */
    private function applyPointSteal(array &$gs, array &$pgs, int $amount): void
    {
        $this->applyPointsToOpponent($gs, $pgs, -$amount);
        $pgs['points'] += $amount;
        PlayerGameStateRepository::save($this->pdo, $pgs);
    }

    /** Heals the playing player up to `recoveryAmount` points, once per game. */
    private function applyInsurance(array $gs, array &$pgs, int $recoveryAmount, array &$stats): void
    {
        if (!empty($stats['insurance_used'])) {
            return;
        }
        $stats['insurance_used'] = true;
        if ($pgs['points'] < $recoveryAmount) {
            $pgs['points'] = $recoveryAmount;
            PlayerGameStateRepository::save($this->pdo, $pgs);
            $this->addLog($gs['id'], 'system', "{$pgs['name']} aktiviert Cyber-Versicherung – Punkte auf {$recoveryAmount} geheilt", ['SOC', 'GM', 'CYREM']);
        }
    }

    /** Moves one card from a SOC player's played-cards pile into the playing (APT) player's hand. */
    private function applyStealCard(array $gs, array &$pgs): void
    {
        $socStates = PlayerGameStateRepository::findSocStates($this->pdo, $gs['id']);
        foreach ($socStates as $socPgs) {
            if (empty($socPgs['played_cards'])) {
                continue;
            }
            $stolen = array_pop($socPgs['played_cards']);
            PlayerGameStateRepository::save($this->pdo, $socPgs);
            $pgs['hand'][] = $stolen;
            PlayerGameStateRepository::save($this->pdo, $pgs);
            $this->addLog($gs['id'], 'apt', "{$pgs['name']} stiehlt \"{$stolen['title']}\" aus dem SOC-Abwurfstapel", ['APT', 'GM', 'CYREM']);
            return;
        }
    }

    /** Advances the current APT target's stage by `amount`, capped at the target's max stage. */
    private function applyStageAdvance(array &$gs, array $pgs, int $amount, array &$stats): void
    {
        if (empty($gs['apt_target_card_id'])) {
            return;
        }
        $targetCard = CardRepository::find($this->pdo, $gs['apt_target_card_id']);
        $stages = WinChecker::parseStagesFromCard($targetCard['text'] ?? []);
        $maxStage = $stages ? max(array_column($stages, 'index')) : 0;
        $newStage = min($gs['apt_target_stage'] + $amount, $maxStage);
        if ($newStage <= $gs['apt_target_stage']) {
            return;
        }
        $gs['apt_target_stage'] = $newStage;
        $stats['stage_advanced_this_round'] = true;

        $stageName = "Stage {$newStage}";
        foreach ($stages as $s) {
            if ($s['index'] === $newStage) {
                $stageName = $s['name'];
                break;
            }
        }
        $this->addLog($gs['id'], 'system', "APT erreicht {$stageName} durch Karteneffekt!", ['SOC', 'APT', 'GM', 'CYREM']);
    }

    /** Ends the game immediately in favor of the playing player's side. */
    private function applyWinGame(array &$gs, array $pgs, array $player): void
    {
        $winnerRole = (self::baseRole($player['role']) === 'SOC' && !$pgs['switched_to_apt']) ? 'SOC' : 'APT';
        $gs['phase'] = 'GAME_OVER';
        $gs['winner'] = $winnerRole;
        $gs['win_reason'] = 'instant_win_card';
        $this->addLog($gs['id'], 'system', "Spiel beendet! {$winnerRole} gewinnt (Sofort-Sieg-Karte)", ['SOC', 'APT', 'GM', 'CYREM']);
    }

    public function refillHand(string $gameStateId, string $playerId, int $targetCount = 7): array
    {
        $gs = GameStateRepository::find($this->pdo, $gameStateId);
        $player = PlayerRepository::find($this->pdo, $playerId);
        $pgs = PlayerGameStateRepository::findByGameAndPlayer($this->pdo, $gs['id'], $playerId);

        if (!in_array($gs['phase'], ['BUDGET', 'SHOP'], true)) {
            return [];
        }

        $isApt = $player['role'] === 'APT' || $pgs['switched_to_apt'];
        $aptCats = ['APT_TOOLS', 'INSIDER'];
        $socCats = ['DEFENSE', 'TOOL'];
        $cats = $isApt ? $aptCats : $socCats;

        $drawnCards = [];
        while (count($pgs['hand']) < $targetCount) {
            $cat = $cats[array_rand($cats)];
            $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $cat);
            if (!$deck['card_ids']) {
                $deck = $this->recyclePlayedCards($gs, $deck, $cat);
                if (!$deck['card_ids']) {
                    $cat = $cat === $cats[0] ? $cats[1] : $cats[0];
                    $deck = DeckRepository::findByGameAndCategory($this->pdo, $gs['id'], $cat);
                    if (!$deck['card_ids']) {
                        $deck = $this->recyclePlayedCards($gs, $deck, $cat);
                        if (!$deck['card_ids']) {
                            break;
                        }
                    }
                }
            }

            [$cardId, $deck] = DeckRepository::drawFrom($deck);
            DeckRepository::save($this->pdo, $deck);
            $card = CardRepository::find($this->pdo, $cardId);
            if ($card) {
                $cardItem = CardRepository::toHandItem($card);
                $pgs['hand'][] = $cardItem;
                $drawnCards[] = $cardItem;
            }
        }

        if ($drawnCards) {
            $this->addLog($gs['id'], 'system', "{$player['name']} hat " . count($drawnCards) . ' Karten gezogen.', ['SOC', 'APT', 'GM']);
        }

        PlayerGameStateRepository::save($this->pdo, $pgs);
        return $drawnCards;
    }

    // ── Bot turns ─────────────────────────────────────────────

    /**
     * Find active bots and execute their actions until no more bot actions
     * are possible. Replaces the always-running Python event loop: this
     * is called inline at the end of every human action and defensively
     * from the /state polling endpoint, so bot-only games keep moving.
     */
    public function runBotTurns(string $gameStateId): void
    {
        for ($i = 0; $i < 50; $i++) {
            $gs = GameStateRepository::find($this->pdo, $gameStateId);
            if (!$gs || $gs['phase'] === 'GAME_OVER') {
                break;
            }

            $allPgs = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
            $pendingDiceActions = PendingActionRepository::findUnresolvedByType($this->pdo, $gs['id'], 'dice_roll');
            $counterPa = PendingActionRepository::findLatestUnresolvedByType($this->pdo, $gs['id'], 'counter_window');

            $activeBots = $this->findActiveBots($allPgs, $pendingDiceActions, $counterPa);
            if (!$activeBots) {
                break;
            }

            $botsWhoCanAct = $this->findBotsWhoCanAct($gs, $activeBots, $pendingDiceActions, $counterPa);
            if (!$botsWhoCanAct) {
                break;
            }

            $botPs = $botsWhoCanAct[0];
            $bot = new HeuristicBot($botPs['bot_difficulty'] ?? 'standard');

            $botPendingDice = false;
            foreach ($pendingDiceActions as $pa) {
                if (($pa['data']['played_by'] ?? null) === $botPs['player_id']) {
                    $botPendingDice = true;
                    break;
                }
            }

            $gsView = [
                'phase' => $gs['phase'],
                'apt_target_stage' => $gs['apt_target_stage'],
                'apt_target_choices' => $gs['apt_target_choices'],
                'stats' => $gs['stats'],
                'pending_dice_roll' => $botPendingDice,
                'pending_counter' => $counterPa ? [
                    'counter_name' => $counterPa['data']['counter_name'] ?? null,
                    'card_title' => $counterPa['data']['card']['title'] ?? null,
                    'is_my_turn' => ($counterPa['data']['played_by'] ?? null) !== $botPs['player_id'],
                ] : null,
            ];
            $psView = [
                'player_id' => $botPs['player_id'],
                'role' => $botPs['role'],
                'points' => $botPs['points'],
                'hand' => $botPs['hand'],
            ];

            $action = $bot->decideAction($gsView, $psView);

            try {
                $this->dispatchBotAction($gs['id'], $botPs['player_id'], $action);
            } catch (Throwable $e) {
                error_log('Bot action failed: ' . $e->getMessage());
                try {
                    $this->advancePhase($gs['id'], $botPs['player_id']);
                } catch (Throwable) {
                    // give up on this bot for this tick, outer loop cap prevents infinite retries
                }
                break;
            }
        }
    }

    private function dispatchBotAction(string $gameStateId, string $botPlayerId, array $action): void
    {
        switch ($action['type']) {
            case 'apt_choose_target':
                $this->aptChooseTarget($gameStateId, $botPlayerId, $action['data']['target_card_id']);
                break;
            case 'buy_card':
                $this->buyCard($gameStateId, $botPlayerId, $action['data']['category']);
                break;
            case 'play_card':
                $this->playCard($gameStateId, $botPlayerId, $action['data']['card_instance_id']);
                break;
            case 'play_card_facedown':
                $this->playCardFacedown($gameStateId, $botPlayerId, $action['data']['card_instance_id']);
                break;
            case 'activate_facedown_card':
                $this->activateFacedownCard($gameStateId, $botPlayerId, $action['data']['card_instance_id']);
                break;
            case 'advance_stage':
                $this->advanceStage($gameStateId, $botPlayerId, $action['data']['target_stage'] ?? null);
                break;
            case 'advance_phase':
                $this->advancePhase($gameStateId, $botPlayerId);
                break;
            case 'dice_roll':
                $this->resolveDice($gameStateId, Dice::rollD6(), $botPlayerId);
                break;
            case 'counter':
                $this->attemptCounter($gameStateId, $botPlayerId, $action['data']['card_instance_id']);
                break;
            case 'decline_counter':
                $this->declineCounter($gameStateId);
                break;
            default:
                $this->advancePhase($gameStateId, $botPlayerId);
        }
    }

    /** @return array<int,array<string,mixed>> */
    private function findActiveBots(array $allPgs, array $pendingDiceActions, ?array $counterPa): array
    {
        $activeBots = [];
        foreach ($allPgs as $ps) {
            if (!$ps['is_bot']) {
                continue;
            }
            $canAct = false;
            if (!$ps['phase_ready']) {
                $canAct = true;
            }
            foreach ($pendingDiceActions as $pa) {
                if (($pa['data']['played_by'] ?? null) === $ps['player_id']) {
                    $canAct = true;
                    break;
                }
            }
            if ($counterPa) {
                $attackerId = $counterPa['data']['played_by'] ?? null;
                if ($attackerId !== $ps['player_id']) {
                    $canAct = true;
                }
            }
            if ($canAct) {
                $activeBots[] = $ps;
            }
        }
        return $activeBots;
    }

    /** @return array<int,array<string,mixed>> */
    private function findBotsWhoCanAct(array $gs, array $activeBots, array $pendingDiceActions, ?array $counterPa): array
    {
        $botsWhoCanAct = [];
        $subPhase = $gs['stats']['sub_phase'] ?? 'a';

        foreach ($activeBots as $botPs) {
            $botNeedsToRoll = false;
            foreach ($pendingDiceActions as $pa) {
                if (($pa['data']['played_by'] ?? null) === $botPs['player_id']) {
                    $botNeedsToRoll = true;
                    break;
                }
            }
            if ($botNeedsToRoll) {
                $botsWhoCanAct[] = $botPs;
                continue;
            }

            $isSoc = self::baseRole($botPs['role']) === 'SOC' && !$botPs['switched_to_apt'];
            $isApt = self::baseRole($botPs['role']) === 'APT' || $botPs['switched_to_apt'];

            if ($gs['phase'] === 'SETUP') {
                // Only APT has anything to do during SETUP (choosing a target).
                // A SOC bot offered a turn here has no valid action and would
                // fall through to advance_phase, which is invalid from SETUP —
                // and since it's always first when seated before APT, it would
                // otherwise starve the APT bot of ever getting a turn at all.
                if ($isApt) {
                    $botsWhoCanAct[] = $botPs;
                }
            } elseif (in_array($gs['phase'], ['BUDGET', 'EVENT', 'CLEANUP'], true)) {
                $botsWhoCanAct[] = $botPs;
            } elseif ($gs['phase'] === 'ACTION') {
                if ($counterPa) {
                    $attackerId = $counterPa['data']['played_by'] ?? null;
                    if ($attackerId !== $botPs['player_id']) {
                        $botsWhoCanAct[] = $botPs;
                    }
                } else {
                    if ($subPhase === 'a' && $isSoc) {
                        $botsWhoCanAct[] = $botPs;
                    } elseif ($subPhase === 'b' && $isApt) {
                        $botsWhoCanAct[] = $botPs;
                    } elseif ($subPhase === 'c' && $isSoc) {
                        $botsWhoCanAct[] = $botPs;
                    }
                }
            }
        }
        return $botsWhoCanAct;
    }
}
