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
