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
