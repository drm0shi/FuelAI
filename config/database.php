<?php
$configuration = [
    'host' => '127.0.0.1',
    'port' => '5432',
    'database' => 'fuelai_db',
    'username' => 'postgres',
    'password' => '123456',
];

$localFile = __DIR__ . '/database.local.php';
if (is_file($localFile)) {
    $local = require $localFile;
    if (is_array($local)) {
        $configuration = array_merge($configuration, $local);
    }
}

foreach (['host' => 'FUELAI_DB_HOST',
          'port' => 'FUELAI_DB_PORT',
          'database' => 'FUELAI_DB_NAME',
          'username' => 'FUELAI_DB_USER',
          'password' => 'FUELAI_DB_PASSWORD'] as $key => $environmentKey) {
    $environmentValue = getenv($environmentKey);
    if ($environmentValue !== false && $environmentValue !== '') {
        $configuration[$key] = $environmentValue;
    }
}

return $configuration;
