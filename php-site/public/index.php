<?php

declare(strict_types=1);

require __DIR__ . '/../src/bootstrap.php';

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?? '/';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

$router = new Router();

// ── Rooms ─────────────────────────────────────────────────────

$router->add('POST', '#^/api/rooms$#', function () {
    $body = Validation::readJsonBody();
    Validation::requireFields($body, ['name', 'role']);
    $pdo = Db::connect();
    $rm = new RoomManager($pdo);
    [$code, $playerId, $token] = $rm->createRoom(
        Validation::sanitizeName((string)$body['name']),
        (string)$body['role'],
        isset($body['ai_difficulty']) ? (string)$body['ai_difficulty'] : null
    );
    Response::json(['room_code' => $code, 'player_id' => $playerId, 'token' => $token]);
});

$router->add('POST', '#^/api/rooms/([A-Za-z0-9]{6})/join$#', function ($m) {
    $body = Validation::readJsonBody();
    Validation::requireFields($body, ['name', 'role']);
    $pdo = Db::connect();
    $rm = new RoomManager($pdo);
    [$playerId, $token] = $rm->joinRoom(
        Validation::roomCode($m[1]),
        Validation::sanitizeName((string)$body['name']),
        (string)$body['role']
    );
    Response::json(['player_id' => $playerId, 'token' => $token]);
});

$router->add('GET', '#^/api/rooms/([A-Za-z0-9]{6})$#', function ($m) {
    $pdo = Db::connect();
    $rm = new RoomManager($pdo);
    Response::json($rm->getRoomWithPlayers(Validation::roomCode($m[1])));
});

$router->add('POST', '#^/api/rooms/([A-Za-z0-9]{6})/start$#', function ($m) {
    $body = Validation::readJsonBody();
    Validation::requireFields($body, ['player_id']);
    $pdo = Db::connect();
    $rm = new RoomManager($pdo);
    $rm->startGame(Validation::roomCode($m[1]), (string)$body['player_id']);
    Response::json(['started' => true]);
});

$router->add('POST', '#^/api/rooms/([A-Za-z0-9]{6})/bot$#', function ($m) {
    $body = Validation::readJsonBody();
    Validation::requireFields($body, ['role']);
    $pdo = Db::connect();
    $rm = new RoomManager($pdo);
    $playerId = $rm->addBot(
        Validation::roomCode($m[1]),
        (string)$body['role'],
        isset($body['difficulty']) ? (string)$body['difficulty'] : 'standard'
    );
    Response::json(['player_id' => $playerId]);
});

// ── Polling state + actions ───────────────────────────────────

$router->add('GET', '#^/api/rooms/([A-Za-z0-9]{6})/state$#', function ($m) {
    $roomCode = Validation::roomCode($m[1]);
    $playerId = (string)($_GET['player_id'] ?? '');
    $token = (string)($_GET['token'] ?? '');
    $followSide = isset($_GET['follow_side']) ? (string)$_GET['follow_side'] : null;
    $since = isset($_GET['since']) ? (int)$_GET['since'] : null;

    Validation::requireFields(['player_id' => $playerId, 'token' => $token], ['player_id', 'token']);

    $pdo = Db::connect();
    $room = RoomRepository::findByCode($pdo, $roomCode);
    if (!$room) {
        throw new RuntimeException('Raum nicht gefunden');
    }
    $player = PlayerRepository::findByIdAndToken($pdo, $playerId, $token);
    if (!$player || $player['room_id'] !== $room['id']) {
        throw new RuntimeException('Ungültiger Token');
    }

    $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
    if ($gs) {
        $engine = new GameEngine($pdo);
        $engine->resolveExpiredCounters($gs['id']);
        $engine->runBotTurns($gs['id']);
        $gs = GameStateRepository::findByRoomId($pdo, $room['id']);
    }

    if ($since !== null && $gs && $gs['version'] === $since) {
        Response::json(['unchanged' => true, 'version' => $gs['version']]);
        return;
    }

    $sync = new StateSync($pdo);
    Response::json($sync->createPlayerView($room, $player, $followSide));
});

$router->add('POST', '#^/api/rooms/([A-Za-z0-9]{6})/action$#', function ($m) {
    $roomCode = Validation::roomCode($m[1]);
    $body = Validation::readJsonBody();
    Validation::requireFields($body, ['action_type', 'player_id', 'token']);

    $pdo = Db::connect();
    $room = RoomRepository::findByCode($pdo, $roomCode);
    if (!$room) {
        throw new RuntimeException('Raum nicht gefunden');
    }
    $player = PlayerRepository::findByIdAndToken($pdo, (string)$body['player_id'], (string)$body['token']);
    if (!$player || $player['room_id'] !== $room['id']) {
        throw new RuntimeException('Ungültiger Token');
    }

    $engine = new GameEngine($pdo);
    $gs = GameStateRepository::findByRoomId($pdo, $room['id'], true);
    if ($gs) {
        $engine->resolveExpiredCounters($gs['id']);
    }

    $result = ActionDispatcher::dispatch($pdo, $engine, $room, $player, $gs, (string)$body['action_type'], $body['data'] ?? []);

    if ($gs) {
        $engine->runBotTurns($gs['id']);
    }

    // Re-fetch room/player: ActionDispatcher receives them by value, so any
    // mutation it made (e.g. ready -> auto_started flips room to IN_GAME)
    // only reached the repository's cache/DB, not this local $room/$player.
    $room = RoomRepository::find($pdo, $room['id']);
    $player = PlayerRepository::find($pdo, $player['id']);

    $followSide = $result['follow_side'] ?? (isset($body['follow_side']) ? (string)$body['follow_side'] : null);
    $sync = new StateSync($pdo);
    $view = $sync->createPlayerView($room, $player, $followSide);
    $view['action_result'] = $result;
    Response::json($view);
});

// ── Card / scenario catalog ───────────────────────────────────

$router->add('GET', '#^/api/cards$#', function () {
    $pdo = Db::connect();
    $category = isset($_GET['category']) ? (string)$_GET['category'] : null;
    Response::json(CardRepository::listAll($pdo, $category));
});

$router->add('GET', '#^/api/cards/([a-zA-Z0-9_-]+)$#', function ($m) {
    $pdo = Db::connect();
    $card = CardRepository::find($pdo, $m[1]);
    if (!$card) {
        throw new RuntimeException('Card not found');
    }
    Response::json($card);
});

$router->add('GET', '#^/api/cyrem/scenarios$#', function () {
    $pdo = Db::connect();
    Response::json(CyremScenarioRepository::listAll($pdo));
});

$router->add('GET', '#^/api/cyrem/scenarios/([a-zA-Z0-9_-]+)$#', function ($m) {
    $pdo = Db::connect();
    $scenario = CyremScenarioRepository::find($pdo, $m[1]);
    if (!$scenario) {
        throw new RuntimeException('Scenario not found');
    }
    Response::json($scenario);
});

// ── Frontend ──────────────────────────────────────────────────
// Ohne diese Route liefert "/" ein {"error":"Not found"} — game.js leitet
// aber genau dorthin um, wenn keine Session existiert.

$router->add('GET', '#^/$#', function () {
    $index = __DIR__ . '/index.html';
    if (!is_file($index)) {
        Response::error('Frontend not found', 404);
        return;
    }
    header('Content-Type: text/html; charset=utf-8');
    readfile($index);
});

$router->dispatch($method, $path);
