<?php

declare(strict_types=1);

final class GameStateRepository
{
    /**
     * In-process identity map, scoped to a single request — see the
     * comment on PlayerGameStateRepository::$cache for why this exists.
     *
     * @var array<string,array<string,mixed>>
     */
    private static array $cache = [];

    public static function find(PDO $pdo, string $id, bool $forUpdate = false): ?array
    {
        $sql = 'SELECT * FROM game_states WHERE id = :id' . ($forUpdate ? ' FOR UPDATE' : '');
        $stmt = $pdo->prepare($sql);
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        return self::$cache[$row['id']] ?? self::hydrate($row);
    }

    public static function findByRoomId(PDO $pdo, string $roomId, bool $forUpdate = false): ?array
    {
        $sql = 'SELECT * FROM game_states WHERE room_id = :room_id' . ($forUpdate ? ' FOR UPDATE' : '');
        $stmt = $pdo->prepare($sql);
        $stmt->execute(['room_id' => $roomId]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        return self::$cache[$row['id']] ?? self::hydrate($row);
    }

    public static function insert(PDO $pdo, array $gs): void
    {
        $stmt = $pdo->prepare(
            'INSERT INTO game_states (id, room_id, round_number, phase, max_rounds, cost_multiplier, '
            . 'synergy_chain, winner, win_reason, apt_target_card_id, apt_target_stage, apt_target_choices, '
            . 'stats, current_turn, version) VALUES '
            . '(:id, :room_id, :round_number, :phase, :max_rounds, :cost_multiplier, :synergy_chain, :winner, '
            . ':win_reason, :apt_target_card_id, :apt_target_stage, :apt_target_choices, :stats, :current_turn, :version)'
        );
        $stmt->execute(self::params($gs));
        self::$cache[$gs['id']] = $gs;
    }

    public static function save(PDO $pdo, array $gs): void
    {
        $gs['version'] = ($gs['version'] ?? 1) + 1;
        $stmt = $pdo->prepare(
            'UPDATE game_states SET round_number=:round_number, phase=:phase, max_rounds=:max_rounds, '
            . 'cost_multiplier=:cost_multiplier, synergy_chain=:synergy_chain, winner=:winner, '
            . 'win_reason=:win_reason, apt_target_card_id=:apt_target_card_id, apt_target_stage=:apt_target_stage, '
            . 'apt_target_choices=:apt_target_choices, stats=:stats, current_turn=:current_turn, version=:version '
            . 'WHERE id=:id'
        );
        $params = self::params($gs);
        unset($params['room_id']);
        $stmt->execute($params);
        self::$cache[$gs['id']] = $gs;
    }

    private static function params(array $gs): array
    {
        return [
            'id' => $gs['id'],
            'room_id' => $gs['room_id'],
            'round_number' => $gs['round_number'] ?? 1,
            'phase' => $gs['phase'] ?? 'SETUP',
            'max_rounds' => $gs['max_rounds'] ?? Config::MAX_ROUNDS,
            'cost_multiplier' => $gs['cost_multiplier'] ?? 1.0,
            'synergy_chain' => Db::jsonOut($gs['synergy_chain'] ?? []),
            'winner' => $gs['winner'] ?? null,
            'win_reason' => $gs['win_reason'] ?? null,
            'apt_target_card_id' => $gs['apt_target_card_id'] ?? null,
            'apt_target_stage' => $gs['apt_target_stage'] ?? 0,
            'apt_target_choices' => isset($gs['apt_target_choices']) ? Db::jsonOut($gs['apt_target_choices']) : null,
            'stats' => Db::jsonOut($gs['stats'] ?? []),
            'current_turn' => $gs['current_turn'] ?? null,
            'version' => $gs['version'] ?? 1,
        ];
    }

    private static function hydrate(array $row): array
    {
        $row['synergy_chain'] = Db::jsonIn($row['synergy_chain'] ?? null, []);
        $row['apt_target_choices'] = Db::jsonIn($row['apt_target_choices'] ?? null, null);
        $row['stats'] = Db::jsonIn($row['stats'] ?? null, []);
        $row['cost_multiplier'] = (float)$row['cost_multiplier'];
        $row['round_number'] = (int)$row['round_number'];
        $row['max_rounds'] = (int)$row['max_rounds'];
        $row['apt_target_stage'] = (int)$row['apt_target_stage'];
        $row['version'] = (int)$row['version'];
        return $row;
    }
}
