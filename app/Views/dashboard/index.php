<?php

/**
 * Variables recibidas desde DashboardController.
 *
 * @var array $summary
 * @var array $departments
 * @var array $fuels
 * @var string $baseUrl
 */

$summary = $summary ?? [];
$departments = $departments ?? [];
$fuels = $fuels ?? [];
$baseUrl = $baseUrl ?? '';

$summary = array_merge([
  'mode' => 'Sin conexión',
  'stations' => 0,
  'departments' => 0,
  'fuels' => 0,
  'stock' => 0,
  'alerts' => 0,
], $summary);

$e = static fn($value): string => htmlspecialchars(
  (string)($value ?? ''),
  ENT_QUOTES,
  'UTF-8'
);
?>

<style>
  /* ==========================================================
     MAPA GIS - DIMENSIONES Y CONTROLES
     ========================================================== */

  #boliviaMapPanel {
    position: relative;
    width: 100%;
    min-height: 390px;
    height: clamp(390px, 55vh, 570px);
    overflow: hidden;
    isolation: isolate;
  }

  #boliviaMap {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    min-height: 390px;
    z-index: 1;
    background: #091722;
    border-radius: inherit;
  }

  #boliviaMap .leaflet-control-container {
    z-index: 500;
  }

  #boliviaMap .leaflet-control-zoom {
    border: 1px solid rgba(85, 230, 193, .2) !important;
    border-radius: 12px !important;
    overflow: hidden;
    box-shadow: 0 8px 24px rgba(0, 0, 0, .25) !important;
  }

  #boliviaMap .leaflet-control-zoom a {
    width: 34px !important;
    height: 34px !important;
    line-height: 34px !important;
    color: #55e6c1 !important;
    background: #102431 !important;
    border-bottom-color: rgba(85, 230, 193, .12) !important;
  }

  #boliviaMap .leaflet-control-zoom a:hover {
    color: #07111b !important;
    background: #55e6c1 !important;
  }

  #boliviaMap .leaflet-control-attribution {
    background: rgba(7, 17, 27, .75) !important;
    color: #8193a3 !important;
    font-size: 9px !important;
  }

  #boliviaMap .leaflet-control-attribution a {
    color: #55e6c1 !important;
  }

  #mapLoading {
    position: absolute;
    inset: 0;
    z-index: 20;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
    text-align: center;
    background: rgba(7, 17, 27, .88);
    color: #a9c2ca;
    font-size: 12px;
    pointer-events: none;
    transition: opacity .25s ease;
  }

  #mapLoading.is-hidden {
    display: none;
  }

  #mapSubtitle {
    min-height: 18px;
  }

  #mapBack {
    white-space: nowrap;
  }

  #departmentDetail {
    position: relative;
    z-index: 2;
  }

  .map-scope-indicator {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    max-width: 100%;
    padding: 6px 10px;
    border: 1px solid rgba(85, 230, 193, .16);
    border-radius: 999px;
    background: rgba(85, 230, 193, .055);
    color: #55e6c1;
    font-size: 10px;
  }

  .map-scope-indicator span:last-child {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .map-scope-dot {
    width: 6px;
    height: 6px;
    flex: 0 0 6px;
    border-radius: 50%;
    background: #55e6c1;
    box-shadow: 0 0 9px rgba(85, 230, 193, .65);
  }

  @media (max-width: 640px) {
    #boliviaMapPanel {
      height: 400px;
      min-height: 400px;
    }

    #boliviaMap {
      min-height: 400px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    #mapLoading {
      transition: none;
    }
  }
</style>

<!-- ==========================================================
     ENCABEZADO
     ========================================================== -->

<section class="pt-8 pb-7 flex flex-col lg:flex-row lg:items-end justify-between gap-5">
  <div>
    <div class="eyebrow">
      <span class="eyebrow-line"></span>
      PLATAFORMA NACIONAL · BOLIVIA
    </div>

    <h1 class="font-display text-4xl md:text-5xl font-bold tracking-tight mt-4">
      Distribución inteligente<span class="text-fuel-400">.</span>
    </h1>

    <p class="text-slate-400 mt-3 max-w-2xl leading-relaxed">
      Plataforma de apoyo a la planificación de combustibles en Bolivia.
      Integra información histórica y operativa, estima la demanda,
      evalúa escenarios de escasez y optimiza la asignación de recursos disponibles.
    </p>
  </div>

  <div class="flex items-center gap-3">
    <div class="glass-pill">
      <span class="live-dot"></span>
      <span><?= $e($summary['mode']) ?></span>
    </div>

    <button id="refreshBtn" class="btn-secondary" type="button">
      ↻ Actualizar
    </button>
  </div>
