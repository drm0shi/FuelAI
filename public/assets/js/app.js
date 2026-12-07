
(() => {
  'use strict';

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const fmt = (value) => new Intl.NumberFormat('es-BO', {
    maximumFractionDigits: 1
  }).format(Number(value || 0));

  const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[char]);

  const api = window.FUELAI_CONFIG?.apiUrl || 'http://127.0.0.1:8000';

  function setText(selector, value) {
    const element = $(selector);
    if (element) element.textContent = value;
  }

  function setHtml(selector, value) {
    const element = $(selector);
    if (element) element.innerHTML = value;
  }

  function setValue(selector, value) {
    const element = $(selector);
    if (element) element.value = value;
  }

  function setDisabled(selector, value) {
    const element = $(selector);
    if (element) element.disabled = value;
  }

  function getValue(selector, fallback = '') {
    return $(selector)?.value ?? fallback;
  }

  function getChecked(selector) {
    return Boolean($(selector)?.checked);
  }

  // ============================================================
  // ANIMACIONES Y EFECTOS VISUALES
  // ============================================================

  const revealItems = $$('.glass-card');

  revealItems.forEach((el, index) => {
    el.style.setProperty('--reveal-delay', `${Math.min(index * 65, 520)}ms`);
    el.classList.add('reveal-pending');
  });

  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('reveal-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });

    revealItems.forEach((el) => observer.observe(el));
  } else {
    revealItems.forEach((el) => el.classList.add('reveal-visible'));
  }

  $$('[data-count]').forEach((el) => {
    const target = Number(el.dataset.count || 0);
    const compact = el.dataset.format === 'compact';
    const start = performance.now();
    const duration = 1250;

    const tick = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 4);
      const value = Math.round(target * eased);

      el.textContent = compact
        ? new Intl.NumberFormat('es-BO', {
          notation: 'compact',
          maximumFractionDigits: 1
        }).format(value)
        : fmt(value);

      if (progress < 1) requestAnimationFrame(tick);
    };

    requestAnimationFrame(tick);
  });

  $$('.glass-card').forEach((card) => {
    card.addEventListener('pointermove', (event) => {
      const rect = card.getBoundingClientRect();

      card.style.setProperty('--mouse-x', `${event.clientX - rect.left}px`);
      card.style.setProperty('--mouse-y', `${event.clientY - rect.top}px`);

      const nx = (event.clientX - rect.left) / Math.max(1, rect.width) - .5;
      const ny = (event.clientY - rect.top) / Math.max(1, rect.height) - .5;

      card.style.setProperty('--tilt-x', `${(-ny * 1.8).toFixed(2)}deg`);
      card.style.setProperty('--tilt-y', `${(nx * 2.2).toFixed(2)}deg`);
    }, { passive: true });

    card.addEventListener('pointerleave', () => {
      card.style.setProperty('--tilt-x', '0deg');
      card.style.setProperty('--tilt-y', '0deg');
    }, { passive: true });
  });

  function toast(message) {
    const node = document.createElement('div');
    node.className = 'fuelai-toast';
    node.textContent = message;

    document.body.appendChild(node);
    window.setTimeout(() => node.remove(), 3600);
  }

  async function post(path, body) {
    const response = await fetch(`${api}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    });

    let payload;

    try {
      payload = await response.json();
    } catch {
      throw new Error(`Respuesta no válida de la API (${response.status}).`);
    }

    if (!response.ok) {
      const detail = payload?.detail;

      throw new Error(
        Array.isArray(detail)
          ? detail.map(x => x.msg).join(', ')
          : (detail || `API ${response.status}`)
      );
    }

    return payload;
  }

  function loading(element, message) {
    if (!element) return;

    element.innerHTML = `
      <div class="empty-state">
        <span class="animate-pulse">◌</span>
        <p>${escapeHtml(message)}</p>
      </div>`;
  }

  function showError(element, error) {
    if (!element) return;

    const message = String(error?.message || error || 'Error desconocido');
    const networkFailure = error instanceof TypeError &&
      /fetch|network|failed to fetch/i.test(message);

    const heading = networkFailure
      ? 'No se pudo conectar con la API Python. Comprueba que Uvicorn esté activo en 127.0.0.1:8000.'
      : 'La API respondió, pero no pudo completar esta operación.';

    element.innerHTML = `
      <div class="text-xs ${networkFailure ? 'text-rose-300' : 'text-amber-300'}">
        ${heading}
        <p class="text-slate-400 mt-2">${escapeHtml(message)}</p>
      </div>`;
  }

  function showNotice(element, message) {
    if (!element) return;

    element.innerHTML = `
      <div class="rounded-xl border border-amber-400/20 bg-amber-400/5 p-4 text-xs text-amber-200">
        <strong class="block mb-2">Datos de entrenamiento todavía no disponibles</strong>
        <p class="text-slate-300">${escapeHtml(message)}</p>
      </div>`;
  }

  function statRows(items) {
    return items.map(([label, value]) => `
      <div class="result-stat">
        <span>${escapeHtml(label)}</span>
        <strong>${escapeHtml(value)}</strong>
      </div>
    `).join('');
  }

  function coverageBar(value) {
    const safe = Math.max(0, Math.min(100, Number(value) || 0));

    return `
      <div class="coverage-track">
        <div class="coverage-fill" style="width:${safe}%"></div>
      </div>`;
  }

  $('#refreshBtn')?.addEventListener('click', () => location.reload());

  $('#reduction')?.addEventListener('input', (event) => {
    const output = $('#reductionValue');
    if (output) output.textContent = `${event.target.value}%`;
  });

  // ============================================================
  // MAPA GIS Y SELECTOR GLOBAL DE DEPARTAMENTO
  // ============================================================

  let gisMap = null;
  let geoLayer = null;
  let stationLayer = null;
  let originLayer = null;
  let inventoryLayer = null;
  let selectedFeature = null;
  let initialBounds = null;
  let mapPayload = null;
  let lastOptimization = null;

  const mapNode = $('#boliviaMap');

  const normalizeName = (value) => String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();

  const featureName = (feature) =>
    feature?.properties?.shapeName ||
    feature?.properties?.shapeName_en ||
    feature?.properties?.name ||
    feature?.properties?.NAME_1 ||
    'Departamento';

  function getSelectedDepartment() {
    return selectedFeature ? featureName(selectedFeature) : null;
  }

  function getDepartmentScope() {
    return getSelectedDepartment() || 'NACIONAL';
  }

  function getDepartmentLabel() {
    return getSelectedDepartment() || 'Bolivia · Nacional';
  }

  const mapStyle = (feature) => {
    const fuel = getValue('#fuelFilter');

    const plan = lastOptimization && lastOptimization.fuel === fuel
      ? (lastOptimization.department_allocations || []).find(
        x => normalizeName(x.department) === normalizeName(featureName(feature))
      )
      : null;

    const coverage = Number(plan?.coverage_percentage);

    const shade = plan
      ? (
        coverage < 25 ? '#b85b62'
          : coverage < 50 ? '#bd9848'
            : coverage < 75 ? '#258f83'
              : '#55e6c1'
      )
      : '#187d78';

    const isSelected = selectedFeature === feature;
    const isOther = selectedFeature && !isSelected;

    return {
      color: isSelected ? '#b9ffeb' : '#65d9bd',
      weight: isSelected ? 3 : 1.5,
      opacity: isOther ? .35 : .95,
      fillColor: isSelected ? '#3ed5ae' : shade,
      fillOpacity: isOther ? .12 : (isSelected ? .55 : .34)
    };
  };

  function updateScopeIndicators() {
    const scope = getDepartmentLabel();

    $$('[data-department-scope]').forEach((element) => {
      element.textContent = scope;
    });

    document.dispatchEvent(new CustomEvent('fuelai:department-change', {
      detail: {
        department: getDepartmentScope(),
        national: !selectedFeature
      }
    }));
  }

  function showDepartment(feature) {
    if (!feature || !gisMap || !geoLayer) return;

    const bounds = L.geoJSON(feature).getBounds();

    if (!bounds.isValid()) {
      console.warn('FuelAI: límites inválidos para', featureName(feature));
      return;
    }

    selectedFeature = feature;

    geoLayer.setStyle(mapStyle);

    // Mantiene la transición animada del mapa.
    gisMap.stop();

    gisMap.flyToBounds(bounds, {
      padding: [28, 28],
      duration: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.01 : 1.15,
      maxZoom: 8
    });

    const name = featureName(feature);

    const stats = (mapPayload?.department_stats || []).find(
      x => normalizeName(x.departamento) === normalizeName(name)
    ) || {};

    const stationCount = (mapPayload?.stations || []).filter(
      x => normalizeName(x.departamento) === normalizeName(name)
    ).length;
    const originCount = (mapPayload?.origins || []).filter(
      x => normalizeName(x.departamento) === normalizeName(name)
    ).length;

    setText(
      '#mapSubtitle',
      `${name} · Vista departamental · Zoom interactivo`
    );

    $('#mapBack')?.classList.remove('hidden');

    const detail = $('#departmentDetail');

    if (detail) {
      detail.classList.remove('hidden');

      const fuel = getValue('#fuelFilter');

      const plan = lastOptimization && lastOptimization.fuel === fuel
        ? (lastOptimization.department_allocations || []).find(
          x => normalizeName(x.department) === normalizeName(name)
        )
        : null;

      detail.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <strong class="text-sm text-slate-100">${escapeHtml(name)}</strong>
          <span class="text-[10px] text-slate-500">
            Indicadores PostgreSQL · ${escapeHtml(fuel)}
          </span>
        </div>

        <div class="department-detail-grid">
          <div class="department-detail-metric">
            <span>Estaciones georreferenciadas</span>
            <strong>${fmt(stationCount)}</strong>
          </div>

          <div class="department-detail-metric">
            <span>Centros georreferenciados</span>
            <strong>${fmt(originCount)}</strong>
          </div>

          <div class="department-detail-metric">
            <span>Demanda histórica importada</span>
            <strong>${fmt(stats.demanda_historica || 0)}</strong>
          </div>

          <div class="department-detail-metric">
            <span>Último registro</span>
            <strong>${escapeHtml(stats.ultima_fecha || 'Sin datos')}</strong>
          </div>
        </div>

        ${plan ? `
          <div class="section-kicker mt-4">
            ÚLTIMO PLAN · ${escapeHtml(lastOptimization.fuel)}
          </div>

          <div class="department-detail-grid">
            <div class="department-detail-metric">
              <span>Demanda del plan</span>
              <strong>${fmt(plan.demand)} ${escapeHtml(lastOptimization.unit)}</strong>
            </div>

            <div class="department-detail-metric">
              <span>Asignado</span>
              <strong>${fmt(plan.allocated)} ${escapeHtml(lastOptimization.unit)}</strong>
            </div>

            <div class="department-detail-metric">
              <span>Cobertura / déficit</span>
              <strong>${fmt(plan.coverage_percentage)}% · ${fmt(plan.unmet)}</strong>
            </div>
          </div>
        ` : ''}

        <p class="text-[10px] text-slate-500 mt-3">
          Las estaciones solo aparecen si fueron importadas con latitud y longitud.
          Los límites representan divisiones administrativas, no rutas ni infraestructura de abastecimiento.
        </p>`;
    }

    updateScopeIndicators();
  }

  function returnNationalView() {
    if (!gisMap || !initialBounds) return;

    selectedFeature = null;

    // Conserva la transición animada de regreso a Bolivia.
    gisMap.stop();

    geoLayer?.setStyle(mapStyle);

    gisMap.flyToBounds(initialBounds, {
      padding: [20, 20],
      duration: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.01 : 1.05,
      maxZoom: 5.5
    });

    setText(
      '#mapSubtitle',
      'Selecciona un departamento para acercarte; clic fuera o Volver para regresar'
    );

    $('#mapBack')?.classList.add('hidden');
    $('#departmentDetail')?.classList.add('hidden');

    updateScopeIndicators();
  }

  // ============================================================
  // PRONÓSTICO
  // ============================================================

  $('#forecastBtn')?.addEventListener('click', async () => {
    const output = $('#forecastResult');

    if (!output) return;

    loading(output, 'Calculando pronóstico de siete días…');

    try {
      const department = getDepartmentScope();

      const result = await post('/api/v1/predictions/forecast', {
        fuel: getValue('#forecastFuel'),
        department,
        horizon_days: 7
      });

      const days = (result.daily_forecast || []).map((day) => ({
        date: day.date,
        demand: Number(day.demand || 0)
      }));

      const max = Math.max(1, ...days.map(day => day.demand));

      const bars = days.map((day) => {
        const height = Math.max(5, day.demand / max * 100);

        const date = new Date(`${day.date}T12:00:00`)
          .toLocaleDateString('es-BO', {
            weekday: 'short',
            day: '2-digit'
          });

        return `
          <div class="flex-1 min-w-0 text-center">
            <div class="h-24 flex items-end justify-center">
              <div
                title="${fmt(day.demand)} ${escapeHtml(result.unit)}"
                class="w-full max-w-7 rounded-t-md coverage-fill"
                style="height:${height}%">
              </div>
            </div>

            <div class="text-[9px] text-slate-500 mt-2">
              ${escapeHtml(date)}
            </div>

            <div class="text-[9px] text-slate-400 mt-1">
              ${fmt(day.demand)}
            </div>
          </div>`;
      }).join('');

      output.innerHTML = `
        <div class="result-heading">
          Demanda estimada · ${escapeHtml(result.fuel)}
        </div>

        ${statRows([
        ['Ámbito', result.department || department],
        ['Horizonte', `${result.horizon_days} días`],
        ['Demanda estimada', `${fmt(result.total_forecast)} ${result.unit}`],
        ['Método', result.method],
        ['Tipo de datos', result.data_type]
      ])}

        <div class="flex items-end gap-2 mt-5">
          ${bars || '<p class="text-xs text-slate-500">La API no devolvió valores diarios.</p>'}
        </div>

        <div class="mt-4 text-[10px] text-amber-300">
          ${escapeHtml(result.note || '')}
        </div>`;
    } catch (error) {
      showError(output, error);
    }
  });

  // ============================================================
  // OPTIMIZACIÓN DE DISTRIBUCIÓN
  // ============================================================

  $('#optimizeBtn')?.addEventListener('click', async () => {
    const output = $('#optimizationResult');

    if (!output) return;

    const availability = Number(getValue('#availability'));

    if (!Number.isFinite(availability) || availability < 0) {
      toast('Introduce una disponibilidad válida, igual o mayor a cero.');
      return;
    }

    const department = getDepartmentScope();

    loading(
      output,
      `Resolviendo asignación ${department === 'NACIONAL' ? 'nacional' : `para ${department}`} con política Max-Min…`
    );

    try {
      const result = await post('/api/v1/optimization/run', {
        fuel: getValue('#optimizationFuel'),
        availability,
        department,
        use_priorities: getChecked('#usePriorities'),
        use_capacity: getChecked('#useCapacity')
      });

      lastOptimization = result;

      setValue('#fuelFilter', result.fuel);

      geoLayer?.setStyle(mapStyle);

      if (selectedFeature) {
        showDepartment(selectedFeature);
      }

      const departments = (result.department_allocations || []).map((item) => `
        <div class="department-row">
          <div class="flex justify-between gap-3 text-[11px]">
            <strong class="text-slate-200">
              ${escapeHtml(item.department)}
            </strong>

            <span class="text-slate-400">
              ${fmt(item.allocated)} / ${fmt(item.demand)} ${escapeHtml(result.unit)}
            </span>
          </div>

          ${coverageBar(item.coverage_percentage)}

          <div class="text-[9px] text-slate-600 mt-1">
            Cobertura ${fmt(item.coverage_percentage)}% · Pendiente ${fmt(item.unmet)}
          </div>
        </div>
      `).join('');

      const stations = (result.station_allocations || [])
        .slice(0, 12)
        .map((item) => `
          <div class="result-stat">
            <span>
              ${escapeHtml(item.station)}
              <span class="text-slate-600">· ${escapeHtml(item.department)}</span>
            </span>

            <strong>
              ${fmt(item.allocated)} ${escapeHtml(result.unit)}
            </strong>
          </div>
        `).join('');

      output.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="result-heading">
            Plan generado · ${escapeHtml(result.status)}
          </div>

          <span class="status-tag">
            ${escapeHtml(result.policy || 'Max-Min')}
          </span>
        </div>

        ${statRows([
        ['Ámbito', result.department || department],
        ['Demanda estimada', `${fmt(result.total_demand)} ${result.unit}`],
        ['Disponibilidad', `${fmt(result.availability)} ${result.unit}`],
        ['Asignado', `${fmt(result.total_allocated)} ${result.unit}`],
        ['Demanda pendiente', `${fmt(result.unmet_demand)} ${result.unit}`],
        ['Cobertura global', `${fmt(result.coverage_percentage)}%`],
        ['Capacidad total', `${fmt(result.total_capacity)} ${result.unit}`],
        ['Sin asignar', `${fmt(result.unused_availability)} ${result.unit}`],
        ['Solver', result.solver],
        ['Origen de demanda', result.demand_source || 'N/D'],
        ['Origen de estaciones', result.station_source || 'N/D'],
        ['Capacidad aplicada', result.capacity_source || 'N/D']
      ])}

        <div class="mt-5">
          <div class="result-heading">
            Cobertura por departamento
          </div>
          ${departments || '<p class="text-xs text-slate-500">Sin desglose departamental disponible.</p>'}
        </div>

        <details class="mt-4">
          <summary class="cursor-pointer text-[11px] text-fuel-400">
            Ver destinos de estación (muestra de 12)
          </summary>

          <div class="mt-2">
            ${stations || '<p class="text-xs text-slate-500">Sin asignaciones por estación.</p>'}
          </div>
        </details>

        <div class="mt-4 text-[10px] text-amber-300">
          ${escapeHtml(result.note || '')}
        </div>`;
    } catch (error) {
      showError(output, error);
    }
  });

  // ============================================================
  // SIMULACIÓN DE ESCASEZ
  // ============================================================

  $('#simulateBtn')?.addEventListener('click', async () => {
    const output = $('#scenarioResult');

    if (!output) return;

    const availability = Number(getValue('#availability'));

    if (!Number.isFinite(availability) || availability <= 0) {
      toast('La disponibilidad debe ser mayor que cero para simular.');
      return;
    }

    const department = getDepartmentScope();

    loading(
      output,
      `Simulando reducción de oferta para ${department === 'NACIONAL' ? 'Bolivia' : department}…`
    );

    try {
      const result = await post('/api/v1/scenarios/simulate', {
        fuel: getValue('#optimizationFuel'),
        availability,
        department,
        reduction_percentage: Number(getValue('#reduction'))
      });

      output.innerHTML = `
        <div class="result-heading">
          Escenario simulado · −${fmt(result.reduction_percentage)}%
        </div>

        ${statRows([
        ['Ámbito', result.department || department],
        ['Oferta original', `${fmt(result.original_availability)} ${result.unit}`],
        ['Oferta reducida', `${fmt(result.reduced_availability)} ${result.unit}`],
        ['Demanda estimada', `${fmt(result.total_demand)} ${result.unit}`],
        ['Asignación resultante', `${fmt(result.total_allocated)} ${result.unit}`],
        ['Demanda pendiente', `${fmt(result.unmet_demand)} ${result.unit}`],
        ['Cobertura', `${fmt(result.coverage_percentage)}%`]
      ])}

        ${coverageBar(result.coverage_percentage)}

        <div class="mt-3 text-[10px] text-amber-300">
          ${escapeHtml(result.note || '')}
        </div>`;
    } catch (error) {
      showError(output, error);
    }
  });

  // ============================================================
  // CARGA DEL MAPA
  // ============================================================

  async function loadMap() {
    const loadingNode = $('#mapLoading');

    if (!mapNode) return;

    if (!window.L) {
      if (loadingNode) {
        loadingNode.textContent = 'No se pudo cargar Leaflet. Comprueba tu conexión.';
      }
      return;
    }

    // Evita inicializar Leaflet dos veces sobre el mismo contenedor.
    if (gisMap) {
      gisMap.remove();
      gisMap = null;
    }

    gisMap = L.map(mapNode, {
      zoomControl: true,
      scrollWheelZoom: true,
      doubleClickZoom: true,
      touchZoom: true,
      dragging: true,
      boxZoom: true,
      keyboard: true,
      minZoom: 4,
      maxZoom: 11,
      zoomSnap: .25,
      zoomDelta: .5
    }).setView([-17.2, -64.7], 5.1);

    gisMap.scrollWheelZoom.enable();
    gisMap.doubleClickZoom.enable();
    gisMap.touchZoom.enable();
    gisMap.dragging.enable();

    // Clic en el fondo del mapa: regresar a vista nacional.
    // Los polígonos tienen bubblingMouseEvents desactivado.
    gisMap.on('click', () => {
      if (selectedFeature) {
        returnNationalView();
      }
    });

    $('#mapBack')?.addEventListener('click', returnNationalView);

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && selectedFeature) {
        returnNationalView();
      }
    });

    try {
      let geojson = null;
      let metadata = {};

      const baseUrl = window.FUELAI_CONFIG?.baseUrl || '';

      const localGeo = await fetch(
        `${baseUrl}/assets/geo/bolivia_adm1.geojson`
      );

      if (localGeo.ok) {
        geojson = await localGeo.json();

        const localMeta = await fetch(
          `${baseUrl}/assets/geo/bolivia_adm1_metadata.json`
        );

        metadata = localMeta.ok
          ? await localMeta.json()
          : {
            boundaryID: 'geoBoundaries ADM1 BOL',
            boundaryYearRepresented: 'no indicado'
          };
      } else {
        const metaResponse = await fetch(
          'https://www.geoboundaries.org/api/current/gbOpen/BOL/ADM1/'
        );

        if (!metaResponse.ok) {
          throw new Error(`geoBoundaries respondió ${metaResponse.status}`);
        }

        metadata = await metaResponse.json();

        const geoUrl = metadata.simplifiedGeometryGeoJSON ||
          metadata.gjDownloadURL;

        if (!geoUrl) {
          throw new Error('La fuente no publicó una URL GeoJSON.');
        }

        const geoResponse = await fetch(geoUrl);

        if (!geoResponse.ok) {
          throw new Error(`No se pudo descargar la geometría (${geoResponse.status}).`);
        }

        geojson = await geoResponse.json();
      }

      if (!geojson || !Array.isArray(geojson.features) || !geojson.features.length) {
        throw new Error('El archivo GeoJSON no contiene departamentos válidos.');
      }

      if (geojson.features.length !== 9) {
        console.warn(
          'FuelAI: se esperaba ADM1 de 9 departamentos; encontrados:',
          geojson.features.length
        );
      }

      geoLayer = L.geoJSON(geojson, {
        style: mapStyle,

        // CAMBIO IMPORTANTE:
        // Impide que los clics de los polígonos se propaguen al mapa.
        bubblingMouseEvents: false,

        onEachFeature: (feature, layer) => {
          layer.bindTooltip(featureName(feature), {
            sticky: true,
            className: 'fuel-map-tooltip'
          });

          layer.on('click', (event) => {
            // Detiene la propagación del evento DOM original.
            L.DomEvent.stop(event.originalEvent);

            // Selecciona el departamento y ejecuta el zoom animado.
            showDepartment(feature);
          });
        }
      }).addTo(gisMap);

      initialBounds = geoLayer.getBounds();

      if (!initialBounds.isValid()) {
        throw new Error('Los límites geográficos del mapa no son válidos.');
      }

      gisMap.fitBounds(initialBounds, {
        padding: [18, 18],
        maxZoom: 5.5
      });

      setText(
        '#mapSource',
        `geoBoundaries ${metadata.boundaryID || 'ADM1'} · año ${metadata.boundaryYearRepresented || 'fuente'} · color por cobertura del último plan`
      );

      const mapDataUrl = window.FUELAI_CONFIG?.mapDataUrl;

      if (mapDataUrl) {
        const mapDataResponse = await fetch(
          `${mapDataUrl}?fuel=${encodeURIComponent(getValue('#fuelFilter'))}`
        );

        if (mapDataResponse.ok) {
          mapPayload = await mapDataResponse.json();
          const anhCount = Array.isArray(mapPayload.inventory_stations)
            ? mapPayload.inventory_stations.length
            : 0;
          if (anhCount) {
            const observationDates = mapPayload.inventory_stations
              .flatMap((station) => Array.isArray(station.productos) ? station.productos : [])
              .map((product) => String(product.fecha_observacion || '').slice(0, 10))
              .filter(Boolean)
              .sort();
            const periodLabel = observationDates.length
              ? `${observationDates[0]} a ${observationDates[observationDates.length - 1]}`
              : 'fechas por producto';
            setText(
              '#mapSource',
              `geoBoundaries ${metadata.boundaryID || 'ADM1'} · ${anhCount} estaciones ANH · inventario histórico ${periodLabel}`
            );
          }
        }
      }

      renderStations();

      loadingNode?.classList.add('is-hidden');

      requestAnimationFrame(() => {
        gisMap?.invalidateSize({ pan: false });

        if (initialBounds?.isValid()) {
          gisMap?.fitBounds(initialBounds, {
            padding: [18, 18],
            maxZoom: 5.5
          });
        }
      });

      updateScopeIndicators();

    } catch (error) {
      if (loadingNode) {
        loadingNode.textContent =
          `No se pudieron cargar los límites ADM1. ${error.message}. Revisa tu conexión a Internet; el resto del sistema sigue disponible.`;
      }

      setText(
        '#mapSource',
        'Fuente externa requerida: geoBoundaries'
      );

      console.error('FuelAI mapa:', error);
    }
  }

  function renderStations() {
    if (!gisMap || !mapPayload) return;

    if (stationLayer) gisMap.removeLayer(stationLayer);
    if (originLayer) gisMap.removeLayer(originLayer);
    if (inventoryLayer) gisMap.removeLayer(inventoryLayer);

    stationLayer = L.layerGroup();
    originLayer = L.layerGroup();
    inventoryLayer = L.layerGroup();

    (mapPayload.stations || []).forEach((station) => {
      const lat = Number(station.latitud);
      const lon = Number(station.longitud);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;

      const marker = L.circleMarker([lat, lon], {
        radius: 5,
        color: '#d5fff3',
        weight: 1.5,
        fillColor: '#55e6c1',
        fillOpacity: .92,
        className: 'fuelai-station-marker'
      });

      marker.bindPopup(`
        <strong>${escapeHtml(station.nombre)}</strong><br>
        Código: ${escapeHtml(station.codigo)}<br>
        ${escapeHtml(station.departamento)} · ${escapeHtml(station.municipio)}
        ${station.direccion ? `<br>${escapeHtml(station.direccion)}` : ''}
      `);

      marker.on('click', (event) => L.DomEvent.stop(event.originalEvent));
      marker.addTo(stationLayer);
    });

    (mapPayload.origins || []).forEach((origin) => {
      const lat = Number(origin.latitud);
      const lon = Number(origin.longitud);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;

      const marker = L.circleMarker([lat, lon], {
        radius: 7,
        color: '#ffe5a3',
        weight: 2,
        fillColor: '#f5b942',
        fillOpacity: .95,
        className: 'fuelai-origin-marker'
      });

      marker.bindPopup(`
        <strong>${escapeHtml(origin.nombre)}</strong><br>
        Código: ${escapeHtml(origin.codigo)}<br>
        Tipo: ${escapeHtml(origin.tipo || 'Centro')}<br>
        ${escapeHtml(origin.departamento || 'Departamento no indicado')}
        ${origin.municipio ? ` · ${escapeHtml(origin.municipio)}` : ''}
        ${origin.direccion ? `<br>${escapeHtml(origin.direccion)}` : ''}
      `);

      marker.on('click', (event) => L.DomEvent.stop(event.originalEvent));
      marker.addTo(originLayer);
    });

    (mapPayload.inventory_stations || []).forEach((station) => {
      const lat = Number(station.latitud);
      const lon = Number(station.longitud);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;

      const products = Array.isArray(station.productos)
        ? station.productos
        : [];

      const productRows = products.map((product) => {
        const code = escapeHtml(product.codigo_producto_anh || 'Sin código');
        const balance = product.saldo_litros === null || product.saldo_litros === undefined
          ? 'Sin dato'
          : `${fmt(product.saldo_litros)} L`;
        const sale = escapeHtml(product.con_venta || 'No informado');
        const dispatch = escapeHtml(product.despacho_en_curso || 'No informado');
        const observed = escapeHtml(
          product.fecha_observacion
            ? String(product.fecha_observacion).slice(0, 10)
            : 'Fecha no disponible'
        );

        return `
          <div class="mt-2 border-t border-slate-200 pt-2">
            <strong>Código de producto ANH: ${code}</strong><br>
            Saldo observado: ${balance}<br>
            Venta reportada: ${sale}<br>
            Despacho en curso: ${dispatch}<br>
            Observación: ${observed}
          </div>`;
      }).join('');

      const marker = L.circleMarker([lat, lon], {
        radius: 6,
        color: '#e6d5ff',
        weight: 1.5,
        fillColor: '#a78bfa',
        fillOpacity: .95,
        className: 'fuelai-anh-marker'
      });

      marker.bindPopup(`
        <strong>${escapeHtml(station.nombre || 'Estación ANH')}</strong><br>
        Código EESS: ${escapeHtml(station.codigo || '')}<br>
        ${escapeHtml(station.departamento || 'Departamento no indicado')}
        ${productRows}
        <div class="mt-2 text-xs text-slate-500">
          Inventario histórico ANH. No representa disponibilidad actual.
        </div>
      `);

      marker.on('click', (event) => L.DomEvent.stop(event.originalEvent));
      marker.addTo(inventoryLayer);
    });

    stationLayer.addTo(gisMap);
    originLayer.addTo(gisMap);
    inventoryLayer.addTo(gisMap);
  }

  $('#fuelFilter')?.addEventListener('change', async () => {
    const mapDataUrl = window.FUELAI_CONFIG?.mapDataUrl;

    if (!mapDataUrl) return;

    try {
      const response = await fetch(
        `${mapDataUrl}?fuel=${encodeURIComponent(getValue('#fuelFilter'))}`
      );

      if (response.ok) {
        mapPayload = await response.json();
      }

      renderStations();
      geoLayer?.setStyle(mapStyle);

      if (selectedFeature) {
        showDepartment(selectedFeature);
      }
    } catch (error) {
      toast('No se pudieron actualizar los indicadores del mapa.');
      console.error(error);
    }
  });

  loadMap();

  // ============================================================
  // LABORATORIO DE MODELOS
  // ============================================================

  function renderMetrics(payload) {
    const metrics = payload.metrics || payload;
    const ml = metrics.lightgbm || {};
    const base = metrics.baseline || metrics.baseline_lag7 || {};
    const perSeries = Array.isArray(metrics.per_series) ? metrics.per_series : [];
    const keys = ['MAE', 'RMSE', 'R2'];
    const number = (value) => value === null || value === undefined || value === '' ? null : (Number.isFinite(Number(value)) ? Number(value) : null);
    const metricLabel = (key) => key === 'R2' ? 'R²' : key;
    const formatMetric = (key, value) => {
      const n = number(value);
      if (n === null) return 'N/D';
      return key === 'R2' ? n.toFixed(3) : fmt(n);
    };
    const better = (key) => {
      const a = number(ml[key]);
      const b = number(base[key]);
      if (a === null || b === null) return 'Sin comparación';
      if (Math.abs(a - b) < 1e-9) return 'Empate';
      return key === 'R2'
        ? (a > b ? 'LightGBM mejor' : 'Baseline mejor')
        : (a < b ? 'LightGBM mejor' : 'Baseline mejor');
    };
    const scoreStatus = number(ml.R2) === null
      ? 'R² no disponible'
      : number(ml.R2) < 0
        ? 'Rendimiento insuficiente: R² negativo'
        : number(ml.R2) < .5
          ? 'Capacidad explicativa limitada'
          : 'Capacidad explicativa positiva';
    const warnings = Array.isArray(metrics.evaluation_notes) ? metrics.evaluation_notes : [];
    const auxiliary = Array.isArray(metrics.fuentes_auxiliares) ? metrics.fuentes_auxiliares : [];
    const r2Text = number(ml.R2) === null
      ? 'No se pudo calcular R².'
      : number(ml.R2) < 0
        ? 'El modelo es peor que una referencia que predice la media del conjunto de prueba.'
        : `El modelo explica aproximadamente ${(number(ml.R2) * 100).toFixed(1)}% de la variabilidad observada en el conjunto de prueba.`;

    return `
      <div class="flex flex-wrap justify-between items-start gap-2">
        <div>
          <div class="result-heading">
            ${escapeHtml(metrics.model || 'Estado del modelo')} · ${escapeHtml(metrics.data_type || '')}
          </div>
          <div class="text-[10px] text-slate-500 mb-3">
            Corte temporal: ${escapeHtml(metrics.split_date || 'N/D')}
            · Frecuencia: ${escapeHtml(metrics.frequency || 'N/D')}
            · Baseline: ${escapeHtml(metrics.baseline_label || 'N/D')}
            · Entrenamiento: ${fmt(metrics.rows_train || 0)} filas
            · Prueba: ${fmt(metrics.rows_test || 0)} filas
            · Series: ${fmt((metrics.series || []).length)}
          </div>
        </div>
        <span class="metric-status">${escapeHtml(scoreStatus)}</span>
      </div>

      <div class="csv-table-wrap">
        <table class="csv-table">
          <thead>
            <tr><th>Métrica</th><th>LightGBM</th><th>${escapeHtml(metrics.baseline_label || 'Baseline estacional')}</th><th>Comparación</th></tr>
          </thead>
          <tbody>
            ${keys.map((key) => `
              <tr>
                <td>${metricLabel(key)}</td>
                <td>${formatMetric(key, ml[key])}</td>
                <td>${formatMetric(key, base[key])}</td>
                <td>${escapeHtml(better(key))}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>

      <div class="metric-explain-grid mt-4">
        <div class="metric-explain">
          <strong>MAE · Error absoluto medio</strong>
          <p>Promedio de la distancia entre el valor real y la predicción. Se expresa en la misma unidad de la demanda. Cuanto menor, mejor.</p>
        </div>
        <div class="metric-explain">
          <strong>RMSE · Raíz del error cuadrático medio</strong>
          <p>También mide error en la unidad de la demanda, pero penaliza más los errores grandes. Cuanto menor, mejor.</p>
        </div>
        <div class="metric-explain">
          <strong>R² · Coeficiente de determinación</strong>
          <p>Compara el modelo con una referencia que predice la media. 1 es ajuste perfecto, 0 equivale a esa referencia y un valor negativo indica peor resultado.</p>
        </div>
      </div>

      <div class="inner-card mt-4">
        <div class="text-[11px] font-semibold text-slate-200">Interpretación de esta evaluación</div>
        <p class="text-[10px] text-slate-300 mt-2">${r2Text}</p>
        <p class="text-[10px] text-slate-500 mt-2">
          MAE y RMSE se expresan en unidades de la variable objetivo. Si se mezclan combustibles con unidades distintas, las métricas agregadas no son directamente comparables entre combustibles; revisa el desglose por serie.
        </p>
        <p class="text-[10px] text-slate-500 mt-2">
          Variables auxiliares efectivamente utilizadas: ${auxiliary.length ? auxiliary.map(escapeHtml).join(', ') : 'ninguna detectada en el conjunto de entrenamiento'}.
          Registros auxiliares agregados: ${fmt(metrics.auxiliary_rows || 0)}.
          · Filas objetivo con auxiliares alineadas: ${fmt(metrics.auxiliary_matched_rows || 0)}.
          · Estado: ${escapeHtml(metrics.auxiliary_alignment_status || 'N/D')}.
        </p>
      </div>

      ${perSeries.length ? `
        <div class="text-[10px] font-semibold text-slate-300 mt-4 mb-2">Desempeño por serie (cada combustible y departamento)</div>
        <div class="csv-table-wrap">
          <table class="csv-table">
            <thead><tr><th>Departamento</th><th>Combustible</th><th>Filas prueba</th><th>MAE LightGBM</th><th>MAE baseline</th><th>RMSE LightGBM</th><th>R² LightGBM</th></tr></thead>
            <tbody>${perSeries.map((item) => `
              <tr>
                <td>${escapeHtml(item.departamento || 'N/D')}</td>
                <td>${escapeHtml(item.combustible || 'N/D')}</td>
                <td>${fmt(item.rows_test || 0)}</td>
                <td>${number(item.lightgbm?.MAE) === null ? 'N/D' : fmt(item.lightgbm.MAE)}</td>
                <td>${number(item.baseline?.MAE) === null ? 'N/D' : fmt(item.baseline.MAE)}</td>
                <td>${number(item.lightgbm?.RMSE) === null ? 'N/D' : fmt(item.lightgbm.RMSE)}</td>
                <td>${formatMetric('R2', item.lightgbm?.R2)}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>` : ''}

      ${warnings.length ? `
        <div class="inner-card mt-4">
          <div class="text-[11px] font-semibold text-amber-200">Observaciones de evaluación</div>
          <ul class="list-disc pl-5 mt-2 space-y-1 text-[10px] text-amber-200">
            ${warnings.map(item => `<li>${escapeHtml(item)}</li>`).join('')}
          </ul>
        </div>` : ''}

      <p class="text-[10px] text-amber-300 mt-3">
        ${escapeHtml(metrics.warning || 'Las métricas describen únicamente el conjunto de prueba importado.')}
      </p>`;
  }

  $('#trainModelBtn')?.addEventListener('click', async () => {
    const out = $('#modelResult');
    const button = $('#trainModelBtn');

    if (!out || !button) return;

    loading(out, 'Comprobando datos y entrenando LightGBM…');

    button.disabled = true;

    try {
      const response = await fetch(`${api}/api/v1/models/train`, {
        method: 'POST'
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || result.error || `API ${response.status}`);
      }

      if (!result.ok) {
        if (result.code === 'DEMAND_DATASET_MISSING') {
          showNotice(out, result.error);
        } else {
          showError(out, new Error(result.error || 'No se pudo entrenar el modelo.'));
        }

        return;
      }

      out.innerHTML = renderMetrics(result);

      toast('Entrenamiento completado. Revisa la comparación de métricas.');
    } catch (error) {
      showError(out, error);
    } finally {
      button.disabled = false;
    }
  });

  $('#modelStatusBtn')?.addEventListener('click', async () => {
    const out = $('#modelResult');

    if (!out) return;

    loading(out, 'Consultando disponibilidad del conjunto de demanda…');

    try {
      const response = await fetch(`${api}/api/v1/models/status`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || data.error || `API ${response.status}`);
      }

      if (!data.dataset_available) {
        showNotice(out, data.message || 'Importa un CSV clasificado como DEMANDA.');
        return;
      }

      if (!data.trained) {
        showNotice(out, data.message || 'Todavía no hay un modelo entrenado.');
        return;
      }

      out.innerHTML = renderMetrics(data);
    } catch (error) {
      showError(out, error);
    }
  });

  // ============================================================
  // HISTORIAL DE IMPORTACIONES
  // ============================================================

  async function loadImportHistory() {
    const out = $('#importHistory');

    if (!out) return;

    try {
      const url = window.FUELAI_CONFIG?.importHistoryUrl;

      if (!url) return;

      const response = await fetch(url);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'No se pudo consultar el historial.');
      }

      const rows = data.imports || [];

      if (!rows.length) {
        out.innerHTML = `
          <div class="empty-state">
            <span>◷</span>
            <p>Aún no hay importaciones registradas.</p>
          </div>`;
        return;
      }

      out.innerHTML = `
        <div class="csv-table-wrap">
          <table class="csv-table">
            <thead>
              <tr>
                <th>ID / Archivo</th>
                <th>Tipo</th>
                <th>Fecha</th>
                <th>Leídas</th>
                <th>Importadas</th>
                <th>Inválidas</th>
                <th>Duplicadas</th>
              </tr>
            </thead>

            <tbody>
              ${rows.map(x => `
                <tr>
                  <td>#${fmt(x.id)} · ${escapeHtml(x.nombre_archivo)}</td>
                  <td>${escapeHtml(x.tipo_dato || 'DEMANDA')}</td>
                  <td>${escapeHtml(x.creado_en)}</td>
                  <td>${fmt(x.filas_total)}</td>
                  <td>${fmt(x.filas_validas)}</td>
                  <td>${fmt(x.filas_invalidas)}</td>
                  <td>${fmt(x.duplicados)}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>`;
    } catch (error) {
      out.innerHTML = `
        <p class="text-xs text-slate-500">
          ${escapeHtml(error.message)}
        </p>`;
    }
  }

  loadImportHistory();

  // ============================================================
  // ETL CSV ADAPTABLE
  // ============================================================

  let csvHeaders = [];
  let csvRows = [];
  let csvFile = null;
  let csvMapping = {};
  let detectedType = 'GENERICO';

  const fieldAliases = {
    fecha: [
      'fecha', 'date', 'periodo_fecha', 'fecha_datos',
      'fecha_operacion', 'fecha_despacho_efectivo',
      'fecha_actualizacion', 'fecha_ultima_venta'
    ],

    departamento: [
      'departamento', 'department',
      'departamento_nombre', 'nombre_departamento'
    ],

    distrito: [
      'distrito', 'distrito_nombre', 'distrito_codigo', 'zona'
    ],

    combustible: [
      'combustible', 'fuel', 'producto',
      'producto_general', 'producto_despachado',
      'familia', 'producto_bsa'
    ],

    cantidad: [
      'demanda', 'cantidad', 'consumo', 'demand',
      'volumen_comercializado', 'cantidad_comercializada',
      'cantidad_despachada', 'volumen_programado',
      'saldo_litros', 'saldo_bsa', 'saldo_planta', 'saldo_octano'
    ],

    unidad: [
      'unidad', 'unit', 'unidad_medida'
    ],

    estacion: [
      'estacion', 'station', 'nombre_estacion',
      'nombre', 'nombreestacion', 'cliente'
    ],

    codigo_estacion: [
      'codigo_estacion', 'cod_estacion', 'estacion_id', 'station_code',
      'id_estacion', 'id_eess', 'id_eess_saldo', 'id_entidad', 'codigo'
    ],

    latitud: [
      'latitud', 'latitude', 'lat', 'latitud_estacion'
    ],

    longitud: [
      'longitud', 'longitude', 'lon', 'lng', 'longitud_estacion'
    ],

    municipio: [
      'municipio', 'localidad'
    ],

    estado: [
      'estado',
      'saldo_estado',
      'despacho_confirmado',
      'atendida'
    ],

    capacidad_7d: [
      'capacidad_7d', 'capacidad',
      'capacidad_maxima', 'capacity_7d'
    ],

    codigo_origen: [
      'codigo_origen', 'codigo_centro', 'id_centro',
      'codigo_planta', 'codigo_deposito', 'id_origen',
      'codigo', 'cod_planta', 'cod_deposito'
    ],

    tipo_origen: [
      'tipo_origen', 'tipo_centro', 'tipo_instalacion',
      'tipo_planta', 'tipo'
    ],

    direccion: [
      'direccion', 'dirección', 'address', 'ubicacion_textual'
    ],
    departamento_codigo_anh: [
      'departamento_id'
    ],

    producto_codigo_anh: [
      'id_producto_abs'
    ],

    fecha_ultima_venta: [
      'fecha_ultima_venta'
    ],

    con_venta: [
      'con_venta'
    ],

    despacho_en_curso: [
      'despacho_en_curso'
    ],

    fecha_actualizacion_sistema: [
      'fecha_actualizacion_sistema'
    ]

  };

  const fieldLabels = {
    departamento_codigo_anh: 'Código externo de departamento ANH',
    producto_codigo_anh: 'Código externo de producto ANH',
    fecha_ultima_venta: 'Fecha de última venta',
    con_venta: 'Indicador de venta',
    despacho_en_curso: 'Despacho en curso',
    fecha_actualizacion_sistema: 'Fecha de actualización del sistema',
    fecha: 'Fecha / fecha de registro',
    departamento: 'Departamento',
    distrito: 'Distrito / zona',
    combustible: 'Combustible / producto',
    cantidad: 'Cantidad / volumen / saldo',
    unidad: 'Unidad',
    estacion: 'Nombre de estación / cliente',
    codigo_estacion: 'Código / ID estación',
    latitud: 'Latitud',
    longitud: 'Longitud',
    municipio: 'Municipio',
    estado: 'Estado / condición',
    capacidad_7d: 'Capacidad 7 días',
    codigo_origen: 'Código centro / depósito',
    tipo_origen: 'Tipo de centro / planta',
    direccion: 'Dirección'
  };

  const normalizeHeader = (value) => String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_|_$/g, '');

  function detectType(headers) {
    const h = headers.map(normalizeHeader);

    if (h.includes('cantidad_despachada') || h.includes('fecha_despacho_efectivo')) {
      return 'DESPACHO';
    }

    if (h.includes('volumen_programado') || h.includes('atendida')) {
      return 'PROGRAMACION';
    }

    if (h.includes('saldo_litros') || h.includes('saldo_estado')) {
      return 'INVENTARIO';
    }

    if (h.includes('saldo_bsa') || h.includes('saldo_planta')) {
      return 'HISTORICO_INVENTARIO';
    }

    if (h.some(x => ['codigo_origen', 'codigo_centro', 'codigo_planta', 'codigo_deposito', 'id_origen', 'cod_planta', 'cod_deposito'].includes(x))) {
      return 'CENTROS_ABASTECIMIENTO';
    }

    if (h.includes('nombreestacion') || h.includes('nombre_estacion') || h.includes('id_eess_saldo') ||
      (h.some(x => ['codigo_estacion', 'cod_estacion', 'id_eess', 'station_code'].includes(x)) &&
        h.some(x => ['latitud', 'latitude', 'lat'].includes(x)))) {
      return 'ESTACIONES';
    }

    if (['demanda', 'consumo', 'demand'].some(x => h.includes(x))) {
      return 'DEMANDA';
    }

    return 'GENERICO';
  }

  function autoMap(headers) {
    const normalized = headers.map(normalizeHeader);
    const result = {};

    Object.entries(fieldAliases).forEach(([field, aliases]) => {
      const wanted = aliases.map(normalizeHeader);
      const index = normalized.findIndex(h => wanted.includes(h));

      if (index >= 0) {
        result[field] = index;
      }
    });

    return result;
  }

  function renderCsvMapping() {
    const box = $('#csvMapping');

    if (!box) return;

    const typeOptions = [
      ['DEMANDA', 'Demanda observada'],
      ['DESPACHO', 'Despachos YPFB'],
      ['PROGRAMACION', 'Programación YPFB'],
      ['INVENTARIO', 'Inventario ANH'],
      ['HISTORICO_INVENTARIO', 'Histórico de inventario'],
      ['ESTACIONES', 'Catálogo de estaciones'],
      ['CENTROS_ABASTECIMIENTO', 'Centros de abastecimiento'],
      ['GENERICO', 'Datos genéricos']
    ];

    const typeSelect = `
      <label class="field-label">Tipo de fuente</label>

      <select id="csvDatasetType" class="select-dark w-full mt-2">
        ${typeOptions.map(([value, label]) => `
          <option value="${value}" ${value === detectedType ? 'selected' : ''}>
            ${label}
          </option>
        `).join('')}
      </select>`;

    const fields = Object.keys(fieldLabels).map((field) => `
      <label class="block">
        <span class="field-label">
          ${fieldLabels[field]}
          ${field === 'cantidad' ? '' : ' <span class="text-slate-600">· opcional</span>'}
        </span>

        <select data-map-field="${field}" class="select-dark w-full mt-1">
          <option value="">— No asignar —</option>

          ${csvHeaders.map((header, index) => `
            <option
              value="${index}"
              ${csvMapping[field] === index ? 'selected' : ''}>
              ${escapeHtml(header)} · columna ${index + 1}
            </option>
          `).join('')}
        </select>
      </label>
    `).join('');

    box.innerHTML = `
      <div class="inner-card">
        <div class="grid md:grid-cols-2 gap-4">
          ${typeSelect}

          <div>
            <div class="field-label">Detección automática</div>

            <p class="text-xs text-slate-300 mt-2">
              Tipo sugerido:
              <strong>
                ${typeOptions.find(x => x[0] === detectedType)?.[1] || 'Datos genéricos'}
              </strong>.
              Puedes cambiarlo.
            </p>
          </div>
        </div>

        <div class="field-label mt-4">
          Mapeo de columnas · revisa las asociaciones
        </div>

        <div class="grid md:grid-cols-3 gap-3 mt-3">
          ${fields}
        </div>

        <p class="text-[10px] text-slate-500 mt-3">
          Los campos no asignados se conservan dentro del registro original.
          DEMANDA es el objetivo. Despachos, programación e inventarios se incorporan
          como variables auxiliares cuando coinciden fecha, combustible y ámbito;
          nunca se etiquetan como demanda.
        </p>
      </div>`;

    $('#csvDatasetType')?.addEventListener('change', (event) => {
      detectedType = event.target.value;
    });

    box.querySelectorAll('[data-map-field]').forEach((element) => {
      element.addEventListener('change', (event) => {
        const key = event.target.dataset.mapField;

        if (event.target.value === '') {
          delete csvMapping[key];
        } else {
          csvMapping[key] = Number(event.target.value);
        }
      });
    });
  }

  function parseCSV(text) {
    const first = String(text).split(/\r?\n/, 1)[0] || '';

    const delimiter = first.split(';').length > first.split(',').length
      ? ';'
      : ',';

    const rows = [];

    let row = [];
    let field = '';
    let quoted = false;

    for (let i = 0; i < text.length; i++) {
      const char = text[i];

      if (quoted) {
        if (char === '"' && text[i + 1] === '"') {
          field += '"';
          i++;
        } else if (char === '"') {
          quoted = false;
        } else {
          field += char;
        }
      } else if (char === '"') {
        quoted = true;
      } else if (char === delimiter) {
        row.push(field);
        field = '';
      } else if (char === '\n') {
        row.push(field.replace(/\r$/, ''));
        rows.push(row);
        row = [];
        field = '';
      } else {
        field += char;
      }
    }

    if (field.length || row.length) {
      row.push(field.replace(/\r$/, ''));
      rows.push(row);
    }

    return rows.filter(r => r.some(v => String(v).trim() !== ''));
  }

  $('#csvFile')?.addEventListener('change', () => {
    csvFile = $('#csvFile')?.files?.[0] || null;

    csvHeaders = [];
    csvRows = [];
    csvMapping = {};

    setDisabled('#importCsvBtn', true);
    setHtml('#csvMapping', '');

    setHtml(
      '#csvPreview',
      '<div class="empty-state"><span>⇧</span><p>Archivo seleccionado. Pulsa Previsualizar para analizar sus columnas.</p></div>'
    );
  });


  function normalizeIneMonthly(text) {
    const lines = String(text)
      .replace(/^\uFEFF/, '')
      .split(/\r?\n/);

    const headerIndex = lines.findIndex(
      line => /^\s*PERIODO\s*;/i.test(line)
    );

    if (headerIndex < 0) return null;

    const raw = parseCSV(lines.slice(headerIndex).join('\n'));

    if (!raw.length || raw.length < 2) return null;

    const originalHeaders = raw[0].map(x => String(x || '').trim());
    const cols = originalHeaders.map(normalizeHeader);

    const monthNames = {
      enero: '01',
      febrero: '02',
      marzo: '03',
      abril: '04',
      mayo: '05',
      junio: '06',
      julio: '07',
      agosto: '08',
      septiembre: '09',
      octubre: '10',
      noviembre: '11',
      diciembre: '12'
    };

    // Identificar cada columna del INE sin perder su encabezado.
    const products = cols.map((name, index) => {
      let fuel = null;

      if (name.includes('gasolina_automotriz')) {
        fuel = 'GASOLINA';
      } else if (name.includes('diesel_oil')) {
        fuel = 'DIESEL';
      }

      return fuel
        ? {
          index,
          name,
          originalName: originalHeaders[index],
          fuel
        }
        : null;
    }).filter(Boolean);

    if (!products.length) return null;

    // No se permite colapsar varias series en un único combustible.
    const gasolineColumns = products.filter(
      product => product.fuel === 'GASOLINA'
    );

    const dieselColumns = products.filter(
      product => product.fuel === 'DIESEL'
    );

    const ambiguous = [];

    if (gasolineColumns.length > 1) {
      ambiguous.push({
        fuel: 'GASOLINA',
        columns: gasolineColumns.map(x => x.originalName)
      });
    }

    if (dieselColumns.length > 1) {
      ambiguous.push({
        fuel: 'DIESEL',
        columns: dieselColumns.map(x => x.originalName)
      });
    }

    if (ambiguous.length) {
      console.error(
        'FuelAI: el CSV del INE contiene varias columnas para el mismo combustible.',
        ambiguous
      );

      const details = ambiguous.map(item =>
        `${item.fuel}: ${item.columns.join(' | ')}`
      ).join('\n');

      throw new Error(
        'No se puede normalizar este CSV del INE de forma segura. ' +
        'Se encontraron varias series para un mismo combustible y ' +
        'no conocemos todavía si representan categorías diferentes.\n\n' +
        details +
        '\n\nNo se generó ningún archivo normalizado ni se importaron datos. ' +
        'Revisa los encabezados originales antes de continuar.'
      );
    }

    let year = null;

    const normalized = [
      ['fecha', 'combustible', 'cantidad', 'unidad']
    ];

    let validRows = 0;

    for (const row of raw.slice(1)) {
      const period = String(row[0] || '').trim();

      if (/^\d{4}$/.test(period)) {
        year = period;
        continue;
      }

      const month = monthNames[normalizeHeader(period)];

      if (!year || !month) continue;

      for (const product of products) {
        let value = String(row[product.index] || '').trim();

        if (!value) continue;

        // Formato numérico del CSV: 1.234,56
        value = value.replace(/\./g, '').replace(',', '.');

        const numeric = Number(value);

        if (!Number.isFinite(numeric) || numeric < 0) {
          continue;
        }

        // Conversión de barriles a litros.
        const liters = numeric * 158.987294928;

        if (!Number.isFinite(liters)) continue;

        normalized.push([
          `${year}-${month}-01`,
          product.fuel,
          String(liters),
          'L'
        ]);

        validRows++;
      }
    }

    if (validRows === 0) {
      throw new Error(
        'No se encontraron valores mensuales válidos en el CSV del INE.'
      );
    }

    // Comprobación final: una observación por fecha y combustible.
    const keys = new Set();

    for (const row of normalized.slice(1)) {
      const key = `${row[0]}|${row[1]}`;

      if (keys.has(key)) {
        throw new Error(
          `Se detectó más de un registro para ${key}. ` +
          'Se canceló la normalización para evitar duplicar la demanda.'
        );
      }

      keys.add(key);
    }

    console.info('FuelAI: normalización INE validada.', {
      registros: validRows,
      columnas: products.map(product => ({
        encabezado: product.originalName,
        combustible: product.fuel
      })),
      rango: {
        inicio: normalized[1]?.[0],
        fin: normalized[normalized.length - 1]?.[0]
      }
    });

    return normalized;
  }


  $('#previewCsvBtn')?.addEventListener('click', async () => {
    if (!csvFile) {
      toast('Selecciona primero un archivo CSV.');
      return;
    }

    if (csvFile.size > 15 * 1024 * 1024) {
      toast('El archivo supera 15 MB.');
      return;
    }

    try {
      const text = await csvFile.text();

      const ineRows = normalizeIneMonthly(text);

      const parsed = ineRows || parseCSV(
        text.replace(/^\uFEFF/, '')
      );

      if (ineRows) {
        csvFile = new File(
          [parsed.map(row => row.join(',')).join('\n')],
          'ine_demanda_nacional_normalizada.csv',
          { type: 'text/csv' }
        );
      }

      if (parsed.length < 2) {
        throw new Error('El CSV necesita encabezados y al menos una fila.');
      }

      csvHeaders = parsed[0].map(x => x.trim());
      csvRows = parsed.slice(1);

      detectedType = ineRows
        ? 'DEMANDA'
        : detectType(csvHeaders);

      csvMapping = autoMap(csvHeaders);

      renderCsvMapping();

      const sample = csvRows.slice(0, 5);

      const table = `
        <div class="csv-table-wrap">
          <table class="csv-table">
            <thead>
              <tr>
                ${csvHeaders.map(header => `
                  <th>${escapeHtml(header)}</th>
                `).join('')}
              </tr>
            </thead>

            <tbody>
              ${sample.map(row => `
                <tr>
                  ${csvHeaders.map((_, index) => `
                    <td>${escapeHtml(row[index] || '')}</td>
                  `).join('')}
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>`;

      setHtml(
        '#csvPreview',
        `
          <div class="flex justify-between gap-3 text-xs mb-3">
            <strong class="text-slate-200">
              ${escapeHtml(csvFile.name)}
            </strong>

            <span class="text-slate-400">
              ${fmt(csvRows.length)} filas · ${csvHeaders.length} columnas
            </span>
          </div>

          ${table}

          <p class="text-[10px] text-emerald-300 mt-3">
            Archivo leído. Confirma el tipo de fuente y revisa el mapeo antes de importar.
          </p>`
      );

      setDisabled('#importCsvBtn', false);

    } catch (error) {
      setHtml(
        '#csvPreview',
        `<p class="text-xs text-rose-300">${escapeHtml(error.message)}</p>`
      );
    }
  });

  $('#importCsvBtn')?.addEventListener('click', async () => {
    if (!csvFile || !csvRows.length) return;

    const requiredByType = {
      DEMANDA: ['fecha', 'combustible', 'cantidad'],
      ESTACIONES: ['departamento', 'estacion', 'codigo_estacion'],
      CENTROS_ABASTECIMIENTO: ['estacion', 'codigo_origen']
    };
    const required = requiredByType[detectedType] || [];
    const missing = required.filter(key => csvMapping[key] === undefined);
    if (missing.length) {
      toast(`Para ${detectedType} faltan asignaciones: ${missing.join(', ')}`);
      return;
    }

    const label = {
      DEMANDA: 'demanda observada',
      DESPACHO: 'despachos',
      PROGRAMACION: 'programación',
      INVENTARIO: 'inventario',
      HISTORICO_INVENTARIO: 'histórico de inventario',
      ESTACIONES: 'catálogo de estaciones',
      CENTROS_ABASTECIMIENTO: 'centros de abastecimiento',
      GENERICO: 'datos genéricos'
    }[detectedType];

    if (!confirm(
      `¿Importar ${csvRows.length} filas como ${label}? Se conservarán las columnas originales. DEMANDA es la variable objetivo; despachos, programación e inventarios aportan variables auxiliares.`
    )) {
      return;
    }

    const button = $('#importCsvBtn');

    if (!button) return;

    button.disabled = true;
    button.textContent = 'Procesando ETL…';

    try {
      const importUrl = window.FUELAI_CONFIG?.importUrl;

      if (!importUrl) {
        throw new Error('No se encontró la URL del importador.');
      }

      const data = new FormData();

      data.append('csv', csvFile);
      data.append('dataset_type', detectedType);
      data.append('mapping', JSON.stringify(csvMapping));

      const response = await fetch(importUrl, {
        method: 'POST',
        headers: {
          'X-CSRF-Token': window.FUELAI_CONFIG?.csrfToken || ''
        },
        body: data
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail || result.error || 'Error de importación'
        );
      }

      const errors = (result.errores || []).map(error => `
        <div class="text-[10px] text-rose-300">
          Fila ${error.fila}: ${escapeHtml(error.error)}
        </div>
      `).join('');

      setHtml(
        '#csvPreview',
        `
          <div class="result-heading">
            Importación #${result.importacion_id} · ${escapeHtml(result.tipo_dato)}
          </div>

          ${statRows([
          ['Filas leídas', result.filas_total],
          ['Importadas', result.importadas],
          ['Inválidas', result.invalidas],
          ['Duplicadas', result.duplicadas]
        ])}

          <p class="text-[10px] text-slate-300 mt-3">
            ${escapeHtml(result.message)}
            ${result.tipo_dato === 'DEMANDA'
          ? (
            result.dataset_exported
              ? ' Fuente PostgreSQL lista para ML.'
              : ' No se pudo sincronizar el dataset ML.'
          )
          : ' Los datos originales permanecen disponibles para trazabilidad.'
        }
          </p>

          ${errors}`
      );

      toast(`ETL terminado: ${result.importadas} filas importadas.`);

      csvRows = [];
      csvFile = null;

      setValue('#csvFile', '');

      await loadImportHistory();

      if (gisMap) {
        const mapDataUrl = window.FUELAI_CONFIG?.mapDataUrl;

        if (mapDataUrl) {
          const response = await fetch(
            `${mapDataUrl}?fuel=${encodeURIComponent(getValue('#fuelFilter'))}`
          );

          if (response.ok) {
            mapPayload = await response.json();
            renderStations();

            if (selectedFeature) {
              showDepartment(selectedFeature);
            }
          }
        }
      }

    } catch (error) {
      setHtml(
        '#csvPreview',
        `<p class="text-xs text-rose-300">${escapeHtml(error.message)}</p>`
      );
    } finally {
      button.disabled = !csvFile;
      button.textContent = 'Validar e importar';
    }
  });

})();
