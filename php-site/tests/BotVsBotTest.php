<?php
declare(strict_types=1);

class BotVsBotTest {
    public function testMain() {

        /**
         * Verifies the core architectural claim of the polling-based migration:
         * a bot-vs-bot game can run to completion purely by repeatedly invoking
         * GameEngine::runBotTurns() — the same call the /state polling endpoint
         * makes on every request — with no human action and no background daemon.
         */

        require_once __DIR__ . '/bootstrap_db.php';

        try {
            $pdo = test_db_connect();
        } catch (RuntimeException $e) {
            echo "SKIPPED BotVsBotTest: {$e->getMessage()}\n";
            return;
        }
        test_db_reset($pdo);

        // createRoom(..., ai_difficulty) only creates ONE bot opponent for a human
        // host — for genuine bot-vs-bot, both seats must be explicit addBot() bots,
        // driven by a non-playing GM host who never needs to act.
        $rm = new RoomManager($pdo);
        [$roomCode, $hostPlayerId] = $rm->createRoom('Observer', 'GM');
        $rm->addBot($roomCode, 'SOC', 'standard');
        $rm->addBot($roomCode, 'APT', 'hard');

        $room = RoomRepository::findByCode($pdo, $roomCode);
        $rm->startGame($roomCode, $hostPlayerId);

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertTrue($gs !== null, 'bot-vs-bot game state was created via createRoom(ai_difficulty=standard)');

        $engine = new GameEngine($pdo);

        // APT bot must choose its target before anything else can proceed —
        // setupGame()'s own runBotTurns() call should already have done this.
        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertTrue($gs['phase'] !== 'SETUP', 'APT bot auto-chose a target during setup, leaving SETUP phase');

        $maxTicks = 300;
        $reachedGameOver = false;
        for ($i = 0; $i < $maxTicks; $i++) {
            $engine->resolveExpiredCounters($gs['id']);
            $engine->runBotTurns($gs['id']);
            $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
            if ($gs['phase'] === 'GAME_OVER') {
                $reachedGameOver = true;
                break;
            }
        }

        assertTrue($reachedGameOver, "bot-vs-bot game reaches GAME_OVER within {$maxTicks} polling ticks (no human action, no daemon)");
        if ($reachedGameOver) {
            assertTrue(in_array($gs['winner'], ['SOC', 'APT'], true), 'GAME_OVER state has a valid winner');
            echo "  Bot-vs-bot game finished: winner={$gs['winner']} reason={$gs['win_reason']} after round {$gs['round_number']}\n";
        }

        echo "BotVsBotTest scenario completed.\n";

    }
}