</section>

<!-- ==========================================================
     INDICADORES GENERALES
     ========================================================== -->

<section class="grid grid-cols-2 xl:grid-cols-4 gap-4 mb-5">

  <article class="glass-card metric-card">
    <div class="metric-top">
      <span>Estaciones georreferenciadas</span>
      <span class="metric-icon">⌖</span>
    </div>

    <div class="metric-value" data-count="<?= (int)$summary['stations'] ?>">
      0
    </div>

    <div class="metric-foot">
      <span class="text-fuel-400">●</span>
      Con coordenadas verificables en el catálogo
    </div>
  </article>

  <article class="glass-card metric-card">
    <div class="metric-top">
      <span>Departamentos</span>
      <span class="metric-icon">◈</span>
    </div>

    <div class="metric-value" data-count="<?= (int)$summary['departments'] ?>">
      0
    </div>

    <div class="metric-foot">
      Cobertura territorial registrada
    </div>
  </article>

  <article class="glass-card metric-card">
    <div class="metric-top">
      <span>Productos</span>
      <span class="metric-icon">◇</span>
    </div>

    <div class="metric-value" data-count="<?= (int)$summary['fuels'] ?>">
      0
    </div>

    <div class="metric-foot">
      Gasolina · Diésel · GLP · GNV
    </div>
  </article>

  <article class="glass-card metric-card">
    <div class="metric-top">
      <span>Registros de inventario</span>
      <span class="metric-icon">▤</span>
    </div>

    <div
      class="metric-value text-3xl"
      data-count="<?= (int)$summary['stock'] ?>"
      data-format="compact">
      0
    </div>

    <div class="metric-foot">
      Registros importados · PostgreSQL
    </div>
  </article>

</section>

<!-- ==========================================================
     CONTENIDO PRINCIPAL
     ========================================================== -->

