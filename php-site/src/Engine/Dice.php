<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/dice.py
 */
final class Dice
{
    public static function rollD6(): int
    {
        return random_int(1, 6);
    }

    /**
     * Parse German dice effect string into [target, points].
     *
     *   'SOC -2 Punkte' -> ['SOC', -2]
     *   'Bonus +6 Punkte' -> ['ACTIVE', 6]
     *   'Nichts' -> [null, 0]
     *
     * @return array{0:?string,1:int}
     */
    public static function parseDiceEffect(?string $effectStr): array
    {
        if (!$effectStr || mb_strtolower(trim($effectStr)) === 'nichts') {
            return [null, 0];
        }

        $normalized = str_replace(["\u{2212}", "\u{2013}"], '-', $effectStr);

        if (!preg_match('/([+-]?\d+)\s*Punkte?/u', $normalized, $m)) {
            return [null, 0];
        }
        $points = (int)$m[1];

        $upper = mb_strtoupper($effectStr);
        if (str_contains($upper, 'SOC')) {
            return ['SOC', $points];
        }
        if (str_contains($upper, 'APT')) {
            return ['APT', $points];
        }
        if (str_contains($effectStr, 'Bonus') || str_contains($effectStr, 'bonus')) {
            return ['ACTIVE', $points];
        }
        return ['ACTIVE', $points];
    }

    /**
     * @param array<string,mixed> $cardDiceEffect keys: on_1, on_normal, on_6
     * @return array{roll:int,effect_text:string,target:?string,points:int}
     */
    public static function resolveEventDice(array $cardDiceEffect, int $roll): array
    {
        if ($roll === 1) {
            $effectText = $cardDiceEffect['on_1'] ?? 'Nichts';
        } elseif ($roll === 6) {
            $effectText = $cardDiceEffect['on_6'] ?? 'Nichts';
        } else {
            $effectText = $cardDiceEffect['on_normal'] ?? 'Nichts';
        }

        [$target, $points] = self::parseDiceEffect($effectText);

        return [
            'roll' => $roll,
            'effect_text' => $effectText,
            'target' => $target,
            'points' => $points,
        ];
    }
}
