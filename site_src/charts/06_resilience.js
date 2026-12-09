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
