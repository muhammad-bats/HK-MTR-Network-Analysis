/* 00_core.js */
/* Shared core for the explorable figures: data, colours, sizing, and the maths (MTR.calc) re-derived in the browser.
   scripts/check_site.py calls MTR.calc at the study's defaults and compares the results with results_summary.json. */
window.MTR = (() => {
  const D = window.SITE_DATA;
  const n = D.stations.length;
  const names = D.stations.map(s => s.name);
  const idx = Object.fromEntries(names.map((s, i) => [s, i]));
  const css = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
  const col = () => ({
    accent: css('--c-accent'), blue: css('--c-blue'), green: css('--c-green'), purple: css('--c-purple'),
    context: css('--c-context'), faint: css('--c-faint'), ink: css('--ink'), muted: css('--muted'),
    hair: css('--hair'), hair2: css('--hair-strong'), card: css('--card'), canvas: css('--canvas'),
    accentText: css('--accent-text')
  });
  const CAT = c => [c.blue, c.accent, c.green, c.purple, c.ink, c.context];

  // ---------------------------------------------------------------- maths
  const calc = {};

  // line-expanded graph: (station, line) nodes; a closed station loses all its line-nodes
  const LG = D.line_graph;
  const V = LG.nodes.length;
  const nodeSt = LG.nodes.map(nd => nd[0]);
  const isAel = LG.nodes.map(nd => nd[1] === 'AEL');
  const adj = Array.from({ length: V }, () => []);
  LG.edges.forEach(([a, b, w]) => { adj[a].push([b, w]); adj[b].push([a, w]); });
  const stNodes = Array.from({ length: n }, () => []);
  nodeSt.forEach((s, i) => stNodes[s].push(i));
  const aelOnly = new Set(LG.ael_only);

  function dijkstra(sources, allowed) {
    const dist = new Float64Array(V).fill(Infinity), done = new Uint8Array(V);
    sources.forEach(s => { dist[s] = 0; });
    for (;;) {
      let u = -1, best = Infinity;
      for (let i = 0; i < V; i++) if (!done[i] && allowed[i] && dist[i] < best) { best = dist[i]; u = i; }
      if (u < 0) break;
      done[u] = 1;
      for (const [v, w] of adj[u]) if (allowed[v] && !done[v] && best + w < dist[v]) dist[v] = best + w;
    }
    return dist;
  }
  function stationRow(s, allowed) {
    const src = stNodes[s].filter(i => allowed[i]);
    const row = new Float64Array(n).fill(Infinity);
    if (!src.length) return row;
    const d = dijkstra(src, allowed);
    for (let t = 0; t < n; t++) for (const i of stNodes[t]) if (allowed[i] && d[i] < row[t]) row[t] = d[i];
    return row;
  }
  // all-pairs station times; trips that neither start nor end at an Airport-Express-only station never ride AEL track
  calc.times = (removed = new Set()) => {
    const keep = nodeSt.map(s => !removed.has(s));
    const keepNo = keep.map((k, i) => k && !isAel[i]);
    const T = [];
    for (let s = 0; s < n; s++) T.push(stationRow(s, keepNo));
    for (const a of aelOnly) {
      const r = stationRow(a, keep);
      for (let t = 0; t < n; t++) { T[a][t] = r[t]; T[t][a] = r[t]; }
    }
    for (let s = 0; s < n; s++) T[s][s] = removed.has(s) ? Infinity : 0;
    return T;
  };
  calc.efficiency = T => {
    let sum = 0;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (i !== j && isFinite(T[i][j]) && T[i][j] > 0) sum += 1 / T[i][j];
    return sum / (n * (n - 1));
  };
  let _T0 = null, _E0 = null;
  calc.T0 = () => (_T0 = _T0 || calc.times());
  calc.E0 = () => (_E0 = _E0 ?? calc.efficiency(calc.T0()));
  calc.closure = removed => {
    const T = calc.times(removed);
    return { T, lossPct: 100 * (calc.E0() - calc.efficiency(T)) / calc.E0(), pieces: calc.components(removed) };
  };
  // physical graph components after removing stations
  const padj = Array.from({ length: n }, () => []);
  D.edges.forEach(([u, v]) => { padj[u].push(v); padj[v].push(u); });
  calc.components = removed => {
    const seen = new Uint8Array(n); let c = 0;
    for (let s = 0; s < n; s++) {
      if (seen[s] || removed.has(s)) continue;
      c++; const st = [s]; seen[s] = 1;
      while (st.length) { const u = st.pop(); for (const v of padj[u]) if (!seen[v] && !removed.has(v)) { seen[v] = 1; st.push(v); } }
    }
    return c;
  };

  // PageRank by power iteration on the physical graph, W_ij = 1/t_ij, A = W D^-1
  const W = Array.from({ length: n }, () => new Float64Array(n));
  D.edges.forEach(([u, v, , w]) => { W[u][v] = w; W[v][u] = w; });
  const wdeg = W.map(r => r.reduce((a, b) => a + b, 0));
  const wsum = wdeg.reduce((a, b) => a + b, 0);
  calc.pi = wdeg.map(x => x / wsum);
  calc.W = W;
  calc.pagerank = (d, tol = 1e-12, maxIter = 2000) => {
    const colSum = new Float64Array(n);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) colSum[j] += W[i][j];
    let x = new Float64Array(n).fill(1 / n); const base = (1 - d) / n, hist = [];
    for (let it = 0; it < maxIter; it++) {
      const xn = new Float64Array(n);
      for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < n; j++) if (W[i][j]) s += W[i][j] / colSum[j] * x[j]; xn[i] = base + d * s; }
      let err = 0; for (let i = 0; i < n; i++) err += Math.abs(xn[i] - x[i]);
      hist.push(err); x = xn;
      if (err < tol) break;
    }
    return { x: Array.from(x), hist };
  };
  const ranks = a => {             // average ranks for ties (as scipy)
    const o = a.map((v, i) => [v, i]).sort((p, q) => p[0] - q[0]), r = new Array(a.length);
    for (let i = 0; i < o.length;) { let j = i; while (j + 1 < o.length && o[j + 1][0] === o[i][0]) j++;
      for (let k = i; k <= j; k++) r[o[k][1]] = (i + j) / 2 + 1; i = j + 1; }
    return r;
  };
  const pearson = (a, b) => {
    const m = a.length, ma = a.reduce((s, v) => s + v, 0) / m, mb = b.reduce((s, v) => s + v, 0) / m;
    let sab = 0, saa = 0, sbb = 0;
    for (let i = 0; i < m; i++) { sab += (a[i] - ma) * (b[i] - mb); saa += (a[i] - ma) ** 2; sbb += (b[i] - mb) ** 2; }
    return sab / Math.sqrt(saa * sbb);
  };
  calc.spearman = (a, b) => pearson(ranks(a), ranks(b));
  calc.rankDesc = a => { const r = ranks(a.map(v => -v)); return r; };

  // spectral partitions
  calc.cutLinks = labels => D.edges.reduce((c, [u, v]) => c + (labels[u] !== labels[v] ? 1 : 0), 0);
  calc.cutWeight = labels => D.edges.reduce((c, [u, v, , w]) => c + (labels[u] !== labels[v] ? w : 0), 0);
  calc.partition = (k, method) => D.spectral.labels[String(k)][method];
  let _Drail = null;
  calc.Drail = () => (_Drail = _Drail || calc.T0().map(r => r.map(v => Math.round(v * 100) / 100)));
  calc.silhouette = labels => {        // precomputed rail-time distances, as sklearn
    const Dm = calc.Drail(), k = Math.max(...labels) + 1;
    const size = new Array(k).fill(0); labels.forEach(l => size[l]++);
    let tot = 0;
    for (let i = 0; i < n; i++) {
      const sums = new Array(k).fill(0);
      for (let j = 0; j < n; j++) if (j !== i) sums[labels[j]] += Dm[i][j];
      const own = labels[i];
      if (size[own] <= 1) continue;
      const a = sums[own] / (size[own] - 1);
      let b = Infinity; for (let c = 0; c < k; c++) if (c !== own && size[c]) b = Math.min(b, sums[c] / size[c]);
      tot += (b - a) / Math.max(a, b);
    }
    return tot / n;
  };

  // statistics
  calc.mean = a => a.reduce((s, v) => s + v, 0) / a.length;
  calc.sd = a => { const m = calc.mean(a); return Math.sqrt(a.reduce((s, v) => s + (v - m) ** 2, 0) / (a.length - 1)); };
  calc.quantile = (a, p) => {                    // numpy 'linear'
    const s = [...a].sort((x, y) => x - y), pos = p * (s.length - 1), lo = Math.floor(pos), hi = Math.ceil(pos);
    return s[lo] + (s[hi] - s[lo]) * (pos - lo);
  };
  calc.kde = (grid, x, h, kernel) => grid.map(g => {
    let s = 0;
    for (const xi of x) { const u = (g - xi) / h;
      s += kernel === 'epanechnikov' ? (Math.abs(u) <= 1 ? 0.75 * (1 - u * u) : 0) : Math.exp(-0.5 * u * u) / Math.sqrt(2 * Math.PI); }
    return s / x.length / h;
  });
  calc.linspace = (a, b, m) => Array.from({ length: m }, (_, i) => a + (b - a) * i / (m - 1));
  calc.modes = (grid, f) => { const out = []; for (let i = 1; i < f.length - 1; i++) if (f[i] > f[i - 1] && f[i] > f[i + 1]) out.push(grid[i]); return out; };
  calc.normCdf = z => {                          // Abramowitz and Stegun 7.1.26
    const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z / 2);
    return z >= 0 ? (1 + y) / 2 : (1 - y) / 2;
  };
  calc.normPpf = p => {                          // Acklam's rational approximation
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
    const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
    const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
    const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    const q0 = Math.min(p, 1 - p);
    if (q0 < 0.02425) { const q = Math.sqrt(-2 * Math.log(q0));
      const z = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
      return p < 0.5 ? z : -z; }
    const q = p - 0.5, r = q * q;
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
  };

  // ---------------------------------------------------------------- drawing helpers
  const charts = [];
  // chart(el, draw): draw(width) re-runs on resize and on theme change
  function chart(el, draw) {
    let w = 0;
    const run = () => { const nw = Math.round(el.clientWidth); if (nw > 0) { w = nw; draw(w); } };
    const ro = new ResizeObserver(() => { if (Math.round(el.clientWidth) !== w) run(); });
    ro.observe(el);
    const c = { el, redraw: run };
    charts.push(c); run();
    return c;
  }
  document.addEventListener('themechange', () => charts.forEach(c => c.redraw()));
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => charts.forEach(c => c.redraw()));

  function svg(el, w, h) {
    const s = d3.select(el).selectAll('svg').data([0]).join('svg')
      .attr('viewBox', `0 0 ${w} ${h}`).attr('width', w).attr('height', h);
    s.selectAll('*').remove();
    return s;
  }
  function axes(g, x, y, w, h, m, o = {}) {
    const c = col();
    const ax = g.append('g').attr('class', 'ax');
    const xa = ax.append('g').attr('transform', `translate(0,${h - m.b})`)
      .call((o.xAxis || d3.axisBottom(x)).ticks(o.xt || Math.max(3, Math.floor((w - m.l - m.r) / 80))).tickSizeOuter(0));
    const ya = ax.append('g').attr('transform', `translate(${m.l},0)`)
      .call((o.yAxis || d3.axisLeft(y)).ticks(o.yt || 5).tickSizeOuter(0));
    [xa, ya].forEach(a => { a.selectAll('path,line').attr('stroke', c.hair2); a.selectAll('text').attr('fill', c.muted); });
    if (o.grid !== false) ya.selectAll('.tick line').clone().attr('x2', w - m.l - m.r).attr('stroke', c.hair).attr('stroke-opacity', .8);
    if (o.xl) ax.append('text').attr('class', 'ax-t').attr('x', w - m.r).attr('y', h - 4).attr('text-anchor', 'end').text(o.xl);
    if (o.yl) ax.append('text').attr('class', 'ax-t').attr('x', m.l).attr('y', 11).attr('text-anchor', 'start').text(o.yl);
    return ax;
  }
  function tip(el) {
    let t = el.querySelector(':scope > .tip');
    if (!t) { t = document.createElement('div'); t.className = 'tip'; t.setAttribute('role', 'status'); el.appendChild(t); }
    return {
      show(html, x, y) {
        t.innerHTML = html; t.style.opacity = 1;
        const W0 = el.clientWidth, tw = t.offsetWidth;
        t.style.left = Math.max(0, Math.min(W0 - tw, x + 12)) + 'px'; t.style.top = Math.max(0, y - t.offsetHeight - 10) + 'px';
      },
      hide() { t.style.opacity = 0; }
    };
  }
  // equirectangular map projection at Hong Kong's latitude
  function geo(w, pts, pad = 10, aspectMax = 0.78) {
    const k = Math.cos(22.35 * Math.PI / 180);
    const xs = pts.map(p => p.lon * k), ys = pts.map(p => p.lat);
    const [x0, x1] = d3.extent(xs), [y0, y1] = d3.extent(ys);
    const s = (w - 2 * pad) / (x1 - x0);
    const h = Math.min((y1 - y0) * s + 2 * pad, w * aspectMax);
    const s2 = Math.min(s, (h - 2 * pad) / (y1 - y0));
    const ox = (w - (x1 - x0) * s2) / 2, oy = (h - (y1 - y0) * s2) / 2;
    return { h, x: lon => ox + (lon * k - x0) * s2, y: lat => oy + (y1 - lat) * s2 };
  }
  const fmt = (v, d = 1) => (v == null || !isFinite(v)) ? '–' : (v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const set = (root, key, html) => root.querySelectorAll(`[data-out="${key}"]`).forEach(e => { e.innerHTML = html; });
  // greedy colouring so that clusters joined by a rail link never share a colour
  function clusterColours(labels, palette) {
    const k = Math.max(...labels) + 1, nb = Array.from({ length: k }, () => new Set());
    D.edges.forEach(([u, v]) => { const a = labels[u], b = labels[v]; if (a !== b) { nb[a].add(b); nb[b].add(a); } });
    const order = [...Array(k).keys()].sort((a, b) => nb[b].size - nb[a].size), out = new Array(k);
    order.forEach(c => { const used = new Set([...nb[c]].map(o => out[o]).filter(x => x != null));
      let j = 0; while (used.has(j % palette.length) && j < palette.length) j++; out[c] = j % palette.length; });
    return out.map(j => palette[j]);
  }
  const mount = (id, fn) => { const el = document.getElementById(id); if (el && D) { try { fn(el); } catch (e) { console.error(id, e); el.dataset.error = String(e); } } };

  return { D, n, names, idx, col, CAT, calc, chart, svg, axes, tip, geo, fmt, set, clusterColours, mount };
})();

