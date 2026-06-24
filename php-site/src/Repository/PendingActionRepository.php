<?php

declare(strict_types=1);

final class PendingActionRepository
{
    public static function insert(
        PDO $pdo,
        string $gameStateId,
        string $actionType,
        array $data,
        ?string $expiresAt = null
    ): string {
        $id = Uuid::v4();
        $stmt = $pdo->prepare(
            'INSERT INTO pending_actions (id, game_state_id, action_type, data, expires_at, resolved) VALUES '
            . '(:id, :gs, :action_type, :data, :expires_at, :resolved)'
        );
        $stmt->execute([
            'id' => $id,
            'gs' => $gameStateId,
            'action_type' => $actionType,
            'data' => Db::jsonOut($data),
            'expires_at' => $expiresAt,
            'resolved' => Db::boolOut(false),
        ]);
        return $id;
    }

    public static function find(PDO $pdo, string $id): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM pending_actions WHERE id = :id');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    public static function findLatestUnresolvedByType(PDO $pdo, string $gameStateId, string $actionType): ?array
    {
        $stmt = $pdo->prepare(
            'SELECT * FROM pending_actions WHERE game_state_id = :gs AND action_type = :type '
            . 'AND resolved = ' . Db::boolLiteral(false) . ' ORDER BY id DESC LIMIT 1'
        );
        $stmt->execute(['gs' => $gameStateId, 'type' => $actionType]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    /** @return array<int,array<string,mixed>> */
    public static function findUnresolvedByType(PDO $pdo, string $gameStateId, string $actionType): array
    {
        $stmt = $pdo->prepare(
            'SELECT * FROM pending_actions WHERE game_state_id = :gs AND action_type = :type '
            . 'AND resolved = ' . Db::boolLiteral(false)
        );
        $stmt->execute(['gs' => $gameStateId, 'type' => $actionType]);
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    /** @return array<int,array<string,mixed>> all unresolved pending actions for a game state */
    public static function findAllUnresolved(PDO $pdo, string $gameStateId): array
    {
        $stmt = $pdo->prepare(
            'SELECT * FROM pending_actions WHERE game_state_id = :gs AND resolved = ' . Db::boolLiteral(false)
        );
        $stmt->execute(['gs' => $gameStateId]);
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    /** @return array<int,array<string,mixed>> unresolved + expired (expires_at <= now) */
    public static function findExpired(PDO $pdo, string $gameStateId, string $actionType): array
    {
        $stmt = $pdo->prepare(
            'SELECT * FROM pending_actions WHERE game_state_id = :gs AND action_type = :type '
            . 'AND resolved = ' . Db::boolLiteral(false) . ' AND expires_at IS NOT NULL AND expires_at <= ' . Db::now()
        );
        $stmt->execute(['gs' => $gameStateId, 'type' => $actionType]);
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    public static function markResolved(PDO $pdo, string $id): void
    {
        $stmt = $pdo->prepare('UPDATE pending_actions SET resolved = ' . Db::boolLiteral(true) . ' WHERE id = :id');
        $stmt->execute(['id' => $id]);
    }

    public static function resolveAllForGameState(PDO $pdo, string $gameStateId): void
    {
        $stmt = $pdo->prepare(
            'UPDATE pending_actions SET resolved = ' . Db::boolLiteral(true)
            . ' WHERE game_state_id = :gs AND resolved = ' . Db::boolLiteral(false)
        );
        $stmt->execute(['gs' => $gameStateId]);
    }

    private static function hydrate(array $row): array
    {
        $row['data'] = Db::jsonIn($row['data'] ?? null, []);
        $row['resolved'] = (bool)$row['resolved'];
        return $row;
    }
}
