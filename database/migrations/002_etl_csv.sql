-- Migracion ETL autocontenida e idempotente para FuelAI.
-- Puede ejecutarse en la base de datos que usa la aplicacion, incluso si
-- la tabla de auditoria aun no existe. No elimina ni modifica filas existentes.

CREATE TABLE IF NOT EXISTS importaciones_csv (
    id BIGSERIAL PRIMARY KEY,
    nombre_archivo VARCHAR(255) NOT NULL,
    filas_total INT NOT NULL DEFAULT 0,
    filas_validas INT NOT NULL DEFAULT 0,
    filas_invalidas INT NOT NULL DEFAULT 0,
    duplicados INT NOT NULL DEFAULT 0,
    estado VARCHAR(30) NOT NULL DEFAULT 'RECIBIDA',
    creado_en TIMESTAMP NOT NULL DEFAULT NOW()
);

ALTER TABLE importaciones_csv
    ADD COLUMN IF NOT EXISTS tipo_dato VARCHAR(40) NOT NULL DEFAULT 'DEMANDA';

CREATE TABLE IF NOT EXISTS importacion_errores (
    id BIGSERIAL PRIMARY KEY,
    importacion_id BIGINT NOT NULL REFERENCES importaciones_csv(id) ON DELETE CASCADE,
    fila INT NOT NULL,
    mensaje TEXT NOT NULL,
    contenido JSONB
);

CREATE INDEX IF NOT EXISTS idx_importaciones_fecha
    ON importaciones_csv(creado_en DESC);

CREATE TABLE IF NOT EXISTS fuentes_csv_registros (
    id BIGSERIAL PRIMARY KEY,
    importacion_id BIGINT NOT NULL REFERENCES importaciones_csv(id) ON DELETE CASCADE,
    tipo_dato VARCHAR(40) NOT NULL,
    numero_fila INT NOT NULL,
    fecha TIMESTAMP NULL,
    departamento VARCHAR(100) NULL,
    distrito VARCHAR(120) NULL,
    combustible VARCHAR(80) NULL,
    cantidad NUMERIC(20,4) NULL,
    unidad VARCHAR(30) NULL,
    estacion VARCHAR(200) NULL,
    codigo_estacion VARCHAR(80) NULL,
    latitud NUMERIC(10,7) NULL,
    longitud NUMERIC(10,7) NULL,
    estado VARCHAR(100) NULL,
    datos_originales JSONB NOT NULL,
    creado_en TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(importacion_id, numero_fila)
);

CREATE INDEX IF NOT EXISTS idx_fuentes_csv_tipo_fecha
    ON fuentes_csv_registros(tipo_dato, fecha);
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_depto
    ON fuentes_csv_registros(departamento);