/* 01_model.js */
/* Model: the transfer penalty tau against the official benchmark journey times */
(() => {
  const { D, calc, chart, svg, axes, tip, fmt, col } = MTR;
  const B = D.benchmarks;
  calc.tauStats = tau => {
    const i = B.tau_grid.indexOf(tau), est = B.est_by_tau[i], off = B.routes.map(r => r[2]);
    const err = est.map((e, j) => e - off[j]), mo = calc.mean(off);
    const mae = calc.mean(err.map(Math.abs)), rmse = Math.sqrt(calc.mean(err.map(e => e * e)));
    const r2 = 1 - err.reduce((s, e) => s + e * e, 0) / off.reduce((s, o) => s + (o - mo) ** 2, 0);
    return { est, off, mae, rmse, r2 };
  };
  calc.tauChosen = () => {
    const maes = B.tau_grid.map(t => calc.tauStats(t).mae);
    return B.tau_grid[maes.indexOf(Math.min(...maes))];
  };

  MTR.mount('ex-tau', el => {
    const body = el.querySelector('.ex-body');
    const grid = B.tau_grid, chosen = calc.tauChosen();
    const moves = B.routes.map((_, j) => new Set(B.est_by_tau.map(r => r[j])).size > 1);
    body.innerHTML = `
      <div class="ctl"><label><span>Transfer penalty τ</span>
        <input type="range" min="0" max="${grid.length - 1}" step="1" value="${grid.indexOf(chosen)}" aria-label="Transfer penalty in minutes">
        <output class="val"></output></label></div>
      <div class="ex-grid wide-left"><div class="chart" data-c="sc"><p class="chart-t">Model against official journey time</p></div>
        <div class="chart" data-c="mae"><p class="chart-t">Mean absolute error across τ</p></div></div>
      <dl class="read"><div><dt>τ</dt><dd data-out="tau"></dd></div><div><dt>Mean abs. error</dt><dd data-out="mae"></dd></div>
        <div><dt>RMSE</dt><dd data-out="rmse"></dd></div><div><dt>R²</dt><dd data-out="r2"></dd></div>
        <div><dt>Error-minimising τ</dt><dd data-out="best" class="acc"></dd></div></dl>
      <div class="legend"><span><i class="sq" style="--k:var(--c-accent)"></i>route with a change of line</span>
        <span><i class="sq" style="--k:var(--c-context)"></i>single-line route</span></div>`;
    const input = body.querySelector('input'), out = body.querySelector('output');
    const scEl = body.querySelector('[data-c=sc]'), maeEl = body.querySelector('[data-c=mae]');
    const t1 = tip(scEl);
    let tau = chosen;
    const maes = grid.map(t => calc.tauStats(t).mae);
    const sc = chart(scEl, w => {
      const c = col(), h = Math.round(Math.min(360, w * 0.8)), m = { l: 40, r: 12, t: 22, b: 30 };
      const s = svg(scEl, w, h), st = calc.tauStats(tau);
      const lim = [0, Math.ceil(Math.max(...B.est_by_tau.flat(), ...st.off) / 10) * 10];
      const x = d3.scaleLinear(lim, [m.l, w - m.r]), y = d3.scaleLinear(lim, [h - m.b, m.t]);
      axes(s, x, y, w, h, m, { xl: 'official (min)', yl: 'model (min)' });
      s.append('line').attr('x1', x(0)).attr('y1', y(0)).attr('x2', x(lim[1])).attr('y2', y(lim[1]))
        .attr('stroke', c.ink).attr('stroke-dasharray', '3 3').attr('stroke-width', 1);
      s.append('g').selectAll('circle').data(B.routes).join('circle')
        .attr('cx', r => x(r[2])).attr('cy', (r, j) => y(st.est[j])).attr('r', 5)
        .attr('fill', (r, j) => moves[j] ? c.accent : c.context).attr('stroke', c.card).attr('stroke-width', 1.2)
        .on('pointerenter pointermove', (e, r) => { const j = B.routes.indexOf(r), [px, py] = d3.pointer(e, scEl);
          t1.show(`<b>${r[0]} → ${r[1]}</b><br>${r[3]}<br>official ${fmt(r[2])} min · model ${fmt(st.est[j], 2)} min`, px, py); })
        .on('pointerleave', () => t1.hide());
    });
    const mc = chart(maeEl, w => {
      const c = col(), h = Math.round(Math.min(360, w * 0.8)), m = { l: 40, r: 12, t: 22, b: 30 };
      const s = svg(maeEl, w, h);
      const x = d3.scaleLinear(d3.extent(grid), [m.l, w - m.r]), y = d3.scaleLinear([0, d3.max(maes) * 1.1], [h - m.b, m.t]);
      axes(s, x, y, w, h, m, { xl: 'τ (min)', yl: 'MAE (min)' });
      s.append('path').datum(grid).attr('fill', 'none').attr('stroke', c.ink).attr('stroke-width', 1.6)
        .attr('d', d3.line((t) => x(t), (t, i) => y(maes[i])));
      s.append('circle').attr('cx', x(chosen)).attr('cy', y(maes[grid.indexOf(chosen)])).attr('r', 7)
        .attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 2);
      s.append('circle').attr('cx', x(tau)).attr('cy', y(maes[grid.indexOf(tau)])).attr('r', 4.5).attr('fill', c.accent);
      s.append('text').attr('class', 'lbl').attr('x', x(chosen)).attr('y', y(maes[grid.indexOf(chosen)]) + 22)
        .attr('text-anchor', 'middle').attr('fill', c.accentText).text('lowest error');
    });
    const update = () => {
      tau = grid[+input.value];
      const st = calc.tauStats(tau);
      out.textContent = `${fmt(tau)} min`;
      MTR.set(body, 'tau', `${fmt(tau)} min`); MTR.set(body, 'mae', `${fmt(st.mae, 2)} min`);
      MTR.set(body, 'rmse', `${fmt(st.rmse, 2)} min`); MTR.set(body, 'r2', fmt(st.r2, 3));
      MTR.set(body, 'best', `${fmt(chosen)} min`);
      sc.redraw(); mc.redraw();
    };
    input.addEventListener('input', update); update();
  });
})();

