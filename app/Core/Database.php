<?php
namespace App\Core;
use PDO;
use PDOException;

class Database {
    private static ?PDO $connection = null;
    public static function connection(): ?PDO {
        if (self::$connection) return self::$connection;
        $cfg = require __DIR__ . '/../../config/database.php';
        try {
            $dsn = "pgsql:host={$cfg['host']};port={$cfg['port']};dbname={$cfg['database']}";
            self::$connection = new PDO($dsn, $cfg['username'], $cfg['password'], [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            ]);
            return self::$connection;
        } catch (PDOException $e) {
            return null;
        }
    }
}
