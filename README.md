# FuelAI 0.7.0 — Plataforma de apoyo a la distribución de combustibles

FuelAI es una aplicación académica funcional para cargar demanda histórica, visualizar los nueve departamentos de Bolivia, entrenar un modelo de pronóstico y calcular planes de distribución bajo disponibilidad limitada. Está construida con PHP MVC, PostgreSQL, FastAPI, LightGBM, PuLP/CBC, Leaflet y JavaScript.

> **Transparencia:** los datos del `seed_demo.sql`, los destinos `DEMO-*`, las capacidades de demostración y los pronósticos sin histórico son sintéticos. Los límites departamentales son cartografía administrativa ADM1, no una red logística. FuelAI no crea combustible ni elimina una escasez estructural.

## Qué incluye esta versión

1. **Dashboard nacional responsive:** indicadores, tarjetas Bento, glassmorphism, fondos aurora animados, luces ambientales, microinteracciones y soporte de movimiento reducido.
2. **Mapa GIS de Bolivia:** polígonos ADM1 de los nueve departamentos desde geoBoundaries. Seleccionar un departamento hace zoom y atenúa el resto; Volver, Escape o clic fuera regresa al país. Los marcadores son estaciones importadas que tengan coordenadas. La geometría se puede descargar localmente para no depender de la API en cada visita.
3. **Importador CSV real:** previsualización local, detección de coma o punto y coma, validación de columnas, departamentos, combustibles, fechas, unidades, cantidades y coordenadas, detección de duplicados, transacción PostgreSQL, historial de carga y detalle de filas rechazadas.
4. **Laboratorio ML:** entrenamiento de LightGBM con datos importados, validación temporal y comparación contra baseline lag-7 mediante MAE, RMSE y R².
5. **Pronóstico a siete días:** usa LightGBM si hay modelo entrenado e histórico suficiente; en su defecto usa media móvil importada si existe histórico suficiente; sin datos usa baseline sintético claramente etiquetado.
6. **Optimización nacional:** PuLP/CBC Max-Min ponderado. Usa demanda importada de los últimos siete días solo si hay cobertura en los nueve departamentos; si no, no mezcla datos parciales con cifras inventadas y utiliza el escenario sintético explícito. Segundo nivel proporcional por estación cuando se importaron registros por estación.
7. **Escenarios What-if:** reduce la disponibilidad ingresada y vuelve a resolver el reparto.

## Requisitos

- Windows 10/11, XAMPP con PHP 8.1+ y extensión `pdo_pgsql` habilitada.
- PostgreSQL 15+.
- Python 3.14.x (el entorno `.venv` incluido fue creado con Python 3.14).
- Conexión a Internet para cargar Tailwind CDN, Leaflet y descargar los límites geográficos la primera vez. El GeoJSON puede quedar local después de ejecutar el descargador.

## Instalación

### 1. PHP y PostgreSQL

1. Extrae la carpeta `FuelAI` en `C:\xampp\htdocs\FuelAI`.
2. En pgAdmin crea la base `fuelai_db`.
3. Ejecuta `database/schema.sql` y luego `database/seed_demo.sql`.
4. Si ya tenías la versión anterior, ejecuta las migraciones pendientes en orden: `002_etl_csv.sql`, `003_infraestructura_geografica.sql` y `004_inventario_anh.sql`. No vuelvas a importar los CSV que ya están en PostgreSQL.
5. Copia `config/database.local.php.example` como `config/database.local.php` y coloca allí el host, puerto, base, usuario y contraseña de tu PostgreSQL. No compartas ese archivo.
6. En `C:\xampp\php\php.ini`, habilita `extension=pdo_pgsql` (y `extension=pgsql` si está disponible); reinicia Apache.
7. Abre `http://localhost/FuelAI/public/`.

### 2. API Python

PowerShell:

```powershell
cd C:\xampp\htdocs\FuelAI
Set-ExecutionPolicy -Scope Process Bypass -Force
.\iniciar_api.ps1
```

El script solicita la contraseña de PostgreSQL para esa sesión y ejecuta Uvicorn con el `.venv` que viene en el ZIP. No hace falta recrear el entorno. Si `pip check` detecta dependencias faltantes, recién entonces ejecuta `python -m pip install -r .\ml\requirements.txt`.

Si prefieres iniciarlo manualmente, configura `FUELAI_DB_PASSWORD` en esa terminal y ejecuta `python -m uvicorn ml.api.main:app --host 127.0.0.1 --port 8000 --reload` desde la raíz del proyecto.

- API: `http://127.0.0.1:8000/api/v1/health`
- Swagger: `http://127.0.0.1:8000/docs`

### 3. Descargar mapa geográfico para uso local

Con Internet, desde `C:\xampp\htdocs\FuelAI\ml` y el entorno activo:

