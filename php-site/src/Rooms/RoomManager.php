<?php

declare(strict_types=1);

/**
 * Port of game-backend/app/rooms/room_manager.py
 */
final class RoomManager
{
    private const CODE_CHARS = 'ABCDEFGHJKMNPQRSTUVWXYZ2345689'; // no ambiguous 0/O, 1/I/L

    private PDO $pdo;

    public function __construct(PDO $pdo)
    {
        $this->pdo = $pdo;
    }

    public static function generateRoomCode(): string
    {
        $code = '';
        $max = strlen(self::CODE_CHARS) - 1;
        for ($i = 0; $i < 6; $i++) {
            $code .= self::CODE_CHARS[random_int(0, $max)];
        }
        return $code;
    }

    public static function generateToken(): string
    {
        return rtrim(strtr(base64_encode(random_bytes(32)), '+/', '-_'), '=');
    }

    /** @return array{0:string,1:string,2:string} [room_code, player_id, token] */
    public function createRoom(string $hostName, string $hostRole, ?string $aiDifficulty = null): array
    {
        $this->validateRole($hostRole);

        $code = null;
        for ($i = 0; $i < 100; $i++) {
            $candidate = self::generateRoomCode();
            if (!RoomRepository::codeExists($this->pdo, $candidate)) {
                $code = $candidate;
                break;
            }
        }
        if ($code === null) {
            throw new RuntimeException('Could not generate unique room code');
        }

        $roomId = Uuid::v4();
        RoomRepository::insert($this->pdo, [
            'id' => $roomId,
            'room_code' => $code,
            'status' => 'LOBBY',
            'ai_difficulty' => $aiDifficulty,
        ]);

        $token = self::generateToken();
        $playerId = Uuid::v4();
        PlayerRepository::insert($this->pdo, [
            'id' => $playerId,
            'room_id' => $roomId,
            'name' => $hostName,
            'role' => $hostRole,
            'token' => $token,
        ]);

        $room = RoomRepository::find($this->pdo, $roomId);
        $room['host_player_id'] = $playerId;
        RoomRepository::save($this->pdo, $room);

        if ($aiDifficulty !== null) {
            $diff = $aiDifficulty ?: 'hard';
            $botRole = $hostRole === 'SOC' ? 'APT' : 'SOC';
            $botName = 'Bot-' . $botRole . '-' . mb_strtoupper(substr($diff, 0, 1));
            PlayerRepository::insert($this->pdo, [
                'id' => Uuid::v4(),
                'room_id' => $roomId,
                'name' => $botName,
                'role' => $botRole,
                'token' => self::generateToken(),
                'is_bot' => true,
                'bot_difficulty' => $diff,
                'connected' => true,
                'ready' => true,
            ]);
        }

        return [$code, $playerId, $token];
    }

    /** @return array{0:string,1:string} [player_id, token] */
    public function joinRoom(string $roomCode, string $name, string $role): array
    {
        $this->validateRole($role);

        $room = $this->getRoomByCode($roomCode);
        if ($room['status'] !== 'LOBBY' && !in_array($role, ['SPECTATOR', 'GM', 'CYREM'], true)) {
            throw new RuntimeException('Spiel hat bereits begonnen');
        }

        $players = PlayerRepository::findByRoomId($this->pdo, $room['id']);
        $this->checkRoleLimits($players, $role);

        $token = self::generateToken();
        $playerId = Uuid::v4();
        PlayerRepository::insert($this->pdo, [
            'id' => $playerId,
            'room_id' => $room['id'],
            'name' => $name,
            'role' => $role,
            'token' => $token,
        ]);

        return [$playerId, $token];
    }

    public function addBot(string $roomCode, string $role, string $difficulty = 'standard'): string
    {
        $this->validateRole($role);

        $room = $this->getRoomByCode($roomCode);
        if ($room['status'] !== 'LOBBY') {
            throw new RuntimeException('Spiel hat bereits begonnen');
        }

        $players = PlayerRepository::findByRoomId($this->pdo, $room['id']);
        $this->checkRoleLimits($players, $role);

        $botName = 'Bot-' . $role . '-' . mb_strtoupper(substr($difficulty, 0, 1));
        $playerId = Uuid::v4();
        PlayerRepository::insert($this->pdo, [
            'id' => $playerId,
            'room_id' => $room['id'],
            'name' => $botName,
            'role' => $role,
            'token' => self::generateToken(),
            'is_bot' => true,
            'bot_difficulty' => $difficulty,
            'connected' => true,
            'ready' => true,
        ]);

        return $playerId;
    }

