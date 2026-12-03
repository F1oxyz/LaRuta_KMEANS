/**
 * Controlador principal de "La Ruta":
 * - Pantalla de bienvenida con identidad Ragick.
 * - Botón Sol/Luna separado arriba a la izquierda + Navbar píldora con selector deslizable.
 * - Mapa selector izquierdo (con zonas sombreadas siempre encendidas) sincronizado con el formulario.
 * - Panel derecho con estado en espera (datos curiosos del proyecto) y resultado + mapa con ruta punteada
 *   y botón "Simulación de entrega".
 * - Pestañas Registro (MySQL) y Datos (gráficas K-Means animadas).
 */
document.addEventListener("DOMContentLoaded", () => {
  const appDataEl = document.getElementById("initial-app-data");
  const appData = appDataEl
    ? JSON.parse(appDataEl.textContent)
    : { zones: [], lab: {}, bounds: { lat: [40.4, 41.1], lon: [-74.4, -73.5] }, initialResult: null, cartoKey: "" };

  // 1. Pantalla de presentación inicial con tipografía Ragick
  const splash = document.getElementById("app-splash");
  if (splash && !splash.classList.contains("is-hidden")) {
    const hideSplash = () => splash.classList.add("is-hidden");
    splash.addEventListener("click", hideSplash);
    setTimeout(hideSplash, 1150);
  }

  // 2. Modo claro / oscuro desde el botón superior izquierdo separado
  const themeBtn = document.getElementById("theme-toggle-btn");
  const savedTheme = localStorage.getItem("laruta-theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);

  let pickerMap = null;
  let resultMap = null;
  let pickerLightTiles = null;
  let pickerDarkTiles = null;
  let resultLightTiles = null;
  let resultDarkTiles = null;

  const createTilePair = () => {
    const keyQuery = appData.cartoKey ? `?key=${encodeURIComponent(appData.cartoKey)}` : "";
    return {
      light: L.tileLayer(
        `https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png${keyQuery}`,
        { maxZoom: 19, detectRetina: true }
      ),
      dark: L.tileLayer(
        `https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}.png${keyQuery}`,
        { maxZoom: 19, detectRetina: true }
      ),
    };
  };

  const applyTilesToMap = (mapInstance, lightLayer, darkLayer) => {
    if (!mapInstance || !lightLayer || !darkLayer) return;
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    if (isDark) {
      if (mapInstance.hasLayer(lightLayer)) mapInstance.removeLayer(lightLayer);
      if (!mapInstance.hasLayer(darkLayer)) darkLayer.addTo(mapInstance);
    } else {
      if (mapInstance.hasLayer(darkLayer)) mapInstance.removeLayer(darkLayer);
      if (!mapInstance.hasLayer(lightLayer)) lightLayer.addTo(mapInstance);
    }
  };

  const syncAllMapThemes = () => {
    applyTilesToMap(pickerMap, pickerLightTiles, pickerDarkTiles);
    applyTilesToMap(resultMap, resultLightTiles, resultDarkTiles);
  };

  themeBtn?.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("laruta-theme", next);
    syncAllMapThemes();
    if (document.getElementById("panel-datos")?.classList.contains("is-active")) {
      animateLabCharts();
    }
  });

  // 3. Navbar redondeado central con selector deslizable animado
  const navTabs = Array.from(document.querySelectorAll(".nav-pill-tab"));
  const navGlider = document.getElementById("nav-glider");
  const tabPanels = Array.from(document.querySelectorAll(".tab-panel"));

  const positionGlider = (activeBtn) => {
    if (!navGlider || !activeBtn) return;
    navGlider.style.width = `${activeBtn.offsetWidth}px`;
    navGlider.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
  };

  const activateTab = (panelId) => {
    let targetBtn = null;
    navTabs.forEach((btn) => {
      const active = btn.dataset.panel === panelId;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
      if (active) targetBtn = btn;
    });
    tabPanels.forEach((panel) => {
      panel.classList.toggle("is-active", panel.id === panelId);
    });
    if (targetBtn) positionGlider(targetBtn);

    if (panelId === "panel-inicio") {
      setTimeout(() => {
        pickerMap?.invalidateSize();
        resultMap?.invalidateSize();
      }, 60);
    } else if (panelId === "panel-datos") {
      animateLabCharts();
    }
  };

  navTabs.forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.panel));
  });

  window.addEventListener("resize", () => {
    const currentActive = document.querySelector(".nav-pill-tab.is-active");
    if (currentActive) positionGlider(currentActive);
  });

  if (document.fonts?.ready) {
    document.fonts.ready.then(() => {
      const currentActive = document.querySelector(".nav-pill-tab.is-active");
      if (currentActive) positionGlider(currentActive);
    });
  }
  positionGlider(document.querySelector(".nav-pill-tab.is-active"));

  // 4. Datos curiosos rotativos en el estado de espera derecho
  const curiousFacts = [
    "El modelo K-Means analizó 564,094 viajes reales en Nueva York sin etiquetas previas para encontrar matemáticamente dónde ubicar cada Dark Store.",
    "Antes de entrenar se aplica StandardScaler para que la hora del día (0 a 23) y las coordenadas GPS tengan el mismo peso en la distancia euclidiana.",
    "El Coeficiente de Silueta alcanzó su punto más alto en K = 3 (0.375), demostrando que tres centros cubren Manhattan y el corredor de Queens sin traslaparse de más.",
    "Al eliminar la columna identificadora Base del dataset original, el agrupamiento trabaja bajo Aprendizaje No Supervisado puro.",
    "Cada vez que presionas Calcular, la consulta se almacena en MySQL dentro de historial_segmentacion junto con su distancia exacta al centroide.",
  ];
  let factIdx = 0;
  const factTextEl = document.getElementById("curious-fact-text");
  const factCardEl = document.getElementById("curious-fact-card");

  const rotateFact = () => {
    if (!factTextEl) return;
    factIdx = (factIdx + 1) % curiousFacts.length;
    factTextEl.style.opacity = "0";
    setTimeout(() => {
      factTextEl.textContent = curiousFacts[factIdx];
      factTextEl.style.opacity = "1";
    }, 200);
  };

  factCardEl?.addEventListener("click", rotateFact);
  setInterval(rotateFact, 6800);

  // 5. Dibuja en cualquier mapa Leaflet las zonas sombreadas ENCENDIDAS por defecto
  const renderZonesOnMap = (mapInstance, clickable = false) => {
    if (!mapInstance || typeof L === "undefined") return [];
    const zoneColors = ["#2D6A4F", "#40916C", "#74C69D"];
    const hubTags = [];

    (appData.zones || []).forEach((z, idx) => {
      const color = zoneColors[idx % zoneColors.length];
      // Sombra de cobertura encendida permanentemente por defecto
      const circle = L.circle([z.latitude, z.longitude], {
        radius: 4200,
        color,
        weight: 1.6,
        dashArray: "4, 4",
        fillColor: color,
        fillOpacity: 0.16,
        interactive: clickable,
      }).addTo(mapInstance);

      if (clickable) {
        circle.on("click", (ev) => {
          L.DomEvent.stopPropagation(ev);
          handlePickerSelection(ev.latlng.lat, ev.latlng.lng);
        });
      }

      const icon = L.divIcon({
        className: "",
        html: `<div class="hub-pin-tag" data-zone-cluster="${z.cluster}">${z.code}</div>`,
        iconSize: [38, 22],
        iconAnchor: [19, 11],
      });
      const marker = L.marker([z.latitude, z.longitude], { icon })
        .bindTooltip(`${z.code} · ${z.corridor} (${z.peak_window})`, { direction: "top" })
        .addTo(mapInstance);

      hubTags.push({ cluster: z.cluster, marker });
    });

    return hubTags;
  };

  // 6. Lado Izquierdo: Formulario + Botón "Seleccionar el punto en el mapa"
  const splitLeftForm = document.getElementById("dispatch-form");
  const btnTogglePicker = document.getElementById("btn-toggle-picker");
  const pickerBtnLabel = document.getElementById("picker-btn-label");
  const pickerHintPill = document.getElementById("picker-hint-pill");
  const latInput = document.getElementById("latitude-input");
  const lonInput = document.getElementById("longitude-input");
  const hourSelect = document.getElementById("hour-select");
  const errorBanner = document.getElementById("form-error-banner");
  const sampleChips = Array.from(document.querySelectorAll(".sample-chip"));

  let pickerDestMarker = null;

  const showError = (msg) => {
    if (!errorBanner) return;
    errorBanner.textContent = msg;
    errorBanner.classList.remove("d-none");
  };

  const hideError = () => {
    errorBanner?.classList.add("d-none");
  };

  const ensurePickerMap = () => {
    if (pickerMap || typeof L === "undefined") return;
    const el = document.getElementById("picker-map");
    if (!el) return;

    pickerMap = L.map("picker-map", {
      zoomControl: false,
      attributionControl: false,
    }).setView([40.732, -73.935], 11);

    L.control.zoom({ position: "bottomright" }).addTo(pickerMap);
    const pair = createTilePair();
    pickerLightTiles = pair.light;
    pickerDarkTiles = pair.dark;
    syncAllMapThemes();

    renderZonesOnMap(pickerMap, true);

    pickerMap.on("click", (ev) => {
      handlePickerSelection(ev.latlng.lat, ev.latlng.lng);
    });

    // Si ya había coordenadas en el formulario, muestra el pin en el mapa selector
    const curLat = parseFloat(latInput?.value || "");
    const curLon = parseFloat(lonInput?.value || "");
    if (!Number.isNaN(curLat) && !Number.isNaN(curLon)) {
      updatePickerMarker(curLat, curLon);
    }
  };

  const updatePickerMarker = (lat, lon) => {
    if (!pickerMap || typeof L === "undefined") return;
    const icon = L.divIcon({
      className: "",
      html: '<div class="delivery-point-pin"></div>',
      iconSize: [24, 24],
      iconAnchor: [12, 24],
    });
    if (!pickerDestMarker) {
      pickerDestMarker = L.marker([lat, lon], { icon }).addTo(pickerMap);
    } else {
      pickerDestMarker.setLatLng([lat, lon]);
    }
  };

  const handlePickerSelection = (lat, lon) => {
    const b = appData.bounds || { lat: [40.4, 41.1], lon: [-74.4, -73.5] };
    if (lat < b.lat[0] || lat > b.lat[1] || lon < b.lon[0] || lon > b.lon[1]) {
      showError(
        `Selecciona un punto dentro de los límites operativos de NYC (${b.lat[0]}–${b.lat[1]}, ${b.lon[0]}–${b.lon[1]}).`
      );
      return;
    }
    hideError();
    latInput.value = lat.toFixed(4);
    lonInput.value = lon.toFixed(4);
    updatePickerMarker(lat, lon);
    syncChipSelection();
    if (pickerHintPill) {
      pickerHintPill.textContent = `Seleccionado: ${lat.toFixed(4)}, ${lon.toFixed(4)} · Presiona Calcular`;
    }
  };

  btnTogglePicker?.addEventListener("click", () => {
    const isMapMode = splitLeftForm.classList.toggle("is-map-mode");
    btnTogglePicker.classList.toggle("is-active", isMapMode);
    btnTogglePicker.setAttribute("aria-expanded", isMapMode ? "true" : "false");
    if (pickerBtnLabel) {
      pickerBtnLabel.textContent = isMapMode
        ? "Volver a formulario principal"
        : "Seleccionar el punto en el mapa";
    }
    if (isMapMode) {
      ensurePickerMap();
      setTimeout(() => pickerMap?.invalidateSize(), 80);
    }
  });

  const syncChipSelection = () => {
    const lat = parseFloat(latInput?.value || "");
    const lon = parseFloat(lonInput?.value || "");
    const hour = parseInt(hourSelect?.value || "0", 10);
    sampleChips.forEach((chip) => {
      const match =
        !Number.isNaN(lat) &&
        !Number.isNaN(lon) &&
        Math.abs(lat - parseFloat(chip.dataset.latitude)) < 0.0002 &&
        Math.abs(lon - parseFloat(chip.dataset.longitude)) < 0.0002 &&
        hour === parseInt(chip.dataset.hour, 10);
      chip.classList.toggle("is-selected", match);
    });
  };

  sampleChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      hideError();
      const lat = parseFloat(chip.dataset.latitude);
      const lon = parseFloat(chip.dataset.longitude);
      latInput.value = lat.toFixed(4);
      lonInput.value = lon.toFixed(4);
      hourSelect.value = chip.dataset.hour;
      syncChipSelection();
      updatePickerMarker(lat, lon);
      pickerMap?.panTo([lat, lon]);
    });
  });

  [latInput, lonInput, hourSelect].forEach((el) => {
    el?.addEventListener("input", () => {
      syncChipSelection();
      const lat = parseFloat(latInput.value);
      const lon = parseFloat(lonInput.value);
      if (!Number.isNaN(lat) && !Number.isNaN(lon)) {
        updatePickerMarker(lat, lon);
      }
    });
  });

  // 7. Lado Derecho: Resultado, Mapa con ruta punteada y botón "Simulación de entrega"
  const waitingBox = document.getElementById("right-waiting-state");
  const resultBox = document.getElementById("right-result-state");
  const resZoneTitle = document.getElementById("res-zone-title");
  const resInstruction = document.getElementById("res-instruction-text");
  const resDistKm = document.getElementById("res-dist-km");
  const resEtaMin = document.getElementById("res-eta-min");
  const resSavingsKm = document.getElementById("res-savings-km");
  const resCentroidNote = document.getElementById("res-centroid-footnote");

  const btnStartSim = document.getElementById("btn-start-simulation");
  const btnSimLabel = document.getElementById("btn-sim-label");

  let resultDestMarker = null;
  let dashedRouteLine = null;
  let activeProgressLine = null;
  let cartMarker = null;
  let currentRoutePath = [];
  let simFrameId = null;

  const cartSvgIcon = `
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <rect x="1" y="4" width="14" height="12" rx="2"></rect>
      <path d="M15 8h4l3 3.5V16h-7V8z"></path>
      <circle cx="5.5" cy="18" r="2"></circle>
      <circle cx="18.5" cy="18" r="2"></circle>
    </svg>`;

  const ensureResultMap = () => {
    if (resultMap || typeof L === "undefined") return;
    const el = document.getElementById("result-map");
    if (!el) return;

    resultMap = L.map("result-map", {
      zoomControl: false,
      attributionControl: false,
    }).setView([40.735, -73.94], 12);

    L.control.zoom({ position: "bottomright" }).addTo(resultMap);
    const pair = createTilePair();
    resultLightTiles = pair.light;
    resultDarkTiles = pair.dark;
    syncAllMapThemes();

    // Zonas sombreadas encendidas por defecto también en el mapa de resultados
    renderZonesOnMap(resultMap, false);
  };

  const stopSimulation = () => {
    if (simFrameId) {
      cancelAnimationFrame(simFrameId);
      simFrameId = null;
    }
    btnStartSim?.classList.remove("is-running");
  };

  const buildFallbackGridRoute = (startLat, startLon, endLat, endLon) => {
    const steps = 44;
    const midLat = startLat + (endLat - startLat) * 0.6;
    const cornerLon = startLon + (endLon - startLon) * 0.4;
    const waypoints = [
      [startLat, startLon],
      [midLat, cornerLon],
      [endLat, endLon],
    ];
    const pts = [];
    for (let s = 0; s < waypoints.length - 1; s++) {
      const [aLat, aLon] = waypoints[s];
      const [bLat, bLon] = waypoints[s + 1];
      for (let i = 0; i < steps; i++) {
        const t = i / steps;
        pts.push([aLat + (bLat - aLat) * t, aLon + (bLon - aLon) * t]);
      }
    }
    pts.push([endLat, endLon]);
    return pts;
  };

  const fetchStreetRoute = async (hubLat, hubLon, destLat, destLon) => {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 4000);
    try {
      const url = `https://router.project-osrm.org/route/v1/driving/${hubLon},${hubLat};${destLon},${destLat}?overview=full&geometries=geojson`;
      const resp = await fetch(url, { signal: ctrl.signal });
      clearTimeout(timer);
      if (!resp.ok) throw new Error("Sin respuesta vial");
      const json = await resp.json();
      const route = json.routes?.[0];
      if (!route?.geometry?.coordinates?.length) throw new Error("Sin geometría");
      return {
        coords: route.geometry.coordinates.map(([lon, lat]) => [lat, lon]),
        roadKm: route.distance / 1000.0,
        roadMin: Math.max(5, Math.round(route.duration / 60.0) + 3),
      };
    } catch (_) {
      clearTimeout(timer);
      return {
        coords: buildFallbackGridRoute(hubLat, hubLon, destLat, destLon),
        roadKm: null,
        roadMin: null,
      };
    }
  };

  const interpolatePath = (coords, t) => {
    if (!coords.length) return [40.7484, -73.9857];
    if (t <= 0) return coords[0];
    if (t >= 1) return coords[coords.length - 1];
    const scaled = t * (coords.length - 1);
    const idx = Math.floor(scaled);
    const frac = scaled - idx;
    const p1 = coords[idx];
    const p2 = coords[Math.min(idx + 1, coords.length - 1)];
    return [p1[0] + (p2[0] - p1[0]) * frac, p1[1] + (p2[1] - p1[1]) * frac];
  };

  // Renderiza la información y traza inicialmente SOLO la ruta punteada esperando "Simulación de entrega"
  const renderCalculatedResult = async (result, destLat, destLon) => {
    waitingBox?.classList.add("d-none");
    resultBox?.classList.remove("d-none");

    if (resZoneTitle) resZoneTitle.textContent = result.profile;
    if (resInstruction) resInstruction.textContent = result.action;
    if (resDistKm) resDistKm.textContent = `${Number(result.distance_km).toFixed(2)} km`;
    if (resEtaMin) resEtaMin.textContent = `${result.eta_minutes} min`;
    if (resSavingsKm) resSavingsKm.textContent = `+${Number(result.savings_km || 0).toFixed(1)} km`;
    if (resCentroidNote) {
      resCentroidNote.textContent =
        `Precisión del centroide: Lat ${Number(result.centroid[0]).toFixed(4)}, ` +
        `Lon ${Number(result.centroid[1]).toFixed(4)} · ` +
        `Distancia al centroide: ${Number(result.distance).toFixed(3)}`;
    }

    ensureResultMap();
    if (!resultMap || typeof L === "undefined") return;
    setTimeout(() => resultMap.invalidateSize(), 40);

    stopSimulation();
    if (btnSimLabel) btnSimLabel.textContent = "Simulación de entrega";

    const hubLat = Number(result.centroid[0]);
    const hubLon = Number(result.centroid[1]);

    // Destaca la zona asignada en el mapa derecho
    document.querySelectorAll("#result-map .hub-pin-tag").forEach((el) => {
      el.classList.toggle("is-winner", Number(el.dataset.zoneCluster) === Number(result.cluster));
    });

    const routeInfo = await fetchStreetRoute(hubLat, hubLon, destLat, destLon);
    currentRoutePath = routeInfo.coords;

    if (routeInfo.roadKm !== null && resDistKm) {
      resDistKm.textContent = `${routeInfo.roadKm.toFixed(2)} km`;
    }
    if (routeInfo.roadMin !== null && resEtaMin) {
      resEtaMin.textContent = `${routeInfo.roadMin} min`;
    }

    if (dashedRouteLine) resultMap.removeLayer(dashedRouteLine);
    if (activeProgressLine) resultMap.removeLayer(activeProgressLine);
    if (cartMarker) {
      resultMap.removeLayer(cartMarker);
      cartMarker = null;
    }

    const destIcon = L.divIcon({
      className: "",
      html: '<div class="delivery-point-pin"></div>',
      iconSize: [24, 24],
      iconAnchor: [12, 24],
    });
    if (!resultDestMarker) {
      resultDestMarker = L.marker([destLat, destLon], { icon: destIcon }).addTo(resultMap);
    } else {
      resultDestMarker.setLatLng([destLat, destLon]);
    }

    // Ruta punteada inicial mostrando el trayecto por calles que tomará el pedido
    dashedRouteLine = L.polyline(currentRoutePath, {
      color: "#1B4332",
      weight: 3.6,
      opacity: 0.78,
      dashArray: "7, 8",
    }).addTo(resultMap);

    resultMap.fitBounds(L.latLngBounds(currentRoutePath), { padding: [38, 38], maxZoom: 15 });
  };

  // Al presionar "Simulación de entrega", anima el carrito de reparto calle por calle
  btnStartSim?.addEventListener("click", () => {
    if (!resultMap || !currentRoutePath.length || typeof L === "undefined") return;
    stopSimulation();

    if (activeProgressLine) resultMap.removeLayer(activeProgressLine);
    activeProgressLine = L.polyline([currentRoutePath[0]], {
      color: "#2D6A4F",
      weight: 4.5,
      opacity: 0.96,
    }).addTo(resultMap);

    const icon = L.divIcon({
      className: "",
      html: `<div class="delivery-cart-marker" title="En repartición">${cartSvgIcon}</div>`,
      iconSize: [36, 36],
      iconAnchor: [18, 18],
    });
    if (!cartMarker) {
      cartMarker = L.marker(currentRoutePath[0], { icon, zIndexOffset: 900 }).addTo(resultMap);
    } else {
      cartMarker.setLatLng(currentRoutePath[0]);
    }

    btnStartSim.classList.add("is-running");
    if (btnSimLabel) btnSimLabel.textContent = "En repartición...";

    const startTime = performance.now();
    const durationMs = 6200;

    const step = (now) => {
      const progress = Math.min(1, (now - startTime) / durationMs);
      const pos = interpolatePath(currentRoutePath, progress);
      cartMarker.setLatLng(pos);

      const cut = Math.max(1, Math.floor(progress * currentRoutePath.length));
      activeProgressLine.setLatLngs(currentRoutePath.slice(0, cut));

      if (progress < 1) {
        simFrameId = requestAnimationFrame(step);
      } else {
        btnStartSim.classList.remove("is-running");
        if (btnSimLabel) btnSimLabel.textContent = "Repetir simulación de entrega";
        simFrameId = null;
      }
    };
    simFrameId = requestAnimationFrame(step);
  });

  // 8. Envío del formulario ("Calcular") conservando intacta la información izquierda + botón "Limpiar"
  const prependHistoryRow = (entry) => {
    const tbody = document.getElementById("mysql-history-tbody");
    if (!tbody || !entry) return;
    document.getElementById("empty-history-row")?.remove();

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="fw-medium">${entry.profile}</td>
      <td class="tabular">${Number(entry.latitude).toFixed(4)}, ${Number(entry.longitude).toFixed(4)}</td>
      <td class="tabular">${entry.hour_label}</td>
      <td class="tabular text-end fw-medium">${Number(entry.distance_km).toFixed(2)} km</td>
      <td class="tabular text-end">${Number(entry.distance).toFixed(3)}</td>
      <td class="tabular text-end small">${entry.created_at}</td>
      <td class="text-end">
        <button type="button" class="btn-table-action replay-row-btn"
          data-lat="${entry.latitude}"
          data-lon="${entry.longitude}"
          data-hour="${entry.franja_horaria}"
          data-clat="${entry.centroid_latitude}"
          data-clon="${entry.centroid_longitude}"
          data-profile="${entry.profile}"
          data-action="${entry.action}"
          data-dist="${entry.distance}"
          data-km="${entry.distance_km}">
          Cargar en Inicio
        </button>
      </td>`;
    tbody.prepend(tr);
    bindHistoryLoadButtons();
  };

  splitLeftForm?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    hideError();

    const rawLat = latInput.value.trim();
    const rawLon = lonInput.value.trim();
    const rawHour = hourSelect.value;

    try {
      const resp = await fetch("/api/assign", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ latitude: rawLat, longitude: rawLon, hour: rawHour }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        showError(data.error || "Verifica las coordenadas ingresadas.");
        return;
      }
      // Se conserva intacto el formulario izquierdo y se carga la parte derecha
      prependHistoryRow(data.entry);
      await renderCalculatedResult(data.result, parseFloat(rawLat), parseFloat(rawLon));
    } catch (_) {
      splitLeftForm.submit();
    }
  });

  document.getElementById("btn-limpiar")?.addEventListener("click", () => {
    hideError();
    latInput.value = "";
    lonInput.value = "";
    hourSelect.value = "13";
    syncChipSelection();
    if (pickerDestMarker && pickerMap) {
      pickerMap.removeLayer(pickerDestMarker);
      pickerDestMarker = null;
    }
    if (pickerHintPill) {
      pickerHintPill.textContent = "Haz clic sobre cualquier zona sombreada para llenar el formulario";
    }
    stopSimulation();
    resultBox?.classList.add("d-none");
    waitingBox?.classList.remove("d-none");
    latInput.focus();
  });

  const bindHistoryLoadButtons = () => {
    document.querySelectorAll(".replay-row-btn").forEach((btn) => {
      btn.onclick = async () => {
        const lat = parseFloat(btn.dataset.lat);
        const lon = parseFloat(btn.dataset.lon);
        const hour = parseInt(btn.dataset.hour, 10);
        const cLat = parseFloat(btn.dataset.clat);
        const cLon = parseFloat(btn.dataset.clon);
        const km = parseFloat(btn.dataset.km);

        latInput.value = lat.toFixed(4);
        lonInput.value = lon.toFixed(4);
        hourSelect.value = String(hour);
        syncChipSelection();
        updatePickerMarker(lat, lon);
        activateTab("panel-inicio");

        const matchedZone = (appData.zones || []).find(
          (z) => Math.abs(z.latitude - cLat) < 0.01 && Math.abs(z.longitude - cLon) < 0.01
        );
        const restored = {
          cluster: matchedZone ? matchedZone.cluster : 0,
          code: matchedZone ? matchedZone.code : "Z1",
          profile: btn.dataset.profile,
          action: btn.dataset.action,
          distance: parseFloat(btn.dataset.dist),
          distance_km: km,
          savings_km: 3.4,
          eta_minutes: Math.max(5, Math.round(4 + km * 3.1)),
          centroid: [cLat, cLon, hour],
        };
        setTimeout(() => renderCalculatedResult(restored, lat, lon), 90);
      };
    });
  };
  bindHistoryLoadButtons();

  // 9. Pestaña Datos: Gráficas animadas en HTML5 Canvas (Codo, Silueta y Clústeres)
  const setupCanvas = (canvas) => {
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(240, rect.width || 300);
    const h = Math.max(165, rect.height || 195);
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w, h };
  };

  const getChartColors = () => {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      text: dark ? "#EDF5EF" : "#141E17",
      muted: dark ? "#84998C" : "#6B7F72",
      grid: dark ? "rgba(255,255,255,0.08)" : "rgba(20,30,23,0.07)",
      line: dark ? "#74C69D" : "#1B4332",
      barIdle: dark ? "rgba(116,198,157,0.28)" : "#D7EFD0",
      barSelected: dark ? "#B7E4C7" : "#2D6A4F",
      clusters: dark ? ["#B7E4C7", "#52B788", "#74C69D"] : ["#1B4332", "#40916C", "#74C69D"],
    };
  };

  const drawMetricChart = (canvas, xs, ys, selectedK, progress, barMode = false) => {
    if (!canvas || !xs?.length || !ys?.length) return;
    const { ctx, w, h } = setupCanvas(canvas);
    const pal = getChartColors();
    ctx.clearRect(0, 0, w, h);

    const pad = { top: 18, right: 16, bottom: 26, left: 42 };
    const pw = w - pad.left - pad.right;
    const ph = h - pad.top - pad.bottom;
    const minY = Math.min(...ys) * 0.94;
    const maxY = Math.max(...ys) * 1.04;

    const toX = (i) => pad.left + (i / Math.max(1, xs.length - 1)) * pw;
    const toY = (v) => pad.top + ph - ((v - minY) / Math.max(1e-6, maxY - minY)) * ph;

    ctx.strokeStyle = pal.grid;
    ctx.lineWidth = 1;
    for (let g = 0; g <= 3; g++) {
      const gy = pad.top + (g / 3) * ph;
      ctx.beginPath();
      ctx.moveTo(pad.left, gy);
      ctx.lineTo(w - pad.right, gy);
      ctx.stroke();
    }

    ctx.fillStyle = pal.muted;
    ctx.font = '10.5px "Lexend", sans-serif';
    xs.forEach((k, i) => {
      ctx.textAlign = "center";
      ctx.fillText(`K=${k}`, toX(i), h - 8);
    });

    if (barMode) {
      const barW = Math.min(26, (pw / xs.length) * 0.56);
      xs.forEach((k, i) => {
        const x = toX(i) - barW / 2;
        const targetY = toY(ys[i]);
        const curH = (pad.top + ph - targetY) * progress;
        const curY = pad.top + ph - curH;
        ctx.fillStyle = k === selectedK ? pal.barSelected : pal.barIdle;
        ctx.beginPath();
        ctx.roundRect(x, curY, barW, curH, 6);
        ctx.fill();
        if (k === selectedK && progress > 0.72) {
          ctx.fillStyle = pal.text;
          ctx.font = '600 10.5px "Lexend", sans-serif';
          ctx.fillText(ys[i].toFixed(3), toX(i), curY - 5);
        }
      });
    } else {
      const maxIdx = (xs.length - 1) * progress;
      ctx.strokeStyle = pal.line;
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      xs.forEach((_, i) => {
        if (i <= Math.ceil(maxIdx)) {
          const frac = i > maxIdx ? maxIdx - Math.floor(maxIdx) : 1;
          const prev = Math.max(0, i - 1);
          const x = toX(prev) + (toX(i) - toX(prev)) * frac;
          const y = toY(ys[prev]) + (toY(ys[i]) - toY(prev)) * frac;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
      });
      ctx.stroke();

      xs.forEach((k, i) => {
        if (i <= maxIdx + 0.05) {
          const x = toX(i);
          const y = toY(ys[i]);
          ctx.fillStyle = k === selectedK ? pal.barSelected : pal.line;
          ctx.beginPath();
          ctx.arc(x, y, k === selectedK ? 6 : 3.8, 0, Math.PI * 2);
          ctx.fill();
          if (k === selectedK && progress > 0.75) {
            ctx.fillStyle = pal.text;
            ctx.font = '600 10.5px "Lexend", sans-serif';
            ctx.textAlign = "left";
            ctx.fillText(`Óptimo K=${k}`, x + 8, y - 5);
          }
        }
      });
    }
  };

  const drawClustersCanvas = (canvas, points, zones, progress) => {
    if (!canvas || !points?.length) return;
    const { ctx, w, h } = setupCanvas(canvas);
    const pal = getChartColors();
    ctx.clearRect(0, 0, w, h);

    const pad = 16;
    const minLon = -74.06;
    const maxLon = -73.74;
    const minLat = 40.62;
    const maxLat = 40.86;
    const toX = (lon) => pad + ((lon - minLon) / (maxLon - minLon)) * (w - pad * 2);
    const toY = (lat) => h - pad - ((lat - minLat) / (maxLat - minLat)) * (h - pad * 2);

    const limit = Math.floor(points.length * progress);
    for (let i = 0; i < limit; i++) {
      const pt = points[i];
      const px = toX(pt.lon);
      const py = toY(pt.lat);
      if (px < 3 || px > w - 3 || py < 3 || py > h - 3) continue;
      ctx.fillStyle = pal.clusters[pt.cluster % pal.clusters.length];
      ctx.globalAlpha = 0.65;
      ctx.beginPath();
      ctx.arc(px, py, 2.4, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    (zones || []).forEach((z) => {
      const cx = toX(z.longitude);
      const cy = toY(z.latitude);
      ctx.fillStyle = "rgba(64, 145, 108, 0.25)";
      ctx.beginPath();
      ctx.arc(cx, cy, 9 * progress + 3, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#18201B";
      ctx.strokeStyle = "#FFFFFF";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(cx, cy, 5.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      if (progress > 0.65) {
        ctx.fillStyle = pal.text;
        ctx.font = '600 10.5px "Lexend", sans-serif';
        ctx.fillText(z.code, cx + 8, cy + 3);
      }
    });
  };

  let labAnimId = null;
  const animateLabCharts = () => {
    const cElbow = document.getElementById("canvas-elbow");
    const cSil = document.getElementById("canvas-silhouette");
    const cClust = document.getElementById("canvas-clusters");
    const lab = appData.lab || {};
    if (!cElbow || !lab.k_values?.length) return;

    if (labAnimId) cancelAnimationFrame(labAnimId);
    const t0 = performance.now();
    const dur = 920;

    const frame = (now) => {
      const raw = Math.min(1, (now - t0) / dur);
      const eased = 1 - Math.pow(1 - raw, 3);
      drawMetricChart(cElbow, lab.k_values, lab.inertias, lab.selected_k, eased, false);
      drawMetricChart(cSil, lab.k_values, lab.silhouettes, lab.selected_k, eased, true);
      drawClustersCanvas(cClust, lab.sample_points || [], lab.zones || appData.zones, eased);
      if (raw < 1) labAnimId = requestAnimationFrame(frame);
    };
    labAnimId = requestAnimationFrame(frame);
  };

  document.getElementById("replay-lab-btn")?.addEventListener("click", animateLabCharts);

  // Si hubo un envío POST directo desde el servidor, inicializa el mapa derecho con la ruta punteada
  if (appData.initialResult) {
    const initLat = parseFloat(latInput?.value || "40.7484");
    const initLon = parseFloat(lonInput?.value || "-73.9857");
    renderCalculatedResult(appData.initialResult, initLat, initLon);
  }
});