<section class="grid grid-cols-1 xl:grid-cols-12 gap-4">

  <!-- ========================================================
       MAPA GIS
       ======================================================== -->

  <article class="glass-card p-5 xl:col-span-8 min-h-[390px]" id="map">

    <div class="flex flex-wrap items-start justify-between gap-3">

      <div class="min-w-0">
        <div class="section-kicker">
          COBERTURA TERRITORIAL · GIS
        </div>

        <h2 class="panel-title">
          Mapa administrativo de Bolivia
        </h2>

        <p
          id="mapSubtitle"
          class="text-xs text-slate-500 mt-1">
          Selecciona un departamento para acercarte; clic fuera o Volver para regresar
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">

        <select
          id="fuelFilter"
          class="select-dark"
          aria-label="Filtrar mapa por combustible">

          <?php if (!empty($fuels)): ?>
            <?php foreach ($fuels as $fuel): ?>
              <option value="<?= $e($fuel) ?>">
                <?= $e($fuel) ?>
              </option>
            <?php endforeach; ?>
          <?php else: ?>
            <option value="">
              Sin combustibles registrados
            </option>
          <?php endif; ?>

        </select>

        <button
          id="mapBack"
          class="btn-secondary hidden"
          type="button"
          aria-label="Volver a la vista nacional">
          ← Volver
        </button>

      </div>
    </div>

    <!-- MAPA -->

    <div class="map-panel mt-5" id="boliviaMapPanel">

      <div
        id="boliviaMap"
        role="application"
        aria-label="Mapa interactivo de los nueve departamentos de Bolivia">
      </div>

      <div id="mapLoading" class="map-loading">
        Cargando límites administrativos de Bolivia…
      </div>

    </div>

    <!-- LEYENDA -->

    <div class="map-legend mt-3">

      <span>
        <i class="legend-dot"></i>
        Departamento seleccionable
      </span>

      <span>
        <i class="legend-ring"></i>
        Estación georreferenciada
      </span>

      <span>
        <i class="legend-origin"></i>
        Centro de abastecimiento
      </span>

      <span>
        <i class="legend-anh"></i>
        Estación ANH · inventario histórico
      </span>

      <span
        id="mapSource"
        class="text-slate-600">
        Límites administrativos ADM1 · geoBoundaries.org
      </span>

    </div>

    <!-- DETALLE DEL DEPARTAMENTO -->

    <div
      id="departmentDetail"
      class="hidden mt-4 inner-card">
    </div>

    <div class="mt-4 text-xs text-slate-500 leading-relaxed">
      <strong class="text-slate-300">
        ¿Qué hace este módulo?
      </strong>

      Permite explorar geográficamente la cobertura del sistema.
      Selecciona un departamento para establecer el ámbito de análisis
      de los módulos de pronóstico, distribución y simulación.
      Los datos dependen de las fuentes importadas y de su cobertura territorial.
    </div>

  </article>

  <!-- ========================================================
       PRONÓSTICO
       ======================================================== -->

  <article class="glass-card p-5 xl:col-span-4" id="forecast">

    <div class="section-kicker">
      INTELIGENCIA ARTIFICIAL · MACHINE LEARNING
    </div>

    <h2 class="panel-title">
      Pronóstico de demanda
    </h2>

    <p class="text-xs text-slate-500 mt-1">
      Proyección según el ámbito geográfico seleccionado
    </p>

    <div class="mt-5">
      <div class="map-scope-indicator">
        <span class="map-scope-dot"></span>
        <span data-department-scope>Bolivia · Nacional</span>
      </div>
    </div>

    <div class="mt-5">
      <label class="field-label" for="forecastFuel">
        Combustible
      </label>

      <select id="forecastFuel" class="select-dark w-full">

        <?php if (!empty($fuels)): ?>
          <?php foreach ($fuels as $fuel): ?>
            <option value="<?= $e($fuel) ?>">
              <?= $e($fuel) ?>
            </option>
          <?php endforeach; ?>
        <?php else: ?>
          <option value="">
            Sin combustibles registrados
          </option>
        <?php endif; ?>

      </select>
    </div>

    <div class="mt-4 inner-card">

      <div class="field-label">
        Ámbito de predicción
      </div>

      <div
        class="text-sm font-semibold text-fuel-400 mt-2"
        data-department-scope>
        Bolivia · Nacional
      </div>

      <p class="text-[10px] text-slate-500 mt-2">
        El ámbito se establece desde el mapa. La precisión departamental
        depende de que existan suficientes registros históricos identificados
        por departamento.
      </p>

    </div>

    <button
      id="forecastBtn"
      class="btn-primary w-full mt-5"
      type="button"
      <?= empty($fuels) ? 'disabled' : '' ?>>

      Generar pronóstico <span>↗</span>

    </button>

    <div id="forecastResult" class="result-panel mt-4">

      <div class="empty-state">
        <span>⌁</span>

        <p>
          Selecciona un combustible y el ámbito geográfico en el mapa
          para estimar la demanda futura.
        </p>
      </div>

    </div>

    <div class="mt-4 text-xs text-slate-500 leading-relaxed">
      <strong class="text-slate-300">
        ¿Qué hace este módulo?
      </strong>

      Utiliza modelos predictivos entrenados con registros históricos
      para estimar la evolución de la demanda. Las estimaciones dependen
      de la granularidad y calidad de los datos disponibles.
      Una proyección estadística no garantiza la disponibilidad futura.
    </div>

  </article>

  <!-- ========================================================
       OPTIMIZACIÓN DE DISTRIBUCIÓN
       ======================================================== -->

  <article class="glass-card p-5 xl:col-span-7" id="distribution">

    <div class="flex flex-wrap justify-between items-start gap-3">

      <div>
        <div class="section-kicker">
          INVESTIGACIÓN OPERATIVA · OPTIMIZACIÓN MATEMÁTICA
        </div>

        <h2 class="panel-title">
          Plan de distribución
        </h2>

        <p class="text-xs text-slate-500 mt-1">
          Calcula una asignación recomendada considerando necesidades,
          prioridades y restricciones de capacidad.
        </p>
      </div>

      <span class="status-tag">
        Optimización Max-Min
      </span>

    </div>

    <div class="mt-4">
      <div class="map-scope-indicator">
        <span class="map-scope-dot"></span>
        <span data-department-scope>Bolivia · Nacional</span>
      </div>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4">

      <div class="inner-card">

        <div class="field-label">
          Combustible
        </div>

        <select
          id="optimizationFuel"
          class="select-dark w-full mt-2">

          <?php if (!empty($fuels)): ?>
            <?php foreach ($fuels as $fuel): ?>
              <option value="<?= $e($fuel) ?>">
                <?= $e($fuel) ?>
              </option>
            <?php endforeach; ?>
          <?php else: ?>
            <option value="">
              Sin combustibles registrados
            </option>
          <?php endif; ?>

        </select>

      </div>

      <div class="inner-card">

        <div class="field-label">
          Disponibilidad del producto
        </div>

        <input
          id="availability"
          class="input-dark w-full mt-2"
          type="number"
          min="0"
          step="any"
          value="85000"
          aria-label="Cantidad hipotética de combustible disponible">

        <div class="text-[10px] text-slate-500 mt-1">
          Cantidad hipotética para el ámbito seleccionado
        </div>

      </div>

    </div>

    <div class="flex flex-wrap gap-2 mt-4">

      <label class="check-pill">
        <input
          type="checkbox"
          id="usePriorities"
          checked>
        Priorizar déficit
      </label>

      <label class="check-pill">
        <input
          type="checkbox"
          id="useCapacity"
          checked>
        Aplicar límite de capacidad
      </label>

    </div>

    <button
      id="optimizeBtn"
      class="btn-primary w-full mt-5"
      type="button"
      <?= empty($fuels) ? 'disabled' : '' ?>>

      Optimizar distribución <span>↗</span>

    </button>

    <div id="optimizationResult" class="mt-4 result-panel">

      <div class="empty-state">
        <span>⌘</span>

        <p>
          El optimizador mostrará la asignación calculada
          y los indicadores de cobertura resultantes.
        </p>
      </div>

    </div>

    <div class="mt-4 text-xs text-slate-500 leading-relaxed">
      <strong class="text-slate-300">
        ¿Qué hace este módulo?
      </strong>

      Formula un problema de optimización para distribuir una cantidad limitada
      entre destinos. Busca mejorar la cobertura y atender las prioridades
      configuradas, respetando las restricciones disponibles.
      La disponibilidad introducida es un parámetro del escenario,
      no una confirmación de existencias físicas.
    </div>

  </article>

  <!-- ========================================================
       SIMULACIÓN DE ESCASEZ
       ======================================================== -->

  <article class="glass-card p-5 xl:col-span-5" id="scenarios">

    <div class="section-kicker">
      ANÁLISIS DE ESCENARIOS · WHAT-IF
    </div>

    <h2 class="panel-title">
      Simulación de escasez
    </h2>

    <p class="text-xs text-slate-500 mt-1">
      Analiza cómo podría cambiar la cobertura si disminuye
      la disponibilidad de combustible.
    </p>

    <div class="mt-4">
      <div class="map-scope-indicator">
        <span class="map-scope-dot"></span>
        <span data-department-scope>Bolivia · Nacional</span>
      </div>
    </div>

    <div class="mt-6 flex items-center justify-between gap-3">

      <label for="reduction" class="field-label">
        Reducción de disponibilidad
      </label>

      <strong
        id="reductionValue"
        class="text-fuel-400 text-2xl font-display">
        20%
      </strong>

    </div>

    <input
      id="reduction"
      type="range"
      min="0"
      max="60"
      step="5"
      value="20"
      class="range-slider mt-4">

    <div class="flex justify-between text-[10px] text-slate-600 mt-1">
      <span>0%</span>
      <span>30%</span>
      <span>60%</span>
    </div>

    <button
      id="simulateBtn"
      class="btn-secondary w-full mt-6"
      type="button"
      <?= empty($fuels) ? 'disabled' : '' ?>>

      Simular escenario

    </button>

    <div id="scenarioResult" class="result-panel mt-4">

      <div class="empty-state">
        <span>◌</span>

        <p>
          Configura una reducción de oferta para evaluar su posible
          efecto sobre la distribución y la cobertura.
        </p>
      </div>

    </div>

    <div class="mt-4 text-xs text-slate-500 leading-relaxed">
      <strong class="text-slate-300">
        ¿Qué hace este módulo?
      </strong>

      Ejecuta un análisis hipotético de sensibilidad. Compara un escenario
      base con otro en el que se reduce la oferta, permitiendo observar
      posibles déficits y cambios en la cobertura.
      No predice cuándo ocurrirá una crisis real.
    </div>

  </article>

