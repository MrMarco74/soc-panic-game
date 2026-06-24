<?php

declare(strict_types=1);

final class Validation
{
    public static function requireFields(array $body, array $fields): void
    {
        foreach ($fields as $field) {
            if (!array_key_exists($field, $body) || $body[$field] === null || $body[$field] === '') {
                throw new RuntimeException("Missing required field: {$field}");
            }
        }
    }

    /** Whitelist-sanitize a player-supplied name (mirrors website/soc-panic preg_replace pattern). */
    public static function sanitizeName(string $name): string
    {
        $name = trim($name);
        $name = preg_replace('/[^\p{L}\p{N}_\-\s]/u', '', $name) ?? '';
        return mb_substr($name, 0, 20);
    }

    public static function roomCode(string $code): string
    {
        $code = mb_strtoupper(trim($code));
        if (!preg_match('/^[A-Z0-9]{6}$/', $code)) {
            throw new RuntimeException('Invalid room code');
        }
        return $code;
    }

    public static function readJsonBody(): array
    {
        $raw = file_get_contents('php://input');
        if ($raw === '' || $raw === false) {
            return [];
        }
        $decoded = json_decode($raw, true);
        return is_array($decoded) ? $decoded : [];
    }
}
