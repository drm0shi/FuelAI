# Correcciones FuelAI — 6 de diciembre de 2026

## Cambios incluidos

- API: el entrenamiento se ejecuta como `python -m ml.training.train_lightgbm` desde la raíz del proyecto, evitando fallos de resolución del paquete `ml`.
- PostgreSQL: normalización de nombres departamentales con acentos y de combustibles; reconocimiento de variantes habituales de DESPACHO, PROGRAMACION e INVENTARIO en las fuentes auxiliares.
- Entrenamiento: integración de auxiliares por periodo anterior, departamento y combustible; regularización del calendario antes de calcular rezagos para que lag-7 sea siete días y lag-12 sean doce meses.
- Evaluación: baseline etiquetado según frecuencia, métricas globales y por serie, y advertencias explícitas cuando R² es negativo o LightGBM queda por detrás del baseline.
- Pronóstico: rechazo de series mensuales para un horizonte diario y de series diarias con huecos largos; no se rellenan vacíos extensos con valores repetidos.
- Optimización: solo se usa demanda diaria reciente con cobertura suficiente. Una serie mensual o parcial no se interpreta como demanda de siete días; no se mezclan estaciones importadas con demanda sintética fuera del ámbito observado.
- Importador: rechazo explícito de archivos que no sean CSV, detección de binarios y eliminación de BOM UTF-8 del primer encabezado.
- Model Lab: visualización de frecuencia, cantidad de series y comparación MAE por serie.
- Pruebas: imports de pruebas alineados con el paquete `ml.api` y agregadas expectativas para la política de cobertura nacional completa.

## Validaciones ejecutadas

- `python -m compileall -q ml`: correcto.
- `python -m pytest -q ml/tests`: 6 pruebas aprobadas.
- `php -l` para todos los archivos PHP de `app`, `config` y `public`: correcto.
- `node --check public/assets/js/app.js`: correcto.

## Pendiente de validar en el equipo de ejecución

No se dispone de la instancia PostgreSQL/XAMPP del usuario en este entorno, por lo que no se ejecutó una importación real ni una consulta integrada contra su base. Después de extraer el ZIP, verificar credenciales y servicio PostgreSQL, ejecutar `/api/v1/health`, volver a entrenar y revisar `ml/models/metrics.json`.

Los artefactos de modelo anteriores quedan conservados, pero la API los marca como versión anterior y solicita reentrenar con este pipeline. Los datos nacionales mensuales no permiten pronosticar demanda diaria departamental; para eso hacen falta series diarias observadas por departamento.


## Complemento de revisión integral — 7 de diciembre de 2026

- El mapa PHP ahora devuelve las estaciones ANH como una capa separada, con un marcador por EESS y la observación más reciente por código de producto.
- Los popups muestran el código ANH original, saldo, fecha e indicadores textuales; no se asignan nombres comerciales ni combustibles sin catálogo oficial.
- Se eliminó una tabla de equivalencias de productos ANH que no tenía respaldo documental dentro del proyecto.
- Las claves mensuales nacionales duplicadas de INE se excluyen del entrenamiento cuando no existe la dimensión original que permita distinguir las series. No se suman ni se selecciona una arbitrariamente.
- Se incorporó `database/migrations/004_inventario_anh.sql` para normalización idempotente e índices.
- La contraseña de PostgreSQL se configura localmente y ya no está escrita en los archivos entregables.
- Se agregó `iniciar_api.ps1` para activar el `.venv` incluido y ejecutar Uvicorn con la clave solicitada en la sesión.
