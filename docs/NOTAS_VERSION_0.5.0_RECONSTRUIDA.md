# FuelAI — paquete reconstruido 0.5.0

Este paquete se reconstruyó desde el `FuelAI.zip` adjuntado por el usuario.

## Cambio aplicado y verificado en este paquete

- Se añadió un sistema de scrollbar para Chromium/Opera y Firefox en `public/assets/css/fuelai.css`.
- Se conserva la identidad visual existente: verde menta `#55e6c1` y fondos oscuros. El thumb cambia al pasar el cursor y al arrastrarlo, con brillo discreto.
- Se respeta `prefers-reduced-motion`.
- Se conserva el contenido original del proyecto, incluido `.venv`.

## Alcance y limitaciones

Este ZIP no debe confundirse con una implementación nueva de CRUD de estaciones ni con una reescritura completa del módulo de inventario. Esas funciones no se añadieron en esta reconstrucción. Tampoco se ha validado la conexión contra la instancia local de PostgreSQL/XAMPP del usuario.

## Instalación

Extraer manteniendo la carpeta `FuelAI`. El entorno virtual incluido conserva los archivos del entorno original; si se mueve a otra ruta o equipo, puede ser necesario recrearlo debido a las rutas absolutas de los entornos virtuales de Windows.