/* 02_commute.js */
/* RQ1: kernel density of CBD times, bandwidth and kernel, normal Q-Q and P-P */
(() => {
  const { D, calc, chart, svg, axes, tip, fmt, col } = MTR;
  const x = D.kde.x, names = D.kde.names, m = x.length;
  const mean = calc.mean(x), sd = calc.sd(x);
  calc.silverman = () => 1.06 * sd * Math.pow(m, -1 / 5);
  const gridModes = calc.linspace(0, Math.max(...x) + 8, 2001);
  calc.kdeModes = h => calc.modes(gridModes, calc.kde(gridModes, x, h, 'gaussian'));
  const mom = k => x.reduce((s, v) => s + (v - mean) ** k, 0) / m;
  calc.skew = () => mom(3) / Math.pow(mom(2), 1.5);
  calc.exKurt = () => mom(4) / (mom(2) ** 2) - 3;

  MTR.mount('ex-kde', el => {
    const body = el.querySelector('.ex-body'), hS = calc.silverman();
    body.innerHTML = `
      <div class="ctl"><label><span>Bandwidth h</span>
        <input type="range" min="0.25" max="2.5" step="0.05" value="1" aria-label="Bandwidth as a multiple of Silverman's rule">
        <output class="val"></output></label>
        <button type="button" class="act" data-act="silverman">Silverman’s h</button>
        <div class="seg" role="group" aria-label="Kernel"><button type="button" data-k="gaussian" aria-pressed="true">Gaussian</button>
          <button type="button" data-k="epanechnikov" aria-pressed="false">Epanechnikov</button></div>
        <div class="seg" role="group" aria-label="View"><button type="button" data-v="kde" aria-pressed="true">Density</button>
          <button type="button" data-v="qq" aria-pressed="false">Q-Q</button><button type="button" data-v="pp" aria-pressed="false">P-P</button></div></div>
      <div class="chart" data-c="k"></div>
      <dl class="read"><div><dt>Bandwidth h</dt><dd data-out="h"></dd></div><div><dt>Peaks (Gaussian)</dt><dd data-out="modes" class="acc"></dd></div>
        <div><dt>Mean / median</dt><dd data-out="mean"></dd></div><div><dt>Skewness</dt><dd data-out="skew"></dd></div>
        <div><dt>Excess kurtosis</dt><dd data-out="kurt"></dd></div></dl>
      <p class="ex-note" data-out="note"></p>`;
    const input = body.querySelector('input'), out = body.querySelector('output'), cEl = body.querySelector('[data-c=k]');
    const t1 = tip(cEl);
    let kernel = 'gaussian', view = 'kde';
    const notes = {
      kde: 'Each station adds one kernel bump of width h; the curve is their average. Small h shows every cluster of stations, large h smooths them into one hump.',
      qq: 'Sorted CBD times against normal quantiles at the Hazen positions (i − 0.5)/n. Points bending away from the line at both ends show the hard floor near the CBD and a light upper tail.',
      pp: 'The same comparison on the probability scale. P-P plots squeeze differences in the tails into the corners, which is why the Q-Q plot shows them more clearly.'
    };
    const ch = chart(cEl, w => {
      const c = col(), h = Math.round(Math.min(380, Math.max(260, w * 0.45))), mg = { l: 46, r: 14, t: 22, b: 32 };
      const s = svg(cEl, w, h), hh = +input.value * hS;
      if (view === 'kde') {
        const g = calc.linspace(0, Math.max(...x) + 8, 400), f = calc.kde(g, x, hh, kernel);
        const X = d3.scaleLinear([0, g[g.length - 1]], [mg.l, w - mg.r]), Y = d3.scaleLinear([0, Math.max(...f) * 1.12], [h - mg.b - 10, mg.t]);
        axes(s, X, Y, w, h, mg, { xl: 'minutes to the CBD', yl: 'density', yAxis: d3.axisLeft(Y).tickFormat(d3.format('.3f')) });
        s.append('path').datum(g).attr('fill', c.accent).attr('fill-opacity', .12)
          .attr('d', d3.area(v => X(v), Y(0), (v, i) => Y(f[i])));
        s.append('path').datum(g).attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 2)
          .attr('d', d3.line(v => X(v), (v, i) => Y(f[i])));
        if (kernel === 'gaussian') calc.kdeModes(hh).forEach(mo => {
          s.append('line').attr('x1', X(mo)).attr('x2', X(mo)).attr('y1', Y(0)).attr('y2', mg.t).attr('stroke', c.ink).attr('stroke-dasharray', '2 3');
        });
        s.append('g').selectAll('line').data(x).join('line').attr('class', 'stn-pick')
          .attr('x1', v => X(v)).attr('x2', v => X(v)).attr('y1', h - mg.b - 8).attr('y2', h - mg.b)
          .attr('stroke', c.ink).attr('stroke-width', 1.4)
          .on('pointerenter', (e, v) => { const i = x.indexOf(v), [px, py] = d3.pointer(e, cEl); t1.show(`<b>${names[i]}</b><br>${fmt(v)} min`, px, py); })
          .on('pointerleave', () => t1.hide());
      } else {
        const pts = x.map((v, i) => view === 'qq'
          ? [calc.normPpf((i + 0.5) / m), v]
          : [calc.normCdf((v - mean) / sd), (i + 1) / m]);
        const X = d3.scaleLinear().domain(d3.extent(pts, p => p[0])).nice().range([mg.l, w - mg.r]);
        const Y = d3.scaleLinear().domain(d3.extent(pts, p => p[1])).nice().range([h - mg.b, mg.t]);
        axes(s, X, Y, w, h, mg, view === 'qq' ? { xl: 'normal quantile z', yl: 'minutes to the CBD' } : { xl: 'normal probability', yl: 'empirical probability' });
        const [a, b] = X.domain(), ln = view === 'qq' ? z => mean + sd * z : p => p;
        s.append('line').attr('x1', X(a)).attr('x2', X(b)).attr('y1', Y(ln(a))).attr('y2', Y(ln(b)))
          .attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
        s.append('g').selectAll('circle').data(pts).join('circle').attr('cx', p => X(p[0])).attr('cy', p => Y(p[1])).attr('r', 3.2)
          .attr('fill', c.accent)
          .on('pointerenter', (e, p) => { const i = pts.indexOf(p), [px, py] = d3.pointer(e, cEl); t1.show(`<b>${names[i]}</b><br>${fmt(x[i])} min`, px, py); })
          .on('pointerleave', () => t1.hide());
      }
    });
    const update = () => {
      const hh = +input.value * hS, mo = calc.kdeModes(hh);
      out.textContent = `${fmt(hh, 2)} min`;
      MTR.set(body, 'h', `${fmt(hh, 2)} min`);
      MTR.set(body, 'modes', `${mo.length} <small>at ${mo.map(v => fmt(v)).join(', ')} min</small>`);
      MTR.set(body, 'mean', `${fmt(mean)} / ${fmt(calc.quantile(x, 0.5))} min`);
      MTR.set(body, 'skew', fmt(calc.skew(), 2)); MTR.set(body, 'kurt', fmt(calc.exKurt(), 2));
      MTR.set(body, 'note', notes[view]);
      ch.redraw();
    };
    input.addEventListener('input', update);
    body.querySelector('[data-act="silverman"]').addEventListener('click', () => { input.value = 1; update(); });
    body.querySelectorAll('[data-k]').forEach(b => b.addEventListener('click', () => {
      kernel = b.dataset.k; body.querySelectorAll('[data-k]').forEach(o => o.setAttribute('aria-pressed', String(o === b))); update(); }));
    body.querySelectorAll('[data-v]').forEach(b => b.addEventListener('click', () => {
      view = b.dataset.v; body.querySelectorAll('[data-v]').forEach(o => o.setAttribute('aria-pressed', String(o === b))); update(); }));
    update();
  });
})();

/* 03_pagerank.js */
/* RQ2: PageRank computed live by power iteration; as d -> 1 it collapses onto the weighted-degree share */
(() => {
  const { D, calc, chart, svg, axes, tip, fmt, col, idx, names } = MTR;
  calc.prStats = d => {
    const r = calc.pagerank(d);
    const l1 = r.x.reduce((s, v, i) => s + Math.abs(v - calc.pi[i]), 0);
    return { ...r, iters: r.hist.length, rho: calc.spearman(r.x, calc.pi), l1 };
  };
  const FOCUS = ['Tai Wai', 'Che Kung Temple', 'Ho Man Tin', 'Admiralty'];

  MTR.mount('ex-pagerank', el => {
    const body = el.querySelector('.ex-body');
    body.innerHTML = `
      <div class="ctl"><label><span>Damping d</span>
        <input type="range" min="0.5" max="0.99" step="0.01" value="0.85" aria-label="Damping factor">
        <output class="val"></output></label>
        <div class="seg" role="group" aria-label="Preset"><button type="button" data-d="0.85">d = 0.85</button><button type="button" data-d="0.99">d = 0.99</button></div></div>
      <div class="ex-grid wide-left"><div class="chart" data-c="sc"><p class="chart-t">PageRank against weighted-degree share, every station</p></div>
        <div class="chart" data-c="cv"><p class="chart-t">Power iteration: change per step (log scale)</p></div></div>
      <dl class="read"><div><dt>Iterations to 10⁻¹²</dt><dd data-out="it"></dd></div><div><dt>Spearman ρ with degree</dt><dd data-out="rho" class="acc"></dd></div>
        <div><dt>L1 distance to π</dt><dd data-out="l1"></dd></div><div><dt>Top station</dt><dd data-out="top"></dd></div></dl>
      <p class="ex-note">Each step moves rank along links in proportion to 1/t and adds the teleport share (1 − d)/n. The error shrinks by about a factor d per step, so convergence slows sharply as d approaches 1.</p>`;
    const input = body.querySelector('input'), out = body.querySelector('output');
    const scEl = body.querySelector('[data-c=sc]'), cvEl = body.querySelector('[data-c=cv]'), t1 = tip(scEl);
    let st = calc.prStats(+input.value);
    const sc = chart(scEl, w => {
      const c = col(), h = Math.round(Math.min(380, w * 0.75)), m = { l: 50, r: 16, t: 22, b: 32 };
      const s = svg(scEl, w, h), mx = Math.max(...calc.pi, ...st.x) * 1.08;
      const X = d3.scaleLinear([0, mx], [m.l, w - m.r]), Y = d3.scaleLinear([0, mx], [h - m.b, m.t]);
      const f3 = d3.format('.3f');
      axes(s, X, Y, w, h, m, { xl: 'weighted-degree share π', yl: 'PageRank', xAxis: d3.axisBottom(X).tickFormat(f3), yAxis: d3.axisLeft(Y).tickFormat(f3) });
      s.append('line').attr('x1', X(0)).attr('y1', Y(0)).attr('x2', X(mx)).attr('y2', Y(mx)).attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
      s.append('g').selectAll('circle').data(names).join('circle').attr('cx', (n, i) => X(calc.pi[i])).attr('cy', (n, i) => Y(st.x[i]))
        .attr('r', n => FOCUS.includes(n) ? 5 : 3.2).attr('fill', n => n === 'Tai Wai' ? c.accent : FOCUS.includes(n) ? c.ink : c.context)
        .attr('fill-opacity', n => FOCUS.includes(n) ? 1 : .75)
        .on('pointerenter', (e, nm) => { const i = idx[nm], [px, py] = d3.pointer(e, scEl);
          t1.show(`<b>${nm}</b><br>PageRank ${fmt(st.x[i], 4)} · π ${fmt(calc.pi[i], 4)}`, px, py); })
        .on('pointerleave', () => t1.hide());
      FOCUS.forEach(nm => { const i = idx[nm], px = X(calc.pi[i]), left = px > w - m.r - 110;
        s.append('text').attr('class', 'lbl').attr('x', left ? px - 7 : px + 7).attr('y', Y(st.x[i]) + 4).attr('text-anchor', left ? 'end' : 'start')
          .attr('fill', nm === 'Tai Wai' ? c.accentText : c.ink).text(nm); });
    });
    const cv = chart(cvEl, w => {
      const c = col(), h = Math.round(Math.min(380, w * 0.75)), m = { l: 50, r: 12, t: 22, b: 32 };
      const s = svg(cvEl, w, h), H = st.hist;
      const X = d3.scaleLinear([1, Math.max(150, H.length)], [m.l, w - m.r]), Y = d3.scaleLog([1e-13, 2], [h - m.b, m.t]);
      axes(s, X, Y, w, h, m, { xl: 'iteration', yl: 'L1 change', yAxis: d3.axisLeft(Y).tickValues([1, 1e-3, 1e-6, 1e-9, 1e-12]).tickFormat(d3.format('.0e')) });
      s.append('line').attr('x1', m.l).attr('x2', w - m.r).attr('y1', Y(1e-12)).attr('y2', Y(1e-12)).attr('stroke', c.ink).attr('stroke-dasharray', '2 3');
      s.append('path').datum(H).attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 2)
        .attr('d', d3.line((v, i) => X(i + 1), v => Y(Math.max(v, 1e-13))));
    });
    const update = () => {
      const d = +input.value; st = calc.prStats(d);
      out.textContent = d.toFixed(2);
      const top = st.x.indexOf(Math.max(...st.x));
      MTR.set(body, 'it', String(st.iters)); MTR.set(body, 'rho', fmt(st.rho, 2));
      MTR.set(body, 'l1', fmt(st.l1, 4)); MTR.set(body, 'top', names[top]);
      sc.redraw(); cv.redraw();
    };
    input.addEventListener('input', update);
    body.querySelectorAll('[data-d]').forEach(b => b.addEventListener('click', () => { input.value = b.dataset.d; update(); }));
    update();
  });
})();

