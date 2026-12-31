(() => {
  const monitor = document.querySelector('[data-live-monitor]');
  const canvas = document.getElementById('traffic-chart');
  const source = document.getElementById('dashboard-history');
  if (!monitor || !canvas || !source) return;

  let points = JSON.parse(source.textContent || '[]');
  let rangeName = 'live';
  let loadedRange = 'live';
  let chartMetric = 'traffic';
  let requestSerial = 0;
  const context = canvas.getContext('2d');
  const empty = monitor.querySelector('[data-chart-empty]');
  const state = monitor.querySelector('[data-chart-state]');
  const yAxis = [...monitor.querySelectorAll('[data-chart-y]')];
  const xAxis = [...monitor.querySelectorAll('[data-chart-x]')];
  const legend = monitor.querySelector('[data-chart-legend]');
  const rangeLabels = { live: '2 часа', '24h': '24 часа', '7d': '7 дней', '30d': '30 дней' };

  const formatRate = (value, compact = false) => {
    if (!Number.isFinite(value)) return '—';
    const rate = value;
    if (rate >= 1_000_000_000) return `${(rate / 1_000_000_000).toFixed(compact ? 1 : 2)} ${compact ? 'Г' : 'Гбит/с'}`;
    if (rate >= 1_000_000) return `${(rate / 1_000_000).toFixed(compact ? 1 : 2)} ${compact ? 'М' : 'Мбит/с'}`;
    if (rate >= 1_000) return `${(rate / 1_000).toFixed(compact ? 0 : 1)} ${compact ? 'к' : 'кбит/с'}`;
    return `${Math.round(rate)}${compact ? '' : ' бит/с'}`;
  };

  const niceMaximum = (value) => {
    if (!Number.isFinite(value) || value <= 0) return 1;
    const exponent = Math.floor(Math.log10(value));
    const magnitude = 10 ** exponent;
    const fraction = value / magnitude;
    const rounded = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
    return rounded * magnitude;
  };

  const metricSeries = () => {
    if (chartMetric === 'load') return [{ label: 'Нагрузка', key: 'load_1m', color: '#f2ae4a' }];
    if (chartMetric === 'memory') return [{ label: 'Память', key: 'memory_percent', color: '#63df9b' }];
    if (chartMetric === 'temperature') return [{ label: 'Температура', key: 'temperature_celsius', color: '#f2ae4a' }];
    if (chartMetric === 'storage') return [{ label: 'Накопитель', key: 'storage_percent', color: '#6ea8ff' }];
    if (chartMetric === 'clients') return [{ label: 'Клиенты', key: 'client_count', color: '#42d3e8' }];
    const light = document.documentElement.dataset.theme === 'light';
    return [
      { label: 'Приём', key: 'rx_bps', color: light ? '#1166cf' : '#69adff' },
      { label: 'Передача', key: 'tx_bps', color: light ? '#00867c' : '#4ad7bf' },
    ];
  };

  const formatMetric = (value, compact = false) => {
    const numeric = Number(value) || 0;
    if (chartMetric === 'traffic') return formatRate(numeric, compact);
    if (chartMetric === 'memory' || chartMetric === 'storage') return `${Math.round(numeric)}%`;
    if (chartMetric === 'temperature') return `${numeric.toFixed(1)} °C`;
    if (chartMetric === 'clients') return `${Math.round(numeric)}`;
    return numeric.toFixed(compact ? 1 : 2);
  };

  const formatTime = (value, range = loadedRange) => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    if (range === 'live' || range === '24h') {
      return date.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
    }
    return date.toLocaleDateString('ru-RU', { day: '2-digit', month: 'short' });
  };

  const formatCoverageTime = (value) => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    return date.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  };

  const drawLine = (items, key, color, width, height, maximum, ctx = context) => {
    ctx.beginPath();
    let connected = false;
    items.forEach((point, index) => {
      if (point[key] == null || !Number.isFinite(Number(point[key]))) {
        connected = false;
        return;
      }
      const x = (index / Math.max(1, items.length - 1)) * width;
      const y = height - (Number(point[key]) / maximum) * height;
      if (connected) ctx.lineTo(x, y); else ctx.moveTo(x, y);
      connected = true;
    });
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.stroke();
    if (key === 'rx_bps' && items.every(item => Number.isFinite(item[key]))) {
      ctx.lineTo(width, height);
      ctx.lineTo(0, height);
      const fill = ctx.createLinearGradient(0, 0, 0, height);
      fill.addColorStop(0, color + '42');
      fill.addColorStop(1, color + '04');
      ctx.fillStyle = fill;
      ctx.fill();
    }
  };

  const renderTrends = () => {
    document.querySelectorAll('[data-trend]').forEach(plot => {
      const key = plot.dataset.trend;
      const values = points.map(p => p[key]).filter(Number.isFinite);
      const latest = points.at(-1)?.[key];
      plot.parentElement.querySelector('[data-value]').textContent =
        Number.isFinite(latest) ? Math.round(latest * 10) / 10 + ' ' + plot.dataset.unit : 'Нет данных';
      const period = plot.parentElement.querySelector('[data-period]');
      const width = plot.clientWidth;
      const height = plot.clientHeight;
      const scale = window.devicePixelRatio || 1;
      plot.width = width * scale;
      plot.height = height * scale;
      if (values.length < 2) {
        period.textContent = 'Недостаточно измерений';
        return;
      }
      const ctx = plot.getContext('2d');
      ctx.scale(scale, scale);
      const maximum = key === 'memory_percent' ? 100 : Math.max(1, ...values) * 1.15;
      drawLine(points, key, getComputedStyle(plot).color, width, height, maximum, ctx);
      period.textContent = formatTime(points[0].created_at) + ' – ' + formatTime(points.at(-1).created_at);
    });
  };

  let hiddenSeries = null;
  const tip = document.createElement('div');
  tip.className = 'chart-tooltip';
  tip.hidden = true;
  canvas.after(tip);
  canvas.onpointermove = canvas.onpointerdown = event => {
    if (points.length < 2) return;
    const rect = canvas.getBoundingClientRect();
    const fraction = (event.clientX - rect.left) / rect.width;
    const point = points[Math.round(fraction * (points.length - 1))];
    if (!point) return;
    tip.hidden = false;
    tip.style.left = fraction < .5 ? 'auto' : '6px';
    tip.style.right = fraction < .5 ? '6px' : 'auto';
    tip.textContent = [formatCoverageTime(point.created_at), ...metricSeries()
      .filter(item => item.key !== hiddenSeries)
      .map(item => item.label + ': ' + (point[item.key] == null ? '—' : formatMetric(point[item.key])))].join(' · ');
  };
  canvas.onpointerleave = () => { tip.hidden = true; };

  const renderChart = () => {
    tip.hidden = true;
    renderTrends();
    const items = points;
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.max(1, window.devicePixelRatio || 1);
    const width = Math.max(240, Math.round(rect.width));
    const height = Math.max(150, Math.round(rect.height));
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    const allSeries = metricSeries();
    const hasData = item => items.some(point => Number.isFinite(point[item.key]));
    const available = allSeries.some(hasData);
    empty.hidden = items.length >= 2 && available;
    if (!empty.hidden) {
      empty.textContent = available ? 'Накопление данных…' : 'Нет данных за период';
      legend.replaceChildren();
      for (const label of [...xAxis, ...yAxis]) label.textContent = '';
      return;
    }

    if (!allSeries.some(item => item.key !== hiddenSeries && hasData(item))) hiddenSeries = null;
    const series = allSeries.filter(item => item.key !== hiddenSeries);
    const observedMaximum = Math.max(0, ...items.flatMap((point) => series.map((item) => Number(point[item.key]) || 0)));
    const maximum = chartMetric === 'memory' || chartMetric === 'storage' ? 100 : niceMaximum(observedMaximum);
    context.strokeStyle = 'rgba(133, 157, 184, .18)';
    context.lineWidth = 1;
    for (let row = 0; row < 4; row += 1) {
      const y = row * (height / 3);
      context.beginPath(); context.moveTo(0, y); context.lineTo(width, y); context.stroke();
    }
    for (let column = 0; column < 3; column += 1) {
      const x = column * (width / 2);
      context.beginPath(); context.moveTo(x, 0); context.lineTo(x, height); context.stroke();
    }
    series.forEach((item) => drawLine(items, item.key, item.color, width, height, maximum));

    yAxis.forEach((label, index) => { label.textContent = formatMetric(maximum * (3 - index) / 3, true); });
    const timePoints = [items[0], items[Math.floor(items.length / 2)], items[items.length - 1]];
    xAxis.forEach((label, index) => { label.textContent = formatTime(timePoints[index]?.created_at); });
    const focus = legend.contains(document.activeElement) && document.activeElement.dataset.series;
    legend.replaceChildren(...allSeries.map((item) => {
      const row = document.createElement(allSeries.length > 1 ? 'button' : 'span');
      if (allSeries.length > 1) {
        row.type = 'button';
        row.dataset.series = item.key;
        row.setAttribute('aria-pressed', String(hiddenSeries !== item.key));
        row.onclick = () => {
          hiddenSeries = hiddenSeries === item.key ? null : item.key;
          renderChart();
        };
      }
      const marker = document.createElement('i');
      const value = document.createElement('strong');
      marker.style.setProperty('--series-color', item.color);
      row.append(marker, `${item.label}: `);
      const last = items[items.length - 1]?.[item.key];
      value.textContent = last == null ? 'Нет данных' : formatMetric(last);
      row.append(value);
      return row;
    }));
    if (focus) legend.querySelector('[data-series="' + focus + '"]')?.focus({preventScroll:true});
  };

  const renderValues = () => {
    const last = points.at(-1);
    document.querySelector('[data-live-samples]').textContent = `${points.length} точек`;
    const coverage = document.querySelector('[data-chart-coverage]');
    if (coverage) coverage.textContent = last
      ? `${rangeLabels[loadedRange]} · ${formatCoverageTime(points[0].created_at)} — ${formatCoverageTime(last.created_at)}`
      : 'Нет данных за период';
    document.querySelector('[data-live-rx]').textContent = formatRate(last?.rx_bps);
    document.querySelector('[data-live-tx]').textContent = formatRate(last?.tx_bps);
    if (loadedRange !== 'live') return;
    const updated = document.querySelector('[data-live-updated]');
    const timestamp = Date.parse(last?.created_at);
    if (updated && Number.isFinite(timestamp)) {
      updated.textContent = Math.max(0, Math.floor((Date.now() - timestamp) / 1000)) + ' сек назад';
    }
    if (!last) return;
    document.querySelector('[data-live-load]').textContent = Number.isFinite(last.load_1m) ? last.load_1m.toFixed(2) : '—';
    document.querySelector('[data-live-clients]').textContent = last.client_count ?? '—';
    for (const [selector, value] of [['[data-live-memory]', last.memory_percent], ['[data-storage]', last.storage_percent]]) {
      const field = document.querySelector(selector);
      if (!field) continue;
      const available = Number.isFinite(value);
      field.textContent = available ? Math.round(value) + '%' : '—';
      const bar = field.parentElement.nextElementSibling;
      bar.hidden = !available;
      if (available) bar.value = value;
    }
  };

  const render = () => { renderValues(); renderChart(); };

  const loadRange = async (requestedRange) => {
    const serial = ++requestSerial;
    monitor.classList.add('is-chart-loading');
    monitor.setAttribute('aria-busy', 'true');
    if (state) state.textContent = `Загрузка: ${rangeLabels[requestedRange]}`;
    try {
      const response = await fetch(`${monitor.dataset.endpoint}?range=${encodeURIComponent(requestedRange)}`, { credentials: 'same-origin' });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (serial !== requestSerial) return;
      points = data.points || [];
      loadedRange = requestedRange;
      monitor.dataset.loadedRange = requestedRange;
      if (state) state.textContent = `Загружено: ${rangeLabels[loadedRange]}`;
      render();
    } catch (error) {
      if (serial !== requestSerial) return;
      rangeName = loadedRange;
      monitor.querySelectorAll('[data-chart-range]').forEach(item => item.classList.toggle('is-active', item.dataset.chartRange === loadedRange));
      if (state) state.textContent = `Не удалось загрузить ${rangeLabels[requestedRange]}`;
      throw error;
    } finally {
      if (serial === requestSerial) {
        monitor.classList.remove('is-chart-loading');
        monitor.removeAttribute('aria-busy');
      }
    }
  };

  monitor.querySelectorAll('[data-chart-range]').forEach((button) => {
    button.addEventListener('click', async () => {
      rangeName = button.dataset.chartRange || 'live';
      monitor.querySelectorAll('[data-chart-range]').forEach((item) => item.classList.toggle('is-active', item === button));
      try { await loadRange(rangeName); } catch (_) { /* Keep the last valid range and explain the error. */ }
    });
  });

  monitor.querySelectorAll('[data-chart-metric]').forEach((button) => {
    button.addEventListener('click', () => {
      chartMetric = button.dataset.chartMetric || 'traffic';
      monitor.querySelectorAll('[data-chart-metric]').forEach((item) => item.classList.toggle('is-active', item === button));
      renderChart();
    });
  });

  const poll = async () => {
    if (!document.hidden && rangeName === 'live') {
      try {
        await loadRange('live');
      } catch (_) {
        // The last valid snapshot remains visible while the connection recovers.
      }
    }
    window.setTimeout(poll, 30000);
  };

  window.addEventListener('wrtmonitor:telemetry', async () => {
    if (document.hidden || rangeName !== 'live') return;
    try {
      await loadRange('live');
    } catch (_) {
      // The fallback timer will retry after a transient disconnect.
    }
  });

  monitor.dataset.loadedRange = loadedRange;
  if (state) state.textContent = `Загружено: ${rangeLabels[loadedRange]}`;
  new ResizeObserver(renderChart).observe(canvas);
  new MutationObserver(renderChart).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  render();
  window.setTimeout(poll, 30000);
})();
