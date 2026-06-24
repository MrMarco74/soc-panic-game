#!/usr/bin/env php
<?php

declare(strict_types=1);

require __DIR__ . '/../src/Config.php';
require __DIR__ . '/../src/Db.php';

$pdo = Db::connect();
$schemaFile = Db::isPgsql()
    ? __DIR__ . '/../sql/schema.pgsql.sql'
    : __DIR__ . '/../sql/schema.mysql.sql';

echo "Applying schema from {$schemaFile} ...\n";
$sql = file_get_contents($schemaFile);

foreach (Db::splitSqlStatements($sql) as $stmt) {
    $pdo->exec($stmt);
}
echo "Done.\n";
