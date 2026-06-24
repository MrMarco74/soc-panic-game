<?php

declare(strict_types=1);

/**
 * Minimal UUIDv4 generator — avoids depending on a Composer package and
 * avoids requiring CREATE EXTENSION pgcrypto privileges on the DB side.
 */
final class Uuid
{
    public static function v4(): string
    {
        $data = random_bytes(16);
        $data[6] = chr((ord($data[6]) & 0x0f) | 0x40); // version 4
        $data[8] = chr((ord($data[8]) & 0x3f) | 0x80); // variant
        return vsprintf('%s%s-%s-%s-%s-%s%s%s', str_split(bin2hex($data), 4));
    }
}
