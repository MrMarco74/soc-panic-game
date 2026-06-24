<?php

declare(strict_types=1);

/**
 * Port of the WebSocket message dispatch in game-backend/app/api/routes_ws.py
 * (_handle_message), adapted to a single REST POST endpoint. The caller
 * (ActionController) is responsible for running resolveExpiredCounters
 * before dispatch and runBotTurns after — this class only contains the
 * per-action_type routing and payload-specific side effects.
 */
final class ActionDispatcher
{
    private const NO_GAME_NEEDED = [
        'ready', 'pause', 'resume', 'end_game',
        'cyrem_select', 'cyrem_inject', 'cyrem_eval_toggle', 'cyrem_notes',
        'spectator_follow',
    ];

    public static function dispatch(
        PDO $pdo,
        GameEngine $engine,
        array $room,
        array $player,
        ?array $gs,
        string $actionType,
        array $data
    ): array {
        if ($player['role'] === 'SPECTATOR' && !in_array($actionType, ['ready', 'spectator_follow'], true)) {
            throw new RuntimeException('Zuschauer können keine Spielaktionen durchführen');
        }

        if (!in_array($actionType, self::NO_GAME_NEEDED, true) && !$gs) {
            throw new RuntimeException('Spiel wurde noch nicht gestartet');
        }

        $playerId = $player['id'];

        switch ($actionType) {
            case 'choose_target':
                $engine->aptChooseTarget($gs['id'], $playerId, (string)($data['target_card_id'] ?? ''));
                return [];

            case 'advance_phase':
                $isGm = $player['role'] === 'GM';
                return $engine->advancePhase($gs['id'], $playerId, $isGm);

            case 'buy_card':
                $card = $engine->buyCard($gs['id'], $playerId, (string)($data['category'] ?? ''));
                $result = ['card' => $card];
                if (!empty($card['game_over'])) {
                    $result['game_over'] = $card['game_over'];
                }
                return $result;

            case 'play_card':
                return $engine->playCard($gs['id'], $playerId, (string)($data['card_instance_id'] ?? ''));

            case 'play_card_facedown':
                return $engine->playCardFacedown($gs['id'], $playerId, (string)($data['card_instance_id'] ?? ''));

            case 'activate_facedown':
                return $engine->activateFacedownCard($gs['id'], $playerId, (string)($data['card_instance_id'] ?? ''));

            case 'advance_stage':
                return $engine->advanceStage($gs['id'], $playerId, isset($data['target_stage']) ? (int)$data['target_stage'] : null);

            case 'counter':
                return $engine->attemptCounter($gs['id'], $playerId, (string)($data['card_instance_id'] ?? ''));

            case 'decline_counter':
                return $engine->declineCounter($gs['id']);

            case 'dice_roll':
                return $engine->resolveDice($gs['id'], isset($data['roll']) ? (int)$data['roll'] : null, $playerId);

            case 'discard':
                return $engine->discardCards($gs['id'], $playerId, $data['card_instance_ids'] ?? []);

            case 'use_emergency_credit':
                return $engine->useEmergencyCredit($gs['id'], $playerId);

            case 'cyrem_select':
                $room['active_scenario_id'] = $data['scenario_id'] ?? null;
                RoomRepository::save($pdo, $room);
                return [];

            case 'cyrem_inject':
                if ($gs) {
                    $text = mb_substr((string)($data['text'] ?? ''), 0, 2000);
                    GameLogRepository::add($pdo, $gs['id'], 'cyrem', "[CYREM Inject] {$text}", ['GM', 'CYREM']);
                }
                return [];

            case 'cyrem_eval_toggle':
                $checklist = $room['eval_checklist'] ?? [];
                $checklist[$data['key'] ?? ''] = $data['value'] ?? null;
                $room['eval_checklist'] = $checklist;
                RoomRepository::save($pdo, $room);
                return [];

            case 'cyrem_notes':
                $room['cyrem_notes'] = mb_substr((string)($data['text'] ?? ''), 0, 5000);
                RoomRepository::save($pdo, $room);
                return [];

            case 'ready':
                return self::handleReady($pdo, $engine, $room, $player);

            case 'end_game':
                if ($gs) {
                    $gs['phase'] = 'GAME_OVER';
                    $gs['winner'] = 'NONE';
                    $gs['win_reason'] = 'game_ended_by_player';
                    GameStateRepository::save($pdo, $gs);
                    $room['status'] = 'FINISHED';
                    RoomRepository::save($pdo, $room);
                }
                return [];

            case 'pause':
                $room['paused'] = true;
                RoomRepository::save($pdo, $room);
                return [];

            case 'resume':
                $room['paused'] = false;
                RoomRepository::save($pdo, $room);
                return [];

            case 'spectator_follow':
                $side = $data['side'] ?? 'GLOBAL';
                if (!in_array($side, ['GLOBAL', 'SOC', 'APT'], true)) {
                    throw new RuntimeException("Ungültige Perspektive: {$side}");
                }
                return ['follow_side' => $side];

            default:
                throw new RuntimeException("Unknown message type: {$actionType}");
        }
    }

    private static function handleReady(PDO $pdo, GameEngine $engine, array $room, array $player): array
    {
        $player['ready'] = !$player['ready'];
        PlayerRepository::save($pdo, $player);

        $players = PlayerRepository::findByRoomId($pdo, $room['id']);
        $roles = array_column($players, 'role');
        $hasSoc = array_intersect($roles, ['SOC', 'SOC_LLM']) !== [];
        $hasApt = array_intersect($roles, ['APT', 'APT_LLM']) !== [];
        $relevant = array_values(array_filter($players, fn($p) => in_array($p['role'], ['SOC', 'SOC_LLM', 'APT', 'APT_LLM'], true)));
        $allReady = $relevant !== [];
        foreach ($relevant as $p) {
            if (!$p['ready']) {
                $allReady = false;
                break;
            }
        }

        if ($hasSoc && $hasApt && $allReady && $room['status'] === 'LOBBY') {
            $room['status'] = 'IN_GAME';
            RoomRepository::save($pdo, $room);
            $engine->setupGame($room['id']);
            return ['auto_started' => true];
        }

        return ['ready' => $player['ready']];
    }
}
