<?php

declare(strict_types=1);

final class DeckRepository
{
    public static function findByGameAndCategory(PDO $pdo, string $gameStateId, string $category): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM decks WHERE game_state_id = :gs AND category = :cat');
        $stmt->execute(['gs' => $gameStateId, 'cat' => $category]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    /** @return array<int,array<string,mixed>> */
    public static function findAllByGameState(PDO $pdo, string $gameStateId): array
    {
        $stmt = $pdo->prepare('SELECT * FROM decks WHERE game_state_id = :gs');
        $stmt->execute(['gs' => $gameStateId]);
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    /** @return array<string,int> category => remaining card count */
    public static function counts(PDO $pdo, string $gameStateId): array
    {
        $counts = [];
        foreach (self::findAllByGameState($pdo, $gameStateId) as $deck) {
            $counts[$deck['category']] = count($deck['card_ids']);
        }
        return $counts;
    }

    public static function insert(PDO $pdo, array $deck): void
    {
        $stmt = $pdo->prepare(
            'INSERT INTO decks (id, game_state_id, category, card_ids) VALUES (:id, :game_state_id, :category, :card_ids)'
        );
        $stmt->execute([
            'id' => $deck['id'],
            'game_state_id' => $deck['game_state_id'],
            'category' => $deck['category'],
            'card_ids' => Db::jsonOut($deck['card_ids'] ?? []),
        ]);
    }

    public static function save(PDO $pdo, array $deck): void
    {
        $stmt = $pdo->prepare('UPDATE decks SET card_ids = :card_ids WHERE id = :id');
        $stmt->execute([
            'id' => $deck['id'],
            'card_ids' => Db::jsonOut($deck['card_ids'] ?? []),
        ]);
    }

    /** Draw the top card id from a deck array (mutates and returns [card_id, $deck]). */
    public static function drawFrom(array $deck): array
    {
        $remaining = $deck['card_ids'];
        $cardId = array_shift($remaining);
        $deck['card_ids'] = $remaining;
        return [$cardId, $deck];
    }

    private static function hydrate(array $row): array
    {
        $row['card_ids'] = Db::jsonIn($row['card_ids'] ?? null, []);
        return $row;
    }
}
