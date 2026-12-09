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
