# FuelAI ETL Adaptable v0.3.2

## Corrección del mensaje de Model Lab

- La API diferencia ausencia de datos de demanda de un fallo de conectividad.
- El estado del modelo informa si existe el conjunto `DEMANDA OBSERVADA`.
- El entrenamiento se detiene con un código explícito `DEMAND_DATASET_MISSING` cuando no existe ese conjunto.
- La interfaz muestra una explicación cuando los datos importados pertenecen a DESPACHO, PROGRAMACION o INVENTARIO.
- El mensaje de API desconectada solo se muestra ante un error de red/fetch.

## Importante

Una importación exitosa de tipo DESPACHO conserva registros y normaliza campos, pero no crea `ml/data/processed/demanda_observada.csv`. El modelo LightGBM actual está definido para DEMANDA OBSERVADA; no se deben reinterpretar automáticamente despachos como consumo.
