<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/engine/card_loader.py — idempotent upsert of
 * card master data JSON files into the `cards` / `cyrem_scenarios` tables.
 */
final class CardLoader
{
    public const CATEGORY_FILE_MAP = [
        'apttarget.json' => 'APT_TARGETS',
        'apttool.json' => 'APT_TOOLS',
        'event.json' => 'EVENT',
        'management.json' => 'MANAGEMENT',
        'defense.json' => 'DEFENSE',
        'insider.json' => 'INSIDER',
        'tool.json' => 'TOOL',
        'placeholder.json' => 'PLACEHOLDER',
        'expansion_set_1.json' => 'EXPANSION',
        'expansion_set_ai_50.json' => 'EXPANSION',
        'expansion_cards_unique.json' => 'EXPANSION',
    ];

    public static function seedCards(PDO $pdo, string $dataDir): int
    {
        $existingIds = [];
        foreach ($pdo->query('SELECT id FROM cards') as $row) {
            $existingIds[$row['id']] = true;
        }

        $count = 0;

        foreach (self::CATEGORY_FILE_MAP as $filename => $defaultCategory) {
            $filepath = rtrim($dataDir, '/') . '/' . $filename;
            if (!is_file($filepath)) {
                continue;
            }

            $raw = file_get_contents($filepath);
            $cardsData = json_decode($raw, true);
            if (!is_array($cardsData)) {
                fwrite(STDERR, "Skipping {$filename}: invalid JSON\n");
                continue;
            }

            foreach ($cardsData as $cardData) {
                $cardId = $cardData['id'] ?? null;
                if (!$cardId) {
                    continue;
                }

                $category = self::normalizeCategory($cardData['card_type'] ?? $cardData['category'] ?? $defaultCategory);

                $params = [
                    'id' => $cardId,
                    'category' => $category,
                    'title' => $cardData['title'] ?? '',
                    'icon' => $cardData['icon'] ?? null,
                    'cost' => $cardData['cost'] ?? null,
                    'text' => Db::jsonOut($cardData['text'] ?? []),
                    'footer' => $cardData['footer'] ?? null,
                    'card_type' => $cardData['card_type'] ?? null,
                    'is_free_card' => Db::boolOut((bool)($cardData['is_free_card'] ?? false)),
                    'tool_class' => $cardData['tool_class'] ?? null,
                    'requires_target_stage' => $cardData['requires_target_stage'] ?? null,
                    'synergy_with' => isset($cardData['synergy_with']) ? Db::jsonOut($cardData['synergy_with']) : null,
                    'dice_effect' => isset($cardData['dice_effect']) ? Db::jsonOut($cardData['dice_effect']) : null,
                    'effect_type' => $cardData['effect_type'] ?? null,
                    'effect_value' => $cardData['effect_value'] ?? null,
                    'counter_type' => $cardData['counter_type'] ?? null,
                    'play_phase' => $cardData['play_phase'] ?? null,
                    'rarity' => $cardData['rarity'] ?? null,
                    'slug' => $cardData['slug'] ?? null,
                    'requires_target' => Db::boolOut((bool)($cardData['requires_target'] ?? false)),
                    'effects' => Db::jsonOut($cardData['effects'] ?? []),
                ];

                if (isset($existingIds[$cardId])) {
                    $stmt = $pdo->prepare(
                        'UPDATE cards SET category=:category, title=:title, icon=:icon, cost=:cost, text=:text, '
                        . 'footer=:footer, card_type=:card_type, is_free_card=:is_free_card, tool_class=:tool_class, '
                        . 'requires_target_stage=:requires_target_stage, synergy_with=:synergy_with, '
                        . 'dice_effect=:dice_effect, effect_type=:effect_type, effect_value=:effect_value, '
                        . 'counter_type=:counter_type, play_phase=:play_phase, rarity=:rarity, slug=:slug, '
                        . 'requires_target=:requires_target, effects=:effects WHERE id=:id'
                    );
                } else {
                    $stmt = $pdo->prepare(
                        'INSERT INTO cards (id, category, title, icon, cost, text, footer, card_type, is_free_card, '
                        . 'tool_class, requires_target_stage, synergy_with, dice_effect, effect_type, effect_value, '
                        . 'counter_type, play_phase, rarity, slug, requires_target, effects) VALUES '
                        . '(:id, :category, :title, :icon, :cost, :text, :footer, :card_type, :is_free_card, '
                        . ':tool_class, :requires_target_stage, :synergy_with, :dice_effect, :effect_type, :effect_value, '
                        . ':counter_type, :play_phase, :rarity, :slug, :requires_target, :effects)'
                    );
                    $existingIds[$cardId] = true;
                }
                $stmt->execute($params);
                $count++;
            }
        }

        return $count;
    }

    public static function seedCyrem(PDO $pdo, string $path): int
    {
        if (!is_file($path)) {
            return 0;
        }

        $scenarios = json_decode(file_get_contents($path), true);
        if (!is_array($scenarios)) {
            return 0;
        }

        $existingIds = [];
        foreach ($pdo->query('SELECT id FROM cyrem_scenarios') as $row) {
            $existingIds[$row['id']] = true;
        }

        $count = 0;
        foreach ($scenarios as $scenarioData) {
            $scenarioId = $scenarioData['id'] ?? null;
            if (!$scenarioId) {
                continue;
            }

            $params = [
                'id' => $scenarioId,
                'title' => $scenarioData['title'] ?? '',
                'icon' => $scenarioData['icon'] ?? null,
                'card_type' => $scenarioData['card_type'] ?? null,
                'category' => $scenarioData['category'] ?? null,
                'scenario' => Db::jsonOut($scenarioData['scenario'] ?? []),
                'learning_goals' => Db::jsonOut($scenarioData['learning_goals'] ?? []),
                'team_actions' => Db::jsonOut($scenarioData['team_actions'] ?? []),
                'moderator_actions' => Db::jsonOut($scenarioData['moderator_actions'] ?? []),
                'injects' => Db::jsonOut($scenarioData['injects'] ?? []),
                'evaluation' => Db::jsonOut($scenarioData['evaluation'] ?? []),
            ];

            if (isset($existingIds[$scenarioId])) {
                $stmt = $pdo->prepare(
                    'UPDATE cyrem_scenarios SET title=:title, icon=:icon, card_type=:card_type, category=:category, '
                    . 'scenario=:scenario, learning_goals=:learning_goals, team_actions=:team_actions, '
                    . 'moderator_actions=:moderator_actions, injects=:injects, evaluation=:evaluation WHERE id=:id'
                );
            } else {
                $stmt = $pdo->prepare(
                    'INSERT INTO cyrem_scenarios (id, title, icon, card_type, category, scenario, learning_goals, '
                    . 'team_actions, moderator_actions, injects, evaluation) VALUES '
                    . '(:id, :title, :icon, :card_type, :category, :scenario, :learning_goals, :team_actions, '
                    . ':moderator_actions, :injects, :evaluation)'
                );
                $existingIds[$scenarioId] = true;
            }
            $stmt->execute($params);
            $count++;
        }

        return $count;
    }

    private static function normalizeCategory(string $category): string
    {
        $mapping = [
            'APT TARGETS' => 'APT_TARGETS',
            'APT TOOLS' => 'APT_TOOLS',
            'BUG' => 'INSIDER',
        ];
        $key = mb_strtoupper(trim($category));
        return $mapping[$key] ?? str_replace(' ', '_', $key);
    }
}
