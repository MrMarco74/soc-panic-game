#!/usr/bin/env php
<?php

declare(strict_types=1);

require __DIR__ . '/../src/Config.php';
require __DIR__ . '/../src/Engine/EffectParser.php';
require __DIR__ . '/../src/Engine/CounterSystem.php';
require __DIR__ . '/../src/Engine/WinChecker.php';
require __DIR__ . '/../src/Engine/Dice.php';

$GLOBALS['__failures'] = [];

function assertEqual(mixed $actual, mixed $expected, string $msg): void {
    if ($actual !== $expected) {
        $GLOBALS['__failures'][] = "{$msg}: expected " . var_export($expected, true) . ', got ' . var_export($actual, true);
    }
}
function assertTrue(mixed $cond, string $msg): void {
    assertEqual((bool)$cond, true, $msg);
}
function assertFalse(mixed $cond, string $msg): void {
    assertEqual((bool)$cond, false, $msg);
}


$args = array_slice($argv, 1);
$targetNodes = [];
foreach ($args as $a) {
    if (strpos($a, 'tests/') === 0) {
        $targetNodes[] = $a;
    }
}

$files = glob(__DIR__ . '/*Test.php');
$totalFailures = 0;
$totalPassed = 0;

foreach ($files as $file) {
    require_once $file;
    $className = basename($file, '.php');
    if (class_exists($className)) {
        $testObj = new $className();
        $methods = get_class_methods($testObj);
        foreach ($methods as $method) {
            if (strpos($method, 'test') === 0) {
                $node = "tests/" . basename($file) . "::" . $className . "::" . $method;
                if (!empty($targetNodes) && !in_array($node, $targetNodes) && !in_array("tests/" . basename($file), $targetNodes)) {
                    continue; // Skip if specific tests were requested and this is not one of them
                }

                $GLOBALS['__failures'] = [];
                try {
                    $testObj->$method();
                } catch (\Throwable $e) {
                    $GLOBALS['__failures'][] = "Exception: " . $e->getMessage();
                }

                if (empty($GLOBALS['__failures'])) {
                    echo "$node PASSED\n";
                    $totalPassed++;
                } else {
                    echo "$node FAILED\n";
                    foreach ($GLOBALS['__failures'] as $f) {
                        echo "  FAIL: $f\n";
                    }
                    $totalFailures++;
                }
            }
        }
    }
}

echo "\nPassed: $totalPassed, Failed: $totalFailures\n";
exit($totalFailures > 0 ? 1 : 0);
