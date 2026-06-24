#!/usr/bin/env php
<?php

declare(strict_types=1);

require __DIR__ . '/../src/Config.php';
require __DIR__ . '/../src/Engine/EffectParser.php';
require __DIR__ . '/../src/Engine/CounterSystem.php';
require __DIR__ . '/../src/Engine/WinChecker.php';
require __DIR__ . '/../src/Engine/Dice.php';

$GLOBALS['__passed'] = 0;
$GLOBALS['__failures'] = [];

function assertEqual(mixed $actual, mixed $expected, string $msg): void
{
    if ($actual === $expected) {
        $GLOBALS['__passed']++;
        return;
    }
    $GLOBALS['__failures'][] = "{$msg}: expected " . var_export($expected, true) . ', got ' . var_export($actual, true);
}

function assertTrue(mixed $cond, string $msg): void
{
    assertEqual((bool)$cond, true, $msg);
}

function assertFalse(mixed $cond, string $msg): void
{
    assertEqual((bool)$cond, false, $msg);
}

foreach (glob(__DIR__ . '/*Test.php') as $file) {
    require $file;
}

echo "Passed: {$GLOBALS['__passed']}, Failed: " . count($GLOBALS['__failures']) . "\n";
foreach ($GLOBALS['__failures'] as $f) {
    echo "  FAIL: {$f}\n";
}
exit(count($GLOBALS['__failures']) > 0 ? 1 : 0);
