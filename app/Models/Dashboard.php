<?php

namespace App\Models;

use App\Core\Database;

class Dashboard
{
    public function summary(): array
    {
        $db = Database::connection();

        // No presentar cifras de demostración como si fueran datos reales.
        if (!$db) {
            return $this->emptySummary('Sin conexión a PostgreSQL');
        }

        try {
            $stations = (int) $db->query("
                SELECT COUNT(*)
                FROM estaciones
                WHERE activo = TRUE
                  AND latitud IS NOT NULL
                  AND longitud IS NOT NULL
            ")->fetchColumn();

            $departments = (int) $db->query("
                SELECT COUNT(*)
                FROM departamentos
            ")->fetchColumn();

            $fuels = (int) $db->query("
                SELECT COUNT(*)
                FROM combustibles
                WHERE activo = TRUE
            ")->fetchColumn();

            /*
             * Cuenta registros de inventario importados.
             * No suma cantidades porque el indicador representa
             * registros, no volumen físico disponible.
             */
            $stock = (int) $db->query("
                SELECT COUNT(*)
                FROM fuentes_csv_registros
                WHERE tipo_dato IN ('INVENTARIO', 'HISTORICO_INVENTARIO')
            ")->fetchColumn();

            $alerts = (int) $db->query("
                SELECT COUNT(*)
                FROM alertas
                WHERE estado = 'ACTIVA'
            ")->fetchColumn();

            return [
                'stations' => $stations,
                'departments' => $departments,
                'fuels' => $fuels,
                'stock' => $stock,
                'alerts' => $alerts,
                'mode' => 'PostgreSQL · Datos registrados'
            ];

        } catch (\Throwable $e) {
            error_log('Dashboard summary error: ' . $e->getMessage());

            return $this->emptySummary('Error al consultar los datos');
        }
    }

    private function emptySummary(string $mode): array
    {
        return [
            'stations' => 0,
            'departments' => 0,
            'fuels' => 0,
            'stock' => 0,
            'alerts' => 0,
            'mode' => $mode
        ];
    }

    public function departments(): array
    {
        $db = Database::connection();

        if (!$db) {
            return ['NACIONAL'];
        }

        try {
            $items = $db->query("
                SELECT nombre
                FROM departamentos
                ORDER BY nombre
            ")->fetchAll(\PDO::FETCH_COLUMN);

            if (!in_array('NACIONAL', $items, true)) {
                $items[] = 'NACIONAL';
            }

            return $items;

        } catch (\Throwable $e) {
            error_log('Dashboard departments error: ' . $e->getMessage());
            return ['NACIONAL'];
        }
    }

    public function fuelTypes(): array
    {
        $db = Database::connection();

        if (!$db) {
            return ['GASOLINA', 'DIESEL', 'GLP', 'GNV'];
        }

        try {
            return $db->query("
                SELECT codigo
                FROM combustibles
                WHERE activo = TRUE
                ORDER BY id
            ")->fetchAll(\PDO::FETCH_COLUMN);

        } catch (\Throwable $e) {
            error_log('Dashboard fuelTypes error: ' . $e->getMessage());
            return [];
        }
    }
}