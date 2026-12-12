/**
 * AirAware Frontend Controller (Web + Installable Mobile PWA)
 */

const state = {
  city: 'Pune',
  lat: 18.5204,
  lon: 73.8567,
  profile: 'general',
  hours: 24,
  data: null,
  savedLocations: [],
  preferences: {},
  deferredInstallPrompt: null,
  selectedPollutant: null,
};

const AQI_SCALE_TIERS = [
  { range: '0–50', level: 'Good', color: '#10b981', desc: 'Clean air with minimal health risk. Ideal for outdoor exercise and natural home ventilation.' },
  { range: '51–100', level: 'Moderate', color: '#eab308', desc: 'Acceptable quality. Unusually sensitive individuals should monitor symptoms near heavy traffic.' },
  { range: '101–150', level: 'Sensitive', color: '#f97316', desc: 'Asthma patients, children, and seniors should reduce prolonged outdoor exertion.' },
  { range: '151–200', level: 'Unhealthy', color: '#ef4444', desc: 'Everyone may experience airway irritation. Wear KF94/N95 masks on busy commutes.' },
  { range: '201–300', level: 'Very Unhealthy', color: '#a855f7', desc: 'Health alert: avoid outdoor workouts and run indoor HEPA filtration.' },
  { range: '301+', level: 'Hazardous', color: '#be123c', desc: 'Emergency air episode. Stay indoors with windows sealed and clean air circulation.' },
];

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.remove('hidden');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => t.classList.add('hidden'), 2800);
}

