<?php

declare(strict_types=1);

/**
 * PDO connection factory. Each HTTP request gets one fresh connection
 * (no persistent pool) — mirrors the per-request lifecycle FastAPI's
 * asyncpg pool gave us, just without the pooling.
 */
final class Db
{
    private static ?PDO $pdo = null;

    public static function connect(): PDO
    {
        if (self::$pdo !== null) {
            return self::$pdo;
        }

        $cfg = Config::app();
        $pdo = new PDO($cfg['db_dsn'], $cfg['db_user'], $cfg['db_password'], [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
        ]);

        self::$pdo = $pdo;
        return $pdo;
    }

    public static function driver(): string
    {
        return Config::app()['db_driver'] ?? 'pgsql';
    }

    public static function isPgsql(): bool
    {
        return self::driver() === 'pgsql';
    }

    /** Encode a PHP value to a JSON string for storage in a JSON/JSONB column. */
    public static function jsonOut(mixed $value): string
    {
        return json_encode($value ?? [], JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
    }

    /** Decode a JSON/JSONB column value (string) back into a PHP value. */
    public static function jsonIn(?string $raw, mixed $default = []): mixed
    {
        if ($raw === null || $raw === '') {
            return $default;
        }
        $decoded = json_decode($raw, true);
        return $decoded ?? $default;
    }

    /** Bind a PHP bool the way the active driver expects it. */
    /**
     * PDO sends bound parameters as text by default (emulated prepares are
     * off). A native PHP bool gets stringified to "1"/"" — and "" is not a
     * valid Postgres boolean literal — so pgsql needs the explicit 't'/'f'
     * text form instead.
     */
    public static function boolOut(bool $value): string|int
    {
        return self::isPgsql() ? ($value ? 't' : 'f') : ($value ? 1 : 0);
    }

    /** "NOW()" works identically on both drivers; kept as a single helper for clarity at call sites. */
    public static function now(): string
    {
        return self::isPgsql() ? 'now()' : 'CURRENT_TIMESTAMP';
    }

    /** Quote a reserved-word identifier (e.g. `timestamp`) the way the active driver expects. */
    public static function quoteIdent(string $identifier): string
    {
        return self::isPgsql() ? '"' . $identifier . '"' : '`' . $identifier . '`';
    }

    /** Inline boolean literal for use directly in SQL text (not a bound parameter). */
    public static function boolLiteral(bool $value): string
    {
        if (self::isPgsql()) {
            return $value ? 'TRUE' : 'FALSE';
        }
        return $value ? '1' : '0';
    }

    /**
     * Split a .sql file's contents into individual executable statements.
     * pdo_mysql's exec() does not reliably support multi-statement scripts
     * (unlike pdo_pgsql, which handles them fine), so schema/migration
     * scripts always execute one statement at a time for portability.
     * Strips full-line `-- comments` first so a leading comment block
     * doesn't get glued onto the first real statement by the split.
     *
     * @return array<int,string>
     */
    public static function splitSqlStatements(string $sql): array
    {
        $withoutComments = preg_replace('/^\s*--.*$/m', '', $sql);
        $statements = preg_split('/;\s*\n/', $withoutComments);
        return array_values(array_filter(array_map('trim', $statements), fn($s) => $s !== ''));
    }

    public static function withTransaction(callable $fn): mixed
    {
        $pdo = self::connect();
        $pdo->beginTransaction();
        try {
            $result = $fn($pdo);
            $pdo->commit();
            return $result;
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $e;
        }
    }
}
