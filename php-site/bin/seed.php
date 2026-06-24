#!/usr/bin/env php
<?php

declare(strict_types=1);

require __DIR__ . '/../src/Config.php';
require __DIR__ . '/../src/Db.php';
require __DIR__ . '/../src/Seed/CardLoader.php';

$pdo = Db::connect();
$dataDir = Config::app()['card_data_dir'] ?? __DIR__ . '/../data';

$cardCount = CardLoader::seedCards($pdo, $dataDir);
$cyremCount = CardLoader::seedCyrem($pdo, rtrim($dataDir, '/') . '/cyrem_trainings.json');

echo "Seeded {$cardCount} cards, {$cyremCount} cyrem scenarios.\n";
