<?php

declare(strict_types=1);

final class GameLogRepository
{
    /** @param array<int,string> $visibleTo */
    public static function add(PDO $pdo, string $gameStateId, string $entryType, string $message, array $visibleTo): void
    {
        $ts = Db::quoteIdent('timestamp');
        $stmt = $pdo->prepare(
            "INSERT INTO game_logs (id, game_state_id, {$ts}, entry_type, message, visible_to) VALUES "
            . '(:id, :gs, ' . Db::now() . ', :entry_type, :message, :visible_to)'
        );
        $stmt->execute([
            'id' => Uuid::v4(),
            'gs' => $gameStateId,
            'entry_type' => $entryType,
            'message' => $message,
            'visible_to' => Db::jsonOut($visibleTo),
        ]);
    }

    /** @return array<int,array<string,mixed>> ordered oldest first */
    public static function findByGameState(PDO $pdo, string $gameStateId, int $limit = 200): array
    {
        $ts = Db::quoteIdent('timestamp');
        $stmt = $pdo->prepare(
            "SELECT * FROM game_logs WHERE game_state_id = :gs ORDER BY {$ts} DESC LIMIT :lim"
        );
        $stmt->bindValue('gs', $gameStateId);
        $stmt->bindValue('lim', $limit, PDO::PARAM_INT);
        $stmt->execute();
        $rows = array_map(function ($row) {
            $row['visible_to'] = Db::jsonIn($row['visible_to'] ?? null, []);
            return $row;
        }, $stmt->fetchAll());
        return array_reverse($rows);
    }
}
