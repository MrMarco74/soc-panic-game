<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/ws/state_sync.py — builds a fog-of-war filtered
 * game state view for a specific player. Used both by the /action response
 * and by the /state polling endpoint (same payload shape either way).
 */
final class StateSync
{
    private PDO $pdo;

    public function __construct(PDO $pdo)
    {
        $this->pdo = $pdo;
    }

    public function createPlayerView(array $room, array $player, ?string $followSide = null): array
    {
        $gs = GameStateRepository::findByRoomId($this->pdo, $room['id']);
        if (!$gs) {
            return $this->lobbyView($room, $player);
        }

        $allPgs = PlayerGameStateRepository::findAllByGameState($this->pdo, $gs['id']);
        $myPgs = null;
        foreach ($allPgs as $p) {
            if ($p['player_id'] === $player['id']) {
                $myPgs = $p;
                break;
            }
        }

        $decks = DeckRepository::counts($this->pdo, $gs['id']);

        $targetCard = $gs['apt_target_card_id'] ? CardRepository::find($this->pdo, $gs['apt_target_card_id']) : null;

        $role = $player['role'];
        $isSpectator = $role === 'SPECTATOR';

        if ($isSpectator && $followSide) {
            if ($followSide === 'GLOBAL') {
                $effectiveRole = 'GM';
            } elseif (in_array($followSide, ['SOC', 'APT'], true)) {
                $effectiveRole = $followSide;
            } else {
                $effectiveRole = 'GM';
            }
        } else {
            $effectiveRole = $role;
        }
        $effectiveRole = GameEngine::baseRole($effectiveRole);

        $logEntries = $this->filterGameLog($gs['id'], $effectiveRole);

        $activeScenario = $room['active_scenario_id']
            ? CyremScenarioRepository::find($this->pdo, $room['active_scenario_id'])
            : null;

        $myPlayerDict = null;
        if ($isSpectator && in_array($effectiveRole, ['SOC', 'APT'], true)) {
            foreach ($allPgs as $p) {
                if (GameEngine::baseRole($p['role']) === $effectiveRole) {
                    $myPlayerDict = $this->buildMyPlayer($p, $p, false);
                    break;
                }
            }
        } elseif ($myPgs) {
            $myPlayerDict = $this->buildMyPlayer($myPgs, $player, $player['id'] === $room['host_player_id']);
        }

        $view = [
            'room_code' => $room['room_code'],
            'status' => $room['status'],
            'round_number' => $gs['round_number'],
            'phase' => $gs['phase'],
            'max_rounds' => $gs['max_rounds'],
            'cost_multiplier' => $gs['cost_multiplier'],
            'winner' => $gs['winner'],
            'win_reason' => $gs['win_reason'],
            'paused' => $room['paused'],
            'version' => $gs['version'],
            'my_player' => $myPlayerDict,
            'players' => array_map(fn($p) => $this->buildPlayerSummary($p, $effectiveRole), $allPgs),
            'apt_target' => $this->buildTargetView($gs, $targetCard, $effectiveRole),
            'synergy_chain' => $gs['synergy_chain'] ?: [],
            'decks' => $decks,
            'log' => $logEntries,
            'pending_actions' => $this->getPendingActions($gs['id']),
            'stats' => $this->buildStatsView($gs),
            'income_breakdown' => ($gs['phase'] === 'BUDGET') ? ($gs['stats']['income_breakdown'][$effectiveRole] ?? []) : [],
            'apt_target_choices' => in_array($effectiveRole, ['APT', 'GM'], true) ? $gs['apt_target_choices'] : null,
        ];

        if ($isSpectator) {
            $view['is_spectator'] = true;
            $view['spectator_follow'] = $followSide ?: 'GLOBAL';
        }

        if (in_array($effectiveRole, ['CYREM', 'GM'], true)) {
            if ($activeScenario) {
                $view['active_scenario'] = [
                    'id' => $activeScenario['id'],
                    'title' => $activeScenario['title'],
                    'scenario' => $activeScenario['scenario'],
                    'learning_goals' => $activeScenario['learning_goals'],
                    'team_actions' => $activeScenario['team_actions'],
                    'moderator_actions' => $activeScenario['moderator_actions'],
                    'injects' => $activeScenario['injects'],
                    'evaluation' => $activeScenario['evaluation'],
                ];
            }
            $view['cyrem_notes'] = $room['cyrem_notes'];
            $view['eval_checklist'] = $room['eval_checklist'];
        }

        return $view;
    }

    private function buildStatsView(array $gs): array
    {
        $stats = $gs['stats'] ?? [];
        return [
            'current_event_card' => $stats['current_event_card'] ?? null,
            'sub_phase' => $stats['sub_phase'] ?? null,
            'facedown_cards' => $stats['facedown_cards'] ?? [],
            'buys_this_round' => $stats['buys_this_round'] ?? [],
            'apt_stalled_rounds' => $stats['apt_stalled_rounds'] ?? 0,
            'cards_played_soc' => $stats['cards_played_soc'] ?? 0,
            'cards_played_apt' => $stats['cards_played_apt'] ?? 0,
            'counters_used' => $stats['counters_used'] ?? 0,
            'negate_next' => $stats['negate_next'] ?? null,
            'prevent_card_type' => $stats['prevent_card_type'] ?? null,
            'damage_reduction' => $stats['damage_reduction'] ?? 0,
            'damage_reduction_pct' => $stats['damage_reduction_pct'] ?? 0,
            'damage_immune' => $stats['damage_immune'] ?? false,
            'skip_turn' => $stats['skip_turn'] ?? null,
            'extra_play' => $stats['extra_play'] ?? null,
        ];
    }

