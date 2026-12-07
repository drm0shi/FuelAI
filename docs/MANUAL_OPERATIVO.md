# Manual operativo rápido

## Orden recomendado de uso

1. Iniciar PostgreSQL y Apache en XAMPP.
2. Iniciar la API Python desde `FuelAI/ml` con el entorno virtual activo.
3. Abrir `http://localhost/FuelAI/public/`.
4. Revisar el estado de la conexión y los indicadores del catálogo.
5. Importar el CSV histórico, revisar la previsualización y confirmar.
6. Entrenar/evaluar LightGBM en el laboratorio.
7. Generar pronóstico por combustible y departamento.
8. Introducir disponibilidad y ejecutar optimización.
9. Revisar el mapa departamental, marcadores de estaciones y cobertura histórica.
10. Ejecutar escenarios What-if y comparar resultados.

## Lectura del mapa

- Vista nacional: aparecen los nueve polígonos ADM1.
- Clic en departamento: zoom animado y ficha departamental.
- Volver, Escape o clic fuera: vuelve a Bolivia.
- Los marcadores solo aparecen para estaciones con coordenadas válidas en PostgreSQL.
- Si no se carga el mapa, ejecuta `python tools/download_bolivia_boundaries.py` desde `ml` o revisa conexión a geoBoundaries.

## Lectura del origen de datos

- `SINTÉTICA_DEMO`: cifras generadas para probar la aplicación; no son cifras oficiales.
- `IMPORTADA_BASELINE`: histórico importado, pero todavía sin modelo LightGBM activo.
- `IMPORTADA`: pronóstico servido por el artefacto LightGBM entrenado.
- `DEMANDA_IMPORTADA_ULTIMOS_7_DIAS`: optimización basada en datos importados de los nueve departamentos.
- `IMPORTADA_CAPACIDAD_7D`: capacidades por estación cargadas para el horizonte semanal.
- `SUPUESTO_82_POR_CIENTO_DEMANDA`: límite simplificado cuando no se importaron capacidades completas.

## Problemas frecuentes

- **No conecta PostgreSQL:** revisa `config/database.php`, `pdo_pgsql`, puerto 5432 y que `fuelai_db` exista.
- **Importador indica tablas inexistentes:** vuelve a ejecutar `database/schema.sql`.
- **CSV no detecta encabezados:** usa la plantilla y respeta los nombres de columna y departamentos admitidos.
- **No aparece estación en mapa:** importa latitud y longitud válidas para esa estación.
- **LightGBM no entrena:** revisa cantidad de fechas y filas; consulta el mensaje que devuelve el laboratorio.
- **Optimización indica sintético:** revisa que los últimos siete días del combustible elegido tengan registros en los nueve departamentos. El sistema no rellena departamentos ausentes con observaciones inventadas.
- **No aparece CBC:** verifica `pulp.COIN_CMD().available()` en el entorno Python. El algoritmo conserva respaldo Water-filling, pero la defensa debe indicar qué solver se ejecutó.


## Importador ETL adaptable (actualización 0.3)

El importador identifica fuentes por encabezados y permite corregir el mapeo antes de guardar:
- `DEMANDA`: único tipo que alimenta `demanda_historica` y el dataset de entrenamiento.
- `DESPACHO`, `PROGRAMACION`, `INVENTARIO`, `HISTORICO_INVENTARIO`, `ESTACIONES` y `GENERICO`: se guardan en `fuentes_csv_registros`, con sus campos normalizados y el objeto original completo en `datos_originales`.
- No se infieren consumos a partir de despachos ni demanda a partir de inventarios.
- Para archivos ya existentes, ejecutar `database/migrations/002_etl_csv.sql` desde pgAdmin sobre la base FuelAI antes de importar. En instalaciones nuevas, `database/schema.sql` ya incluye las tablas.
- Los campos no reconocidos permanecen en `datos_originales` para evitar pérdida de información. La normalización se limita a las columnas que el usuario mapea.