/* 04_closure.js */
/* RQ2: close stations and recompute every journey (Dijkstra on the line-expanded graph, in the browser) */
(() => {
  const { D, n, calc, chart, svg, tip, fmt, col, idx, names, geo } = MTR;

  // shared network map: rail links in context grey; returns the projection
  MTR.netBase = (s, w, o = {}) => {
    const c = col(), pts = D.stations.concat(o.extra || []);
    const P = geo(w, pts, o.pad ?? 12, o.aspect ?? 0.7);
    const g = s.append('g').attr('class', 'net');
    g.selectAll('line').data(D.edges).join('line')
      .attr('x1', e => P.x(D.stations[e[0]].lon)).attr('y1', e => P.y(D.stations[e[0]].lat))
      .attr('x2', e => P.x(D.stations[e[1]].lon)).attr('y2', e => P.y(D.stations[e[1]].lat))
      .attr('stroke', o.edge || c.faint).attr('stroke-width', o.ew || 2).attr('stroke-linecap', 'round');
    return P;
  };

  MTR.mount('ex-closure', el => {
    const body = el.querySelector('.ex-body');
    const opts = names.map((s, i) => [s, i]).sort((a, b) => a[0].localeCompare(b[0]))
      .map(([s, i]) => `<option value="${i}">${s}</option>`).join('');
    body.innerHTML = `
      <div class="ctl"><label><span>Close a station</span><select aria-label="Station to close"><option value="">Choose…</option>${opts}</select></label>
        <div class="seg" role="group" aria-label="Examples"><button type="button" data-s="Tai Wai">Tai Wai</button>
          <button type="button" data-s="Che Kung Temple">Che Kung Temple</button><button type="button" data-s="Admiralty">Admiralty</button></div>
        <button type="button" class="act" data-act="reset">Reopen all</button></div>
      <div class="chart map-wrap" data-c="map"></div>
      <div class="legend"><span><i class="ring" style="--k:var(--ink)"></i>closed (select on the map to toggle)</span>
        <span><i class="sq" style="--k:var(--c-accent)"></i>trips from here slower (darker = more minutes lost)</span>
        <span><i class="ring" style="--k:var(--c-accent)"></i>cut off from the largest part</span></div>
      <dl class="read"><div><dt>Closed</dt><dd data-out="closed"></dd></div><div><dt>Efficiency lost</dt><dd data-out="loss" class="acc"></dd></div>
        <div><dt>Network pieces</dt><dd data-out="pieces"></dd></div><div><dt>Station pairs cut off</dt><dd data-out="cut"></dd></div>
        <div><dt>Rank as a single closure</dt><dd data-out="rank"></dd></div></dl>`;
    const sel = body.querySelector('select'), mEl = body.querySelector('[data-c=map]'), t1 = tip(mEl);
    const closed = new Set([idx['Tai Wai']]);
    const single = D.stations.map(s => s.eff_drop_pct);
    const rankOf = i => 1 + single.filter(v => v > single[i]).length;
    let res = null, slower = null;
    const recompute = () => {
      res = calc.closure(closed);
      const T0 = calc.T0();
      slower = D.stations.map((_, i) => {
        if (closed.has(i)) return null;
        let s = 0, k = 0, cut = 0;
        for (let j = 0; j < n; j++) { if (j === i || closed.has(j)) continue;
          if (!isFinite(res.T[i][j])) { cut++; continue; } s += res.T[i][j] - T0[i][j]; k++; }
        return { mean: k ? s / k : 0, cut };
      });
    };
    recompute();
    const map = chart(mEl, w => {
      const c = col(), s = svg(mEl, w, 10), P = MTR.netBase(s, w);
      s.attr('viewBox', `0 0 ${w} ${P.h}`).attr('height', P.h);
      const mx = Math.max(1, ...slower.filter(Boolean).map(v => v.mean));
      const shade = d3.scaleLinear([0, mx], [0.08, 1]);
      const r = Math.max(3.5, Math.min(6, w / 140));
      s.append('g').selectAll('circle').data(D.stations).join('circle').attr('class', 'stn-pick')
        .attr('cx', d => P.x(d.lon)).attr('cy', d => P.y(d.lat)).attr('r', (d, i) => closed.has(i) ? r + 2.5 : r)
        .attr('fill', (d, i) => closed.has(i) ? c.canvas : slower[i].cut ? c.canvas : c.accent)
        .attr('fill-opacity', (d, i) => closed.has(i) || slower[i].cut ? 1 : shade(slower[i].mean))
        .attr('stroke', (d, i) => closed.has(i) ? c.ink : slower[i].cut ? c.accent : c.hair2)
        .attr('stroke-width', (d, i) => closed.has(i) ? 2.5 : slower[i].cut ? 2 : 0.6)
        .attr('tabindex', 0).attr('role', 'button').attr('aria-label', d => `Toggle closure of ${d.name}`)
        .on('click', (e, d) => toggle(idx[d.name]))
        .on('keydown', (e, d) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(idx[d.name]); } })
        .on('pointerenter', (e, d) => { const i = idx[d.name], [px, py] = d3.pointer(e, mEl);
          const info = closed.has(i) ? 'closed' : slower[i].cut ? `cut off from ${slower[i].cut} stations`
            : `trips from here ${fmt(slower[i].mean, 2)} min slower on average`;
          t1.show(`<b>${d.name}</b><br>${info}<br>alone: −${fmt(single[i], 2)}% efficiency (rank ${rankOf(i)})`, px, py); })
        .on('pointerleave', () => t1.hide());
      [...closed].forEach(i => { const d = D.stations[i];
        s.append('text').attr('class', 'lbl').attr('x', P.x(d.lon) + 10).attr('y', P.y(d.lat) + 4).attr('fill', c.ink).text(d.name); });
    });
    const update = () => {
      recompute();
      const cutPairs = slower.reduce((s, v) => s + (v ? v.cut : 0), 0) / 2;
      MTR.set(body, 'closed', closed.size ? [...closed].map(i => names[i]).join(', ') : 'none');
      MTR.set(body, 'loss', `${fmt(res.lossPct, 2)}%`);
      MTR.set(body, 'pieces', String(res.pieces));
      MTR.set(body, 'cut', String(cutPairs));
      MTR.set(body, 'rank', closed.size === 1 ? `${rankOf([...closed][0])} of ${n}` : '–');
      map.redraw();
    };
    const toggle = i => { closed.has(i) ? closed.delete(i) : closed.add(i); update(); };
    sel.addEventListener('change', () => { if (sel.value !== '') { closed.clear(); closed.add(+sel.value); update(); } });
    body.querySelectorAll('[data-s]').forEach(b => b.addEventListener('click', () => { closed.clear(); closed.add(idx[b.dataset.s]); update(); }));
    body.querySelector('[data-act="reset"]').addEventListener('click', () => { closed.clear(); sel.value = ''; update(); });
    update();
  });
})();

