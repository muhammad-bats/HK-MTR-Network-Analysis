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
