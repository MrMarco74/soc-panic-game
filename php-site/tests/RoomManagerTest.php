<?php
declare(strict_types=1);

class RoomManagerTest {
    public function testMain() {

        require_once __DIR__ . '/bootstrap_db.php';

        try {
            $pdo = test_db_connect();
        } catch (RuntimeException $e) {
            echo "SKIPPED RoomManagerTest: {$e->getMessage()}\n";
            return;
        }
        test_db_reset($pdo);

        $rm = new RoomManager($pdo);

        [$code, $playerId, $token] = $rm->createRoom('Host', 'SOC');
        assertEqual(strlen($code), 6, 'generated room code is 6 characters');
        assertTrue(strlen($token) > 20, 'generated token looks reasonably long/random');

        $room = RoomRepository::findByCode($pdo, $code);
        assertEqual($room['status'], 'LOBBY', 'new room starts in LOBBY status');
        assertEqual($room['host_player_id'], $playerId, 'host_player_id is set to the creating player');

        [$joinedId, $joinedToken] = $rm->joinRoom($code, 'Guest', 'APT');
        assertTrue($joinedId !== $playerId, 'joining player gets a distinct id');

        $players = PlayerRepository::findByRoomId($pdo, $room['id']);
        assertEqual(count($players), 2, 'room now has two players');

        // Role limit: only one APT allowed
        $threw = false;
        try {
            $rm->joinRoom($code, 'SecondApt', 'APT');
        } catch (RuntimeException $e) {
            $threw = true;
        }
        assertTrue($threw, 'second APT player is rejected by role limit');

        // Invalid role rejected
        $threw = false;
        try {
            $rm->joinRoom($code, 'Nobody', 'NOT_A_ROLE');
        } catch (RuntimeException $e) {
            $threw = true;
        }
        assertTrue($threw, 'invalid role is rejected');

        // Bot addition
        $botId = $rm->addBot($code, 'GM', 'standard');
        assertTrue($botId !== null, 'bot player was created');
        $botPlayer = PlayerRepository::find($pdo, $botId);
        assertTrue($botPlayer['is_bot'], 'added player is flagged as a bot');
        assertEqual($botPlayer['role'], 'GM', 'bot has the requested role');

        // Reconnect with wrong token fails
        $threw = false;
        try {
            $rm->reconnect($code, $playerId, 'wrong-token');
        } catch (RuntimeException $e) {
            $threw = true;
        }
        assertTrue($threw, 'reconnect with wrong token is rejected');

        // Reconnect with correct token succeeds
        $reconnected = $rm->reconnect($code, $playerId, $token);
        assertTrue($reconnected['connected'], 'reconnect marks player as connected');

        // startGame by non-host fails
        $threw = false;
        try {
            $rm->startGame($code, $joinedId);
        } catch (RuntimeException $e) {
            $threw = true;
        }
        assertTrue($threw, 'non-host cannot start the game');

        // startGame by host succeeds and creates a game state
        $rm->startGame($code, $playerId);
        $roomAfterStart = RoomRepository::findByCode($pdo, $code);
        assertEqual($roomAfterStart['status'], 'IN_GAME', 'startGame transitions room to IN_GAME');

        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
        assertTrue($gs !== null, 'startGame creates a game state via GameEngine::setupGame');

        echo "RoomManagerTest scenario completed.\n";

    }
}