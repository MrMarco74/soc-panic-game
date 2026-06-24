<?php

declare(strict_types=1);

final class PlayerRepository
{
    public static function find(PDO $pdo, string $id): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM players WHERE id = :id');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    public static function findByIdAndToken(PDO $pdo, string $id, string $token): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM players WHERE id = :id AND token = :token');
        $stmt->execute(['id' => $id, 'token' => $token]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    /** @return array<int,array<string,mixed>> */
    public static function findByRoomId(PDO $pdo, string $roomId): array
    {
        $stmt = $pdo->prepare('SELECT * FROM players WHERE room_id = :room_id');
        $stmt->execute(['room_id' => $roomId]);
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    public static function insert(PDO $pdo, array $player): void
    {
        $stmt = $pdo->prepare(
            'INSERT INTO players (id, room_id, name, role, token, connected, ready, is_bot, '
            . 'bot_difficulty, last_seen) VALUES '
            . '(:id, :room_id, :name, :role, :token, :connected, :ready, :is_bot, :bot_difficulty, ' . Db::now() . ')'
        );
        $stmt->execute([
            'id' => $player['id'],
            'room_id' => $player['room_id'],
            'name' => $player['name'],
            'role' => $player['role'],
            'token' => $player['token'],
            'connected' => Db::boolOut((bool)($player['connected'] ?? false)),
            'ready' => Db::boolOut((bool)($player['ready'] ?? false)),
            'is_bot' => Db::boolOut((bool)($player['is_bot'] ?? false)),
            'bot_difficulty' => $player['bot_difficulty'] ?? null,
        ]);
    }

    public static function save(PDO $pdo, array $player): void
    {
        $stmt = $pdo->prepare(
            'UPDATE players SET name=:name, role=:role, connected=:connected, ready=:ready, '
            . 'is_bot=:is_bot, bot_difficulty=:bot_difficulty, last_seen=' . Db::now() . ' WHERE id=:id'
        );
        $stmt->execute([
            'id' => $player['id'],
            'name' => $player['name'],
            'role' => $player['role'],
            'connected' => Db::boolOut((bool)($player['connected'] ?? false)),
            'ready' => Db::boolOut((bool)($player['ready'] ?? false)),
            'is_bot' => Db::boolOut((bool)($player['is_bot'] ?? false)),
            'bot_difficulty' => $player['bot_difficulty'] ?? null,
        ]);
    }

    private static function hydrate(array $row): array
    {
        $row['connected'] = (bool)$row['connected'];
        $row['ready'] = (bool)$row['ready'];
        $row['is_bot'] = (bool)$row['is_bot'];
        return $row;
    }
}
