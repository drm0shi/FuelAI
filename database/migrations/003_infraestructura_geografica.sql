-- FuelAI 0.6.0 · Infraestructura geográfica
-- Idempotente: amplía las entidades existentes sin eliminar registros.
BEGIN;

ALTER TABLE estaciones
    ADD COLUMN IF NOT EXISTS direccion VARCHAR(220),
    ADD COLUMN IF NOT EXISTS fuente VARCHAR(200),
    ADD COLUMN IF NOT EXISTS actualizado_en TIMESTAMP;

ALTER TABLE origenes_abastecimiento
    ADD COLUMN IF NOT EXISTS municipio_id INT REFERENCES municipios(id),
    ADD COLUMN IF NOT EXISTS direccion VARCHAR(220),
    ADD COLUMN IF NOT EXISTS latitud NUMERIC(10,7),
    ADD COLUMN IF NOT EXISTS longitud NUMERIC(10,7),
    ADD COLUMN IF NOT EXISTS fuente VARCHAR(200),
    ADD COLUMN IF NOT EXISTS actualizado_en TIMESTAMP;

ALTER TABLE origenes_abastecimiento
    DROP CONSTRAINT IF EXISTS chk_origenes_latitud_bolivia;
ALTER TABLE origenes_abastecimiento
    ADD CONSTRAINT chk_origenes_latitud_bolivia
    CHECK (latitud IS NULL OR (latitud BETWEEN -23 AND -9)) NOT VALID;

ALTER TABLE origenes_abastecimiento
    DROP CONSTRAINT IF EXISTS chk_origenes_longitud_bolivia;
ALTER TABLE origenes_abastecimiento
    ADD CONSTRAINT chk_origenes_longitud_bolivia
    CHECK (longitud IS NULL OR (longitud BETWEEN -70 AND -57)) NOT VALID;

ALTER TABLE estaciones
    DROP CONSTRAINT IF EXISTS chk_estaciones_latitud_bolivia;
ALTER TABLE estaciones
    ADD CONSTRAINT chk_estaciones_latitud_bolivia
    CHECK (latitud IS NULL OR (latitud BETWEEN -23 AND -9)) NOT VALID;

ALTER TABLE estaciones
    DROP CONSTRAINT IF EXISTS chk_estaciones_longitud_bolivia;
ALTER TABLE estaciones
    ADD CONSTRAINT chk_estaciones_longitud_bolivia
    CHECK (longitud IS NULL OR (longitud BETWEEN -70 AND -57)) NOT VALID;

CREATE INDEX IF NOT EXISTS idx_estaciones_georef
    ON estaciones(latitud, longitud)
    WHERE activo = TRUE AND latitud IS NOT NULL AND longitud IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_origenes_georef
    ON origenes_abastecimiento(latitud, longitud)
    WHERE activo = TRUE AND latitud IS NOT NULL AND longitud IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_estaciones_municipio
    ON estaciones(municipio_id);

COMMIT;
