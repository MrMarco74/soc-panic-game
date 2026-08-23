<?php

declare(strict_types=1);

/**
 * Static game-balance constants, mirrors game-backend/app/config.py
 */
final class Config
{
    public const MAX_ROUNDS = 8;
    public const HAND_LIMIT = 7;
    public const MAX_BUYS_PER_ROUND = 3;
    public const SOC_INCOME = 8;
    public const APT_INCOME = 6;
    public const SOC_STARTING_POINTS = 100;
    public const APT_STARTING_POINTS = 20;
    public const APT_INITIAL_HAND = 5;
    public const SOC_LEAD_TOOLS = 3;
    public const COUNTER_WINDOW_MS = 15000;
    public const SYNERGY_BONUS = 15;

    public const MAX_SOC_PLAYERS = 4;
    public const MAX_APT_PLAYERS = 1;
    public const MAX_GM_PLAYERS = 1;
    public const MAX_CYREM_PLAYERS = 1;
    public const MAX_SPECTATOR_PLAYERS = 10;
    public const MAX_LLM_PLAYERS = 1;
    public const MAX_SOC_LLM_PLAYERS = 1;
    public const MAX_APT_LLM_PLAYERS = 1;

    public const SHOP_COSTS = [
        'DEFENSE' => 0,
        'TOOL' => 0,
        'EVENT' => 0,
        'MANAGEMENT' => 0,
        'APT_TOOLS' => 0,
        'INSIDER' => 0,
    ];

    /** @var array<string,mixed>|null */
    private static ?array $appConfig = null;

    public static function app(): array
    {
        if (self::$appConfig === null) {
            $file = __DIR__ . '/../config/config.php';
            if (!is_file($file)) {
                throw new RuntimeException(
                    'config/config.php not found — copy config/config.php.example and fill in DB credentials.'
                );
            }
            self::$appConfig = require $file;
        }
        return self::$appConfig;
    }

    public static function isDev(): bool
    {
        return (self::app()['env'] ?? 'prod') === 'dev';
    }
}
