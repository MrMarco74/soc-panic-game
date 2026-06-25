<?php
declare(strict_types=1);

class GameEngineTest {
    public function testMain() {

        /**
         * Scenario test against a real (test) database — mirrors the Python
         * test_full_game.py style: set up a game, play through several actions,
         * and confirm the engine state machine behaves as expected end to end.
         *
         * Requires config/config.test.php pointing at a throwaway Postgres DB with
         * the schema applied and cards seeded (see tests/bootstrap_db.php).
         */

        require_once __DIR__ . '/bootstrap_db.php';

        try {
            $pdo = test_db_connect();
        } catch (RuntimeException $e) {
            echo "SKIPPED GameEngineTest: {$e->getMessage()}\n";
            return;
        }
        test_db_reset($pdo);

        $rm = new RoomManager($pdo);
        [$roomCode, $hostPlayerId, $hostToken] = $rm->createRoom('Alice', 'SOC');
        [$aptPlayerId, $aptToken] = $rm->joinRoom($roomCode, 'Bob', 'APT');

        $rm->startGame($roomCode, $hostPlayerId);

        $room = RoomRepository::findByCode($pdo, $roomCode);
        assertEqual($room['status'], 'IN_GAME', 'room transitions to IN_GAME after startGame');

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertTrue($gs !== null, 'game state was created');
        assertEqual($gs['phase'], 'SETUP', 'game starts in SETUP phase');
        assertTrue(is_array($gs['apt_target_choices']) && count($gs['apt_target_choices']) > 0, 'APT received target choices');

        $engine = new GameEngine($pdo);

        $targetChoice = $gs['apt_target_choices'][0];
        $engine->aptChooseTarget($gs['id'], $aptPlayerId, (string)$targetChoice['id']);

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertEqual($gs['phase'], 'BUDGET', 'choosing a target advances to BUDGET phase');
        assertEqual($gs['apt_target_card_id'], $targetChoice['id'], 'apt_target_card_id is set to the chosen card');

        // aptChooseTarget already ran startBudgetPhase() once, so one round of
        // income (SOC_INCOME / APT_INCOME) has already been added to the starting points.
        $socPgs = PlayerGameStateRepository::findByGameAndPlayer($pdo, $gs['id'], $hostPlayerId);
        assertEqual($socPgs['points'], Config::SOC_STARTING_POINTS + Config::SOC_INCOME, 'SOC starts with configured starting points plus first budget income');

        $aptPgs = PlayerGameStateRepository::findByGameAndPlayer($pdo, $gs['id'], $aptPlayerId);
        assertEqual($aptPgs['points'], Config::APT_STARTING_POINTS * 2 + Config::APT_INCOME, 'APT starts with double starting points plus first budget income');

        assertTrue(count($socPgs['hand']) > 0, 'SOC hand was refilled during BUDGET phase setup');

        // Buy a DEFENSE card for SOC and confirm points are deducted and hand grows
        $handBefore = count($socPgs['hand']);
        $pointsBefore = $socPgs['points'];
        $bought = $engine->buyCard($gs['id'], $hostPlayerId, 'DEFENSE');
        assertTrue(isset($bought['instance_id']), 'buyCard returns a hand item with instance_id');

        $socPgsAfter = PlayerGameStateRepository::findByGameAndPlayer($pdo, $gs['id'], $hostPlayerId);
        assertTrue($socPgsAfter['points'] < $pointsBefore, 'buying a card deducts points');
        assertEqual(count($socPgsAfter['hand']), $handBefore + 1, 'buying a card adds it to hand');

        // APT cannot buy SOC-only categories
        $threw = false;
        try {
            $engine->buyCard($gs['id'], $aptPlayerId, 'DEFENSE');
        } catch (RuntimeException $e) {
            $threw = true;
        }
        assertTrue($threw, 'APT cannot buy DEFENSE cards (shop access validation)');

        // Advance through BUDGET -> EVENT (both players ready)
        $engine->advancePhase($gs['id'], $hostPlayerId);
        $engine->advancePhase($gs['id'], $aptPlayerId);

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertEqual($gs['phase'], 'EVENT', 'after both players ready in BUDGET, phase advances to EVENT');

        // Advance through EVENT -> ACTION (both players ready)
        $engine->advancePhase($gs['id'], $hostPlayerId);
        $engine->advancePhase($gs['id'], $aptPlayerId);

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertEqual($gs['phase'], 'ACTION', 'after both players ready in EVENT, phase advances to ACTION');
        assertEqual($gs['stats']['sub_phase'] ?? null, 'a', 'ACTION phase starts in sub-phase a (SOC facedown)');

        // Sub-phase a: SOC (the only active SOC player) skips facedown play -> sub_phase b
        $engine->advancePhase($gs['id'], $hostPlayerId);
        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertEqual($gs['stats']['sub_phase'] ?? null, 'b', 'advancing in sub-phase a moves to sub-phase b');

        // Sub-phase b: APT plays an APT_TOOLS card if one was drawn into hand by the
        // BUDGET-phase refill, exercising play_card -> _play_apt_tool -> counter window.
        $aptPgs = PlayerGameStateRepository::findByGameAndPlayer($pdo, $gs['id'], $aptPlayerId);
        $aptToolCard = null;
        foreach ($aptPgs['hand'] as $c) {
            $cost = (int)(($c['cost'] ?? 0) * $gs['cost_multiplier']);
            if (
                ($c['category'] ?? null) === 'APT_TOOLS'
                && ($c['requires_target_stage'] ?? 0) <= $gs['apt_target_stage']
                && $cost <= $aptPgs['points']
            ) {
                $aptToolCard = $c;
                break;
            }
        }

        if ($aptToolCard) {
            $playResult = $engine->playCard($gs['id'], $aptPlayerId, $aptToolCard['instance_id']);
            assertTrue(isset($playResult['card']), 'playing an APT tool card returns a card result');
            assertTrue(array_key_exists('is_hostile', $playResult), 'play_card result includes is_hostile flag');

            $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
            // Either the attack auto-revealed/was negated (stays sub_phase b), or it
            // succeeded and opened sub_phase c for SOC to react/counter.
            assertTrue(in_array($gs['stats']['sub_phase'] ?? null, ['b', 'c'], true), 'after APT plays an attack, sub-phase is b (negated/auto-revealed) or c (awaiting SOC reaction)');

            if (($gs['stats']['sub_phase'] ?? null) === 'c') {
                // SOC has no facedown card to activate in this scenario; just pass.
                $engine->advancePhase($gs['id'], $hostPlayerId);
                $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
                assertEqual($gs['stats']['sub_phase'] ?? null, 'b', 'SOC passing in sub-phase c returns control to sub-phase b');
            }
        } else {
            echo "  (no playable APT_TOOLS card drawn this run — skipping attack-card assertions)\n";
        }

        // APT ends its turn -> ACTION phase completes -> CLEANUP
        $engine->advancePhase($gs['id'], $aptPlayerId);
        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertEqual($gs['phase'], 'CLEANUP', 'APT finishing sub-phase b advances the game to CLEANUP');

        // Both players ready in CLEANUP -> round 2 begins (BUDGET) since no win condition yet
        $engine->advancePhase($gs['id'], $hostPlayerId);
        $engine->advancePhase($gs['id'], $aptPlayerId);
        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertTrue(
            ($gs['phase'] === 'BUDGET' && $gs['round_number'] === 2) || $gs['phase'] === 'GAME_OVER',
            'CLEANUP advances to round 2 BUDGET (or ends the game if a win condition triggered)'
        );

        echo "GameEngineTest scenario completed.\n";

    }
}