</section>

<!-- ==========================================================
     LABORATORIO DE MODELOS
     ========================================================== -->

<section class="glass-card p-5 mt-4" id="model-lab">

  <div class="flex flex-wrap items-start justify-between gap-3">

    <div>
      <div class="section-kicker">
        MODEL LAB · ENTRENAMIENTO Y EVALUACIÓN TEMPORAL
      </div>

      <h2 class="panel-title">
        Laboratorio de modelos predictivos
      </h2>

      <p class="text-xs text-slate-500 mt-1">
        Entrena LightGBM con la demanda histórica importada y evalúa
        su rendimiento frente a un modelo de referencia estacional.
        Utiliza una separación temporal para evaluar datos posteriores
        a los usados durante el entrenamiento.
      </p>
    </div>

    <span class="status-tag">
      LightGBM + baseline
    </span>

  </div>

  <div class="flex flex-wrap gap-2 mt-4">

    <button
      id="trainModelBtn"
      class="btn-primary"
      type="button">
      Entrenar / evaluar modelo ↗
    </button>

    <button
      id="modelStatusBtn"
      class="btn-secondary"
      type="button">
      Consultar estado
    </button>

  </div>

  <div id="modelResult" class="result-panel mt-4">

    <div class="empty-state">
      <span>⌁</span>

      <p>
        Importa primero un histórico de demanda con suficientes observaciones.
        El laboratorio evaluará el modelo mediante un corte temporal
        y mostrará sus métricas.
      </p>
    </div>

  </div>

  <div class="mt-4 text-xs text-slate-500 leading-relaxed">
    <strong class="text-slate-300">
      ¿Qué hace este módulo?
    </strong>

    Gestiona el entrenamiento y la evaluación del modelo de Machine Learning.
    MAE mide el error absoluto medio, RMSE penaliza más los errores grandes
    y R² indica cuánto de la variabilidad logra explicar el modelo.
    Un resultado favorable en la evaluación histórica no garantiza precisión futura.
  </div>

