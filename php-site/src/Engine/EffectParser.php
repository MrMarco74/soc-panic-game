<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/effect_parser.py
 *
 * Effects are represented as plain associative arrays (not typed classes —
 * PHP has no cheap dataclass equivalent, and this shape matches the JSON
 * already stored in the `cards.effects` column), e.g.:
 *   ['type' => 'point_change', 'target' => 'SOC', 'amount' => 13]
 */
final class EffectParser
{
    /**
     * @param array<int,array<string,mixed>> $effectsList
     * @return array<int,array<string,mixed>>
     */
    public static function parseStructuredEffects(array $effectsList): array
    {
        $results = [];
        foreach ($effectsList as $eff) {
            $etype = $eff['type'] ?? '';
            switch ($etype) {
                case 'point_change':
                    $results[] = ['type' => 'point_change', 'target' => $eff['target'] ?? 'SOC', 'amount' => $eff['amount'] ?? 0];
                    break;
                case 'cost_multiplier':
                    $results[] = ['type' => 'cost_multiplier', 'factor' => $eff['factor'] ?? 2.0];
                    break;
                case 'skip_turn':
                    $results[] = ['type' => 'skip_turn', 'target' => $eff['target'] ?? 'SOC'];
                    break;
                case 'draw_card':
                    $results[] = ['type' => 'draw_card', 'count' => $eff['count'] ?? 1, 'from_category' => $eff['from'] ?? null];
                    break;
                case 'negate_next':
                    $results[] = ['type' => 'negate_next', 'card_type' => $eff['card_type'] ?? null];
                    break;
                case 'reveal':
                    $results[] = ['type' => 'reveal', 'target' => $eff['target'] ?? 'APT'];
                    break;
                case 'damage_reduction':
                    $results[] = [
                        'type' => 'damage_reduction',
                        'amount' => $eff['amount'] ?? 0,
                        'percent' => $eff['percent'] ?? 0,
                        'ongoing' => $eff['ongoing'] ?? false,
                    ];
                    break;
                case 'damage_immunity':
                    $results[] = ['type' => 'damage_immunity'];
                    break;
                case 'prevent_card':
                    $results[] = ['type' => 'prevent_card', 'card_type' => $eff['card_type'] ?? null];
                    break;
                case 'extra_play':
                    $results[] = ['type' => 'extra_play', 'target' => $eff['target'] ?? 'APT'];
                    break;
                case 'discard':
                    $results[] = [
                        'type' => 'discard',
                        'target' => $eff['target'] ?? 'SOC',
                        'card_type' => $eff['card_type'] ?? null,
                        'count' => $eff['count'] ?? 1,
                    ];
                    break;
                case 'peek':
                    $results[] = ['type' => 'peek', 'deck' => $eff['deck'] ?? 'EVENT'];
                    break;
                case 'remove_card':
                    $results[] = ['type' => 'remove_card', 'card_type' => $eff['card_type'] ?? null, 'count' => $eff['count'] ?? 1];
                    break;
                case 'damage_bonus':
                    $results[] = ['type' => 'damage_bonus', 'amount' => $eff['amount'] ?? 0, 'trigger' => $eff['trigger'] ?? ''];
                    break;
                case 'stage_advance':
                    $results[] = ['type' => 'stage_advance', 'amount' => $eff['amount'] ?? 1];
                    break;
                case 'insurance':
                    $results[] = ['type' => 'insurance', 'recovery_amount' => $eff['amount'] ?? 15];
                    break;
                case 'point_steal':
                    $results[] = ['type' => 'point_steal', 'amount' => $eff['amount'] ?? 0];
                    break;
                case 'steal_card':
                    $results[] = ['type' => 'steal_card'];
                    break;
                case 'win_game':
                    $results[] = ['type' => 'win_game'];
                    break;
                default:
                    $results[] = ['type' => 'raw', 'description' => is_string($eff) ? $eff : json_encode($eff)];
            }
        }
        return $results;
    }