/* 05_spectral.js */
/* RQ3: the Fiedler split (move the threshold along v2) and corridors for any k (spectral vs k-means) */
(() => {
  const { D, n, calc, chart, svg, tip, fmt, col, names, idx } = MTR;
  const v2 = D.spectral.v2;
  const order = [...Array(n).keys()].sort((a, b) => v2[a] - v2[b]);
  const nNeg = v2.filter(v => v < 0).length;
  calc.split = p => { const lab = new Array(n).fill(1); order.slice(0, p).forEach(i => { lab[i] = 0; }); return lab; };
  calc.fiedlerSign = () => v2.map(v => (v >= 0 ? 1 : 0));
  calc.kStats = k => {
    const sp = calc.partition(k, 'spectral'), km = calc.partition(k, 'kmeans'), ev = D.spectral.eigvals_norm;
    return { cutSp: calc.cutLinks(sp), cutKm: calc.cutLinks(km), silSp: calc.silhouette(sp), silKm: calc.silhouette(km),
             gap: ev[k] - ev[k - 1] };
  };

  MTR.mount('ex-fiedler', el => {
    const body = el.querySelector('.ex-body');
    body.innerHTML = `
      <div class="ctl"><label><span>Split after station</span>
        <input type="range" min="1" max="${n - 1}" step="1" value="${nNeg}" aria-label="Number of stations on the western side, in Fiedler order">
        <output class="val"></output></label><button type="button" class="act" data-act="sign">Split at v₂ = 0</button></div>
      <div class="ex-grid wide-left"><div class="chart map-wrap" data-c="map"><p class="chart-t">Map coloured by side</p></div>
        <div class="chart" data-c="strip"><p class="chart-t">Stations sorted by their Fiedler value v₂</p></div></div>
      <dl class="read"><div><dt>Sides</dt><dd data-out="sizes"></dd></div><div><dt>Links cut</dt><dd data-out="links" class="acc"></dd></div>
        <div><dt>cut(S) = ¼ yᵀLy</dt><dd data-out="cut"></dd></div><div><dt>Ratio cut</dt><dd data-out="ratio"></dd></div></dl>
      <p class="ex-note">The cut weight counts each severed link by its strength 1/t. Moving the split away from v₂ = 0 makes one side tiny or cuts strong urban links; the sign of the Fiedler vector balances the two, which is what the ratio cut cut(S)·(1/|S| + 1/|S̄|) measures.</p>`;
    const input = body.querySelector('input'), out = body.querySelector('output');
    const mEl = body.querySelector('[data-c=map]'), sEl = body.querySelector('[data-c=strip]'), t1 = tip(mEl), t2 = tip(sEl);
    let lab = calc.split(nNeg);
    const map = chart(mEl, w => {
      const c = col(), s = svg(mEl, w, 10), P = MTR.netBase(s, w);
      s.attr('viewBox', `0 0 ${w} ${P.h}`).attr('height', P.h);
      s.append('g').selectAll('line').data(D.edges.filter(e => lab[e[0]] !== lab[e[1]])).join('line')
        .attr('x1', e => P.x(D.stations[e[0]].lon)).attr('y1', e => P.y(D.stations[e[0]].lat))
        .attr('x2', e => P.x(D.stations[e[1]].lon)).attr('y2', e => P.y(D.stations[e[1]].lat))
        .attr('stroke', c.ink).attr('stroke-width', 3).attr('stroke-dasharray', '4 3');
      s.append('g').selectAll('circle').data(D.stations).join('circle')
        .attr('cx', d => P.x(d.lon)).attr('cy', d => P.y(d.lat)).attr('r', 4.2)
        .attr('fill', (d, i) => lab[i] ? c.accent : c.blue).attr('stroke', c.card).attr('stroke-width', .8)
        .on('pointerenter', (e, d) => { const i = idx[d.name], [px, py] = d3.pointer(e, mEl);
          t1.show(`<b>${d.name}</b><br>v₂ = ${fmt(v2[i], 3)}`, px, py); })
        .on('pointerleave', () => t1.hide());
    });
    const strip = chart(sEl, w => {
      const c = col(), h = Math.round(Math.min(320, w * 0.8)), m = { l: 44, r: 10, t: 22, b: 30 };
      const s = svg(sEl, w, h);
      const X = d3.scaleLinear([0, n - 1], [m.l, w - m.r]), Y = d3.scaleLinear().domain(d3.extent(v2)).nice().range([h - m.b, m.t]);
      MTR.axes(s, X, Y, w, h, m, { xl: 'rank by v₂', yl: 'v₂', yAxis: d3.axisLeft(Y).ticks(5).tickFormat(d3.format('.2f')) });
      s.append('line').attr('x1', m.l).attr('x2', w - m.r).attr('y1', Y(0)).attr('y2', Y(0)).attr('stroke', c.ink).attr('stroke-width', .8);
      const p = +input.value;
      s.append('line').attr('x1', X(p - 0.5)).attr('x2', X(p - 0.5)).attr('y1', m.t).attr('y2', h - m.b).attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
      s.append('g').selectAll('circle').data(order).join('circle').attr('cx', (i, r) => X(r)).attr('cy', i => Y(v2[i])).attr('r', 3)
        .attr('fill', i => lab[i] ? c.accent : c.blue)
        .on('pointerenter', (e, i) => { const [px, py] = d3.pointer(e, sEl); t2.show(`<b>${names[i]}</b><br>v₂ = ${fmt(v2[i], 3)}`, px, py); })
        .on('pointerleave', () => t2.hide());
    });
    const update = () => {
      const p = +input.value; lab = calc.split(p);
      const cw = calc.cutWeight(lab);
      out.textContent = `${p} | ${n - p}`;
      MTR.set(body, 'sizes', `${p} west · ${n - p} east`);
      MTR.set(body, 'links', String(calc.cutLinks(lab)));
      MTR.set(body, 'cut', fmt(cw, 3));
      MTR.set(body, 'ratio', fmt(cw * (1 / p + 1 / (n - p)), 4));
      map.redraw(); strip.redraw();
    };
    input.addEventListener('input', update);
    body.querySelector('[data-act="sign"]').addEventListener('click', () => { input.value = nNeg; update(); });
    update();
  });

  MTR.mount('ex-clusters', el => {
    const body = el.querySelector('.ex-body');
    body.innerHTML = `
      <div class="ctl"><label><span>Clusters k</span><input type="range" min="2" max="15" step="1" value="10" aria-label="Number of clusters">
        <output class="val"></output></label>
        <div class="seg" role="group" aria-label="Method"><button type="button" data-m="spectral" aria-pressed="true">Spectral</button>
          <button type="button" data-m="kmeans" aria-pressed="false">k-means on coordinates</button></div></div>
      <div class="ex-grid wide-left"><div class="chart map-wrap" data-c="map"></div>
        <div class="chart" data-c="gap"><p class="chart-t">Eigengap λₖ₊₁ − λₖ of L<sub>sym</sub></p></div></div>
      <dl class="read"><div><dt>Links cut: spectral</dt><dd data-out="csp" class="acc"></dd></div><div><dt>Links cut: k-means</dt><dd data-out="ckm"></dd></div>
        <div><dt>Rail silhouette: spectral</dt><dd data-out="ssp"></dd></div><div><dt>Rail silhouette: k-means</dt><dd data-out="skm"></dd></div></dl>
      <p class="ex-note">Clusters joined by a rail link never share a colour. Links drawn in ink cross between clusters. The silhouette is computed here from the modelled rail journey times.</p>`;
    const input = body.querySelector('input'), out = body.querySelector('output');
    const mEl = body.querySelector('[data-c=map]'), gEl = body.querySelector('[data-c=gap]'), t1 = tip(mEl);
    let method = 'spectral', k = 10;
    const map = chart(mEl, w => {
      const c = col(), s = svg(mEl, w, 10), P = MTR.netBase(s, w), lab = calc.partition(k, method);
      s.attr('viewBox', `0 0 ${w} ${P.h}`).attr('height', P.h);
      const cc = MTR.clusterColours(lab, MTR.CAT(c));
      s.append('g').selectAll('line').data(D.edges.filter(e => lab[e[0]] !== lab[e[1]])).join('line')
        .attr('x1', e => P.x(D.stations[e[0]].lon)).attr('y1', e => P.y(D.stations[e[0]].lat))
        .attr('x2', e => P.x(D.stations[e[1]].lon)).attr('y2', e => P.y(D.stations[e[1]].lat))
        .attr('stroke', c.ink).attr('stroke-width', 2.6);
      s.append('g').selectAll('circle').data(D.stations).join('circle')
        .attr('cx', d => P.x(d.lon)).attr('cy', d => P.y(d.lat)).attr('r', 4.4)
        .attr('fill', (d, i) => cc[lab[i]]).attr('stroke', c.card).attr('stroke-width', .8)
        .on('pointerenter', (e, d) => { const i = idx[d.name], [px, py] = d3.pointer(e, mEl);
          t1.show(`<b>${d.name}</b><br>cluster ${lab[i] + 1} of ${k}`, px, py); })
        .on('pointerleave', () => t1.hide());
    });
    const ks = d3.range(2, 16), ev = D.spectral.eigvals_norm;
    const gap = chart(gEl, w => {
      const c = col(), h = Math.round(Math.min(300, w * 0.75)), m = { l: 48, r: 10, t: 22, b: 30 };
      const s = svg(gEl, w, h), gv = ks.map(q => ev[q] - ev[q - 1]);
      const X = d3.scaleBand(ks, [m.l, w - m.r]).padding(.25), Y = d3.scaleLinear([0, Math.max(...gv) * 1.1], [h - m.b, m.t]);
      MTR.axes(s, X, Y, w, h, m, { xAxis: d3.axisBottom(X).tickValues(ks.filter(q => q % 2 === 0 || q === 15)), xl: 'k',
        yAxis: d3.axisLeft(Y).ticks(4).tickFormat(d3.format('.3f')) });
      s.append('g').selectAll('rect').data(ks).join('rect').attr('x', q => X(q)).attr('width', X.bandwidth())
        .attr('y', (q, i) => Y(gv[i])).attr('height', (q, i) => Y(0) - Y(gv[i]))
        .attr('fill', q => q === k ? c.accent : q === 15 ? c.faint : c.context);
    });
    const update = () => {
      k = +input.value; out.textContent = String(k);
      const st = calc.kStats(k);
      MTR.set(body, 'csp', String(st.cutSp)); MTR.set(body, 'ckm', String(st.cutKm));
      MTR.set(body, 'ssp', fmt(+st.silSp.toFixed(4), 3)); MTR.set(body, 'skm', fmt(+st.silKm.toFixed(4), 3));
      map.redraw(); gap.redraw();
    };
    input.addEventListener('input', update);
    body.querySelectorAll('[data-m]').forEach(b => b.addEventListener('click', () => {
      method = b.dataset.m; body.querySelectorAll('[data-m]').forEach(o => o.setAttribute('aria-pressed', String(o === b))); update(); }));
    update();
  });
})();

/* 06_resilience.js */
/* RQ4: Monte Carlo random closures (first N of the notebook's runs) against targeted attacks */
(() => {
  const { D, calc, chart, svg, tip, fmt, col, names } = MTR;
  const R = D.resilience, M = R.mc_eff[0].length - 1;
  calc.mcStats = (m, N) => {
    const v = R.mc_eff.slice(0, N).map(r => r[m]);
    return { mean: calc.mean(v), p05: calc.quantile(v, .05), p95: calc.quantile(v, .95), median: calc.quantile(v, .5),
             se: N > 1 ? calc.sd(v) / Math.sqrt(N) : NaN, v };
  };
  const ATK = [['pagerank', 'PageRank order'], ['betweenness', 'betweenness order'], ['degree', 'degree order']];

  MTR.mount('ex-mc', el => {
    const body = el.querySelector('.ex-body'), Ns = R.N_grid;
    body.innerHTML = `
      <div class="ctl"><label><span>Stations closed m</span><input type="range" min="0" max="${M}" step="1" value="5" aria-label="Number of stations closed">
        <output class="val" data-o="m"></output></label>
        <label><span>Monte Carlo runs N</span><input type="range" min="0" max="${Ns.length - 1}" step="1" value="${Ns.length - 1}" aria-label="Number of runs">
        <output class="val" data-o="N"></output></label></div>
      <div class="ex-grid wide-left"><div class="chart" data-c="curve"><p class="chart-t">Efficiency left as stations close</p></div>
        <div class="chart" data-c="hist"><p class="chart-t">Distribution across runs at m</p></div></div>
      <dl class="read"><div><dt>Random: mean</dt><dd data-out="mean" class="acc"></dd></div><div><dt>5th–95th percentile</dt><dd data-out="band"></dd></div>
        <div><dt>Standard error s/√N</dt><dd data-out="se"></dd></div><div><dt>Targeted (PageRank)</dt><dd data-out="pr"></dd></div>
        <div><dt>Targeted (degree)</dt><dd data-out="deg"></dd></div></dl>
      <p class="ex-note" data-out="note"></p>`;
    const [im, iN] = body.querySelectorAll('input');
    const cEl = body.querySelector('[data-c=curve]'), hEl = body.querySelector('[data-c=hist]'), t1 = tip(cEl);
    const cur = () => ({ m: +im.value, N: Ns[+iN.value] });
    const curve = chart(cEl, w => {
      const c = col(), h = Math.round(Math.min(360, w * 0.62)), narrow = w < 520, mg = { l: 44, r: narrow ? 84 : 118, t: 22, b: 30 }, { m, N } = cur();
      const s = svg(cEl, w, h), ms = d3.range(0, M + 1), st = ms.map(q => calc.mcStats(q, N));
      const X = d3.scaleLinear([0, M], [mg.l, w - mg.r]);
      const lo = Math.min(...ATK.map(([k]) => Math.min(...R.attacks[k].curve)), ...st.map(q => q.p05));
      const Y = d3.scaleLinear([Math.floor(lo / 10) * 10, 100], [h - mg.b, mg.t]);
      MTR.axes(s, X, Y, w, h, mg, { xl: 'stations closed', yl: '% of efficiency left' });
      s.append('path').datum(ms).attr('fill', c.accent).attr('fill-opacity', .16)
        .attr('d', d3.area(q => X(q), q => Y(st[q].p05), q => Y(st[q].p95)));
      s.append('path').datum(ms).attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 2.2)
        .attr('d', d3.line(q => X(q), q => Y(st[q].mean)));
      const dash = { pagerank: null, betweenness: '6 3', degree: '2 3' };
      const ends = [];
      ATK.forEach(([k, lbl]) => {
        const cv = R.attacks[k].curve;
        s.append('path').datum(cv).attr('fill', 'none').attr('stroke', c.ink).attr('stroke-width', 1.6)
          .attr('stroke-dasharray', dash[k]).attr('d', d3.line((v, q) => X(q), v => Y(v)));
        ends.push([Y(cv[M]), narrow ? lbl.replace(" order", "") : lbl]);
      });
      ends.push([Y(st[M].mean), narrow ? "random" : "random (mean)"]);
      ends.sort((a, b) => a[0] - b[0]);
      for (let i = 1; i < ends.length; i++) ends[i][0] = Math.max(ends[i][0], ends[i - 1][0] + 15);
      ends[ends.length - 1][0] = Math.min(ends[ends.length - 1][0], h - mg.b - 6);
      for (let i = ends.length - 2; i >= 0; i--) ends[i][0] = Math.min(ends[i][0], ends[i + 1][0] - 15);
      ends.forEach(([y, lbl]) => s.append('text').attr('class', 'lbl-sm').attr('x', X(M) + 6).attr('y', y + 4)
        .attr('fill', lbl.startsWith('random') ? c.accentText : c.ink).text(lbl));
      s.append('line').attr('x1', X(m)).attr('x2', X(m)).attr('y1', mg.t).attr('y2', h - mg.b).attr('stroke', c.ink).attr('stroke-dasharray', '2 3');
      s.append('rect').attr('x', mg.l).attr('y', mg.t).attr('width', w - mg.l - mg.r).attr('height', h - mg.t - mg.b).attr('fill', 'transparent')
        .on('pointermove', e => { const [px, py] = d3.pointer(e, cEl), q = Math.round(X.invert(px));
          if (q < 0 || q > M) return;
          t1.show(`<b>m = ${q}</b><br>random mean ${fmt(st[q].mean)}% (${fmt(st[q].p05)}–${fmt(st[q].p95)}%)<br>` +
            ATK.map(([k, l]) => `${l}: ${fmt(R.attacks[k].curve[q])}%` + (q ? ` (closes ${names[R.attacks[k].order[q - 1]]})` : '')).join('<br>'), px, py); })
        .on('pointerleave', () => t1.hide());
    });
    const hist = chart(hEl, w => {
      const c = col(), h = Math.round(Math.min(360, w * 0.75)), mg = { l: 40, r: 10, t: 22, b: 30 }, { m, N } = cur();
      const s = svg(hEl, w, h), st = calc.mcStats(m, N);
      const ext = d3.extent(st.v); if (ext[0] === ext[1]) { ext[0] -= 1; ext[1] += 1; }
      const X = d3.scaleLinear(ext, [mg.l, w - mg.r]).nice();
      const bins = d3.bin().domain(X.domain()).thresholds(X.ticks(24))(st.v);
      const Y = d3.scaleLinear([0, d3.max(bins, b => b.length)], [h - mg.b, mg.t]).nice();
      MTR.axes(s, X, Y, w, h, mg, { xl: '% efficiency left', yl: 'runs', xt: 4 });
      s.append('g').selectAll('rect').data(bins).join('rect').attr('x', b => X(b.x0) + .5).attr('width', b => Math.max(0, X(b.x1) - X(b.x0) - 1))
        .attr('y', b => Y(b.length)).attr('height', b => Y(0) - Y(b.length)).attr('fill', c.context);
      s.append('line').attr('x1', X(st.mean)).attr('x2', X(st.mean)).attr('y1', mg.t).attr('y2', h - mg.b).attr('stroke', c.accent).attr('stroke-width', 2.2);
    });
    const update = () => {
      const { m, N } = cur(), st = calc.mcStats(m, N);
      body.querySelector('[data-o=m]').textContent = String(m); body.querySelector('[data-o=N]').textContent = N.toLocaleString('en-GB');
      MTR.set(body, 'mean', `${fmt(st.mean)}%`); MTR.set(body, 'band', `${fmt(st.p05)}–${fmt(st.p95)}%`);
      MTR.set(body, 'se', m ? `${fmt(st.se, 3)} pts` : '–');
      MTR.set(body, 'pr', `${fmt(R.attacks.pagerank.curve[m])}%`); MTR.set(body, 'deg', `${fmt(R.attacks.degree.curve[m])}%`);
      MTR.set(body, 'note', `The band is where 90% of the ${N.toLocaleString('en-GB')} random runs fall; it describes the spread of outcomes and does not shrink with N. The standard error of the mean does: it falls as 1/√N, so four times the runs halve it.`);
      curve.redraw(); hist.redraw();
    };
    im.addEventListener('input', update); iN.addEventListener('input', update);
    update();
  });
})();