    private function lobbyView(array $room, array $player): array
    {
        $players = PlayerRepository::findByRoomId($this->pdo, $room['id']);
        return [
            'room_code' => $room['room_code'],
            'status' => $room['status'],
            'round_number' => 0,
            'phase' => $room['status'] === 'LOBBY' ? 'LOBBY' : 'LOADING',
            'max_rounds' => 8,
            'cost_multiplier' => 1.0,
            'winner' => null,
            'win_reason' => null,
            'paused' => false,
            'version' => 0,
            'my_player' => [
                'id' => $player['id'],
                'name' => $player['name'],
                'role' => $player['role'],
                'points' => 0,
                'hand' => [],
                'played_cards' => [],
                'active_effects' => [],
                'insider_triggered' => false,
                'switched_to_apt' => false,
                'is_host' => $player['id'] === $room['host_player_id'],
            ],
            'players' => array_map(fn($p) => [
                'id' => $p['id'],
                'name' => $p['name'],
                'role' => $p['role'],
                'points' => 0,
                'hand_count' => 0,
                'connected' => $p['connected'],
                'ready' => $p['ready'],
            ], $players),
            'apt_target' => null,
            'synergy_chain' => [],
            'decks' => [],
            'log' => [],
            'pending_actions' => [],
        ];
    }

    private function buildMyPlayer(array $pgs, array $player, bool $isHost): array
    {
        return [
            'id' => $player['id'],
            'name' => $player['name'],
            'role' => $player['role'],
            'points' => $pgs['points'],
            'hand' => $pgs['hand'] ?: [],
            'played_cards' => $pgs['played_cards'] ?: [],
            'active_effects' => $pgs['active_effects'] ?: [],
            'insider_triggered' => $pgs['insider_triggered'],
            'switched_to_apt' => $pgs['switched_to_apt'],
            'phase_ready' => $pgs['phase_ready'],
            'is_host' => $isHost,
        ];
    }

    private function buildPlayerSummary(array $pgs, string $viewerRole): array
    {
        $base = [
            'id' => $pgs['player_id'],
            'name' => $pgs['name'] ?? '???',
            'role' => $pgs['role'] ?? '???',
            'points' => $pgs['points'],
            'hand_count' => count($pgs['hand'] ?: []),
            'played_cards' => $pgs['played_cards'] ?: [],
            'connected' => $pgs['connected'] ?? false,
            'ready' => $pgs['ready'] ?? false,
            'phase_ready' => $pgs['phase_ready'],
        ];

        if ($viewerRole === 'GM') {
            $base['hand'] = $pgs['hand'] ?: [];
            $base['active_effects'] = $pgs['active_effects'] ?: [];
            $base['insider_card_id'] = $pgs['insider_card_id'] ?? null;
            $base['insider_triggered'] = $pgs['insider_triggered'];
            $base['switched_to_apt'] = $pgs['switched_to_apt'];
        }

        return $base;
    }

    private function buildTargetView(array $gs, ?array $targetCard, string $viewerRole): ?array
    {
        if (!$gs['apt_target_card_id'] || !$targetCard) {
            return null;
        }

        $stages = WinChecker::parseStagesFromCard($targetCard['text'] ?? []);

        if (in_array($viewerRole, ['APT', 'GM'], true)) {
            return [
                'card_id' => $targetCard['id'],
                'title' => $targetCard['title'],
                'current_stage' => $gs['apt_target_stage'],
                'stages' => array_map(fn($s) => [
                    'index' => $s['index'],
                    'name' => $s['name'],
                    'optional' => $s['optional'],
                    'done' => $s['index'] < $gs['apt_target_stage'],
                    'current' => $s['index'] === $gs['apt_target_stage'],
                ], $stages),
                'points_per_stage' => $targetCard['footer'],
            ];
        }

        if ($viewerRole === 'SOC') {
            return [
                'card_id' => null,
                'title' => 'APT Ziel – Erkenntnisse',
                'current_stage' => $gs['apt_target_stage'],
                'stages' => array_map(fn($s) => [
                    'index' => $s['index'],
                    'name' => '???',
                    'optional' => false,
                    'done' => $s['index'] < $gs['apt_target_stage'],
                    'current' => $s['index'] === $gs['apt_target_stage'],
                ], $stages),
                'points_per_stage' => null,
            ];
        }

        return [
            'card_id' => null,
            'title' => 'APT-Ziel aktiv',
            'current_stage' => $gs['apt_target_stage'],
            'stages' => [],
            'points_per_stage' => null,
        ];
    }

    private function filterGameLog(string $gameStateId, string $role): array
    {
        $entries = [];
        foreach (GameLogRepository::findByGameState($this->pdo, $gameStateId) as $log) {
            $visible = $log['visible_to'] ?: [];
            if (!$visible || in_array($role, $visible, true)) {
                $entries[] = [
                    'timestamp' => $log['timestamp'] ?? '',
                    'entry_type' => $log['entry_type'],
                    'message' => $log['message'],
                ];
            }
        }
        return $entries;
    }

    private function getPendingActions(string $gameStateId): array
    {
        $actions = [];
        foreach (PendingActionRepository::findAllUnresolved($this->pdo, $gameStateId) as $pa) {
            $actions[] = [
                'id' => $pa['id'],
                'action_type' => $pa['action_type'],
                'data' => $pa['data'],
            ];
        }
        return $actions;
    }
}
