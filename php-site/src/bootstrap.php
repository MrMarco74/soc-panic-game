<?php

declare(strict_types=1);

error_reporting(E_ALL);
ini_set('display_errors', '0'); // never leak stack traces to clients; logged instead

date_default_timezone_set('UTC');

$root = __DIR__ . '/..';

// Manual require map — no Composer/autoloader dependency.
$files = [
    '/src/Uuid.php',
    '/src/Config.php',
    '/src/Db.php',
    '/src/Response.php',
    '/src/Validation.php',
    '/src/Router.php',

    '/src/Engine/EffectParser.php',
    '/src/Engine/CounterSystem.php',
    '/src/Engine/WinChecker.php',
    '/src/Engine/Dice.php',
    '/src/Engine/HeuristicBot.php',

    '/src/Repository/CardRepository.php',
    '/src/Repository/CyremScenarioRepository.php',
    '/src/Repository/RoomRepository.php',
    '/src/Repository/PlayerRepository.php',
    '/src/Repository/GameStateRepository.php',
    '/src/Repository/PlayerGameStateRepository.php',
    '/src/Repository/DeckRepository.php',
    '/src/Repository/GameLogRepository.php',
    '/src/Repository/PendingActionRepository.php',

    '/src/Engine/GameEngine.php',
    '/src/Rooms/RoomManager.php',
    '/src/StateSync.php',
    '/src/Action/ActionDispatcher.php',
    '/src/Seed/CardLoader.php',
];

foreach ($files as $f) {
    require_once $root . $f;
}
