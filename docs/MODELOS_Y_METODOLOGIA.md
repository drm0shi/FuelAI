# Modelos y metodología de FuelAI

## 1. Pronóstico de demanda — LightGBM

LightGBM es un ensamble de árboles de decisión por gradient boosting. El entrenamiento agrega árboles secuencialmente para reducir el error de la predicción acumulada.

### Variables

- Día de la semana y mes.
- Código categórico numérico del departamento y combustible.
- `lag_1`: demanda del día anterior.
- `lag_7`: demanda de siete días atrás.
- `media_7`: promedio móvil de los siete días previos.

Los datos se agregan por fecha, departamento y combustible. El entrenamiento exige un histórico de demanda importada; no usa el seed sintético para declarar resultados reales.

### Evaluación

Se ordenan las observaciones temporalmente y se separa el 80% inicial para entrenamiento y el 20% final para prueba. Se reportan:

- MAE: error absoluto medio, en unidades de demanda.
- RMSE: raíz del error cuadrático medio, penaliza más errores grandes.
- R²: proporción de variabilidad explicada; puede ser negativa si el modelo es peor que predecir la media.

El baseline comparativo es `lag_7`. Un modelo solo se debe considerar útil si mejora al baseline en el conjunto temporal de prueba y su resultado es estable para los departamentos/combustibles evaluados.

La predicción de siete días es recursiva: cada valor predicho se incorpora al histórico para construir los rezagos del siguiente día. Esto puede acumular error.

## 2. Optimización — PuLP + CBC

PuLP formula el problema matemático y CBC resuelve el modelo lineal. La variable `x_i` es la asignación departamental y `z` el nivel mínimo de cobertura ponderada. La primera fase maximiza `z` bajo:

\[
\sum_i x_i \le A, \qquad 0 \le x_i \le c_i, \qquad x_i \ge z w_i d_i
\]

Donde `A` es disponibilidad, `c_i` capacidad máxima del departamento, `d_i` demanda y `w_i` ponderación/prioridad. Una segunda fase mantiene el nivel mínimo alcanzado y maximiza la cantidad total asignada. El nivel de cobertura ponderada se determina con `w_i d_i` según la formulación implementada.

Cuando existe demanda importada completa de los nueve departamentos, se usa el agregado de los últimos siete días. Si falta un departamento, se evita mezclar datos reales parciales con datos inventados y se utiliza el escenario sintético identificado.

La asignación a estación se distribuye proporcionalmente a la demanda observada por estación dentro del departamento. Si se importan capacidades `capacidad_7d` para las estaciones de los nueve departamentos, el segundo nivel aplica límites individuales y redistribuye el remanente entre estaciones con capacidad disponible. Si no hay cobertura completa de capacidad, se usa la regla departamental seleccionada (82% de demanda como supuesto o sin límite adicional); no se inventan capacidades individuales. Aún faltan stock real, transporte, distancia, tiempo y costos por estación.

## 3. Escenarios

El análisis What-if cambia la disponibilidad por un porcentaje indicado por el usuario y vuelve a resolver el mismo problema. Es una simulación de sensibilidad, no un pronóstico de abastecimiento ni de crisis.

## 4. Cartografía

La capa ADM1 procede de geoBoundaries para Bolivia (BOL). Se usa únicamente como límite administrativo de los nueve departamentos. Los marcadores provienen de estaciones de la base local que tengan latitud y longitud importadas. No se infieren ubicaciones ni se dibujan rutas ficticias.

## 5. Datos y trazabilidad

El esquema diferencia `es_sintetico=TRUE/FALSE`, guarda fuente y fecha, registra lotes de importación y filas rechazadas. El conjunto que consume Python se exporta desde registros no sintéticos de PostgreSQL. No se deben mezclar semillas sintéticas con observaciones para calcular métricas reales.


## Lectura de métricas en Model Lab

Las métricas se calculan sobre el conjunto de prueba separado temporalmente; no son una promesa de precisión futura.

- **MAE (Mean Absolute Error):** media de `|real - predicho|`. Se interpreta como el error absoluto típico y mantiene la unidad de la variable objetivo. Menor es mejor.
- **RMSE (Root Mean Squared Error):** raíz de la media de `(real - predicho)^2`. Mantiene la unidad de la variable objetivo y penaliza con mayor fuerza errores grandes. Menor es mejor.
- **R² (coeficiente de determinación):** `1 - (suma de errores cuadrados / suma total de cuadrados)`. Un valor 1 indica ajuste perfecto; 0 equivale a predecir la media del conjunto de prueba; un valor negativo indica que el modelo queda por debajo de esa referencia.

La comparación con baseline debe respetar el mismo corte temporal y las mismas observaciones. Para series mensuales, el baseline estacional utiliza el valor de 12 meses antes; para series diarias, utiliza 7 días antes. El nombre interno histórico `lag_7` se mantiene por compatibilidad, pero la etiqueta visible aclara el rezago efectivo.

Si se mezclan combustibles con unidades diferentes, MAE y RMSE agregados no son directamente comparables entre combustibles. Debe revisarse el desglose por serie. Las fuentes auxiliares solo se usan cuando coinciden en periodo, departamento y combustible; contar filas auxiliares no significa que hayan podido incorporarse al entrenamiento.
