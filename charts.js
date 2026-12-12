/**
 * AirAware SVG Charting Utilities (Zero external dependencies)
 */

window.AirCharts = {
  renderAqiGauge(svgEl, aqi, color, level) {
    if (!svgEl) return;
    const clamped = Math.max(0, Math.min(350, Number(aqi) || 0));
    const pct = clamped / 300;
    const cx = 110;
    const cy = 110;
    const r = 82;
    const startAngle = Math.PI; // 180 deg (left)
    const endAngle = 2 * Math.PI; // 360 deg (right)
    const curAngle = startAngle + Math.min(1, pct) * Math.PI;

    const polar = (ang) => ({
      x: cx + r * Math.cos(ang),
      y: cy + r * Math.sin(ang),
    });

    const pStart = polar(startAngle);
    const pEnd = polar(endAngle);
    const pCur = polar(curAngle);
    const largeArc = 0;

    svgEl.innerHTML = `
      <defs>
        <linearGradient id="gaugeTrackGrad" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#10b981" />
          <stop offset="33%" stop-color="#eab308" />
          <stop offset="66%" stop-color="#f97316" />
          <stop offset="100%" stop-color="#ef4444" />
        </linearGradient>
      </defs>
      <path d="M ${pStart.x} ${pStart.y} A ${r} ${r} 0 1 1 ${pEnd.x} ${pEnd.y}"
            fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="16" stroke-linecap="round" />
      <path d="M ${pStart.x} ${pStart.y} A ${r} ${r} 0 ${largeArc} 1 ${pCur.x} ${pCur.y}"
            fill="none" stroke="${color}" stroke-width="16" stroke-linecap="round" />
      <circle cx="${pCur.x}" cy="${pCur.y}" r="7" fill="#ffffff" stroke="${color}" stroke-width="4" />
      <text x="${cx}" y="${cy - 18}" text-anchor="middle" font-size="40" font-weight="800" fill="currentColor">${aqi}</text>
      <text x="${cx}" y="${cy + 4}" text-anchor="middle" font-size="12" font-weight="700" fill="${color}">US AQI</text>
      <text x="26" y="132" font-size="10" fill="#94a3b8">0</text>
      <text x="180" y="132" font-size="10" fill="#94a3b8">300+</text>
    `;
  },

  renderForecastChart(svgEl, tooltipEl, points) {
    if (!svgEl || !points || !points.length) return;
    const W = 840;
    const H = 300;
    const padL = 48;
    const padR = 20;
    const padT = 22;
    const padB = 38;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const maxAqi = Math.max(120, ...points.map((p) => Number(p.aqi_high || p.aqi) + 15));
    const minAqi = 0;

    const xAt = (i) => padL + (i / Math.max(1, points.length - 1)) * plotW;
    const yAt = (val) => padT + plotH - ((val - minAqi) / (maxAqi - minAqi)) * plotH;

    // Confidence band polygon
    const upperPts = points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.aqi_high).toFixed(1)}`);
    const lowerPts = [...points]
      .reverse()
      .map((p, ri) => {
        const i = points.length - 1 - ri;
        return `${xAt(i).toFixed(1)},${yAt(p.aqi_low).toFixed(1)}`;
      });
    const bandPath = `M ${upperPts.join(' L ')} L ${lowerPts.join(' L ')} Z`;

    const linePath = points
      .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(p.aqi).toFixed(1)}`)
      .join(' ');

    // Horizontal reference grid lines
    const gridVals = [0, 50, 100, 150, 200].filter((v) => v <= maxAqi);
    const gridSvg = gridVals
      .map((v) => {
        const y = yAt(v).toFixed(1);
        return `
          <line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="rgba(148,163,184,0.16)" stroke-dasharray="4 4" />
          <text x="${padL - 8}" y="${Number(y) + 4}" text-anchor="end" font-size="11" fill="#94a3b8">${v}</text>
        `;
      })
      .join('');

    // X-axis tick labels (roughly 6-8 labels)
    const step = Math.max(1, Math.floor(points.length / 7));
    const xLabels = points
      .map((p, i) => {
        if (i % step !== 0 && i !== points.length - 1) return '';
        return `<text x="${xAt(i).toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="#94a3b8">${p.time_label}</text>`;
      })
      .join('');

    const dots = points
      .map(
        (p, i) => `
        <circle class="fc-dot" data-idx="${i}" cx="${xAt(i).toFixed(1)}" cy="${yAt(p.aqi).toFixed(1)}"
                r="${points.length > 30 ? 3.5 : 4.5}" fill="${p.color}" stroke="#0f172a" stroke-width="1.5" style="cursor:pointer" />
      `
      )
      .join('');

    svgEl.innerHTML = `
      ${gridSvg}
      <path d="${bandPath}" fill="rgba(56, 189, 248, 0.16)" />
      <path d="${linePath}" fill="none" stroke="#38bdf8" stroke-width="3" stroke-linejoin="round" />
      ${xLabels}
      ${dots}
    `;

    svgEl.querySelectorAll('.fc-dot').forEach((dot) => {
      const showTip = () => {
        const idx = Number(dot.getAttribute('data-idx'));
        const pt = points[idx];
        if (!pt || !tooltipEl) return;
        tooltipEl.innerHTML = `
          <div><strong>${pt.time_label}</strong> · <span style="color:${pt.color}">${pt.category}</span></div>
          <div>Predicted AQI: <strong>${pt.aqi}</strong> (${pt.aqi_low}–${pt.aqi_high})</div>
          <div>PM2.5: <strong>${pt.pm2_5} µg/m³</strong> · O₃: <strong>${pt.o3} µg/m³</strong></div>
          <div>Wind: ${pt.wind_speed} km/h · Temp: ${pt.temperature}°C</div>
        `;
        tooltipEl.classList.remove('hidden');
      };
      dot.addEventListener('mouseenter', showTip);
      dot.addEventListener('click', showTip);
    });
  },
};