/* 07_fares.js */
/* RQ5: the fare taper, gradient descent on the least-squares loss, and Ridge / Lasso paths */
(() => {
  const { D, calc, chart, svg, tip, fmt, col } = MTR;
  const F = D.fares, P = F.pairs, b = F.beta_ols;
  calc.fareAt = (km, xh = 0, bd = 0, lt = 0) => Math.exp(b[0] + b[1] * Math.log(km) + b[2] * xh + b[3] * bd + b[4] * lt);
  calc.doublingPct = () => 100 * (Math.pow(2, b[1]) - 1);

  // ---- gradient descent on J(b) = 1/2 b'Hb - b'g + c/2 (standardised features), H = Z'Z/n
  const G = F.gd, H = G.H, g = G.Zty_over_n, p = H.length;
  const mv = (A, x) => A.map(r => r.reduce((s, v, j) => s + v * x[j], 0));
  const J = x => { const Hx = mv(H, x); return 0.5 * x.reduce((s, v, i) => s + v * Hx[i], 0) - x.reduce((s, v, i) => s + v * g[i], 0) + 0.5 * G.yty_over_n; };
  const solve = (A, y) => {                       // Gaussian elimination with partial pivoting
    const M = A.map((r, i) => [...r, y[i]]), m = M.length;
    for (let k = 0; k < m; k++) {
      let piv = k; for (let i = k + 1; i < m; i++) if (Math.abs(M[i][k]) > Math.abs(M[piv][k])) piv = i;
      [M[k], M[piv]] = [M[piv], M[k]];
      for (let i = k + 1; i < m; i++) { const f = M[i][k] / M[k][k]; for (let j = k; j <= m; j++) M[i][j] -= f * M[k][j]; }
    }
    const x = new Array(m).fill(0);
    for (let i = m - 1; i >= 0; i--) { let s = M[i][m]; for (let j = i + 1; j < m; j++) s -= M[i][j] * x[j]; x[i] = s / M[i][i]; }
    return x;
  };
  const eigSym = A => {                           // cyclic Jacobi
    const a = A.map(r => [...r]), m = a.length;
    for (let sweep = 0; sweep < 100; sweep++) {
      let off = 0; for (let i = 0; i < m; i++) for (let j = i + 1; j < m; j++) off += a[i][j] ** 2;
      if (off < 1e-24) break;
      for (let i = 0; i < m; i++) for (let j = i + 1; j < m; j++) {
        if (Math.abs(a[i][j]) < 1e-300) continue;
        const th = (a[j][j] - a[i][i]) / (2 * a[i][j]), t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1));
        const cs = 1 / Math.sqrt(t * t + 1), sn = t * cs;
        for (let k = 0; k < m; k++) { const x = a[k][i], y = a[k][j]; a[k][i] = cs * x - sn * y; a[k][j] = sn * x + cs * y; }
        for (let k = 0; k < m; k++) { const x = a[i][k], y = a[j][k]; a[i][k] = cs * x - sn * y; a[j][k] = sn * x + cs * y; }
      }
    }
    return a.map((r, i) => r[i]).sort((x, y) => x - y);
  };
  const ev = eigSym(H), Lsm = ev[p - 1];
  calc.gdInfo = () => ({ L: Lsm, mu: ev[0], kappa: Lsm / ev[0], lr: 1 / Lsm });
  calc.gdRun = (mult, maxIter = 20000) => {
    const eta = mult / Lsm, bs = solve(H, g), Js = J(bs);
    let x = new Array(p).fill(0); const excess = [], gap = [];
    for (let it = 0; it < maxIter; it++) {
      const gr = mv(H, x).map((v, i) => v - g[i]);
      x = x.map((v, i) => v - eta * gr[i]);
      const e = J(x) - Js, gp = Math.max(...x.map((v, i) => Math.abs(v - bs[i])));
      excess.push(e); gap.push(gp);
      if (gp < 1e-10) return { iters: it + 1, excess, gap, converged: true };
      if (!isFinite(e) || e > 1e8) return { iters: it + 1, excess, gap, converged: false, diverged: true };
    }
    return { iters: maxIter, excess, gap, converged: false };
  };

  // ---- Ridge / Lasso
  const Rg = F.reg;
  calc.oneSE = kind => {
    const cv = Rg['cv_' + kind], se = Rg['se_' + kind], i = cv.indexOf(Math.min(...cv));
    let j = i; cv.forEach((v, q) => { if (v <= cv[i] + se[i]) j = Math.max(j, q); });
    return j;
  };
  calc.nonzero = (kind, i) => Rg[kind + '_path'][i].filter(v => Math.abs(v) > 1e-8).length;

  MTR.mount('ex-fare', el => {
    const body = el.querySelector('.ex-body');
    body.innerHTML = `
      <div class="ctl"><label><span>Rail distance</span><input type="range" min="1" max="60" step="0.5" value="20" aria-label="Rail distance in km">
        <output class="val"></output></label></div>
      <div class="chart" data-c="sc"></div>
      <div class="legend"><span><i class="sq" style="--k:var(--c-context)"></i>same side of the harbour</span>
        <span><i class="sq" style="--k:var(--c-blue)"></i>cross-harbour</span><span><i class="sq" style="--k:var(--c-accent)"></i>to the Lo Wu / Lok Ma Chau border</span></div>
      <dl class="read"><div><dt>Fitted fare, same side</dt><dd data-out="f0"></dd></div><div><dt>Cross-harbour</dt><dd data-out="f1"></dd></div>
        <div><dt>To the border</dt><dd data-out="f2" class="acc"></dd></div><div><dt>Per km, same side</dt><dd data-out="pk"></dd></div>
        <div><dt>Doubling the distance</dt><dd data-out="dbl"></dd></div></dl>
      <p class="ex-note">The fitted curves are F = e^β₀ · km^β₁ · e^(surcharge). With β₁ below one, the fare per kilometre falls as trips get longer, so long trips look cheap per kilometre while still costing the most per trip.</p>`;
    const input = body.querySelector('input'), out = body.querySelector('output'), sEl = body.querySelector('[data-c=sc]');
    let X, Y, marker = null;
    const sc = chart(sEl, w => {
      const c = col(), h = Math.round(Math.min(400, Math.max(280, w * 0.5))), m = { l: 44, r: 16, t: 22, b: 32 };
      const s = svg(sEl, w, h);
      X = d3.scaleLinear([0, 85], [m.l, w - m.r]); Y = d3.scaleLinear([0, 62], [h - m.b, m.t]);
      MTR.axes(s, X, Y, w, h, m, { xl: 'rail distance (km)', yl: 'adult Octopus fare (HK$)' });
      const grp = i => P.bd[i] ? 2 : P.xh[i] ? 1 : 0, cols = [c.context, c.blue, c.accent], al = [.22, .3, .5];
      [0, 1, 2].forEach(gk => s.append('g').selectAll('circle').data(P.km.map((k, i) => i).filter(i => grp(i) === gk)).join('circle')
        .attr('cx', i => X(P.km[i])).attr('cy', i => Y(P.fare[i])).attr('r', 1.6).attr('fill', cols[gk]).attr('fill-opacity', al[gk]));
      const kg = calc.linspace(0.5, 60, 120);
      [[0, 0], [1, 0], [0, 1]].forEach(([xh, bd], q) => s.append('path').datum(kg).attr('fill', 'none').attr('stroke', cols[q]).attr('stroke-width', 2.2)
        .attr('d', d3.line(k => X(k), k => Y(calc.fareAt(k, xh, bd)))));
      marker = s.append('g');
      place();
    });
    function place() {
      if (!marker) return;
      const c = col(), k = +input.value; marker.selectAll('*').remove();
      marker.append('line').attr('x1', X(k)).attr('x2', X(k)).attr('y1', Y(0)).attr('y2', Y(62)).attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
      [[0, 0, c.context], [1, 0, c.blue], [0, 1, c.accent]].forEach(([xh, bd, cl]) =>
        marker.append('circle').attr('cx', X(k)).attr('cy', Y(calc.fareAt(k, xh, bd))).attr('r', 5).attr('fill', cl).attr('stroke', c.card).attr('stroke-width', 1.5));
    }
    const update = () => {
      const k = +input.value; out.textContent = `${fmt(k)} km`;
      MTR.set(body, 'f0', `HK$${fmt(calc.fareAt(k), 2)}`); MTR.set(body, 'f1', `HK$${fmt(calc.fareAt(k, 1), 2)}`);
      MTR.set(body, 'f2', `HK$${fmt(calc.fareAt(k, 0, 1), 2)}`); MTR.set(body, 'pk', `HK$${fmt(calc.fareAt(k) / k, 2)}`);
      MTR.set(body, 'dbl', `+${fmt(calc.doublingPct())}%`);
      place();
    };
    input.addEventListener('input', update); update();
    sc.redraw();
  });

  MTR.mount('ex-gd', el => {
    const body = el.querySelector('.ex-body'), info = calc.gdInfo();
    body.innerHTML = `
      <div class="ctl"><label><span>Step size η × L</span><input type="range" min="0.1" max="2.1" step="0.05" value="1" aria-label="Step size as a multiple of 1/L">
        <output class="val"></output></label>
        <div class="seg" role="group" aria-label="Preset"><button type="button" data-e="1">η = 1/L</button><button type="button" data-e="0.25">η = 1/(4L)</button>
          <button type="button" data-e="2.05">η just above 2/L</button></div></div>
      <div class="chart" data-c="gd"><p class="chart-t">Excess loss J(bₜ) − J(b̂) and the largest coefficient gap, log scale</p></div>
      <dl class="read"><div><dt>Iterations to a 10⁻¹⁰ gap</dt><dd data-out="it" class="acc"></dd></div><div><dt>Smoothness L = λ_max(H)</dt><dd data-out="L"></dd></div>
        <div><dt>Condition number κ</dt><dd data-out="k"></dd></div><div><dt>Status</dt><dd data-out="st"></dd></div></dl>
      <p class="ex-note">The loss is a quadratic bowl with curvature between λ_min and λ_max of H = ZᵀZ/n. A step of 1/L is the largest that never overshoots along the steepest direction; above 2/L the iterates grow without bound. Standardising the features keeps κ small, so a few dozen steps suffice.</p>`;
    const input = body.querySelector('input'), out = body.querySelector('output'), gEl = body.querySelector('[data-c=gd]');
    let run = calc.gdRun(1);
    const ch = chart(gEl, w => {
      const c = col(), h = Math.round(Math.min(320, Math.max(240, w * 0.4))), m = { l: 50, r: 70, t: 22, b: 30 };
      const s = svg(gEl, w, h), N = Math.min(run.iters, 400);
      const X = d3.scaleLinear([1, Math.max(N, 10)], [m.l, w - m.r]), Y = d3.scaleLog([1e-20, 1e3], [h - m.b, m.t]).clamp(true);
      MTR.axes(s, X, Y, w, h, m, { xl: 'iteration', yAxis: d3.axisLeft(Y).tickValues([1, 1e-5, 1e-10, 1e-15, 1e-20]).tickFormat(d3.format('.0e')) });
      const ln = (arr, cl, dash, lbl) => { const a = arr.slice(0, N).map(v => Math.max(Math.abs(v), 1e-20));
        s.append('path').datum(a).attr('fill', 'none').attr('stroke', cl).attr('stroke-width', 2).attr('stroke-dasharray', dash)
          .attr('d', d3.line((v, i) => X(i + 1), v => Y(v)));
        s.append('text').attr('class', 'lbl-sm').attr('x', X(a.length) + 6).attr('y', Y(a[a.length - 1]) + 4).attr('fill', cl).text(lbl); };
      ln(run.excess, c.accent, null, 'excess loss'); ln(run.gap, c.ink, '4 3', 'max gap');
    });
    const update = () => {
      const mult = +input.value; run = calc.gdRun(mult);
      out.textContent = `${mult.toFixed(2)}`;
      MTR.set(body, 'it', run.converged ? String(run.iters) : run.diverged ? 'diverges' : `> ${run.iters}`);
      MTR.set(body, 'L', fmt(info.L, 3)); MTR.set(body, 'k', fmt(info.kappa, 2));
      MTR.set(body, 'st', run.converged ? 'converged to the OLS solution' : run.diverged ? 'step above 2/L: unstable' : 'still converging');
      ch.redraw();
    };
    input.addEventListener('input', update);
    body.querySelectorAll('[data-e]').forEach(bt => bt.addEventListener('click', () => { input.value = bt.dataset.e; update(); }));
    update();
  });

  MTR.mount('ex-reg', el => {
    const body = el.querySelector('.ex-body'), lg = Rg.lam_grid;
    body.innerHTML = `
      <div class="ctl"><div class="seg" role="group" aria-label="Penalty"><button type="button" data-p="lasso" aria-pressed="true">Lasso (L1)</button>
          <button type="button" data-p="ridge" aria-pressed="false">Ridge (L2)</button></div>
        <label><span>Penalty λ</span><input type="range" min="0" max="${lg.length - 1}" step="1" value="0" aria-label="Penalty strength, log scale">
        <output class="val"></output></label><button type="button" class="act" data-act="1se">One-standard-error λ</button></div>
      <div class="ex-grid"><div class="chart" data-c="path"><p class="chart-t">Coefficient paths, degree-10 model</p></div>
        <div class="chart" data-c="cv"><p class="chart-t">Grouped 5-fold CV error ± 1 SE</p></div></div>
      <div class="legend"><span><i style="--k:var(--c-blue)"></i>cross-harbour</span><span><i style="--k:var(--c-accent)"></i>border</span>
        <span><i style="--k:var(--c-green)"></i>Lantau</span><span><i style="--k:var(--c-context)"></i>polynomial terms in ln km</span></div>
      <dl class="read"><div><dt>λ</dt><dd data-out="lam"></dd></div><div><dt>CV mean squared error</dt><dd data-out="cv"></dd></div>
        <div><dt>Non-zero coefficients</dt><dd data-out="nz" class="acc"></dd></div></dl>`;
    const input = body.querySelector('input'), out = body.querySelector('output');
    const pEl = body.querySelector('[data-c=path]'), cEl = body.querySelector('[data-c=cv]');
    let kind = 'lasso';
    input.value = calc.oneSE(kind);
    const X = (w, m) => d3.scaleLog(d3.extent(lg), [m.l, w - m.r]);
    const xax = Xs => d3.axisBottom(Xs).tickValues([1e-8, 1e-6, 1e-4, 1e-2, 1]).tickFormat(d3.format('.0e'));
    const pc = chart(pEl, w => {
      const c = col(), h = Math.round(Math.min(320, w * 0.75)), m = { l: 46, r: 10, t: 22, b: 30 };
      const s = svg(pEl, w, h), path = Rg[kind + '_path'], Xs = X(w, m);
      const Y = d3.scaleLinear().domain(d3.extent(path.flat())).nice().range([h - m.b, m.t]);
      MTR.axes(s, Xs, Y, w, h, m, { xAxis: xax(Xs), xl: 'λ', yl: 'coefficient' });
      const dumCol = { 'Cross-Harbour': c.blue, 'Lo Wu / LMC Border': c.accent, 'Lantau Corridor': c.green };
      Rg.names.forEach((nm, j) => s.append('path').datum(lg).attr('fill', 'none').attr('stroke', dumCol[nm] || c.context)
        .attr('stroke-width', dumCol[nm] ? 2.2 : 1.2).attr('d', d3.line(l => Xs(l), (l, i) => Y(path[i][j]))));
      s.append('line').attr('x1', Xs(lg[+input.value])).attr('x2', Xs(lg[+input.value])).attr('y1', m.t).attr('y2', h - m.b).attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
    });
    const cc = chart(cEl, w => {
      const c = col(), h = Math.round(Math.min(320, w * 0.75)), m = { l: 56, r: 10, t: 22, b: 30 };
      const s = svg(cEl, w, h), cv = Rg['cv_' + kind], se = Rg['se_' + kind], Xs = X(w, m);
      const Y = d3.scaleLog().domain([Math.min(...cv.map((v, i) => v - se[i])), Math.max(...cv.map((v, i) => v + se[i]))]).nice().range([h - m.b, m.t]);
      MTR.axes(s, Xs, Y, w, h, m, { xAxis: xax(Xs), xl: 'λ', yl: 'CV MSE (log scale)', yAxis: d3.axisLeft(Y).ticks(4, '.2~f') });
      s.append('path').datum(lg).attr('fill', c.accent).attr('fill-opacity', .15).attr('d', d3.area(l => Xs(l), (l, i) => Y(cv[i] - se[i]), (l, i) => Y(cv[i] + se[i])));
      s.append('path').datum(lg).attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 2).attr('d', d3.line(l => Xs(l), (l, i) => Y(cv[i])));
      const j = calc.oneSE(kind);
      s.append('circle').attr('cx', Xs(lg[j])).attr('cy', Y(cv[j])).attr('r', 6).attr('fill', 'none').attr('stroke', c.ink).attr('stroke-width', 2);
      s.append('line').attr('x1', Xs(lg[+input.value])).attr('x2', Xs(lg[+input.value])).attr('y1', m.t).attr('y2', h - m.b).attr('stroke', c.ink).attr('stroke-dasharray', '3 3');
    });
    const update = () => {
      const i = +input.value;
      out.textContent = d3.format('.1e')(lg[i]);
      MTR.set(body, 'lam', d3.format('.2e')(lg[i]) + (i === calc.oneSE(kind) ? ' <small>(1-SE rule)</small>' : ''));
      MTR.set(body, 'cv', fmt(Rg['cv_' + kind][i], 5));
      MTR.set(body, 'nz', `${calc.nonzero(kind, i)} of ${Rg.names.length}`);
      pc.redraw(); cc.redraw();
    };
    input.addEventListener('input', update);
    body.querySelector('[data-act="1se"]').addEventListener('click', () => { input.value = calc.oneSE(kind); update(); });
    body.querySelectorAll('[data-p]').forEach(bt => bt.addEventListener('click', () => {
      kind = bt.dataset.p; body.querySelectorAll('[data-p]').forEach(o => o.setAttribute('aria-pressed', String(o === bt)));
      input.value = calc.oneSE(kind); update(); }));
    update();
  });
})();

