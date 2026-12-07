CREATE TABLE IF NOT EXISTS departamentos (
 id SERIAL PRIMARY KEY, nombre VARCHAR(80) NOT NULL UNIQUE, codigo VARCHAR(10) UNIQUE
);
CREATE TABLE IF NOT EXISTS municipios (
 id SERIAL PRIMARY KEY, departamento_id INT NOT NULL REFERENCES departamentos(id), nombre VARCHAR(100) NOT NULL,
 UNIQUE(departamento_id,nombre)
);
CREATE TABLE IF NOT EXISTS combustibles (
 id SERIAL PRIMARY KEY, codigo VARCHAR(20) NOT NULL UNIQUE, nombre VARCHAR(80) NOT NULL,
 unidad VARCHAR(20) NOT NULL, activo BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS estaciones (
 id SERIAL PRIMARY KEY, codigo VARCHAR(30) NOT NULL UNIQUE, nombre VARCHAR(150) NOT NULL,
 municipio_id INT NOT NULL REFERENCES municipios(id), latitud NUMERIC(10,7), longitud NUMERIC(10,7),
 direccion VARCHAR(220), fuente VARCHAR(200), actualizado_en TIMESTAMP,
 activo BOOLEAN NOT NULL DEFAULT TRUE,
 CHECK (latitud IS NULL OR latitud BETWEEN -23 AND -9),
 CHECK (longitud IS NULL OR longitud BETWEEN -70 AND -57)
);
CREATE TABLE IF NOT EXISTS origenes_abastecimiento (
 id SERIAL PRIMARY KEY, codigo VARCHAR(30) UNIQUE NOT NULL, nombre VARCHAR(150) NOT NULL,
 departamento_id INT REFERENCES departamentos(id), municipio_id INT REFERENCES municipios(id),
 tipo VARCHAR(40), direccion VARCHAR(220), latitud NUMERIC(10,7), longitud NUMERIC(10,7),
 fuente VARCHAR(200), actualizado_en TIMESTAMP, activo BOOLEAN DEFAULT TRUE,
 CHECK (latitud IS NULL OR latitud BETWEEN -23 AND -9),
 CHECK (longitud IS NULL OR longitud BETWEEN -70 AND -57)
);
CREATE TABLE IF NOT EXISTS inventarios (
 id BIGSERIAL PRIMARY KEY, entidad_tipo VARCHAR(20) NOT NULL CHECK(entidad_tipo IN ('ORIGEN','ESTACION')),
 entidad_id INT NOT NULL, combustible_id INT NOT NULL REFERENCES combustibles(id),
 fecha_observacion TIMESTAMP NOT NULL, cantidad NUMERIC(16,3) NOT NULL CHECK(cantidad>=0),
 es_ultimo BOOLEAN NOT NULL DEFAULT FALSE, fuente VARCHAR(200), es_sintetico BOOLEAN DEFAULT FALSE
);
CREATE INDEX IF NOT EXISTS idx_inventarios_lookup ON inventarios(entidad_tipo,entidad_id,combustible_id,fecha_observacion);
CREATE TABLE IF NOT EXISTS demanda_historica (
 id BIGSERIAL PRIMARY KEY, estacion_id INT NOT NULL REFERENCES estaciones(id),
 combustible_id INT NOT NULL REFERENCES combustibles(id), fecha DATE NOT NULL,
 cantidad NUMERIC(16,3) NOT NULL CHECK(cantidad>=0), unidad VARCHAR(20) NOT NULL,
 fuente VARCHAR(200), calidad VARCHAR(30) DEFAULT 'NO_VERIFICADA', es_sintetico BOOLEAN DEFAULT FALSE,
 UNIQUE(estacion_id,combustible_id,fecha)
);
CREATE TABLE IF NOT EXISTS despachos (
 id BIGSERIAL PRIMARY KEY, origen_id INT REFERENCES origenes_abastecimiento(id),
 estacion_id INT REFERENCES estaciones(id), departamento_id INT REFERENCES departamentos(id),
 combustible_id INT NOT NULL REFERENCES combustibles(id), fecha TIMESTAMP NOT NULL,
 cantidad NUMERIC(16,3) NOT NULL CHECK(cantidad>=0), unidad VARCHAR(20) NOT NULL,
 fuente VARCHAR(200), es_sintetico BOOLEAN DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS modelos_ml (
 id SERIAL PRIMARY KEY, combustible_id INT REFERENCES combustibles(id),
 algoritmo VARCHAR(80) NOT NULL, version VARCHAR(40) NOT NULL, horizonte_dias INT NOT NULL DEFAULT 7,
 estado VARCHAR(30) NOT NULL, ruta_modelo TEXT, fecha_entrenamiento TIMESTAMP,
 UNIQUE(combustible_id,algoritmo,version)
);
CREATE TABLE IF NOT EXISTS metricas_modelos (
 id BIGSERIAL PRIMARY KEY, modelo_id INT NOT NULL REFERENCES modelos_ml(id),
 conjunto VARCHAR(30) NOT NULL, mae NUMERIC(16,5), rmse NUMERIC(16,5), r2 NUMERIC(12,5),
 fecha_evaluacion TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS predicciones (
 id BIGSERIAL PRIMARY KEY, modelo_id INT REFERENCES modelos_ml(id), fecha_generacion TIMESTAMP DEFAULT NOW(),
 horizonte_dias INT NOT NULL, combustible_id INT REFERENCES combustibles(id), departamento_id INT REFERENCES departamentos(id),
 tipo_dato VARCHAR(30) DEFAULT 'DEMO'
);
CREATE TABLE IF NOT EXISTS predicciones_detalle (
 id BIGSERIAL PRIMARY KEY, prediccion_id BIGINT NOT NULL REFERENCES predicciones(id) ON DELETE CASCADE,
 estacion_id INT REFERENCES estaciones(id), fecha_objetivo DATE NOT NULL, demanda_estimada NUMERIC(16,3) NOT NULL,
 unidad VARCHAR(20) NOT NULL
);
CREATE TABLE IF NOT EXISTS escenarios (
 id BIGSERIAL PRIMARY KEY, nombre VARCHAR(150) NOT NULL, combustible_id INT REFERENCES combustibles(id),
 horizonte_dias INT DEFAULT 7, parametros JSONB NOT NULL DEFAULT '{}', es_sintetico BOOLEAN DEFAULT TRUE,
 creado_en TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS planes_distribucion (
 id BIGSERIAL PRIMARY KEY, escenario_id BIGINT REFERENCES escenarios(id), combustible_id INT REFERENCES combustibles(id),
 estado VARCHAR(30) NOT NULL, solver VARCHAR(80), demanda_total NUMERIC(16,3), disponibilidad NUMERIC(16,3),
 asignado NUMERIC(16,3), deficit NUMERIC(16,3), cobertura NUMERIC(8,3), creado_en TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS asignaciones_departamento (
 id BIGSERIAL PRIMARY KEY, plan_id BIGINT NOT NULL REFERENCES planes_distribucion(id) ON DELETE CASCADE,
 departamento_id INT NOT NULL REFERENCES departamentos(id), cantidad NUMERIC(16,3) NOT NULL,
 demanda NUMERIC(16,3) NOT NULL, deficit NUMERIC(16,3) NOT NULL
);
CREATE TABLE IF NOT EXISTS asignaciones_estacion (
 id BIGSERIAL PRIMARY KEY, plan_id BIGINT NOT NULL REFERENCES planes_distribucion(id) ON DELETE CASCADE,
 estacion_id INT NOT NULL REFERENCES estaciones(id), cantidad NUMERIC(16,3) NOT NULL,
 demanda NUMERIC(16,3) NOT NULL, deficit NUMERIC(16,3) NOT NULL
);
CREATE TABLE IF NOT EXISTS alertas (
 id BIGSERIAL PRIMARY KEY, estacion_id INT REFERENCES estaciones(id), combustible_id INT REFERENCES combustibles(id),
 nivel VARCHAR(20), mensaje TEXT, estado VARCHAR(20) DEFAULT 'ACTIVA', creada_en TIMESTAMP DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS usuarios (
 id SERIAL PRIMARY KEY, nombre VARCHAR(120) NOT NULL, correo VARCHAR(180) UNIQUE NOT NULL,
 password_hash TEXT NOT NULL, rol VARCHAR(40) NOT NULL DEFAULT 'ANALISTA', activo BOOLEAN DEFAULT TRUE
);

-- Auditoría de cargas CSV y detalle de filas rechazadas.
CREATE TABLE IF NOT EXISTS importaciones_csv (
 id BIGSERIAL PRIMARY KEY, nombre_archivo VARCHAR(255) NOT NULL, filas_total INT NOT NULL DEFAULT 0,
 filas_validas INT NOT NULL DEFAULT 0, filas_invalidas INT NOT NULL DEFAULT 0, duplicados INT NOT NULL DEFAULT 0,
 estado VARCHAR(30) NOT NULL DEFAULT 'RECIBIDA', creado_en TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS importacion_errores (
 id BIGSERIAL PRIMARY KEY, importacion_id BIGINT NOT NULL REFERENCES importaciones_csv(id) ON DELETE CASCADE,
 fila INT NOT NULL, mensaje TEXT NOT NULL, contenido JSONB
);
CREATE INDEX IF NOT EXISTS idx_importaciones_fecha ON importaciones_csv(creado_en DESC);

-- Capacidad máxima de recepción por estación y combustible para el horizonte de 7 días.
CREATE TABLE IF NOT EXISTS capacidades_estacion (
 id BIGSERIAL PRIMARY KEY, estacion_id INT NOT NULL REFERENCES estaciones(id) ON DELETE CASCADE,
 combustible_id INT NOT NULL REFERENCES combustibles(id), capacidad_7d NUMERIC(16,3) NOT NULL CHECK(capacidad_7d>=0),
 fecha_actualizacion TIMESTAMP NOT NULL DEFAULT NOW(), fuente VARCHAR(200),
 UNIQUE(estacion_id,combustible_id)
);


-- ETL genérico: conserva cada fila original y sus campos normalizados sin confundir tipos de dato.
ALTER TABLE importaciones_csv ADD COLUMN IF NOT EXISTS tipo_dato VARCHAR(40) NOT NULL DEFAULT 'DEMANDA';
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
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_tipo_fecha ON fuentes_csv_registros(tipo_dato, fecha);
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_depto ON fuentes_csv_registros(departamento);

CREATE INDEX IF NOT EXISTS idx_estaciones_georef
 ON estaciones(latitud,longitud)
 WHERE activo=TRUE AND latitud IS NOT NULL AND longitud IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_origenes_georef
 ON origenes_abastecimiento(latitud,longitud)
 WHERE activo=TRUE AND latitud IS NOT NULL AND longitud IS NOT NULL;


-- Índices para consultar inventario ANH por estación/producto sin duplicar marcadores.
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_anh_estacion_producto_fecha
 ON fuentes_csv_registros(codigo_estacion, (datos_originales->>'id_producto_abs'), fecha DESC, id DESC)
 WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO' AND codigo_estacion IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_fuentes_csv_anh_estacion_fecha
 ON fuentes_csv_registros(codigo_estacion, fecha DESC, id DESC)
 WHERE UPPER(TRIM(tipo_dato)) = 'INVENTARIO' AND codigo_estacion IS NOT NULL;
