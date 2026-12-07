# Evidencias sugeridas para la rúbrica

## Problema y propuesta
- Evidenciar el problema de asignación de combustible bajo disponibilidad limitada.
- Delimitar el sistema como apoyo a decisiones, no como solución a la producción o escasez estructural.
- Mostrar la separación de datos observados y sintéticos.

## Modelo de IA
- Presentar dataset, unidades, cobertura, limpieza, faltantes y duplicados.
- Explicar variables temporales, LightGBM, baseline lag-7 y corte temporal.
- Mostrar MAE, RMSE y R² del conjunto de prueba real; no usar métricas del fixture técnico.
- Explicar Max-Min ponderado, restricciones, PuLP y CBC; indicar solver real ejecutado.

## Prototipo y resultados
- Demostrar carga CSV y auditoría de filas válidas, inválidas y duplicadas.
- Mostrar mapa ADM1 y estaciones georreferenciadas importadas.
- Generar pronóstico, plan de distribución y escenarios.
- Demostrar que los datos parciales no se mezclan silenciosamente con datos sintéticos.
- Exportar/capturar resultados y explicar unidades.

## Defensa
- Explicar arquitectura MVC, PostgreSQL, FastAPI, pipeline de entrenamiento y solver.
- Mostrar límites del modelo: cobertura, calidad, capacidades por estación, rutas y costos pendientes.
- Defender que `OPTIMAL` corresponde al modelo matemático y sus datos/restricciones, no a una garantía nacional.

## Evidencias técnicas de esta entrega
- Seis pruebas unitarias del optimizador.
- `py_compile` para módulos Python.
- `php -l` para controladores, vistas y entrypoint.
- `node --check` para JavaScript.
- Prueba técnica del pipeline con un fixture temporal generado solo para comprobar ejecución; no reportar esos resultados como evaluación real.
