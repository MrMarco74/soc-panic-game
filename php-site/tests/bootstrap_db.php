<?php

declare(strict_types=1);

/**
 * DB-backed test bootstrap. Loads the full application (engine, repos,
 * room manager, state sync) plus a throwaway test-database connection.
 *
 * Config lives in config/config.test.php (gitignored, like config.php) —
 * copy config/config.test.php.example and point it at a disposable DB,
 * never the production database, since test_db_reset() drops all tables.
 */

if (!defined('SOC_PANIC_TEST_BOOTSTRAPPED')) {
    define('SOC_PANIC_TEST_BOOTSTRAPPED', true);

    $root = __DIR__ . '/..';
    require_once $root . '/src/Uuid.php';
    require_once $root . '/src/Config.php';
    require_once $root . '/src/Db.php';
    require_once $root . '/src/Response.php';
    require_once $root . '/src/Validation.php';
    require_once $root . '/src/Router.php';
    require_once $root . '/src/Engine/EffectParser.php';
    require_once $root . '/src/Engine/CounterSystem.php';
    require_once $root . '/src/Engine/WinChecker.php';
    require_once $root . '/src/Engine/Dice.php';
    require_once $root . '/src/Engine/HeuristicBot.php';
    require_once $root . '/src/Repository/CardRepository.php';
    require_once $root . '/src/Repository/CyremScenarioRepository.php';
    require_once $root . '/src/Repository/RoomRepository.php';
    require_once $root . '/src/Repository/PlayerRepository.php';
    require_once $root . '/src/Repository/GameStateRepository.php';
    require_once $root . '/src/Repository/PlayerGameStateRepository.php';
    require_once $root . '/src/Repository/DeckRepository.php';
    require_once $root . '/src/Repository/GameLogRepository.php';
    require_once $root . '/src/Repository/PendingActionRepository.php';
    require_once $root . '/src/Engine/GameEngine.php';
    require_once $root . '/src/Rooms/RoomManager.php';
    require_once $root . '/src/StateSync.php';
    require_once $root . '/src/Action/ActionDispatcher.php';
    require_once $root . '/src/Seed/CardLoader.php';

    // Test-specific Config/Db: load config.test.php directly rather than
    // through Config::app() (which reads config/config.php, the prod file).
    final class TestConfig
    {
        private static ?array $cfg = null;

        public static function get(): array
        {
            if (self::$cfg === null) {
                $file = __DIR__ . '/../config/config.test.php';
                if (!is_file($file)) {
                    throw new RuntimeException(
                        'config/config.test.php not found — copy config/config.test.php.example and point it at a throwaway test DB.'
                    );
                }
                self::$cfg = require $file;
            }
            return self::$cfg;
        }
    }
}

function test_db_connect(): PDO
{
    $cfg = TestConfig::get();
    $pdo = new PDO($cfg['db_dsn'], $cfg['db_user'], $cfg['db_password'], [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        PDO::ATTR_EMULATE_PREPARES => false,
    ]);

    // Point Config/Db at the same test config so GameEngine/repositories
    // (which call Config::app()/Db::driver()) see the right driver.
    $configFile = sys_get_temp_dir() . '/soc_panic_test_config.php';
    file_put_contents($configFile, '<?php return ' . var_export($cfg, true) . ';');
    $ref = new ReflectionClass('Config');
    $prop = $ref->getProperty('appConfig');
    $prop->setAccessible(true);
    $prop->setValue(null, $cfg);

    return $pdo;
}

function test_db_reset(PDO $pdo): void
{
    $driver = TestConfig::get()['db_driver'] ?? 'pgsql';
    $tables = ['pending_actions', 'game_logs', 'decks', 'player_game_states', 'game_states', 'players', 'rooms', 'cyrem_scenarios', 'cards'];
    $cascade = $driver === 'pgsql' ? ' CASCADE' : '';
    foreach ($tables as $t) {
        $pdo->exec("DROP TABLE IF EXISTS {$t}{$cascade}");
    }

    $schemaFile = __DIR__ . '/../sql/' . ($driver === 'pgsql' ? 'schema.pgsql.sql' : 'schema.mysql.sql');
    $sql = file_get_contents($schemaFile);
    foreach (Db::splitSqlStatements($sql) as $stmt) {
        $pdo->exec($stmt);
    }

    $dataDir = __DIR__ . '/../data';
    CardLoader::seedCards($pdo, $dataDir);
}
