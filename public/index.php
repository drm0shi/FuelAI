<?php
declare(strict_types=1);
session_start();
if (empty($_SESSION['csrf_token'])) $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
date_default_timezone_set('America/La_Paz');

spl_autoload_register(function ($class) {
    $prefix = 'App\\';
    if (strncmp($prefix, $class, strlen($prefix)) !== 0) return;
    $relative = substr($class, strlen($prefix));
    $file = __DIR__ . '/../app/' . str_replace('\\', '/', $relative) . '.php';
    if (file_exists($file)) require $file;
});

$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH) ?? '/';
$base = '/FuelAI/public';
$route = '/' . trim(substr($path, strlen($base)), '/');
if ($route === '//') $route = '/';

if ($route === '/api/import-csv' && $_SERVER['REQUEST_METHOD'] === 'POST') { (new App\Controllers\DataController())->importCsv(); exit; }
if ($route === '/api/map-data' && $_SERVER['REQUEST_METHOD'] === 'GET') { (new App\Controllers\DataController())->mapData(); exit; }
if ($route === '/api/import-history' && $_SERVER['REQUEST_METHOD'] === 'GET') { (new App\Controllers\DataController())->importHistory(); exit; }

if ($route === '/' || $route === '') {
    (new App\Controllers\DashboardController())->index();
    exit;
}
http_response_code(404);
echo 'Página no encontrada';