async function apiGet(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function apiPost(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function switchTab(tabName) {
  document.querySelectorAll('.tab-view').forEach((el) => {
    el.classList.toggle('active', el.id === `tab-${tabName}`);
  });
  document.querySelectorAll('.nav-btn, .mnav-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.tab === tabName);
  });
}

async function loadDashboard() {
  try {
    const url = `/api/air-quality?city=${encodeURIComponent(state.city)}&lat=${state.lat}&lon=${state.lon}&profile=${encodeURIComponent(state.profile)}&hours=${state.hours}`;
    const data = await apiGet(url);
    state.data = data;
    renderDashboard(data);
    runSimulation();
  } catch (err) {
    console.error(err);
    showToast('Could not load telemetry. Check server connection.');
  }
}

function renderDashboard(data) {
  const { location, source_mode, aqi, weather, pollutants, sources, health, forecast, profiles } = data;

  // Dynamic ambient glow matching AQI severity
  document.documentElement.style.setProperty('--aqi-glow', aqi.category.bg || 'rgba(56, 189, 248, 0.18)');

  document.getElementById('sourceModeBadge').textContent = source_mode;
  document.getElementById('currentCityTitle').textContent = location.name;
  document.getElementById('currentCoords').textContent = `${Number(location.lat).toFixed(2)}°, ${Number(location.lon).toFixed(2)}°`;

  const pill = document.getElementById('aqiCategoryPill');
  pill.textContent = aqi.category.level;
  pill.style.color = aqi.category.color;
  pill.style.background = aqi.category.bg;

  window.AirCharts.renderAqiGauge(document.getElementById('aqiGaugeSvg'), aqi.aqi, aqi.category.color, aqi.category.level);

  document.getElementById('aqiSummaryText').textContent = aqi.category.summary;
  document.getElementById('dominantPollutantVal').textContent = aqi.dominant_label;
  document.getElementById('heroSafeMinsVal').textContent = `${health.safe_outdoor_minutes} min`;
  document.getElementById('heroCigVal').textContent = `${health.cigarette_equivalent_24h} cig/day`;

  document.getElementById('wxTemp').textContent = `${weather.temperature}°C`;
  document.getElementById('wxHumidity').textContent = `${weather.humidity}%`;
  document.getElementById('wxWind').textContent = `${weather.wind_speed} km/h`;
  document.getElementById('wxUv').textContent = `${weather.uv_index}`;

  // Alert Banner
  const alertBanner = document.getElementById('alertBanner');
  if (data.alert_triggered) {
    document.getElementById('alertBannerMsg').textContent =
      `${location.name} AQI is ${aqi.aqi} (${aqi.category.level}), exceeding your alert threshold of ${data.alert_threshold}.`;
    alertBanner.classList.remove('hidden');
  } else {
    alertBanner.classList.add('hidden');
  }

  // Pollution Source Attribution
  const srcList = document.getElementById('sourcesList');
  srcList.innerHTML = sources
    .map(
      (s) => `
      <div>
        <div class="source-row-top">
          <strong>${s.source}</strong>
          <span>${s.share_pct}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${s.share_pct}%; background:${s.color}"></div>
        </div>
        <div class="source-ev">${s.evidence}</div>
      </div>`
    )
    .join('');
  const topSrc = sources[0];
  document.getElementById('sourceTakeaway').innerHTML = topSrc
    ? `<strong>Primary Local Driver:</strong> ${topSrc.source} (${topSrc.share_pct}%) — ${topSrc.evidence}.`
    : '';

  // Pollutant Grid
  const pGrid = document.getElementById('pollutantGrid');
  pGrid.innerHTML = pollutants
    .map((p) => {
      const badgeColor = p.sub_aqi <= 50 ? '#10b981' : p.sub_aqi <= 100 ? '#eab308' : p.sub_aqi <= 150 ? '#f97316' : '#ef4444';
      const isSelected = state.selectedPollutant === p.key;
      return `
        <div class="pollutant-card ${isSelected ? 'selected' : ''}" data-key="${p.key}">
          <div class="p-head">
            <span class="p-name">${p.name}</span>
            <span class="p-sub-badge" style="color:${badgeColor}; background:rgba(148,163,184,0.14)">AQI ${p.sub_aqi}</span>
          </div>
          <div class="p-val">${p.value} <span class="p-unit">${p.unit}</span></div>
          <div class="p-full">${p.full_name}</div>
        </div>
      `;
    })
    .join('');

  pGrid.querySelectorAll('.pollutant-card').forEach((card) => {
    card.addEventListener('click', () => {
      const key = card.dataset.key;
      state.selectedPollutant = state.selectedPollutant === key ? null : key;
      renderPollutantDetail(pollutants.find((x) => x.key === state.selectedPollutant));
      pGrid.querySelectorAll('.pollutant-card').forEach((c) => c.classList.toggle('selected', c.dataset.key === state.selectedPollutant));
    });
  });

  // Forecast Chart & KPIs
  document.getElementById('mlModelBadge').textContent = forecast.model_name;
  document.getElementById('forecastKpis').innerHTML = `
    <div class="kpi-box"><span>Forecast Trend</span><strong>${forecast.summary.trend}</strong></div>
    <div class="kpi-box"><span>Best Outdoor Window</span><strong>${forecast.summary.best_outdoor_window.hour_label} (AQI ${forecast.summary.best_outdoor_window.aqi})</strong></div>
    <div class="kpi-box"><span>Peak Risk Window</span><strong>${forecast.summary.peak_pollution_window.hour_label} (AQI ${forecast.summary.peak_pollution_window.aqi})</strong></div>
    <div class="kpi-box"><span>Model Fit / Confidence</span><strong>R² ${forecast.metrics.r2_score} · ${forecast.metrics.confidence_pct}%</strong></div>
  `;
  window.AirCharts.renderForecastChart(
    document.getElementById('forecastSvg'),
    document.getElementById('forecastTooltip'),
    forecast.points
  );

  // Profiles & Health Advisor
  renderProfiles(profiles);
  renderHealthAdvisor(health);
  renderEncyclopedia(pollutants);
}

function renderPollutantDetail(p) {
  const drawer = document.getElementById('pollutantDetailPanel');
  if (!p) {
    drawer.classList.add('hidden');
    return;
  }
  drawer.classList.remove('hidden');
  drawer.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
      <strong>${p.name} — ${p.full_name} (${p.value} ${p.unit})</strong>
      <span class="muted">WHO 24h Guideline: ${p.who_guideline}</span>
    </div>
    <p style="font-size:0.88rem;margin-bottom:4px"><strong>Common Origins:</strong> ${p.origin}</p>
    <p style="font-size:0.88rem"><strong>Health Impact:</strong> ${p.impact}</p>
  `;
}

function renderProfiles(profiles) {
  const sel = document.getElementById('sidebarProfileSelect');
  sel.innerHTML = Object.entries(profiles)
    .map(([k, v]) => `<option value="${k}" ${k === state.profile ? 'selected' : ''}>${v.label}</option>`)
    .join('');

  const pills = document.getElementById('healthProfilePills');
  pills.innerHTML = Object.entries(profiles)
    .map(
      ([k, v]) =>
        `<button class="profile-pill ${k === state.profile ? 'active' : ''}" data-profile="${k}">${v.label}</button>`
    )
    .join('');

  pills.querySelectorAll('.profile-pill').forEach((btn) => {
    btn.addEventListener('click', () => changeProfile(btn.dataset.profile));
  });
}

function renderHealthAdvisor(health) {
  document.getElementById('healthAdvisorBox').innerHTML = `
    <div class="hero-stat-pills">
      <div class="mini-stat"><span class="mini-label">Risk Tier</span><strong>${health.risk_tier} (${health.risk_score}/100)</strong></div>
      <div class="mini-stat"><span class="mini-label">Safe Outdoor</span><strong>${health.safe_outdoor_minutes} min</strong></div>
      <div class="mini-stat"><span class="mini-label">Mask Advice</span><strong>${health.mask_recommendation}</strong></div>
    </div>
    <p style="font-size:0.9rem"><strong>Activity Guidance:</strong> ${health.exercise_advice}</p>
    <ul class="checklist">
      ${health.action_checklist.map((item) => `<li>✓ ${item}</li>`).join('')}
    </ul>
  `;
}

function renderEncyclopedia(pollutants) {
  const grid = document.getElementById('encyclopediaGrid');
  grid.innerHTML = pollutants
    .map(
      (p) => `
      <div class="ency-card">
        <div style="display:flex;justify-content:space-between;margin-bottom:4px">
          <strong>${p.name}</strong>
          <span class="muted">${p.who_guideline}</span>
        </div>
        <div class="muted" style="margin-bottom:6px">${p.full_name}</div>
        <p style="margin-bottom:5px"><strong>Source:</strong> ${p.origin}</p>
        <p><strong>Impact:</strong> ${p.impact}</p>
      </div>
    `
    )
    .join('');
}

function initAqiScaleExplorer() {
  const bar = document.getElementById('aqiScaleExplorer');
  const info = document.getElementById('aqiScaleInfo');
  const selectTier = (idx) => {
    const t = AQI_SCALE_TIERS[idx];
    bar.querySelectorAll('.scale-seg').forEach((el, i) => el.classList.toggle('active', i === idx));
    info.innerHTML = `<strong style="color:${t.color}">${t.level} (AQI ${t.range}):</strong> ${t.desc}`;
  };
  bar.innerHTML = AQI_SCALE_TIERS.map(
    (t, i) => `<button class="scale-seg" style="background:${t.color}" data-idx="${i}">${t.range}<br/>${t.level}</button>`
  ).join('');
  bar.querySelectorAll('.scale-seg').forEach((b) =>
    b.addEventListener('click', () => selectTier(Number(b.dataset.idx)))
  );
  selectTier(0);
}

async function runSimulation() {
  const traffic = Number(document.getElementById('simTraffic').value);
  const industry = Number(document.getElementById('simIndustry').value);
  const wind = Number(document.getElementById('simWind').value);
  const green = Number(document.getElementById('simGreen').value);

  document.getElementById('lblTraffic').textContent = `${traffic > 0 ? '+' : ''}${traffic}%`;
  document.getElementById('lblIndustry').textContent = `${industry > 0 ? '+' : ''}${industry}%`;
  document.getElementById('lblWind').textContent = `${wind > 0 ? '+' : ''}${wind} km/h`;
  document.getElementById('lblGreen').textContent = `+${green}%`;

  try {
    const res = await apiPost('/api/simulate', {
      city: state.city,
      lat: state.lat,
      lon: state.lon,
      profile: state.profile,
      traffic_delta_pct: traffic,
      industrial_delta_pct: industry,
      wind_delta_kmh: wind,
      green_cover_pct: green,
    });
    document.getElementById('simBaseAqi').textContent = res.baseline_aqi;
    const newEl = document.getElementById('simNewAqi');
    newEl.textContent = res.simulated_aqi;
    newEl.style.color = res.simulated_category.color;

    const delta = res.aqi_delta;
    const deltaEl = document.getElementById('simDeltaBadge');
    deltaEl.textContent =
      delta === 0
        ? 'Baseline conditions (0 AQI change)'
        : `${delta > 0 ? '+' : ''}${delta} AQI points (${res.simulated_category.level})`;
    deltaEl.style.color = delta <= 0 ? '#10b981' : '#ef4444';

    document.getElementById('simHealthImpact').textContent =
      `Simulated safe outdoor time: ${res.simulated_health.safe_outdoor_minutes} min · Wind: ${res.wind_speed_simulated} km/h`;
  } catch (err) {
    console.error(err);
  }
}

async function loadSavedLocations() {
  const res = await apiGet('/api/locations');
  state.savedLocations = res.locations || [];
  const chips = document.getElementById('savedCityChips');
  chips.innerHTML = state.savedLocations
    .map(
      (loc) =>
        `<button class="city-chip ${loc.name.toLowerCase() === state.city.toLowerCase() ? 'active' : ''}" data-city="${loc.name}" data-lat="${loc.lat}" data-lon="${loc.lon}">${loc.name}</button>`
    )
    .join('');

  chips.querySelectorAll('.city-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      selectCity(chip.dataset.city, Number(chip.dataset.lat), Number(chip.dataset.lon));
    });
  });

  const manage = document.getElementById('savedLocationsManage');
  manage.innerHTML = state.savedLocations
    .map(
      (loc) => `
      <div class="saved-row">
        <span><strong>${loc.name}</strong> <span class="muted">${loc.country || ''}</span></span>
        <button class="btn-chip" data-del-id="${loc.id}">Remove</button>
      </div>`
    )
    .join('');
  manage.querySelectorAll('[data-del-id]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      await fetch(`/api/locations?id=${btn.dataset.delId}`, { method: 'DELETE' });
      await loadSavedLocations();
      loadComparison();
      showToast('City removed from saved list');
    });
  });
}

async function loadComparison() {
  const wrap = document.getElementById('compareChartWrap');
  try {
    const res = await apiGet('/api/compare');
    const maxAqi = Math.max(150, ...res.cities.map((c) => c.aqi));
    wrap.innerHTML = res.cities
      .map(
        (c) => `
        <div class="compare-item" data-city="${c.name}" data-lat="${c.lat}" data-lon="${c.lon}">
          <div><strong>${c.name}</strong><div class="muted" style="font-size:0.74rem">${c.dominant}</div></div>
          <div class="progress-track" style="height:12px">
            <div class="progress-fill" style="width:${Math.min(100, (c.aqi / maxAqi) * 100)}%; background:${c.color}"></div>
          </div>
          <div style="text-align:right"><strong style="color:${c.color}">${c.aqi}</strong> <span class="muted" style="font-size:0.74rem">AQI</span></div>
        </div>`
      )
      .join('');
    wrap.querySelectorAll('.compare-item').forEach((item) => {
      item.addEventListener('click', () => {
        selectCity(item.dataset.city, Number(item.dataset.lat), Number(item.dataset.lon));
      });
    });
  } catch (err) {
    wrap.innerHTML = '<p class="muted">Comparison unavailable offline.</p>';
  }
}

async function loadHealthLogs() {
  const res = await apiGet('/api/health-logs');
  const list = document.getElementById('healthLogsList');
  if (!res.logs.length) {
    list.innerHTML = '<p class="muted">No exposure logs yet. Log your first daily check-in above.</p>';
    return;
  }
  list.innerHTML = res.logs
    .map(
      (l) => `
      <div class="log-entry">
        <div class="log-top"><span>${l.city} (AQI ${l.aqi}) · ${l.exposure_minutes} min</span><span class="muted">${l.created_at.replace('T', ' ')}</span></div>
        <div>Symptoms: <strong>${l.symptoms}</strong> ${l.notes ? `— ${l.notes}` : ''}</div>
      </div>`
    )
    .join('');
}

async function loadCommunityReports() {
  const res = await apiGet('/api/reports');
  const list = document.getElementById('communityReportsList');
  list.innerHTML = res.reports
    .map(
      (r) => `
      <div class="log-entry">
        <div class="log-top"><span>${r.city} · ${r.area}</span><span class="muted">${r.severity} · ${r.category}</span></div>
        <div>${r.description}</div>
      </div>`
    )
    .join('');
}

async function selectCity(name, lat, lon) {
  state.city = name;
  state.lat = lat;
  state.lon = lon;
  document.getElementById('searchResults').classList.add('hidden');
  document.getElementById('citySearchInput').value = '';
  document.querySelectorAll('.city-chip').forEach((c) => {
    c.classList.toggle('active', c.dataset.city.toLowerCase() === name.toLowerCase());
  });
  await apiPost('/api/preferences', { default_city: name, default_lat: lat, default_lon: lon });
  await loadDashboard();
}

async function changeProfile(profileKey) {
  state.profile = profileKey;
  await apiPost('/api/preferences', { health_profile: profileKey });
  await loadDashboard();
  showToast('Health profile updated');
}

function setupEventListeners() {
  document.querySelectorAll('.nav-btn, .mnav-btn').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  document.getElementById('sidebarProfileSelect').addEventListener('change', (e) => {
    changeProfile(e.target.value);
  });

  // Search autocomplete
  const searchInput = document.getElementById('citySearchInput');
  const dropdown = document.getElementById('searchResults');
  let searchTimer;
  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimer);
    const q = searchInput.value.trim();
    if (!q) {
      dropdown.classList.add('hidden');
      return;
    }
    searchTimer = setTimeout(async () => {
      const res = await apiGet(`/api/cities?q=${encodeURIComponent(q)}`);
      dropdown.innerHTML = res.cities
        .map(
          (c) =>
            `<button class="search-item" data-name="${c.name}" data-lat="${c.lat}" data-lon="${c.lon}"><span>${c.name}</span><span class="muted">${c.country || ''}</span></button>`
        )
        .join('');
      dropdown.classList.remove('hidden');
      dropdown.querySelectorAll('.search-item').forEach((item) => {
        item.addEventListener('click', () => {
          selectCity(item.dataset.name, Number(item.dataset.lat), Number(item.dataset.lon));
        });
      });
    }, 260);
  });

  // GPS Locator
  document.getElementById('gpsBtn').addEventListener('click', () => {
    if (!navigator.geolocation) {
      showToast('GPS not supported in this browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        selectCity('My GPS Location', pos.coords.latitude, pos.coords.longitude);
        showToast('Updated to your GPS coordinates');
      },
      () => showToast('Location permission denied; keeping current city.')
    );
  });

  // Save current city
  document.getElementById('saveCityBtn').addEventListener('click', async () => {
    await apiPost('/api/locations', { name: state.city, country: '', lat: state.lat, lon: state.lon });
    await loadSavedLocations();
    loadComparison();
    showToast(`Saved ${state.city}`);
  });

  // Mobile preview toggle (Desktop evaluator view)
  document.getElementById('mobilePreviewBtn').addEventListener('click', () => {
    const shell = document.getElementById('appRoot');
    const active = shell.classList.toggle('mobile-preview');
    document.getElementById('mobilePreviewLabel').textContent = active ? 'Desktop View' : 'Mobile View';
  });

  // Light / Dark theme toggle
  document.getElementById('themeToggleBtn').addEventListener('click', () => {
    const html = document.documentElement;
    const next = html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
  });

  // Horizon 24h / 72h toggle
  document.querySelectorAll('#horizonControl .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.hours = Number(btn.dataset.hours);
      document.querySelectorAll('#horizonControl .seg-btn').forEach((b) => b.classList.toggle('active', b === btn));
      loadDashboard();
    });
  });

  // Simulator sliders
  ['simTraffic', 'simIndustry', 'simWind', 'simGreen'].forEach((id) => {
    document.getElementById(id).addEventListener('input', runSimulation);
  });
  document.getElementById('resetSimBtn').addEventListener('click', () => {
    document.getElementById('simTraffic').value = 0;
    document.getElementById('simIndustry').value = 0;
    document.getElementById('simWind').value = 0;
    document.getElementById('simGreen').value = 0;
    runSimulation();
  });

  document.getElementById('refreshCompareBtn').addEventListener('click', loadComparison);
  document.getElementById('dismissAlertBtn').addEventListener('click', () => {
    document.getElementById('alertBanner').classList.add('hidden');
  });

  // Health Log form
  document.getElementById('healthLogForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    await apiPost('/api/health-logs', {
      city: state.city,
      aqi: state.data?.aqi?.aqi || 50,
      exposure_minutes: Number(document.getElementById('logMinutes').value),
      symptoms: document.getElementById('logSymptoms').value,
      notes: document.getElementById('logNotes').value,
    });
    document.getElementById('logNotes').value = '';
    await loadHealthLogs();
    showToast('Health check-in saved');
  });

  // Alert Threshold settings
  const thrInput = document.getElementById('alertThresholdInput');
  thrInput.addEventListener('input', () => {
    document.getElementById('thresholdValLabel').textContent = thrInput.value;
  });
  document.getElementById('alertSettingsForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    await apiPost('/api/preferences', { alert_threshold: Number(thrInput.value) });
    await loadDashboard();
    showToast(`Alert threshold set to AQI ${thrInput.value}`);
  });

  document.getElementById('enablePushBtn').addEventListener('click', async () => {
    if (!('Notification' in window)) {
      showToast('Browser notifications unsupported here.');
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm === 'granted') {
      new Notification('AirAware Alerts Active', {
        body: `Monitoring ${state.city} (Current AQI: ${state.data?.aqi?.aqi ?? '--'})`,
      });
    } else {
      showToast('Notification permission not granted.');
    }
  });

  // Community Report form
  document.getElementById('reportForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    await apiPost('/api/reports', {
      city: state.city,
      area: document.getElementById('reportArea').value,
      category: document.getElementById('reportCategory').value,
      severity: document.getElementById('reportSeverity').value,
      description: document.getElementById('reportDesc').value,
    });
    document.getElementById('reportArea').value = '';
    document.getElementById('reportDesc').value = '';
    await loadCommunityReports();
    showToast('Community pollution report submitted');
  });

  // PWA Install prompt
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    state.deferredInstallPrompt = e;
    document.getElementById('installPwaBtn').classList.remove('hidden');
  });
  document.getElementById('installPwaBtn').addEventListener('click', async () => {
    if (!state.deferredInstallPrompt) return;
    state.deferredInstallPrompt.prompt();
    await state.deferredInstallPrompt.userChoice;
    state.deferredInstallPrompt = null;
    document.getElementById('installPwaBtn').classList.add('hidden');
  });
}

async function bootstrap() {
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});
  }
  initAqiScaleExplorer();
  setupEventListeners();

  try {
    const prefRes = await apiGet('/api/preferences');
    const prefs = prefRes.preferences || {};
    state.preferences = prefs;
    state.city = prefs.default_city || 'Pune';
    state.lat = prefs.default_lat || 18.5204;
    state.lon = prefs.default_lon || 73.8567;
    state.profile = prefs.health_profile || 'general';
    const thr = prefs.alert_threshold || 100;
    document.getElementById('alertThresholdInput').value = thr;
    document.getElementById('thresholdValLabel').textContent = thr;
  } catch (err) {
    console.warn('Using default preferences');
  }

  await Promise.all([
    loadSavedLocations(),
    loadDashboard(),
    loadComparison(),
    loadHealthLogs(),
    loadCommunityReports(),
  ]);
}

document.addEventListener('DOMContentLoaded', bootstrap);
