-- FuelAI 0.7.0 · Normalización y consulta eficiente del inventario ANH.
-- Idempotente. No elimina ni reescribe datos_originales, cantidades o fechas.
BEGIN;

UPDATE fuentes_csv_registros
SET departamento = CASE datos_originales->>'departamento_id'
    WHEN '1' THEN 'Chuquisaca'
    WHEN '2' THEN 'La Paz'
    WHEN '3' THEN 'Cochabamba'
    WHEN '4' THEN 'Oruro'
    WHEN '5' THEN 'Potosí'
    WHEN '6' THEN 'Tarija'
    WHEN '7' THEN 'Santa Cruz'
    WHEN '8' THEN 'Beni'
    WHEN '9' THEN 'Pando'
    ELSE departamento
END
WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO'
  AND datos_originales->>'departamento_id' IN
      ('1','2','3','4','5','6','7','8','9');

-- Acelera la selección de la observación más reciente por estación y producto.
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_anh_estacion_producto_fecha
ON fuentes_csv_registros (
    codigo_estacion,
    (datos_originales->>'id_producto_abs'),
    fecha DESC,
    id DESC
)
WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO'
  AND codigo_estacion IS NOT NULL;

-- Acelera la selección de la ubicación más reciente por estación.
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_anh_estacion_fecha
ON fuentes_csv_registros (
    codigo_estacion,
    fecha DESC,
    id DESC
)
WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO'
  AND codigo_estacion IS NOT NULL;

COMMIT;
