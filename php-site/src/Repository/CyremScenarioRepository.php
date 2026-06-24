<?php

declare(strict_types=1);

final class CyremScenarioRepository
{
    public static function find(PDO $pdo, string $id): ?array
    {
        $stmt = $pdo->prepare('SELECT * FROM cyrem_scenarios WHERE id = :id');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        return $row ? self::hydrate($row) : null;
    }

    /** @return array<int,array<string,mixed>> */
    public static function listAll(PDO $pdo): array
    {
        $stmt = $pdo->query('SELECT * FROM cyrem_scenarios ORDER BY title');
        return array_map([self::class, 'hydrate'], $stmt->fetchAll());
    }

    private static function hydrate(array $row): array
    {
        $row['scenario'] = Db::jsonIn($row['scenario'] ?? null, []);
        $row['learning_goals'] = Db::jsonIn($row['learning_goals'] ?? null, []);
        $row['team_actions'] = Db::jsonIn($row['team_actions'] ?? null, []);
        $row['moderator_actions'] = Db::jsonIn($row['moderator_actions'] ?? null, []);
        $row['injects'] = Db::jsonIn($row['injects'] ?? null, []);
        $row['evaluation'] = Db::jsonIn($row['evaluation'] ?? null, []);
        return $row;
    }
}