/* 08_nol.js */
/* RQ6: journeys before and after the Northern Link, from any origin */
(() => {
  const { D, n, calc, chart, svg, tip, fmt, col, idx, names } = MTR;
  const NL = D.northern_link;
  const save = Array.from({ length: n }, () => []);
  NL.savings.forEach(([i, j, b, a]) => save[i].push({ j, b, a, s: b - a }));
  save.forEach(l => l.sort((p, q) => q.s - p.s));
  calc.nolMax = () => Math.max(...NL.savings.map(([, , b, a]) => b - a));
  const pos = Object.fromEntries(D.stations.map(s => [s.name, s]).concat(NL.new_stations.map(s => [s.name, s])));

  MTR.mount('ex-nol', el => {
    const body = el.querySelector('.ex-body');
    const origins = [...Array(n).keys()].filter(i => save[i].length).sort((a, b) => save[b][0].s - save[a][0].s);
    body.innerHTML = `
      <div class="ctl"><label><span>Travelling from</span><select aria-label="Origin station">${origins.map(i =>
        `<option value="${i}"${names[i] === 'Yuen Long' ? ' selected' : ''}>${names[i]}</option>`).join('')}</select></label></div>
      <div class="ex-grid"><div class="chart map-wrap" data-c="map"><p class="chart-t">Minutes saved to each station</p></div>
        <div class="chart" data-c="db"><p class="chart-t">Biggest savings: today → with the link (min)</p></div></div>
      <dl class="read"><div><dt>Largest saving</dt><dd data-out="max" class="acc"></dd></div><div><dt>Stations reached faster</dt><dd data-out="cnt"></dd></div>
        <div><dt>Mean saving, all trips</dt><dd data-out="mean"></dd></div></dl>
      <p class="ex-note">Only origins whose trips change are listed. Western origins all ride to Kam Sheung Road and change there, so Tuen Mun, Tin Shui Wai and Yuen Long save the same minutes; a trip that starts at Kam Sheung Road saves one transfer penalty more.</p>`;
    const sel = body.querySelector('select'), mEl = body.querySelector('[data-c=map]'), dEl = body.querySelector('[data-c=db]'), t1 = tip(mEl);
    const map = chart(mEl, w => {
      const c = col(), o = +sel.value, s = svg(mEl, w, 10), P = MTR.netBase(s, w, { extra: NL.new_stations });
      s.attr('viewBox', `0 0 ${w} ${P.h}`).attr('height', P.h);
      const chain = NL.chain.map(nm => pos[nm]);
      s.append('path').datum(chain).attr('fill', 'none').attr('stroke', c.accent).attr('stroke-width', 3.5).attr('stroke-linecap', 'round')
        .attr('d', d3.line(p => P.x(p.lon), p => P.y(p.lat)));
      NL.alternatives.forEach(([a, b]) => s.append('line').attr('x1', P.x(pos[a].lon)).attr('y1', P.y(pos[a].lat))
        .attr('x2', P.x(pos[b].lon)).attr('y2', P.y(pos[b].lat)).attr('stroke', c.ink).attr('stroke-width', 1.4).attr('stroke-dasharray', '3 3'));
      const by = new Map(save[o].map(d => [d.j, d])), mx = save[o].length ? save[o][0].s : 1;
      const rr = d3.scaleSqrt([0, mx], [2.5, 9]);
      s.append('g').selectAll('circle').data(D.stations).join('circle')
        .attr('cx', d => P.x(d.lon)).attr('cy', d => P.y(d.lat))
        .attr('r', (d, i) => i === o ? 7 : by.has(i) ? rr(by.get(i).s) : 2.5)
        .attr('fill', (d, i) => i === o ? c.ink : by.has(i) ? c.accent : c.context).attr('fill-opacity', (d, i) => by.has(i) || i === o ? .9 : .5)
        .attr('stroke', c.card).attr('stroke-width', .8)
        .on('pointerenter', (e, d) => { const i = idx[d.name], [px, py] = d3.pointer(e, mEl), r = by.get(i);
          t1.show(`<b>${d.name}</b><br>` + (r ? `${fmt(r.b)} → ${fmt(r.a)} min (−${fmt(r.s)})` : i === o ? 'origin' : 'no change'), px, py); })
        .on('pointerleave', () => t1.hide());
      NL.new_stations.forEach(st => s.append('circle').attr('cx', P.x(st.lon)).attr('cy', P.y(st.lat)).attr('r', 4)
        .attr('fill', c.canvas).attr('stroke', c.accent).attr('stroke-width', 2));
      const ks = pos['Kwu Tung'];
      s.append('text').attr('class', 'lbl').attr('x', P.x(ks.lon) + 8).attr('y', P.y(ks.lat) - 8).attr('fill', c.accentText).text('Northern Link');
    });
    const db = chart(dEl, w => {
      const c = col(), o = +sel.value, top = save[o].slice(0, 8), rowH = 30;
      const m = { l: Math.min(150, w * 0.36), r: 18, t: 10, b: 30 }, h = m.t + m.b + rowH * Math.max(1, top.length);
      const s = svg(dEl, w, h);
      const X = d3.scaleLinear([0, Math.max(10, ...top.map(d => d.b)) * 1.05], [m.l, w - m.r]);
      const ax = s.append('g').attr('class', 'ax').attr('transform', `translate(0,${h - m.b})`).call(d3.axisBottom(X).ticks(5).tickSizeOuter(0));
      ax.selectAll('path,line').attr('stroke', c.hair2); ax.selectAll('text').attr('fill', c.muted);
      top.forEach((d, q) => { const y = m.t + rowH * q + rowH / 2;
        s.append('text').attr('class', 'lbl-sm').attr('x', m.l - 8).attr('y', y + 4).attr('text-anchor', 'end').attr('fill', c.ink).text(names[d.j]);
        s.append('line').attr('x1', X(d.a)).attr('x2', X(d.b)).attr('y1', y).attr('y2', y).attr('stroke', c.faint).attr('stroke-width', 3);
        s.append('circle').attr('cx', X(d.b)).attr('cy', y).attr('r', 5).attr('fill', c.context);
        s.append('circle').attr('cx', X(d.a)).attr('cy', y).attr('r', 5).attr('fill', c.accent); });
    });
    const update = () => {
      const o = +sel.value, l = save[o];
      MTR.set(body, 'max', l.length ? `${fmt(l[0].s)} min <small>to ${names[l[0].j]}</small>` : '–');
      MTR.set(body, 'cnt', `${l.length} of ${n - 1}`);
      MTR.set(body, 'mean', `${fmt(l.reduce((s, d) => s + d.s, 0) / (n - 1), 2)} min`);
      map.redraw(); db.redraw();
    };
    sel.addEventListener('change', update); update();
  });
})();

