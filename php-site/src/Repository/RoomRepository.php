<?php

declare(strict_types=1);

final class RoomRepository
{
    /**
     * In-process identity map, scoped to a single request — see the
     * comment on PlayerGameStateRepository::$cache for why this exists.
     *
     * @var array<string,array<string,mixed>>
     */
    private static array $cache = [];

    public static function findByCode(PDO $pdo, string $roomCode): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM rooms WHERE room_code = :code');
        $stmt->execute(['code' => $roomCode]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        return self::$cache[$row['id']] ?? self::hydrate($row);
    }

    public static function find(PDO $pdo, string $id): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM rooms WHERE id = :id');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        return self::$cache[$row['id']] ?? self::hydrate($row);
    }

    public static function codeExists(PDO $pdo, string $code): bool
    {
        $stmt = $pdo->prepare('SELECT 1 FROM rooms WHERE room_code = :code');
        $stmt->execute(['code' => $code]);
        return (bool)$stmt->fetchColumn();
    }

    public static function insert(PDO $pdo, array $room): void
    {
        $stmt = $pdo->prepare(
            'INSERT INTO rooms (id, room_code, status, created_at, host_player_id, active_scenario_id, '
            . 'cyrem_notes, eval_checklist, paused, ai_difficulty) VALUES '
            . '(:id, :room_code, :status, ' . Db::now() . ', :host_player_id, :active_scenario_id, '
            . ':cyrem_notes, :eval_checklist, :paused, :ai_difficulty)'
        );
        $stmt->execute([
            'id' => $room['id'],
            'room_code' => $room['room_code'],
            'status' => $room['status'],
            'host_player_id' => $room['host_player_id'] ?? null,
            'active_scenario_id' => $room['active_scenario_id'] ?? null,
            'cyrem_notes' => $room['cyrem_notes'] ?? null,
            'eval_checklist' => Db::jsonOut($room['eval_checklist'] ?? []),
            'paused' => Db::boolOut((bool)($room['paused'] ?? false)),
            'ai_difficulty' => $room['ai_difficulty'] ?? null,
        ]);
        // Re-fetch rather than caching the insert payload directly: the
        // payload is intentionally partial (e.g. created_at is DB-assigned),
        // so caching it as-is would serve an incomplete row on the next read.
        unset(self::$cache[$room['id']]);
        $fresh = self::find($pdo, $room['id']);
        if ($fresh) {
            self::$cache[$room['id']] = $fresh;
        }
    }

    public static function save(PDO $pdo, array $room): void
    {
        $stmt = $pdo->prepare(
            'UPDATE rooms SET status=:status, host_player_id=:host_player_id, '
            . 'active_scenario_id=:active_scenario_id, cyrem_notes=:cyrem_notes, '
            . 'eval_checklist=:eval_checklist, paused=:paused, ai_difficulty=:ai_difficulty WHERE id=:id'
        );
        $stmt->execute([
            'id' => $room['id'],
            'status' => $room['status'],
            'host_player_id' => $room['host_player_id'] ?? null,
            'active_scenario_id' => $room['active_scenario_id'] ?? null,
            'cyrem_notes' => $room['cyrem_notes'] ?? null,
            'eval_checklist' => Db::jsonOut($room['eval_checklist'] ?? []),
            'paused' => Db::boolOut((bool)($room['paused'] ?? false)),
            'ai_difficulty' => $room['ai_difficulty'] ?? null,
        ]);
        self::$cache[$room['id']] = $room;
    }

    private static function hydrate(array $row): array
    {
        $row['eval_checklist'] = Db::jsonIn($row['eval_checklist'] ?? null, []);
        $row['paused'] = (bool)$row['paused'];
        return $row;
    }
}