```powershell
python tools/download_bolivia_boundaries.py
```

El archivo se guarda en `public/assets/geo/bolivia_adm1.geojson`. Si no se ejecuta, el navegador intenta obtener la geometría desde la API pública de geoBoundaries. Fuente y atribución: <https://www.geoboundaries.org/>.

## Importación CSV

En el módulo **Importar demanda histórica desde CSV**, selecciona el archivo, previsualiza y luego pulsa **Validar e importar**. No se guardan filas hasta confirmar.

Para DEMANDA son obligatorios únicamente `fecha`, `combustible` y `cantidad`. `departamento` y `codigo_estacion` son opcionales: si no existen, la serie se conserva como `NACIONAL`, sin inventar ubicación. Para las fuentes auxiliares se mapean las columnas que realmente existan.

El CSV mensual ancho del INE (columna `PERIODO` con meses debajo de cada año) se reconoce automáticamente. El importador genera observaciones mensuales de GASOLINA AUTOMOTRIZ y DIÉSEL OIL, convierte barriles a litros y no inventa datos departamentales ni de estación. Los productos cuya unidad no coincide con el catálogo actual se dejan fuera de esa normalización.

**Reglas de importación:** todas las filas originales se conservan en `fuentes_csv_registros`, junto con tipo de fuente, lote y JSON original. PostgreSQL es la fuente de verdad. DEMANDA es la variable objetivo; DESPACHO, PROGRAMACION e INVENTARIO pueden aportar variables auxiliares cuando hay coincidencia temporal y territorial. Nunca se convierten automáticamente en demanda.

## Entrenamiento y pronóstico

1. Importa una serie DEMANDA con al menos 40 filas con variables calculadas y 15 fechas distintas. El entrenamiento consulta PostgreSQL directamente; no necesita `demanda_observada.csv`.
2. En **Laboratorio de modelos**, pulsa **Entrenar / evaluar modelo**.
3. El script genera variables de calendario, rezagos y medias móviles. Para series diarias usa rezago de 7 días; para series mensuales usa el mismo mes del año anterior (12 periodos).
4. Se separa entrenamiento y prueba por fecha (80/20 temporal); no se usa partición aleatoria.
5. Compara LightGBM con un baseline estacional y guarda artefactos en `ml/models/`.
6. El pronóstico utiliza el artefacto entrenado si existe histórico del departamento/combustible. Si no, devuelve baseline importado o sintético y lo etiqueta.

Comando manual alternativo (siempre desde la raíz del proyecto):

```powershell
cd C:\xampp\htdocs\FuelAI
.\.venv\Scripts\Activate.ps1
python -m ml.training.train_lightgbm
```

No presentes métricas de un CSV de ejemplo como resultados nacionales. La calidad depende de la continuidad, cobertura, unidades y representatividad de los datos importados.

## Optimización

El modelo reparte disponibilidad entre departamentos con una política Max-Min ponderada. Si CBC está instalado, el resultado indica `PuLP 4 / CBC · Max-Min`; de lo contrario usa el respaldo Water-filling. `OPTIMAL` significa óptimo para las restricciones y datos introducidos, no óptimo operativo de Bolivia.

- Si los últimos siete días de demanda importada cubren los nueve departamentos, la optimización usa esos datos y reparte el resultado departamental entre las estaciones importadas en proporción a su demanda observada.
- Si falta cobertura de uno o más departamentos en el período reciente, usa el escenario sintético completo y lo identifica como `SINTÉTICA_DEMO`; nunca completa silenciosamente los huecos con datos inventados. Si un departamento tuvo demanda cero, incluye registros con cantidad `0` para estaciones de ese departamento para distinguir cero observado de dato ausente.
- Si existe `capacidad_7d` para las estaciones de los nueve departamentos, aplica esos límites observados; si no, el checkbox de capacidad aplica un supuesto explícito de 82% de la demanda departamental. Desactívalo para no aplicar ese límite adicional.
- La asignación por estación respeta límites individuales solo cuando las capacidades están completas; aún faltan stock, transporte, distancia, tiempo y costos por estación. Si no hay estaciones importadas, los destinos `DEMO-*` son ficticios.

## Endpoints

- `GET /api/v1/health`
- `POST /api/v1/predictions/forecast`
- `POST /api/v1/optimization/run`
- `POST /api/v1/scenarios/simulate`
- `GET /api/v1/models/status`
- `POST /api/v1/models/train`
- PHP `POST /FuelAI/public/api/import-csv`
- PHP `GET /FuelAI/public/api/map-data?fuel=GASOLINA`
- PHP `GET /FuelAI/public/api/import-history`

## Pruebas realizadas en esta entrega