/* 09_map.js */
/* Verdict: every station, coloured by minutes to the CBD and sized by the efficiency lost if it closes.
   Zoom with the buttons, a pinch, or Ctrl/⌘ + scroll; plain scrolling always scrolls the page. */
(() => {
  const { D, n, chart, svg, tip, fmt, col, idx } = MTR;
  const single = D.stations.map(s => s.eff_drop_pct);
  const rankOf = i => 1 + single.filter(v => v > single[i]).length;
  const LN = { EAL: 'East Rail', ISL: 'Island', KTL: 'Kwun Tong', TWL: 'Tsuen Wan', TKL: 'Tseung Kwan O', TCL: 'Tung Chung',
               AEL: 'Airport Express', SIL: 'South Island', TML: 'Tuen Ma', DRL: 'Disneyland' };

  MTR.mount('ex-map', el => {
    const body = el.querySelector('.ex-body');
    const regions = D.regions;
    body.innerHTML = `
      <div class="ctl"><div class="seg" role="group" aria-label="Highlight a region"><button type="button" data-r="" aria-pressed="true">All regions</button>${
        regions.map(r => `<button type="button" data-r="${r}" aria-pressed="false">${r}</button>`).join('')}</div></div>
      <div class="chart map-wrap" data-c="map"><div class="zoom-ctl"><button type="button" data-z="in" aria-label="Zoom in">+</button>
        <button type="button" data-z="out" aria-label="Zoom out">−</button><button type="button" data-z="reset" aria-label="Reset zoom">⟲</button></div></div>
      <div class="cbar"><span>Minutes to the CBD</span><span data-out="lo"></span><span class="ramp"></span><span data-out="hi"></span>
        <span>· larger dot = more efficiency lost if it closes</span></div>
      <p class="ex-note" data-out="sel">Hover, tap or tab to a station for its figures.</p>`;
    const mEl = body.querySelector('[data-c=map]'), t1 = tip(mEl), noteEl = body.querySelector('[data-out=sel]');
    let region = '', zoomT = d3.zoomIdentity, zoom = null, gZoom = null, selSvg = null;
    const cbd = D.stations.map(s => s.cbd_min), cmax = Math.max(...cbd);
    const colour = d3.scaleSequential([0, cmax], d3.interpolateViridis);
    body.querySelector('.ramp').style.background = `linear-gradient(90deg, ${d3.range(0, 1.01, .1).map(t => d3.interpolateViridis(t)).join(',')})`;
    MTR.set(body, 'lo', '0'); MTR.set(body, 'hi', fmt(cmax, 0));
    const info = i => { const s = D.stations[i];
      return `<b>${s.name}</b> · ${s.region}<br>${s.lines.map(l => LN[l] || l).join(', ')}<br>quickest trip to the CBD: ${fmt(s.cbd_min)} min<br>` +
        `efficiency lost if closed: ${fmt(s.eff_drop_pct, 2)}% (rank ${rankOf(i)} of ${n})`; };
    chart(mEl, w => {
      const c = col(), s = svg(mEl, w, 10);
      selSvg = s;
      const root = s.append('g');
      const P = MTR.netBase(root, w, { aspect: 0.72 });
      s.attr('viewBox', `0 0 ${w} ${P.h}`).attr('height', P.h).attr('role', 'group').attr('aria-label', 'Map of every MTR station');
      const mx = Math.max(...single), rr = d3.scaleSqrt([0, mx], [3, Math.max(9, w / 55)]);
      const order = [...Array(n).keys()].sort((a, b) => single[a] - single[b]);
      root.append('g').selectAll('circle').data(order).join('circle').attr('class', 'stn-pick')
        .attr('cx', i => P.x(D.stations[i].lon)).attr('cy', i => P.y(D.stations[i].lat)).attr('r', i => rr(single[i]))
        .attr('fill', i => colour(cbd[i])).attr('stroke', c.ink).attr('stroke-width', .8)
        .attr('opacity', i => !region || D.stations[i].region === region ? 1 : .15)
        .attr('tabindex', 0).attr('aria-label', i => `${D.stations[i].name}: ${fmt(cbd[i])} minutes to the CBD, ${fmt(single[i], 2)}% efficiency lost if closed`)
        .on('pointerenter focus', (e, i) => { const r = mEl.getBoundingClientRect(), b = e.target.getBoundingClientRect();
          t1.show(info(i), b.left - r.left + b.width / 2, b.top - r.top); noteEl.innerHTML = info(i).replace(/<br>/g, ' · '); })
        .on('pointerleave blur', () => t1.hide());
      gZoom = root;
      zoom = d3.zoom().scaleExtent([1, 8]).translateExtent([[0, 0], [w, P.h]])
        .filter(e => (e.type === 'wheel' ? (e.ctrlKey || e.metaKey) : true) && !e.button)
        .on('zoom', e => { zoomT = e.transform; root.attr('transform', zoomT); });
      s.call(zoom).on('dblclick.zoom', null);
      s.call(zoom.transform, zoomT);
    });
    body.querySelectorAll('[data-z]').forEach(b => b.addEventListener('click', () => {
      if (!zoom) return;
      const z = b.dataset.z;
      if (z === 'reset') selSvg.transition().duration(250).call(zoom.transform, d3.zoomIdentity);
      else selSvg.transition().duration(250).call(zoom.scaleBy, z === 'in' ? 1.6 : 1 / 1.6);
    }));
    const setRegion = r => {
      region = r;
      body.querySelectorAll('[data-r]').forEach(o => o.setAttribute('aria-pressed', String(o.dataset.r === r)));
      if (gZoom) gZoom.selectAll('circle.stn-pick').attr('opacity', i => !region || D.stations[i].region === region ? 1 : .15);
    };
    body.querySelectorAll('[data-r]').forEach(b => b.addEventListener('click', () => setRegion(b.dataset.r)));
    document.querySelectorAll('[data-region]').forEach(r => r.addEventListener('click', () => {
      setRegion(region === r.dataset.region ? '' : r.dataset.region); el.scrollIntoView({ block: 'nearest' }); }));
  });
})();