    public function startGame(string $roomCode, string $playerId): void
    {
        $room = $this->getRoomByCode($roomCode);

        if ($room['host_player_id'] !== $playerId) {
            throw new RuntimeException('Nur der Host kann das Spiel starten');
        }
        if ($room['status'] !== 'LOBBY') {
            throw new RuntimeException('Spiel hat bereits begonnen');
        }

        $players = PlayerRepository::findByRoomId($this->pdo, $room['id']);
        $roles = array_unique(array_column($players, 'role'));
        $hasSoc = array_intersect($roles, ['SOC', 'SOC_LLM']) !== [];
        $hasApt = array_intersect($roles, ['APT', 'APT_LLM']) !== [];

        if (!$hasSoc || !$hasApt) {
            throw new RuntimeException('Mindestens ein SOC- und ein APT-Spieler wird benötigt');
        }

        $room['status'] = 'IN_GAME';
        RoomRepository::save($this->pdo, $room);

        $engine = new GameEngine($this->pdo);
        $engine->setupGame($room['id']);
    }

    public function reconnect(string $roomCode, string $playerId, string $token): array
    {
        $room = $this->getRoomByCode($roomCode);
        $player = PlayerRepository::findByIdAndToken($this->pdo, $playerId, $token);
        if (!$player || $player['room_id'] !== $room['id']) {
            throw new RuntimeException('Ungültiger Reconnect-Token');
        }

        $player['connected'] = true;
        PlayerRepository::save($this->pdo, $player);
        return $player;
    }

    public function disconnect(string $roomCode, string $playerId): void
    {
        $room = $this->getRoomByCode($roomCode);
        $player = PlayerRepository::find($this->pdo, $playerId);
        if ($player && $player['room_id'] === $room['id']) {
            $player['connected'] = false;
            PlayerRepository::save($this->pdo, $player);
        }
    }

    public function getRoomWithPlayers(string $roomCode): array
    {
        $room = $this->getRoomByCode($roomCode);
        $room['players'] = PlayerRepository::findByRoomId($this->pdo, $room['id']);
        $room['game_state'] = GameStateRepository::findByRoomId($this->pdo, $room['id']);
        return $room;
    }

    private function getRoomByCode(string $roomCode): array
    {
        $room = RoomRepository::findByCode($this->pdo, $roomCode);
        if (!$room) {
            throw new RuntimeException('Raum nicht gefunden');
        }
        return $room;
    }

    private function validateRole(string $role): void
    {
        $valid = ['SOC', 'APT', 'GM', 'CYREM', 'SPECTATOR', 'AI'];
        if (Config::isDev()) {
            $valid = array_merge($valid, ['LLM', 'SOC_LLM', 'APT_LLM']);
        }
        if (!in_array($role, $valid, true)) {
            throw new RuntimeException("Ungültige Rolle: {$role}");
        }
    }

    private function checkRoleLimits(array $existingPlayers, string $newRole): void
    {
        $roleCounts = [];
        foreach ($existingPlayers as $p) {
            $roleCounts[$p['role']] = ($roleCounts[$p['role']] ?? 0) + 1;
        }

        $limits = [
            'APT' => [Config::MAX_APT_PLAYERS, 'Es gibt bereits einen APT-Spieler'],
            'GM' => [Config::MAX_GM_PLAYERS, 'Es gibt bereits einen GameMaster'],
            'CYREM' => [Config::MAX_CYREM_PLAYERS, 'Es gibt bereits einen CYREM-Koordinator'],
            'SOC' => [Config::MAX_SOC_PLAYERS, 'Maximal ' . Config::MAX_SOC_PLAYERS . ' SOC-Spieler'],
            'SPECTATOR' => [Config::MAX_SPECTATOR_PLAYERS, 'Maximal ' . Config::MAX_SPECTATOR_PLAYERS . ' Zuschauer'],
            'LLM' => [Config::MAX_LLM_PLAYERS, 'Es gibt bereits einen LLM-Spieler'],
            'SOC_LLM' => [Config::MAX_SOC_LLM_PLAYERS, 'Es gibt bereits einen SOC-LLM-Spieler'],
            'APT_LLM' => [Config::MAX_APT_LLM_PLAYERS, 'Es gibt bereits einen APT-LLM-Spieler'],
        ];

        if (isset($limits[$newRole])) {
            [$limit, $message] = $limits[$newRole];
            if (($roleCounts[$newRole] ?? 0) >= $limit) {
                throw new RuntimeException($message);
            }
        }
    }
}
