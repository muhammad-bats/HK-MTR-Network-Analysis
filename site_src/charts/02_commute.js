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
