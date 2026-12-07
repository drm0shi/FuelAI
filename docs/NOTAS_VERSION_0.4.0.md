# FuelAI 0.4.0 · PostgreSQL-first ML + Bento depth

## Datos y ML
- FastAPI y el entrenamiento LightGBM consultan `fuentes_csv_registros` en PostgreSQL.
- Se elimina la dependencia operativa de `ml/data/processed/demanda_observada.csv`.
- DEMANDA admite series nacionales sin departamento ni código de estación.
- El importador reconoce el CSV mensual ancho del INE, genera filas mensuales normalizadas de GASOLINA y DIESEL y convierte barriles a litros (1 bbl = 158.987294928 L); la serie INE mensual se limita a GASOLINA y DIESEL porque GLP está expresado en una unidad incompatible con el catálogo actual.
- Las series mensuales pueden evaluarse con rezagos de 12 periodos; no se presentan como pronósticos diarios de siete días.
- DESPACHO, PROGRAMACION e INVENTARIO se conservan como variables auxiliares; nunca se convierten en el objetivo de demanda.

## Interfaz
- Se incorpora profundidad Bento moderada: capas, iluminación contextual, perspectiva 3D sutil, sombras de elevación y relieve en controles.
- Se mantiene la estética oscura, responsive y accesible con reducción de movimiento.

## Configuración
- Instalar la dependencia nueva `psycopg[binary]` con `python -m pip install -r .\ml\requirements.txt`.
- La conexión Python usa por defecto los mismos parámetros actuales de `config/database.php`. Si se cambian, definir `FUELAI_DB_HOST`, `FUELAI_DB_PORT`, `FUELAI_DB_NAME`, `FUELAI_DB_USER` y `FUELAI_DB_PASSWORD`.
