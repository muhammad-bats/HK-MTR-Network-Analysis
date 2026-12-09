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
