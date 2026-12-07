<?php

namespace App\Controllers;

use App\Core\Database;
use PDO;
use Throwable;

final class DataController
{
    private const DEPARTMENTS = [
        'La Paz',
        'Cochabamba',
        'Santa Cruz',
        'Oruro',
        'Potosí',
        'Chuquisaca',
        'Tarija',
        'Beni',
        'Pando'
    ];

    private const FUELS = ['GASOLINA', 'DIESEL', 'GLP', 'GNV'];

    /**
     * Mapeo de códigos departamentales ANH validado con las coordenadas
     * y la distribución territorial del CSV importado.
     */
    private const ANH_DEPARTMENT_MAP = [
        '1' => 'Chuquisaca',
        '2' => 'La Paz',
        '3' => 'Cochabamba',
        '4' => 'Oruro',
        '5' => 'Potosí',
        '6' => 'Tarija',
        '7' => 'Santa Cruz',
        '8' => 'Beni',
        '9' => 'Pando',
    ];

    private static function normalizeDepartmentName(string $value): string
    {
        $text = strtoupper(trim($value));

        $text = strtr($text, [
            'Á' => 'A',
            'É' => 'E',
            'Í' => 'I',
            'Ó' => 'O',
            'Ú' => 'U',
            'Ü' => 'U',
            'Ñ' => 'N'
        ]);

        $map = [
            'LA PAZ' => 'La Paz',
            'COCHABAMBA' => 'Cochabamba',
            'SANTA CRUZ' => 'Santa Cruz',
            'ORURO' => 'Oruro',
            'POTOSI' => 'Potosí',
            'CHUQUISACA' => 'Chuquisaca',
            'TARIJA' => 'Tarija',
            'BENI' => 'Beni',
            'PANDO' => 'Pando'
        ];

        return $map[$text] ?? trim($value);
    }

    /**
     * Consulta un campo directamente desde los encabezados originales
     * del CSV, sin depender del mapeo visual del importador.
     */
    private static function originalValue(array $assoc, array $keys): string
    {
        foreach ($keys as $key) {
            foreach ($assoc as $header => $value) {
                if (
                    strtolower(trim((string)$header)) ===
                    strtolower(trim((string)$key))
                ) {
                    return trim((string)($value ?? ''));
                }
            }
        }

        return '';
    }

