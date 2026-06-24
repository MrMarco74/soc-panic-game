<?php

declare(strict_types=1);

final class CardRepository
{
    public static function find(PDO $pdo, string $id): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM cards WHERE id = :id');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    /** @return array<int,string> */
    public static function idsByCategory(PDO $pdo, string $category): array
    {
        $stmt = $pdo->prepare('SELECT id FROM cards WHERE category = :category');
        $stmt->execute(['category' => $category]);
        return array_column($stmt->fetchAll(), 'id');
    }

    /** @return array<int,array<string,mixed>> */
    public static function listAll(PDO $pdo, ?string $category = null): array
    {
        if ($category) {
            $stmt = $pdo->prepare('SELECT * FROM cards WHERE category = :category ORDER BY title');
            $stmt->execute(['category' => $category]);
        } else {
            $stmt = $pdo->query('SELECT * FROM cards ORDER BY category, title');
        }
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    public static function hydrate(array $row): array
    {
        $row['text'] = Db::jsonIn($row['text'] ?? null, []);
        $row['synergy_with'] = Db::jsonIn($row['synergy_with'] ?? null, null);
        $row['dice_effect'] = Db::jsonIn($row['dice_effect'] ?? null, null);
        $row['effects'] = Db::jsonIn($row['effects'] ?? null, []);
        $row['is_free_card'] = (bool)$row['is_free_card'];
        $row['requires_target'] = (bool)$row['requires_target'];
        return $row;
    }

    /** Build the public "hand item" shape — mirrors GameEngine._card_to_hand_item */
    public static function toHandItem(array $card): array
    {
        return [
            'instance_id' => Uuid::v4(),
            'id' => $card['id'],
            'category' => $card['category'],
            'title' => $card['title'],
            'icon' => $card['icon'],
            'cost' => $card['cost'],
            'text' => $card['text'],
            'footer' => $card['footer'],
            'card_type' => $card['card_type'],
            'is_free_card' => $card['is_free_card'],
            'tool_class' => $card['tool_class'],
            'requires_target_stage' => $card['requires_target_stage'],
            'synergy_with' => $card['synergy_with'],
            'dice_effect' => $card['dice_effect'],
            'slug' => $card['slug'],
            'effects' => $card['effects'],
        ];
    }
}