- 6 pruebas unitarias del optimizador: capacidad, reparto, reconciliación por estación y demanda/estaciones importadas.
- Compilación sintáctica Python.
- Validación sintáctica de todos los archivos PHP.
- Validación sintáctica de JavaScript.
- Prueba técnica del pipeline LightGBM y pronóstico recursivo con un conjunto temporal generado solo para comprobar el código; sus métricas **no** son evidencia de rendimiento con datos reales.
- No se pudo ejecutar una prueba integrada contra tu PostgreSQL/XAMPP ni descargar el GeoJSON desde este entorno; esos pasos requieren tu entorno Windows y conexión a Internet.

## Limitaciones que deben exponerse en la defensa

- No hay datos oficiales precargados ni conexión automática a ANH/YPFB/operadores.
- Los límites ADM1 no equivalen a rutas, centros de despacho o estaciones.
- Para que el plan represente operación real aún se necesitan inventario por combustible, capacidad por estación/origen, restricciones de transporte, costos, tiempos, prioridades validadas y series históricas verificadas.
- La asignación actual a estación es proporcional a demanda, no una optimización logística completa.
- La recomendación es apoyo a decisión y requiere validación humana.

## Estructura

- `app/`: MVC PHP y endpoints de importación/mapa.
- `config/`: configuración de aplicación y PostgreSQL.
- `database/`: esquema, seed sintético y auditoría de importaciones.
- `ml/api/`: API, pronóstico y optimización.
- `ml/training/`: entrenamiento y evaluación LightGBM.
- `ml/tools/`: descarga de límites ADM1.
- `public/`: frontend, assets y plantilla CSV.
- `docs/`: arquitectura, manual, metodología y evidencias.


## Actualización ETL CSV adaptable (v0.3)

El módulo de importación ya no exige un único esquema de columnas para todos los CSV:
1. Selecciona un archivo y pulsa **Previsualizar**.
2. FuelAI sugiere el tipo de fuente (demanda, despacho, programación, inventario ANH, histórico de inventario, estaciones o genérico).
3. Revisa y corrige el mapeo de columnas.
4. Confirma la importación. Las columnas originales completas se conservan en `fuentes_csv_registros.datos_originales`; las columnas reconocidas quedan normalizadas.
5. Solo una importación clasificada explícitamente como `DEMANDA`, con los campos requeridos y unidades compatibles, entra a `demanda_historica` y puede alimentar el entrenamiento. Los demás tipos no se convierten en demanda.

### Actualizar una base existente
Ejecuta una vez `database/migrations/002_etl_csv.sql` en pgAdmin, seleccionando la base de FuelAI. Para una base nueva, `database/schema.sql` ya contiene la estructura adicional.

### Importante
La clasificación y persistencia ETL de fuentes distintas de demanda conserva trazabilidad, pero no convierte automáticamente despachos, programaciones ni inventarios en consumo. Su uso en optimización/pronóstico requiere una transformación de negocio explícita y validada.

## Arranque rápido en Windows (ZIP corregido)

Abre dos terminales PowerShell. Primero inicia PostgreSQL y Apache desde los servicios correspondientes/XAMPP. Comprueba que `config/database.php` y las variables `FUELAI_DB_*` apunten a la misma base de datos. Si cambiaste la contraseña de PostgreSQL, configura también en la terminal de la API:

```powershell
$env:FUELAI_DB_HOST = "127.0.0.1"
$env:FUELAI_DB_PORT = "5432"
$env:FUELAI_DB_NAME = "fuelai_db"
$env:FUELAI_DB_USER = "postgres"
$env:FUELAI_DB_PASSWORD = "TU_CLAVE_POSTGRES"
```

Luego, desde la raíz del proyecto, activa el entorno ya incluido y levanta la API:

```powershell
cd C:\xampp\htdocs\FuelAI
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\ml\requirements.txt
python -m pip check
python -m uvicorn ml.api.main:app --host 127.0.0.1 --port 8000 --reload
```

En otra terminal, abre `http://localhost/FuelAI/public/`. Verifica la API en `http://127.0.0.1:8000/api/v1/health` y la documentación en `http://127.0.0.1:8000/docs`.

Para entrenar manualmente, con el entorno activo y desde la raíz:

```powershell
python -m ml.training.train_lightgbm
```

No ejecutes Uvicorn desde `ml`; los módulos de esta versión se resuelven desde la raíz del proyecto. El entorno `.venv` del ZIP se conserva y no debe recrearse.


---

## FuelAI 0.6.0 — puesta en marcha en Windows

### 1. Entorno Python conservado

Este paquete conserva la carpeta `.venv` original con Python 3.14.0. Extrae el proyecto en `C:\xampp\htdocs\FuelAI` y abre PowerShell en esa carpeta.

```powershell
cd C:\xampp\htdocs\FuelAI
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1
python --version
python -m pip check
```