</section>

<!-- ==========================================================
     IMPORTACIÓN DE DATOS
     ========================================================== -->

<section class="glass-card p-5 mt-4" id="data-import">

  <div class="flex flex-wrap justify-between items-start gap-3">

    <div>
      <div class="section-kicker">
        INGESTA · ETL · CALIDAD DE DATOS
      </div>

      <h2 class="panel-title">
        Importación y gestión de datos
      </h2>

      <p class="text-xs text-slate-500 mt-1">
        Carga archivos CSV, revisa su estructura, asigna columnas,
        valida registros y almacena la información normalizada
        para su utilización en los módulos correspondientes.
      </p>
    </div>

    <span class="status-tag">
      Hasta 15 MB
    </span>

  </div>

  <div class="grid lg:grid-cols-2 gap-4 mt-5">

    <div class="inner-card">

      <label class="field-label" for="csvFile">
        Archivo CSV
      </label>

      <input
        id="csvFile"
        type="file"
        accept=".csv,text/csv"
        class="file-input w-full mt-2">

      <p class="text-[10px] text-slate-500 mt-2">
        CSV UTF-8 · separador coma o punto y coma · compatible
        con series mensuales del INE y estructuras tabulares.
      </p>

      <div class="flex flex-wrap gap-2 mt-4">

        <button
          id="previewCsvBtn"
          class="btn-secondary"
          type="button">
          Previsualizar
        </button>

        <button
          id="importCsvBtn"
          class="btn-primary"
          type="button"
          disabled>
          Validar e importar
        </button>

        <a class="text-xs text-fuel-400 self-center" href="<?= $e($baseUrl) ?>/assets/plantilla_demanda.csv" download>Plantilla demanda ↓</a>
        <a class="text-xs text-fuel-400 self-center" href="<?= $e($baseUrl) ?>/assets/plantilla_estaciones.csv" download>Plantilla estaciones ↓</a>
        <a class="text-xs text-fuel-400 self-center" href="<?= $e($baseUrl) ?>/assets/plantilla_centros_abastecimiento.csv" download>Plantilla centros ↓</a>

      </div>

    </div>

    <div class="inner-card">

      <div class="field-label">
        Fuentes compatibles
      </div>

      <p class="text-xs text-slate-300 mt-2 leading-relaxed">
        <strong>Demanda:</strong> consumo histórico observado.<br>
        <strong>Despachos YPFB:</strong> movimientos de combustible despachado.<br>
        <strong>Programación YPFB:</strong> cantidades planificadas de abastecimiento.<br>
        <strong>Inventario ANH:</strong> registros de existencias reportadas.<br>
        <strong>Catálogo de estaciones:</strong> identificación, municipio y coordenadas de estaciones.<br>
        <strong>Centros de abastecimiento:</strong> plantas, depósitos y centros con ubicación geográfica.<br>
        <strong>Histórico de inventario:</strong> evolución temporal de existencias.<br>
        <strong>CSV genérico:</strong> fuente tabular que requiere clasificación y mapeo.
      </p>

      <p class="text-[10px] text-amber-300 mt-4">
        Cada fuente conserva su clasificación. Un despacho,
        una programación o un inventario no se convierten
        automáticamente en demanda observada.
      </p>

    </div>

  </div>

  <!-- MAPEO DINÁMICO -->

  <div id="csvMapping" class="mt-4"></div>

  <!-- PREVISUALIZACIÓN -->

  <div id="csvPreview" class="result-panel mt-4">

    <div class="empty-state">
      <span>⇧</span>

      <p>
        Selecciona un CSV para revisar su estructura y una muestra
        de los registros antes de importarlos.
      </p>
    </div>

  </div>

  <!-- HISTORIAL -->

  <div class="mt-5">

    <div class="section-kicker">
      AUDITORÍA Y TRAZABILIDAD
    </div>

    <h3 class="text-sm font-semibold text-slate-200 mt-1">
      Historial de importaciones
    </h3>

    <p class="text-xs text-slate-500 mt-1">
      Consulta los archivos procesados, sus cantidades de registros
      válidos e inválidos y el resultado de cada carga.
    </p>

    <div id="importHistory" class="result-panel mt-3">

      <div class="empty-state">
        <span>◷</span>
        <p>Consultando historial de cargas…</p>
      </div>

    </div>

  </div>

  <div class="mt-4 text-xs text-slate-500 leading-relaxed">
    <strong class="text-slate-300">
      ¿Qué hace este módulo?
    </strong>

    Funciona como la puerta de entrada de información del sistema.
    El proceso ETL extrae los datos del archivo, transforma sus formatos
    y unidades cuando corresponde, valida su estructura y los carga
    en PostgreSQL. La auditoría permite rastrear el origen de los datos
    utilizados por la plataforma.
  </div>

