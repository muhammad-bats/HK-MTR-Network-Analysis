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
