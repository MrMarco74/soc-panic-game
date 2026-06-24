<?php

declare(strict_types=1);

/**
 * Rows are always returned joined with the owning player's role/is_bot/
 * bot_difficulty/name — the Python code accesses pgs.player.role
 * constantly via a SQLAlchemy relationship; PHP has no lazy relationship
 * loading, so the join happens up front instead.
 */
final class PlayerGameStateRepository
{
    private const SELECT = 'SELECT pgs.*, p.role AS player_role, p.name AS player_name, '
        . 'p.is_bot AS player_is_bot, p.bot_difficulty AS player_bot_difficulty '
        . 'FROM player_game_states pgs JOIN players p ON p.id = pgs.player_id';

    /**
     * In-process identity map, scoped to a single request (a fresh PHP
     * process per request means this never leaks between requests).
     * Without it, a save() in one nested call followed by a fresh DB read
     * in another would silently see stale data — the same row visible
     * through two different in-memory copies that drift apart. Mirrors
     * what SQLAlchemy's session identity map gives the Python code for
     * free.
     *
     * @var array<string,array<string,mixed>>
     */
    private static array $cache = [];

    public static function findByGameAndPlayer(PDO $pdo, string $gameStateId, string $playerId): ?array
    {
        $stmt = $pdo->prepare(self::SELECT . ' WHERE pgs.game_state_id = :gs AND pgs.player_id = :pid');
        $stmt->execute(['gs' => $gameStateId, 'pid' => $playerId]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        $hydrated = self::hydrate($row);
        return self::$cache[$hydrated['id']] ?? $hydrated;
    }

    /** @return array<int,array<string,mixed>> */
    public static function findAllByGameState(PDO $pdo, string $gameStateId): array
    {
        $stmt = $pdo->prepare(self::SELECT . ' WHERE pgs.game_state_id = :gs');
        $stmt->execute(['gs' => $gameStateId]);
        return array_map(
            fn($row) => self::$cache[$row['id']] ?? self::hydrate($row),
            $stmt->fetchAll()
        );
    }

    /** @return array<int,array<string,mixed>> */
    public static function findSocStates(PDO $pdo, string $gameStateId): array
    {
        return array_values(array_filter(
            self::findAllByGameState($pdo, $gameStateId),
            fn($p) => self::baseRole($p['role']) === 'SOC' && !$p['switched_to_apt']
        ));
    }

    /** @return array<int,array<string,mixed>> */
    public static function findAptStates(PDO $pdo, string $gameStateId): array
    {
        return array_values(array_filter(
            self::findAllByGameState($pdo, $gameStateId),
            fn($p) => self::baseRole($p['role']) === 'APT' || $p['switched_to_apt']
        ));
    }

    public static function insert(PDO $pdo, array $pgs): void
    {
        $stmt = $pdo->prepare(
            'INSERT INTO player_game_states (id, game_state_id, player_id, points, hand, played_cards, '
            . 'active_effects, insider_card_id, insider_triggered, switched_to_apt, phase_ready) VALUES '
            . '(:id, :game_state_id, :player_id, :points, :hand, :played_cards, :active_effects, '
            . ':insider_card_id, :insider_triggered, :switched_to_apt, :phase_ready)'
        );
        $stmt->execute(self::params($pgs));
        // Re-fetch joined with player role/name/is_bot rather than caching the
        // raw insert payload, which lacks those joined convenience fields.
        unset(self::$cache[$pgs['id']]);
        $fresh = self::findByGameAndPlayer($pdo, $pgs['game_state_id'], $pgs['player_id']);
        if ($fresh) {
            self::$cache[$pgs['id']] = $fresh;
        }
    }

    public static function save(PDO $pdo, array $pgs): void
    {
        $stmt = $pdo->prepare(
            'UPDATE player_game_states SET points=:points, hand=:hand, played_cards=:played_cards, '
            . 'active_effects=:active_effects, insider_card_id=:insider_card_id, '
            . 'insider_triggered=:insider_triggered, switched_to_apt=:switched_to_apt, '
            . 'phase_ready=:phase_ready WHERE id=:id'
        );
        $params = self::params($pgs);
        unset($params['game_state_id'], $params['player_id']);
        $stmt->execute($params);
        self::$cache[$pgs['id']] = $pgs;
    }

    private static function params(array $pgs): array
    {
        return [
            'id' => $pgs['id'],
            'game_state_id' => $pgs['game_state_id'],
            'player_id' => $pgs['player_id'],
            'points' => $pgs['points'] ?? 0,
            'hand' => Db::jsonOut($pgs['hand'] ?? []),
            'played_cards' => Db::jsonOut($pgs['played_cards'] ?? []),
            'active_effects' => Db::jsonOut($pgs['active_effects'] ?? []),
            'insider_card_id' => $pgs['insider_card_id'] ?? null,
            'insider_triggered' => Db::boolOut((bool)($pgs['insider_triggered'] ?? false)),
            'switched_to_apt' => Db::boolOut((bool)($pgs['switched_to_apt'] ?? false)),
            'phase_ready' => Db::boolOut((bool)($pgs['phase_ready'] ?? false)),
        ];
    }

    private static function hydrate(array $row): array
    {
        $row['hand'] = Db::jsonIn($row['hand'] ?? null, []);
        $row['played_cards'] = Db::jsonIn($row['played_cards'] ?? null, []);
        $row['active_effects'] = Db::jsonIn($row['active_effects'] ?? null, []);
        $row['insider_triggered'] = (bool)$row['insider_triggered'];
        $row['switched_to_apt'] = (bool)$row['switched_to_apt'];
        $row['phase_ready'] = (bool)$row['phase_ready'];
        $row['points'] = (int)$row['points'];
        // Convenience aliases mirroring pgs.player.* access in the Python code.
        $row['role'] = $row['player_role'];
        $row['name'] = $row['player_name'];
        $row['is_bot'] = (bool)$row['player_is_bot'];
        $row['bot_difficulty'] = $row['player_bot_difficulty'];
        return $row;
    }

    private static function baseRole(string $role): string
    {
        if ($role === 'APT_LLM') {
            return 'APT';
        }
        if ($role === 'SOC_LLM') {
            return 'SOC';
        }
        return $role;
    }
}