</section>

<!-- ==========================================================
     PRINCIPIOS DEL SISTEMA
     ========================================================== -->

<section class="glass-card p-5 mt-4">

  <div class="flex flex-wrap items-center justify-between gap-3">

    <div>
      <div class="section-kicker">
        CONTROL · TRANSPARENCIA · TRAZABILIDAD
      </div>

      <h2 class="panel-title">
        Principios operativos
      </h2>
    </div>

    <span class="text-xs text-slate-500">
      Prototipo académico · Fuentes reales y escenarios de simulación
    </span>

  </div>

  <div class="grid md:grid-cols-3 gap-3 mt-5">

    <div class="principle">
      <span>01</span>

      <div>
        <strong>No crear combustible</strong>

        <p>
          El sistema optimiza la asignación de una disponibilidad definida;
          no genera recursos ni resuelve por sí solo déficits estructurales de oferta.
        </p>
      </div>
    </div>

    <div class="principle">
      <span>02</span>

      <div>
        <strong>Datos trazables</strong>

        <p>
          Las fuentes, fechas, unidades, transformaciones y versiones
          de los modelos deben poder identificarse y auditarse.
        </p>
      </div>
    </div>

    <div class="principle">
      <span>03</span>

      <div>
        <strong>Decisión humana</strong>

        <p>
          Los pronósticos y planes son herramientas de apoyo.
          Su aplicación requiere validación y aprobación
          de los responsables operativos.
        </p>
      </div>
    </div>

  </div>

</section>