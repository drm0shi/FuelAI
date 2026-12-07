# FuelAI 0.6.0 — Georreferenciación, evaluación ML y profundidad visual

## Infraestructura geográfica
- La tabla `estaciones` se conserva como catálogo maestro y recibe estaciones importadas desde CSV tipo `ESTACIONES`.
- La importación hace UPSERT por `codigo`, actualiza nombre, municipio, dirección y coordenadas sin duplicar estaciones.
- Se amplía `origenes_abastecimiento` para guardar municipio, dirección, latitud, longitud, fuente y fecha de actualización.
- Nuevo tipo ETL `CENTROS_ABASTECIMIENTO`, que importa plantas, depósitos y centros con UPSERT por código.
- El mapa Leaflet muestra estaciones y centros con coordenadas, usando símbolos/colores distintos.
- Se valida que latitud y longitud vengan juntas y estén dentro de un rango geográfico amplio de Bolivia (latitud -23 a -9; longitud -70 a -57). Las coordenadas ausentes se conservan como ubicación pendiente y no se inventan.
- El contador del dashboard representa estaciones con coordenadas, no todas las estaciones del catálogo.
- Nuevas plantillas vacías: `public/assets/plantilla_estaciones.csv` y `public/assets/plantilla_centros_abastecimiento.csv`.

## PostgreSQL
Ejecutar una vez, sobre `fuelai_db`:

```sql
\i 'C:/xampp/htdocs/FuelAI/database/migrations/003_infraestructura_geografica.sql'
```

La migración es idempotente y no elimina filas. `schema.sql` también incluye la estructura ampliada para instalaciones nuevas.

## Métricas ML
- El Model Lab define MAE, RMSE y R² en el propio dashboard y compara LightGBM con el baseline.
- MAE: error absoluto medio; menor es mejor.
- RMSE: raíz del error cuadrático medio; penaliza más los errores grandes; menor es mejor.
- R²: 1 es ajuste perfecto, 0 equivale a predecir la media, negativo indica peor resultado que esa referencia.
- Se muestra el desglose por departamento/combustible y el estado de alineación de auxiliares.
- El rezago estacional mensual corresponde a 12 meses; el diario corresponde a 7 días. El campo histórico `lag_7` se conserva por compatibilidad interna.
- La versión del pipeline cambia a `fuelai-ml-2026.12.06.3`.
- El ID de última importación utilizado para invalidar el modelo ahora considera únicamente cargas DEMANDA; importar un catálogo geográfico no invalida innecesariamente el entrenamiento.
- Las fuentes auxiliares no se consideran útiles si no coinciden en periodo, departamento y combustible con la demanda. Los 14 registros auxiliares actuales pueden quedar sin alinear si pertenecen a 2026 y la serie objetivo termina en 2022.

## Presentación y UI
- Profundidad visual 3D moderada para tarjetas glassmorphism/bento, reflejo reactivo al puntero y capas internas.
- Respeta `prefers-reduced-motion` y desactiva inclinación en pantallas pequeñas.
- No altera los cálculos de ML ni convierte datos de demostración en datos reales.

## Importante para la demostración
La georreferenciación es funcional cuando se importa un CSV con código, nombre, departamento y coordenadas reales. Las plantillas se entregan solo con encabezados; no contienen estaciones ficticias. Sin coordenadas, la estación se registra, pero no aparece como punto en el mapa.

El modelo ML debe entrenarse de nuevo desde la instalación que tenga conexión a PostgreSQL. No se promete un R² positivo: las métricas reflejan la calidad y cobertura de los datos importados.