    public function mapData(): void
    {
        header('Content-Type: application/json; charset=utf-8');

        $db = Database::connection();

        if (!$db) {
            http_response_code(503);
            echo json_encode(
                ['error' => 'PostgreSQL no está disponible'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        try {
            $sql = "SELECT
                        e.codigo,
                        e.nombre,
                        e.latitud,
                        e.longitud,
                        d.nombre AS departamento,
                        m.nombre AS municipio
                    FROM estaciones e
                    JOIN municipios m ON m.id = e.municipio_id
                    JOIN departamentos d ON d.id = m.departamento_id
                    WHERE e.activo = TRUE
                      AND e.latitud IS NOT NULL
                      AND e.longitud IS NOT NULL
                    ORDER BY d.nombre, e.nombre";

            $stations = $db->query($sql)->fetchAll(PDO::FETCH_ASSOC);

            $origins = $db->query(
                "SELECT
                    o.codigo,
                    o.nombre,
                    o.tipo,
                    o.latitud,
                    o.longitud,
                    o.direccion,
                    d.nombre AS departamento,
                    COALESCE(m.nombre, '') AS municipio
                 FROM origenes_abastecimiento o
                 LEFT JOIN departamentos d ON d.id = o.departamento_id
                 LEFT JOIN municipios m ON m.id = o.municipio_id
                 WHERE o.activo = TRUE
                   AND o.latitud IS NOT NULL
                   AND o.longitud IS NOT NULL
                 ORDER BY o.nombre"
            )->fetchAll(PDO::FETCH_ASSOC);

            /*
             * Inventario ANH: un marcador por estación.
             * Se toma la observación más reciente por estación/producto.
             * Los códigos de producto se muestran sin asignarles un combustible.
             */
            $inventoryStmt = $db->query(
                "WITH latest_station AS (
                    SELECT DISTINCT ON (codigo_estacion)
                        codigo_estacion,
                        estacion,
                        departamento,
                        latitud,
                        longitud,
                        fecha
                    FROM fuentes_csv_registros
                    WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO'
                      AND codigo_estacion IS NOT NULL
                      AND TRIM(codigo_estacion) <> ''
                      AND latitud IS NOT NULL
                      AND longitud IS NOT NULL
                    ORDER BY codigo_estacion, fecha DESC NULLS LAST, id DESC
                ),
                latest_product AS (
                    SELECT DISTINCT ON (
                        codigo_estacion,
                        datos_originales->>'id_producto_abs'
                    )
                        codigo_estacion,
                        fecha,
                        cantidad,
                        datos_originales
                    FROM fuentes_csv_registros
                    WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO'
                      AND codigo_estacion IS NOT NULL
                      AND datos_originales->>'id_producto_abs' IS NOT NULL
                    ORDER BY
                        codigo_estacion,
                        datos_originales->>'id_producto_abs',
                        fecha DESC NULLS LAST,
                        id DESC
                )
                SELECT
                    s.codigo_estacion AS codigo,
                    s.estacion AS nombre,
                    s.departamento,
                    s.latitud,
                    s.longitud,
                    jsonb_agg(
                        jsonb_build_object(
                            'codigo_producto_anh', p.datos_originales->>'id_producto_abs',
                            'saldo_litros', p.cantidad,
                            'fecha_observacion', p.fecha,
                            'con_venta', p.datos_originales->>'con_venta',
                            'despacho_en_curso', p.datos_originales->>'despacho_en_curso',
                            'saldo_estado', p.datos_originales->>'saldo_estado'
                        )
                        ORDER BY p.datos_originales->>'id_producto_abs'
                    ) AS productos
                FROM latest_station s
                JOIN latest_product p
                  ON p.codigo_estacion = s.codigo_estacion
                GROUP BY
                    s.codigo_estacion,
                    s.estacion,
                    s.departamento,
                    s.latitud,
                    s.longitud
                ORDER BY s.departamento, s.estacion"
            );

            $inventoryStations = $inventoryStmt->fetchAll(PDO::FETCH_ASSOC);

            foreach ($inventoryStations as &$inventoryStation) {
                if (is_string($inventoryStation['productos'] ?? null)) {
                    $inventoryStation['productos'] = json_decode(
                        $inventoryStation['productos'],
                        true
                    ) ?: [];
                }
            }
            unset($inventoryStation);

            $fuel = strtoupper((string)($_GET['fuel'] ?? 'GASOLINA'));

            $statsStmt = $db->prepare(
                "SELECT
                    d.nombre AS departamento,
                    COUNT(DISTINCT e.id) FILTER (
                        WHERE e.latitud IS NOT NULL
                          AND e.longitud IS NOT NULL
                    ) AS estaciones,
                    COALESCE(SUM(h.cantidad), 0) AS demanda_historica,
                    MAX(h.fecha) AS ultima_fecha
                 FROM departamentos d
                 LEFT JOIN municipios m ON m.departamento_id = d.id
                 LEFT JOIN estaciones e ON e.municipio_id = m.id
                 LEFT JOIN demanda_historica h
                    ON h.estacion_id = e.id
                   AND h.combustible_id = (
                       SELECT id FROM combustibles WHERE codigo = :fuel
                   )
                 GROUP BY d.nombre
                 ORDER BY d.nombre"
            );

            $statsStmt->execute([':fuel' => $fuel]);

            echo json_encode([
                'stations' => $stations,
                'origins' => $origins,
                'inventory_stations' => $inventoryStations,
                'inventory_period_note' => 'Inventario ANH histórico. La fecha de observación se muestra por producto; no representa disponibilidad actual.',
                'department_stats' => $statsStmt->fetchAll(PDO::FETCH_ASSOC)
            ], JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);

        } catch (Throwable $e) {
            http_response_code(500);
            echo json_encode(
                ['error' => 'No se pudo consultar la red de estaciones'],
                JSON_UNESCAPED_UNICODE
            );
        }
    }

    public function importHistory(): void
    {
        header('Content-Type: application/json; charset=utf-8');

        $db = Database::connection();

        if (!$db) {
            http_response_code(503);
            echo json_encode(
                ['error' => 'PostgreSQL no está disponible'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        try {
            $rows = $db->query(
                "SELECT
                    id,
                    nombre_archivo,
                    tipo_dato,
                    filas_total,
                    filas_validas,
                    filas_invalidas,
                    duplicados,
                    estado,
                    creado_en
                 FROM importaciones_csv
                 ORDER BY creado_en DESC
                 LIMIT 10"
            )->fetchAll(PDO::FETCH_ASSOC);

            echo json_encode(
                ['imports' => $rows],
                JSON_UNESCAPED_UNICODE
            );

        } catch (Throwable $e) {
            http_response_code(500);
            echo json_encode(
                ['error' => 'No se pudo consultar el historial de importaciones'],
                JSON_UNESCAPED_UNICODE
            );
        }
    }

    public function importCsv(): void
    {
        header('Content-Type: application/json; charset=utf-8');

        if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
            http_response_code(405);
            echo json_encode(
                ['error' => 'Método no permitido'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $csrf = $_SERVER['HTTP_X_CSRF_TOKEN'] ?? '';

        if (
            empty($_SESSION['csrf_token']) ||
            !hash_equals($_SESSION['csrf_token'], $csrf)
        ) {
            http_response_code(403);
            echo json_encode(
                ['error' => 'Token de seguridad inválido. Recarga la página.'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        if (
            !isset($_FILES['csv']) ||
            $_FILES['csv']['error'] !== UPLOAD_ERR_OK
        ) {
            http_response_code(400);
            echo json_encode(
                ['error' => 'Selecciona un archivo CSV válido'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        if ($_FILES['csv']['size'] > 15 * 1024 * 1024) {
            http_response_code(413);
            echo json_encode(
                ['error' => 'El archivo supera el límite de 15 MB'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $extension = strtolower(
            pathinfo((string)$_FILES['csv']['name'], PATHINFO_EXTENSION)
        );

        if ($extension !== 'csv') {
            http_response_code(415);
            echo json_encode(
                ['error' => 'El importador acepta archivos .csv. Exporta XLSX como CSV UTF-8 antes de cargarlo.'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $db = Database::connection();

        if (!$db) {
            http_response_code(503);
            echo json_encode(
                ['error' => 'PostgreSQL no está disponible'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $fh = fopen($_FILES['csv']['tmp_name'], 'rb');

        if (!$fh) {
            http_response_code(400);
            echo json_encode(
                ['error' => 'No se pudo leer el archivo'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $first = fgets($fh);

        if ($first === false) {
            fclose($fh);
            http_response_code(400);
            echo json_encode(
                ['error' => 'CSV vacío'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        if (str_contains($first, "\0")) {
            fclose($fh);
            http_response_code(415);
            echo json_encode(
                ['error' => 'El archivo no parece ser un CSV de texto. Guárdalo como CSV UTF-8.'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $delimiter = substr_count($first, ';') > substr_count($first, ',')
            ? ';'
            : ',';

        rewind($fh);

        $headers = fgetcsv($fh, 0, $delimiter);

        if (!$headers) {
            fclose($fh);
            http_response_code(400);
            echo json_encode(
                ['error' => 'No se detectaron encabezados'],
                JSON_UNESCAPED_UNICODE
            );
            return;
        }

        $headers = array_map(
            static fn($v) => trim(ltrim((string)$v, "\xEF\xBB\xBF")),
            $headers
        );

        $mapping = json_decode(
            (string)($_POST['mapping'] ?? '{}'),
            true
        );

        if (!is_array($mapping)) {
            $mapping = [];
        }

        $type = strtoupper(
            trim((string)($_POST['dataset_type'] ?? 'GENERICO'))
        );

        $allowed = [
            'DEMANDA',
            'DESPACHO',
            'PROGRAMACION',
            'INVENTARIO',
            'ESTACIONES',
            'CENTROS_ABASTECIMIENTO',
            'HISTORICO_INVENTARIO',
            'GENERICO'
        ];

        if (!in_array($type, $allowed, true)) {
            $type = 'GENERICO';
        }

        $value = static function (array $row, string $key) use ($mapping): string {
            if (!array_key_exists($key, $mapping)) {
                return '';
            }

            $i = (int)$mapping[$key];

            return trim((string)($row[$i] ?? ''));
        };

        if ($type === 'DEMANDA') {
            foreach (['fecha', 'combustible', 'cantidad'] as $key) {
                if (!array_key_exists($key, $mapping)) {
                    fclose($fh);
                    http_response_code(422);
                    echo json_encode(
                        ['error' => "Para importar DEMANDA debes asignar el campo {$key}."],
                        JSON_UNESCAPED_UNICODE
                    );
                    return;
                }
            }
        }

        $batchId = null;
        $valid = 0;
        $invalid = 0;
        $duplicates = 0;

        $stationsUpserted = 0;
        $stationsGeoreferenced = 0;
        $originsUpserted = 0;
        $originsGeoreferenced = 0;

        $errors = [];
        $rowNo = 1;
        $datasetExported = false;

        try {
            $db->beginTransaction();

            $batch = $db->prepare(
                "INSERT INTO importaciones_csv
                    (nombre_archivo, filas_total, estado, tipo_dato)
                 VALUES (:n, 0, 'PROCESANDO', :t)
                 RETURNING id"
            );

            $batch->execute([
                ':n' => basename($_FILES['csv']['name']),
                ':t' => $type
            ]);

            $batchId = (int)$batch->fetchColumn();

            $rawInsert = $db->prepare(
                "INSERT INTO fuentes_csv_registros(
                    importacion_id,
                    tipo_dato,
                    numero_fila,
                    fecha,
                    departamento,
                    distrito,
                    combustible,
                    cantidad,
                    unidad,
                    estacion,
                    codigo_estacion,
                    latitud,
                    longitud,
                    estado,
                    datos_originales
                )
                VALUES(
                    :i, :t, :r, :f, :d, :di, :c, :q, :u,
                    :e, :ce, :la, :lo, :es, CAST(:raw AS jsonb)
                )
                ON CONFLICT(importacion_id, numero_fila) DO NOTHING"
            );

            $deptStmt = $db->prepare(
                'SELECT id FROM departamentos WHERE lower(nombre) = lower(:n)'
            );

            $munStmt = $db->prepare(
                'SELECT id FROM municipios
                 WHERE departamento_id = :d AND lower(nombre) = lower(:n)'
            );

            $munIns = $db->prepare(
                'INSERT INTO municipios(departamento_id, nombre)
                 VALUES(:d, :n) RETURNING id'
            );

            $fuelStmt = $db->prepare(
                'SELECT id, unidad FROM combustibles WHERE codigo = :c'
            );

            $stationIns = $db->prepare(
                "INSERT INTO estaciones(
                    codigo,
                    nombre,
                    municipio_id,
                    latitud,
                    longitud,
                    direccion,
                    fuente,
                    actualizado_en
                )
                VALUES(:c, :n, :m, :la, :lo, :dir, :src, NOW())
                ON CONFLICT(codigo) DO UPDATE SET
                    nombre = EXCLUDED.nombre,
                    municipio_id = EXCLUDED.municipio_id,
                    latitud = COALESCE(EXCLUDED.latitud, estaciones.latitud),
                    longitud = COALESCE(EXCLUDED.longitud, estaciones.longitud),
                    direccion = COALESCE(EXCLUDED.direccion, estaciones.direccion),
                    fuente = EXCLUDED.fuente,
                    actualizado_en = NOW()
                RETURNING id"
            );

            $originIns = $db->prepare(
                "INSERT INTO origenes_abastecimiento(
                    codigo,
                    nombre,
                    departamento_id,
                    tipo,
                    municipio_id,
                    direccion,
                    latitud,
                    longitud,
                    fuente,
                    actualizado_en
                )
                VALUES(:c, :n, :d, :t, :m, :dir, :la, :lo, :src, NOW())
                ON CONFLICT(codigo) DO UPDATE SET
                    nombre = EXCLUDED.nombre,
                    departamento_id = COALESCE(
                        EXCLUDED.departamento_id,
                        origenes_abastecimiento.departamento_id
                    ),
                    tipo = COALESCE(
                        EXCLUDED.tipo,
                        origenes_abastecimiento.tipo
                    ),
                    municipio_id = COALESCE(
                        EXCLUDED.municipio_id,
                        origenes_abastecimiento.municipio_id
                    ),
                    direccion = COALESCE(
                        EXCLUDED.direccion,
                        origenes_abastecimiento.direccion
                    ),
                    latitud = COALESCE(
                        EXCLUDED.latitud,
                        origenes_abastecimiento.latitud
                    ),
                    longitud = COALESCE(
                        EXCLUDED.longitud,
                        origenes_abastecimiento.longitud
                    ),
                    fuente = EXCLUDED.fuente,
                    actualizado_en = NOW()
                RETURNING id"
            );

            $demandIns = $db->prepare(
                "INSERT INTO demanda_historica(
                    estacion_id,
                    combustible_id,
                    fecha,
                    cantidad,
                    unidad,
                    fuente,
                    calidad,
                    es_sintetico
                )
                VALUES(
                    :e, :f, :dt, :q, :u, :src, 'IMPORTADA', FALSE
                )
                ON CONFLICT(estacion_id, combustible_id, fecha) DO NOTHING"
            );

            $errIns = $db->prepare(
                'INSERT INTO importacion_errores(
                    importacion_id, fila, mensaje, contenido
                )
                VALUES(:i, :r, :m, CAST(:c AS jsonb))'
            );

            while (($row = fgetcsv($fh, 0, $delimiter)) !== false) {
                $rowNo++;

                if (
                    count($row) === 1 &&
                    trim((string)$row[0]) === ''
                ) {
                    continue;
                }

                $assoc = [];

                foreach ($headers as $i => $h) {
                    $assoc[$h] = $row[$i] ?? null;
                }

                $db->exec('SAVEPOINT fuelai_etl_row');

                try {
                    $fecha = $value($row, 'fecha');
                    $depto = self::normalizeDepartmentName(
                        $value($row, 'departamento')
                    );
                    $district = $value($row, 'distrito');
                    $fuel = strtoupper($value($row, 'combustible'));
                    $qty = $value($row, 'cantidad');
                    $unit = $value($row, 'unidad');
                    $station = $value($row, 'estacion');
                    $stationCode = $value($row, 'codigo_estacion');

                    $address = $value($row, 'direccion');
                    $lat = $value($row, 'latitud');
                    $lon = $value($row, 'longitud');
                    $state = $value($row, 'estado');

                    /*
                     * Tratamiento específico de inventarios ANH.
                     *
                     * Se leen los encabezados originales del CSV.
                     * No se asigna id_producto_abs a ningún combustible.
                     */
                    $productCode = '';

                    if ($type === 'INVENTARIO') {
                        $fecha = self::originalValue(
                            $assoc,
                            ['fecha_actualizacion']
                        );

                        $departmentCode = self::originalValue(
                            $assoc,
                            ['departamento_id']
                        );

                        $depto = self::ANH_DEPARTMENT_MAP[
                            $departmentCode
                        ] ?? '';

                        $district = self::originalValue(
                            $assoc,
                            ['zona']
                        );

                        $fuel = '';

                        $qty = self::originalValue(
                            $assoc,
                            ['saldo_litros']
                        );

                        $unit = 'L';

                        $station = self::originalValue(
                            $assoc,
                            ['nombre']
                        );

                        $stationCode = self::originalValue(
                            $assoc,
                            ['id_eess']
                        );

                        $lat = self::originalValue(
                            $assoc,
                            ['lat']
                        );

                        $lon = self::originalValue(
                            $assoc,
                            ['lng']
                        );

                        $state = self::originalValue(
                            $assoc,
                            ['saldo_estado']
                        );

                        $productCode = self::originalValue(
                            $assoc,
                            ['id_producto_abs']
                        );
                    }

                    $originCode = $value($row, 'codigo_origen')
                        ?: $stationCode;

                    $originType = $value($row, 'tipo_origen')
                        ?: 'CENTRO';

                    /*
                     * Fecha.
                     */
                    $dateValue = null;

                    if ($fecha !== '') {
                        try {
                            $dateValue = (new \DateTime($fecha))
                                ->format('Y-m-d H:i:s');
                        } catch (\Throwable $e) {
                            throw new \RuntimeException(
                                'Fecha no reconocida: ' . $fecha
                            );
                        }
                    }

                    /*
                     * Cantidad numérica.
                     */
                    $quantity = null;

                    if ($qty !== '') {
                        $normalized = str_replace(
                            [' ', "\u{00A0}"],
                            '',
                            $qty
                        );

                        if (
                            str_contains($normalized, ',') &&
                            !str_contains($normalized, '.')
                        ) {
                            $normalized = str_replace(
                                ',',
                                '.',
                                $normalized
                            );
                        }

                        if (!is_numeric($normalized)) {
                            throw new \RuntimeException(
                                'La cantidad no es numérica.'
                            );
                        }

                        $quantity = (float)$normalized;

                        if (!is_finite($quantity)) {
                            throw new \RuntimeException(
                                'Cantidad no válida.'
                            );
                        }
                    }

                    /*
                     * Validación de coordenadas.
                     */
                    foreach (
                        [
                            ['latitud', $lat, -90, 90],
                            ['longitud', $lon, -180, 180]
                        ] as [$label, $v, $min, $max]
                    ) {
                        if (
                            $v !== '' &&
                            (
                                !is_numeric($v) ||
                                (float)$v < $min ||
                                (float)$v > $max
                            )
                        ) {
                            throw new \RuntimeException(
                                "{$label} fuera de rango."
                            );
                        }
                    }

                    if (($lat === '') !== ($lon === '')) {
                        throw new \RuntimeException(
                            'Latitud y longitud deben venir juntas.'
                        );
                    }

                    if (
                        $lat !== '' &&
                        (
                            (float)$lat < -23 ||
                            (float)$lat > -9 ||
                            (float)$lon < -70 ||
                            (float)$lon > -57
                        )
                    ) {
                        throw new \RuntimeException(
                            'Las coordenadas están fuera del rango geográfico de Bolivia. Verifica latitud y longitud.'
                        );
                    }

                    /*
                     * Validaciones específicas ANH.
                     */
                    if ($type === 'INVENTARIO') {
                        if (!$dateValue) {
                            throw new \RuntimeException(
                                'Inventario ANH: falta una fecha válida.'
                            );
                        }

                        if (
                            $quantity === null ||
                            $quantity < 0
                        ) {
                            throw new \RuntimeException(
                                'Inventario ANH: saldo_litros debe ser numérico y no negativo.'
                            );
                        }

                        if ($depto === '') {
                            throw new \RuntimeException(
                                'Inventario ANH: código de departamento no reconocido.'
                            );
                        }

                        if (
                            !in_array(
                                $depto,
                                self::DEPARTMENTS,
                                true
                            )
                        ) {
                            throw new \RuntimeException(
                                'Inventario ANH: departamento fuera del catálogo.'
                            );
                        }

                        if ($productCode === '') {
                            throw new \RuntimeException(
                                'Inventario ANH: falta id_producto_abs.'
                            );
                        }

                        if ($stationCode === '') {
                            throw new \RuntimeException(
                                'Inventario ANH: falta el código de estación id_eess.'
                            );
                        }
                    }

                    /*
                     * Guardar campos normalizados y JSON original.
                     *
                     * Los indicadores específicos ANH permanecen
                     * en datos_originales, sin perder información.
                     */
                    $rawJson = json_encode(
                        $assoc,
                        JSON_UNESCAPED_UNICODE |
                        JSON_INVALID_UTF8_SUBSTITUTE
                    );

                    if ($rawJson === false) {
                        throw new \RuntimeException(
                            'No se pudo convertir la fila original a JSON.'
                        );
                    }

                    $rawInsert->execute([
                        ':i' => $batchId,
                        ':t' => $type,
                        ':r' => $rowNo,
                        ':f' => $dateValue,
                        ':d' => $depto ?: null,
                        ':di' => $district ?: null,
                        ':c' => $fuel ?: null,
                        ':q' => $quantity,
                        ':u' => $unit ?: null,
                        ':e' => $station ?: null,
                        ':ce' => $stationCode ?: null,
                        ':la' => $lat !== '' ? $lat : null,
                        ':lo' => $lon !== '' ? $lon : null,
                        ':es' => $state ?: null,
                        ':raw' => $rawJson
                    ]);

                    /*
                     * DEMANDA.
                     */
                    if ($type === 'DEMANDA') {
                        if (!in_array($fuel, self::FUELS, true)) {
                            throw new \RuntimeException(
                                'Combustible no reconocido.'
                            );
                        }

                        if (
                            !$dateValue ||
                            $quantity === null ||
                            $quantity < 0
                        ) {
                            throw new \RuntimeException(
                                'Demanda requiere fecha y cantidad no negativa.'
                            );
                        }

                        $fuelStmt->execute([':c' => $fuel]);
                        $fuelRow = $fuelStmt->fetch(PDO::FETCH_ASSOC);

                        if (!$fuelRow) {
                            throw new \RuntimeException(
                                'Combustible no existe en catálogo.'
                            );
                        }

                        $unit = $unit ?: $fuelRow['unidad'];

                        if ($unit !== $fuelRow['unidad']) {
                            throw new \RuntimeException(
                                'Unidad incompatible con el catálogo.'
                            );
                        }

                        // La demanda nacional puede carecer de departamento y estación.
                        if ($depto !== '') {
                            if (
                                !in_array(
                                    $depto,
                                    self::DEPARTMENTS,
                                    true
                                )
                            ) {
                                throw new \RuntimeException(
                                    'Departamento no reconocido.'
                                );
                            }

                            $deptStmt->execute([':n' => $depto]);
                            $deptId = $deptStmt->fetchColumn();

                            if (!$deptId) {
                                throw new \RuntimeException(
                                    'Departamento no existe en catálogo.'
                                );
                            }

                            if ($stationCode !== '') {
                                $municipality = $value($row, 'municipio')
                                    ?: $depto;

                                $munStmt->execute([
                                    ':d' => $deptId,
                                    ':n' => $municipality
                                ]);

                                $munId = $munStmt->fetchColumn();

                                if (!$munId) {
                                    $munIns->execute([
                                        ':d' => $deptId,
                                        ':n' => $municipality
                                    ]);

                                    $munId = $munIns->fetchColumn();
                                }

                                $stationIns->execute([
                                    ':c' => $stationCode,
                                    ':n' => $station ?: $stationCode,
                                    ':m' => $munId,
                                    ':la' => $lat !== '' ? $lat : null,
                                    ':lo' => $lon !== '' ? $lon : null,
                                    ':dir' => $address ?: null,
                                    ':src' => 'CSV: ' . basename(
                                        $_FILES['csv']['name']
                                    )
                                ]);

                                $stationId = $stationIns->fetchColumn();

                                $demandIns->execute([
                                    ':e' => $stationId,
                                    ':f' => $fuelRow['id'],
                                    ':dt' => substr($dateValue, 0, 10),
                                    ':q' => $quantity,
                                    ':u' => $unit,
                                    ':src' => 'CSV: ' . basename(
                                        $_FILES['csv']['name']
                                    )
                                ]);

                                if ($demandIns->rowCount() === 0) {
                                    $duplicates++;
                                }
                            }
                        }
                    }

                    /*
                     * INVENTARIO ANH.
                     *
                     * No se inserta en demanda_historica.
                     * No se convierte el producto ANH en combustible.
                     * No se altera el catálogo de estaciones.
                     */
                    elseif ($type === 'INVENTARIO') {
                        // Los datos normalizados ya se guardaron en
                        // fuentes_csv_registros y el JSON original conserva
                        // todos los indicadores ANH.
                    }

                    /*
                     * ESTACIONES.
                     */
                    elseif ($type === 'ESTACIONES') {
                        if (
                            $depto === '' ||
                            !in_array(
                                $depto,
                                self::DEPARTMENTS,
                                true
                            )
                        ) {
                            throw new \RuntimeException(
                                'Catálogo de estaciones: asigna un departamento reconocido.'
                            );
                        }

                        if ($stationCode === '') {
                            throw new \RuntimeException(
                                'Catálogo de estaciones: el código de estación es obligatorio para evitar duplicados.'
                            );
                        }

                        if ($station === '') {
                            $station = $stationCode;
                        }

                        $deptStmt->execute([':n' => $depto]);
                        $deptId = $deptStmt->fetchColumn();

                        if (!$deptId) {
                            throw new \RuntimeException(
                                'Departamento no existe en catálogo.'
                            );
                        }

                        $municipality = $value($row, 'municipio')
                            ?: $depto;

                        $munStmt->execute([
                            ':d' => $deptId,
                            ':n' => $municipality
                        ]);

                        $munId = $munStmt->fetchColumn();

                        if (!$munId) {
                            $munIns->execute([
                                ':d' => $deptId,
                                ':n' => $municipality
                            ]);

                            $munId = $munIns->fetchColumn();
                        }

                        $stationIns->execute([
                            ':c' => $stationCode,
                            ':n' => $station,
                            ':m' => $munId,
                            ':la' => $lat !== '' ? $lat : null,
                            ':lo' => $lon !== '' ? $lon : null,
                            ':dir' => $address ?: null,
                            ':src' => 'CSV: ' . basename(
                                $_FILES['csv']['name']
                            )
                        ]);

                        $stationIns->fetchColumn();

                        $stationsUpserted++;

                        if ($lat !== '' && $lon !== '') {
                            $stationsGeoreferenced++;
                        }
                    }

                    /*
                     * CENTROS DE ABASTECIMIENTO.
                     */
                    elseif ($type === 'CENTROS_ABASTECIMIENTO') {
                        if ($originCode === '') {
                            throw new \RuntimeException(
                                'Centros de abastecimiento: el código del centro es obligatorio.'
                            );
                        }

                        if ($station === '') {
                            $station = $originCode;
                        }

                        $deptId = null;
                        $munId = null;

                        if ($depto !== '') {
                            if (
                                !in_array(
                                    $depto,
                                    self::DEPARTMENTS,
                                    true
                                )
                            ) {
                                throw new \RuntimeException(
                                    'Departamento no reconocido.'
                                );
                            }

                            $deptStmt->execute([':n' => $depto]);
                            $deptId = $deptStmt->fetchColumn() ?: null;

                            if (!$deptId) {
                                throw new \RuntimeException(
                                    'Departamento no existe en catálogo.'
                                );
                            }

                            $municipality = $value($row, 'municipio');

                            if ($municipality !== '') {
                                $munStmt->execute([
                                    ':d' => $deptId,
                                    ':n' => $municipality
                                ]);

                                $munId = $munStmt->fetchColumn();

                                if (!$munId) {
                                    $munIns->execute([
                                        ':d' => $deptId,
                                        ':n' => $municipality
                                    ]);

                                    $munId = $munIns->fetchColumn();
                                }
                            }
                        }

                        $originIns->execute([
                            ':c' => $originCode,
                            ':n' => $station,
                            ':d' => $deptId,
                            ':t' => $originType,
                            ':m' => $munId,
                            ':dir' => $address ?: null,
                            ':la' => $lat !== '' ? $lat : null,
                            ':lo' => $lon !== '' ? $lon : null,
                            ':src' => 'CSV: ' . basename(
                                $_FILES['csv']['name']
                            )
                        ]);

                        $originIns->fetchColumn();

                        $originsUpserted++;

                        if ($lat !== '' && $lon !== '') {
                            $originsGeoreferenced++;
                        }
                    }

                    $valid++;

                    $db->exec('RELEASE SAVEPOINT fuelai_etl_row');

                } catch (Throwable $rowError) {
                    $db->exec(
                        'ROLLBACK TO SAVEPOINT fuelai_etl_row'
                    );

                    $db->exec(
                        'RELEASE SAVEPOINT fuelai_etl_row'
                    );

                    $invalid++;

                    $msg = $rowError->getMessage();

                    if (count($errors) < 40) {
                        $errors[] = [
                            'fila' => $rowNo,
                            'error' => $msg
                        ];
                    }

                    $errorJson = json_encode(
                        $assoc,
                        JSON_UNESCAPED_UNICODE |
                        JSON_INVALID_UTF8_SUBSTITUTE
                    );

                    $errIns->execute([
                        ':i' => $batchId,
                        ':r' => $rowNo,
                        ':m' => $msg,
                        ':c' => $errorJson ?: '{}'
                    ]);
                }
            }

            fclose($fh);

            $total = $valid + $invalid;

            $db->prepare(
                "UPDATE importaciones_csv
                 SET
                    filas_total = :t,
                    filas_validas = :v,
                    filas_invalidas = :x,
                    duplicados = :d,
                    estado = 'COMPLETADA'
                 WHERE id = :id"
            )->execute([
                ':t' => $total,
                ':v' => $valid - $duplicates,
                ':x' => $invalid,
                ':d' => $duplicates,
                ':id' => $batchId
            ]);

            $db->commit();

            if ($type === 'DEMANDA') {
                // El entrenamiento consulta PostgreSQL directamente.
                $datasetExported = true;
            }

            $message = match ($type) {
                'DEMANDA' =>
                    'Demanda validada y disponible para ML desde PostgreSQL.',

                'ESTACIONES' =>
                    "Catálogo procesado: {$stationsUpserted} estaciones insertadas o actualizadas; {$stationsGeoreferenced} con coordenadas.",

                'CENTROS_ABASTECIMIENTO' =>
                    "Infraestructura procesada: {$originsUpserted} centros insertados o actualizados; {$originsGeoreferenced} con coordenadas.",

                'INVENTARIO' =>
                    'Inventario ANH validado y conservado con sus campos originales. Los códigos de producto no se asignaron a combustibles.',

                default =>
                    "Archivo {$type} conservado en su estructura original y con campos normalizados; no se convirtió en demanda."
            };

            echo json_encode([
                'ok' => true,
                'importacion_id' => $batchId,
                'tipo_dato' => $type,
                'filas_total' => $total,
                'importadas' => $valid - $duplicates,
                'invalidas' => $invalid,
                'duplicadas' => $duplicates,
                'errores' => $errors,
                'dataset_exported' => $datasetExported,
                'estaciones_actualizadas' => $stationsUpserted,
                'estaciones_georreferenciadas' => $stationsGeoreferenced,
                'centros_actualizados' => $originsUpserted,
                'centros_georreferenciados' => $originsGeoreferenced,
                'message' => $message
            ], JSON_UNESCAPED_UNICODE);

        } catch (Throwable $e) {
            if ($db->inTransaction()) {
                $db->rollBack();
            }

            if (is_resource($fh)) {
                fclose($fh);
            }

            http_response_code(500);

            echo json_encode([
                'error' => 'La importación se revirtió por un error de base de datos.',
                'detail' => $e->getMessage()
            ], JSON_UNESCAPED_UNICODE);
        }
    }
}
