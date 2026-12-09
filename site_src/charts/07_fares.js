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
