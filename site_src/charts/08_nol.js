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
