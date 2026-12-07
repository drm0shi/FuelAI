# Arquitectura FuelAI 0.2

## Componentes

- **Frontend:** PHP Views + Tailwind CDN + CSS/JavaScript. Mapa vectorial Leaflet con GeoJSON ADM1. Animaciones progresivas y fondos dinámicos con `prefers-reduced-motion`.
- **MVC PHP:** Controllers para dashboard y operaciones de importación/mapa; Models para indicadores.
- **PostgreSQL:** catálogos, estaciones, demanda, inventarios, despachos, escenarios, planes, métricas y auditoría de CSV.
- **FastAPI:** pronóstico, entrenamiento/estado de modelo, optimización y simulación.
- **ML:** LightGBM con features temporales y validación cronológica; artefactos locales Joblib.
- **Optimización:** PuLP formula el Max-Min ponderado; CBC resuelve cuando está disponible.

## Flujo de importación

CSV del usuario → previsualización JavaScript → endpoint PHP → validación por fila → transacción PostgreSQL → auditoría de lote y errores. PostgreSQL (`fuentes_csv_registros`) es la fuente de verdad consultada directamente por FastAPI y el pipeline ML; no se requiere exportar `demanda_observada.csv`.

## Flujo analítico

1. Pronóstico consulta histórico importado por departamento y combustible.
2. Si existe LightGBM entrenado, produce pronóstico recursivo de hasta siete días.
3. Si no, usa media móvil importada cuando hay suficiente historial; en otro caso baseline sintético etiquetado.
4. Optimización toma demanda de los últimos siete días solo con cobertura nacional de los nueve departamentos.
5. CBC resuelve asignación departamental; la asignación a estaciones se distribuye por proporción de demanda histórica observada.
6. Si no hay histórico nacional completo, se ejecuta la configuración sintética identificada.

## Separación de responsabilidades

PHP administra interfaz, validación de carga, persistencia y endpoints locales. FastAPI ejecuta los procesos analíticos. PostgreSQL es la fuente de verdad de datos. El pipeline ML consulta PostgreSQL directamente. DEMANDA es la variable objetivo; DESPACHO, PROGRAMACION e INVENTARIO se agregan como variables auxiliares desplazadas temporalmente para evitar usar información del mismo periodo objetivo.

## Limitaciones

El segundo nivel no aplica límites de capacidad por estación; tampoco hay ruteo, costos, distancias, tiempos de viaje ni inventarios de origen conectados al modelo de optimización. El mapa es cartografía administrativa, no geografía logística.