La terminal debe mostrar `(.venv)` y Python 3.14.0. Si la política corporativa impide activar scripts, usa directamente `\.venv\Scripts\python.exe` en los comandos.

### 2. PostgreSQL

En pgAdmin, selecciona `fuelai_db` y ejecuta:

`database/migrations/003_infraestructura_geografica.sql`

La migración amplía `estaciones` y `origenes_abastecimiento`, no borra información y puede ejecutarse nuevamente. En una instalación nueva ejecuta primero `database/schema.sql`, después `database/seed_demo.sql` y finalmente todas las migraciones.

### 3. Levantar API y frontend

Terminal 1 (mantener abierta):

```powershell
python -m uvicorn ml.api.main:app --host 127.0.0.1 --port 8000
```

Terminal 2: inicia Apache y PostgreSQL desde XAMPP / servicios locales. Abre:

- `http://localhost/FuelAI/public/`
- `http://127.0.0.1:8000/api/v1/health`
- `http://127.0.0.1:8000/docs`

### 4. Entrenar/evaluar

Con PostgreSQL activo y con DEMANDA importada:

```powershell
python -m ml.training.train_lightgbm
```

El Model Lab presenta MAE, RMSE, R², comparación con baseline estacional y desglose por serie. Importar estaciones o centros no invalida el modelo; solo una nueva importación DEMANDA cambia la versión de datos que se evalúa.

### 5. Georreferenciar estaciones y centros

Desde Importación de datos:
1. Selecciona el CSV.
2. Pulsa Previsualizar.
3. Selecciona `Catálogo de estaciones` o `Centros de abastecimiento`.
4. Revisa el mapeo: código, nombre, departamento, municipio, latitud y longitud.
5. Pulsa Validar e importar.

Las coordenadas deben venir en grados decimales y dentro del rango geográfico de Bolivia. Latitud y longitud deben venir juntas. Los registros sin coordenadas se guardan, pero no se dibujan en el mapa. No se generan ubicaciones ficticias.

Plantillas:
- `public/assets/plantilla_estaciones.csv`
- `public/assets/plantilla_centros_abastecimiento.csv`

### Limitación de datos
La funcionalidad geográfica queda integrada, pero la cobertura real depende del CSV oficial o verificado que se importe. El modelo ML tampoco debe presentarse como operacional si sus métricas son negativas o si la serie objetivo es únicamente nacional/mensual. El sistema muestra esas limitaciones para no confundir escenarios de demostración con datos observados.


## Entrega integral 0.7.0 · 7 de diciembre de 2026

### Inventario ANH en el mapa
- El endpoint PHP `/api/map-data` devuelve un marcador por `id_eess`.
- Para cada estación incluye la última observación disponible por `id_producto_abs`.
- El popup muestra el código externo, saldo, fecha, `con_venta` y `despacho_en_curso`.
- Los códigos de producto se muestran como códigos ANH; no se convierten a GASOLINA/DIESEL/GLP/GNV sin catálogo oficial verificado.
- El mapa distingue los marcadores ANH con color violeta y los identifica como inventario histórico.

### Calidad de demanda INE
La importación nacional contiene claves mensuales repetidas en las que se perdió una dimensión de serie original. El pipeline excluye esas claves nacionales mensuales ambiguas en vez de sumarlas o elegir arbitrariamente una fila. Los meses sin ambigüedad siguen disponibles para evaluación mensual. Para recuperar 2022 se debe reimportar el archivo original conservando el nombre de cada serie en una columna independiente.

### Credenciales PostgreSQL
Por seguridad, el ZIP no incluye la contraseña local. Copia `config/database.local.php.example` como `config/database.local.php` y coloca allí la clave usada por tu PostgreSQL. Ese archivo está excluido de Git. Para la API, ejecuta `.\iniciar_api.ps1`; solicitará la clave para la sesión actual y arrancará Uvicorn usando el `.venv` incluido.

### Migración nueva
Ejecuta `database/migrations/004_inventario_anh.sql` una sola vez en `fuelai_db`. Es idempotente: vuelve a normalizar el departamento a partir del código ANH original e incorpora índices de consulta. No elimina filas ni modifica `datos_originales`, fechas, saldos o códigos de producto.

### Validaciones de esta entrega
- PHP: todos los archivos de `app`, `config` y `public` pasan `php -l`.
- JavaScript: `node --check public/assets/js/app.js`.
- Python: `python -m compileall -q ml`.
- Pruebas automatizadas: `python -m pytest -q ml/tests` (6 aprobadas).
- No fue posible ejecutar consultas integradas contra tu instancia PostgreSQL/XAMPP desde este entorno. La migración 004 y el endpoint de mapa deben probarse en tu equipo después de extraer el ZIP y configurar la clave local.