    /**
     * Parse card effects. Prefers structured effects JSON if available,
     * falls back to German text parsing.
     *
     * @param array<int,string> $textLines
     * @param array<int,array<string,mixed>>|null $effectsJson
     * @return array<int,array<string,mixed>>
     */
    public static function parseCardEffects(array $textLines, ?int $cost = null, ?array $effectsJson = null): array
    {
        if ($effectsJson) {
            return self::parseStructuredEffects($effectsJson);
        }

        $effects = [];
        $fullText = implode(' ', $textLines);
        $fullTextN = str_replace(["\u{2212}", "\u{2013}"], '-', $fullText);

        if (preg_match_all('/SOC(?:-Team)?\s+verliert\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => -(int)$n];
            }
        }
        if (preg_match_all('/SOC(?:-Team)?\s+gewinnt\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => (int)$n];
            }
        }
        if (preg_match_all('/SOC\s+erh.lt\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => (int)$n];
            }
        }
        if (preg_match_all('/APT\s+(?:erh.lt|gewinnt|bekommt)\s+\+?(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'APT', 'amount' => (int)$n];
            }
        }
        if (preg_match_all('/APT(?:-Team)?\s+verliert\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'APT', 'amount' => -(int)$n];
            }
        }
        if (preg_match_all('/[Rr]eduziert\s+APT-Punkte\s+um\s+(\d+)/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'APT', 'amount' => -(int)$n];
            }
        }
        if (preg_match_all('/[Aa]ktiver?\s+[Ss]pieler\s+(?:erh.lt|gewinnt|bekommt)\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'ACTIVE', 'amount' => (int)$n];
            }
        }
        if (preg_match_all('/[Aa]ktiver?\s+[Ss]pieler\s+verliert\s+(\d+)\s+Punkte?/u', $fullTextN, $m)) {
            foreach ($m[1] as $n) {
                $effects[] = ['type' => 'point_change', 'target' => 'ACTIVE', 'amount' => -(int)$n];
            }
        }

        if (preg_match('/verdreifacht?/iu', $fullTextN)) {
            $effects[] = ['type' => 'cost_multiplier', 'factor' => 3.0];
        } elseif (preg_match('/verdoppel[nt]/iu', $fullTextN)) {
            $effects[] = ['type' => 'cost_multiplier', 'factor' => 2.0];
        }

        if (preg_match('/[Vv]erhindert\s+(?:eine?\s+)?(?:kommende?\s+)?(.+?)(?:\s+vollst.ndig)?(?:\.|,|$)/u', $fullTextN, $m)) {
            $targetText = mb_strtolower(trim($m[1]));
            $cardType = null;
            if (str_contains($targetText, 'insider') || str_contains($targetText, 'bug')) {
                $cardType = 'INSIDER';
            } elseif (str_contains($targetText, 'apt') && str_contains($targetText, 'tool')) {
                $cardType = 'APT_TOOLS';
            } elseif (str_contains($targetText, 'apt') && str_contains($targetText, 'ziel')) {
                $cardType = 'APT_TARGETS';
            } elseif (str_contains($targetText, 'event') || str_contains($targetText, 'glitch')) {
                $cardType = 'EVENT';
            } elseif (str_contains($targetText, 'social')) {
                $cardType = 'INSIDER';
            }
            $effects[] = ['type' => 'prevent_card', 'card_type' => $cardType];
        } elseif (preg_match('/[Nn]eutralisier/u', $fullTextN)) {
            $targetText = mb_strtolower($fullTextN);
            $cardType = null;
            if (str_contains($targetText, 'apt-tools') || str_contains($targetText, 'apt tools')) {
                $cardType = 'APT_TOOLS';
            } elseif (str_contains($targetText, 'apt')) {
                $cardType = 'APT_TOOLS';
            }
            $effects[] = ['type' => 'negate_next', 'card_type' => $cardType];
        }

        if (preg_match('/[Rr]eduziert\s+(?:den\s+)?Schaden.*?um\s+(\d+)/u', $fullTextN, $m)) {
            $effects[] = ['type' => 'damage_reduction', 'amount' => (int)$m[1], 'percent' => 0, 'ongoing' => false];
        }

        if (preg_match('/50\s*%\s*weniger\s+Schaden/u', $fullTextN)) {
            $effects[] = ['type' => 'damage_reduction', 'amount' => 0, 'percent' => 50, 'ongoing' => false];
        }

        if (preg_match('/keinen\s+Punktverlust/u', $fullTextN)) {
            $effects[] = ['type' => 'damage_immunity'];
        }

        if (preg_match('/[Ee]ntfernt\s+(\d+)\s+.*?dauerhaft/u', $fullTextN, $m)) {
            $effects[] = ['type' => 'remove_card', 'card_type' => 'INSIDER', 'count' => (int)$m[1]];
        }

        if (preg_match('/darf.*ansehen|kann.*ansehen/u', $fullTextN)) {
            $deck = str_contains(mb_strtolower($fullTextN), 'ablagestapel') ? 'DISCARD' : 'EVENT';
            $effects[] = ['type' => 'peek', 'deck' => $deck];
        }

        if (preg_match('/[Rr]unde\s+aussetzen/u', $fullTextN)) {
            $effects[] = ['type' => 'skip_turn', 'target' => 'SOC'];
        }

        if (preg_match('/[Zz]iehe?\s+(?:eine?\s+)?(?:zus.tzliche?\s+)?(\d*)?\s*Karte(?:\s+aus\s+dem\s+(.*?)(?:-Stapel|\s|$))?/u', $fullTextN, $m)) {
            $count = !empty($m[1]) ? (int)$m[1] : 1;
            $sourceRaw = $m[2] ?? '';
            $fromCategory = null;
            if ($sourceRaw !== '') {
                if (str_contains($sourceRaw, 'Bug') || str_contains($sourceRaw, 'Insider')) {
                    $fromCategory = 'INSIDER';
                } elseif (str_contains($sourceRaw, 'Event') || str_contains($sourceRaw, 'Glitch')) {
                    $fromCategory = 'EVENT';
                } elseif (str_contains($sourceRaw, 'Tool')) {
                    $fromCategory = 'TOOL';
                }
            }
            $effects[] = ['type' => 'draw_card', 'count' => $count, 'from_category' => $fromCategory];
        }

        $hasNegateOrPrevent = false;
        foreach ($effects as $e) {
            if ($e['type'] === 'negate_next' || $e['type'] === 'prevent_card') {
                $hasNegateOrPrevent = true;
                break;
            }
        }
        if (!$hasNegateOrPrevent && preg_match('/[Nn]egiert/u', $fullTextN)) {
            $negateType = null;
            $upper = mb_strtoupper($fullText);
            if (str_contains($upper, 'BUG') || str_contains($upper, 'INSIDER')) {
                $negateType = 'INSIDER';
            } elseif (str_contains($fullText, 'Event') || str_contains($upper, 'EVENT')) {
                $negateType = 'EVENT';
            }
            $effects[] = ['type' => 'negate_next', 'card_type' => $negateType];
        }

        if (preg_match('/[Dd]eckt.*auf|aufdecken/u', $fullTextN)) {
            $effects[] = ['type' => 'reveal', 'target' => 'APT'];
        }

        if (preg_match('/[Tt]oolkarte\s+abwerfen|muss.*abwerfen/u', $fullTextN)) {
            $effects[] = ['type' => 'discard', 'target' => 'SOC', 'card_type' => 'TOOL', 'count' => 1];
        }

        if (preg_match('/zweite\s+Karte\s+spielen|sofort.*eine.*zweite/u', $fullTextN)) {
            $effects[] = ['type' => 'extra_play', 'target' => 'APT'];
        }

        if (!$effects && $cost !== null && $cost !== 0) {
            if ($cost < 0) {
                $effects[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => abs($cost)];
            } else {
                $effects[] = ['type' => 'point_change', 'target' => 'SOC', 'amount' => -$cost];
            }
        }

        return $effects;
    }

    /** @param array<int,string> $textLines */
    public static function parsePointValueFromText(array $textLines): ?int
    {
        $fullText = str_replace(["\u{2212}", "\u{2013}"], '-', implode(' ', $textLines));
        if (preg_match('/(\d+)\s+Punkte/u', $fullText, $m)) {
            return (int)$m[1];
        }
        return null;
    }
}
