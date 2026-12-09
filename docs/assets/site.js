(() => {
  // theme: follows the system unless the reader picks one (kept for the session)
  const root = document.documentElement;
  const saved = sessionStorage.getItem('theme');
  if (saved) root.dataset.theme = saved;
  const sysDark = matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : sysDark.matches;
  const themeBtn = document.getElementById('theme-btn');
  const syncTheme = () => {
    if (!themeBtn) return;
    themeBtn.setAttribute('aria-label', isDark() ? 'Switch to light theme' : 'Switch to dark theme');
    themeBtn.setAttribute('aria-pressed', String(isDark()));
  };
  const announce = () => { syncTheme(); document.dispatchEvent(new CustomEvent('themechange')); };
  if (themeBtn) themeBtn.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    sessionStorage.setItem('theme', root.dataset.theme);
    announce();
  });
  sysDark.addEventListener('change', () => { if (!root.dataset.theme) announce(); });
  syncTheme();

  // route map: highlight the section in view; on phones a menu button shows the current stop
  const nav = document.querySelector('.route');
  const links = [...document.querySelectorAll('.route a[data-sec]')];
  const ids = links.map(a => a.dataset.sec);
  const menu = document.getElementById('route-menu');
  const extra = { question: 'intro', links: 'checks' };
  const setCur = id => {
    const k = ids.indexOf(id);
    links.forEach((a, j) => {
      a.classList.toggle('cur', j === k); a.classList.toggle('done', j < k);
      if (j === k) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
    });
    if (menu && k >= 0) {
      menu.querySelector('.dot').style.setProperty('--c', links[k].style.getPropertyValue('--c'));
      menu.querySelector('.cur-name').textContent = links[k].textContent.trim();
    }
  };
  const all = [...ids, ...Object.keys(extra)].map(id => document.getElementById(id)).filter(Boolean);
  const vis = new Map();
  if (all.length) {
    const io = new IntersectionObserver(es => {
      es.forEach(e => vis.set(e.target.id, e.isIntersecting ? e.intersectionRect.height : 0));
      let best = null, h = 0;
      vis.forEach((v, id) => { if (v > h) { h = v; best = id; } });
      if (best) setCur(extra[best] || best);
    }, { rootMargin: '-64px 0px -35% 0px', threshold: [0, .1, .25, .5, .75, 1] });
    all.forEach(s => io.observe(s));
  }
  if (menu && nav) {
    const close = () => { nav.classList.remove('open'); menu.setAttribute('aria-expanded', 'false'); };
    menu.addEventListener('click', () => {
      const open = !nav.classList.contains('open');
      nav.classList.toggle('open', open); menu.setAttribute('aria-expanded', String(open));
      if (open) links[Math.max(0, links.findIndex(a => a.classList.contains('cur')))].focus();
    });
    links.forEach(a => a.addEventListener('click', close));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && nav.classList.contains('open')) { close(); menu.focus(); } });
    document.addEventListener('click', e => { if (!nav.contains(e.target)) close(); });
  }

  // a link to a paper figure opens its panel first
  const openTarget = () => {
    const t = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    const d = t && t.closest('details');
    if (d && !d.open) { d.open = true; t.scrollIntoView(); }
  };
  addEventListener('hashchange', openTarget); openTarget();

  // hero video: autoplay muted unless reduced motion; pause control (WCAG 2.2.2)
  const v = document.getElementById('hero-video'), b = document.getElementById('hero-toggle');
  if (v && b) {
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const sync = () => { const p = v.paused; b.textContent = p ? 'Play' : 'Pause'; b.setAttribute('aria-pressed', String(p)); };
    if (!reduce) v.play().catch(() => {});
    v.addEventListener('play', sync); v.addEventListener('pause', sync); sync();
    b.addEventListener('click', () => { v.paused ? v.play() : v.pause(); });
  }

  // click to enlarge (falls back to opening the PNG)
  const lb = document.getElementById('lightbox');
  if (lb && lb.showModal) {
    const img = lb.querySelector('img'), cap = lb.querySelector('.lb-cap');
    let opener = null;
    document.querySelectorAll('a.zoom').forEach(a => a.addEventListener('click', e => {
      e.preventDefault(); opener = a;
      const im = a.querySelector('img'); img.src = a.href; img.alt = im.alt;
      const fc = a.closest('figure').querySelector('figcaption'); cap.textContent = fc ? fc.textContent : '';
      lb.showModal();
    }));
    lb.addEventListener('click', e => { if (e.target === lb) lb.close(); });
    lb.addEventListener('close', () => { if (opener) opener.focus(); });
  }

  // sortable tables
  document.querySelectorAll('table.sortable').forEach(t => {
    const tb = t.tBodies[0];
    t.querySelectorAll('th button').forEach(btn => btn.addEventListener('click', () => {
      const th = btn.parentElement, col = +btn.dataset.col, num = btn.dataset.kind === 'num';
      const dir = th.getAttribute('aria-sort') === 'descending' ? 'ascending' :
                  th.getAttribute('aria-sort') === 'ascending' ? 'descending' : (num ? 'descending' : 'ascending');
      t.querySelectorAll('th[aria-sort]').forEach(h => h.setAttribute('aria-sort', 'none'));
      th.setAttribute('aria-sort', dir);
      const key = r => { const c = r.children[col]; const s = c.dataset.sort ?? c.textContent; return num ? parseFloat(s) : s.toLowerCase(); };
      const rows = [...tb.rows].sort((a, b) => { const x = key(a), y = key(b); const c = x < y ? -1 : x > y ? 1 : 0; return dir === 'ascending' ? c : -c; });
      rows.forEach(r => tb.appendChild(r));
    }));
  });

  // copy citation
  const cb = document.getElementById('cite-copy'), ct = document.getElementById('cite-text');
  if (cb && ct && navigator.clipboard) cb.addEventListener('click', () => navigator.clipboard.writeText(ct.textContent)
    .then(() => { cb.textContent = 'Copied'; setTimeout(() => cb.textContent = 'Copy citation', 1600); }));
  else if (cb) cb.hidden = true;

  // display equations shrink to fit their column (down to 70%); a method card that still overflows
  // spans two grid columns where there are two; otherwise the equation scrolls
  const fit = b => {
    const k = b.querySelector('.katex-display');
    if (!k || !b.clientWidth) return true;
    k.style.fontSize = '';
    const ratio = b.clientWidth / b.scrollWidth;
    if (ratio < 1) k.style.fontSize = Math.max(0.7, ratio * 0.98) + 'em';
    return b.scrollWidth <= b.clientWidth + 2;
  };
  const fitEqs = () => {
    document.querySelectorAll('.mcard.wide').forEach(c => c.classList.remove('wide'));
    document.querySelectorAll('.eq .body').forEach(b => {
      if (fit(b)) return;
      const card = b.closest('.mcard');
      if (card) { card.classList.add('wide'); fit(b); }
    });
  };
  let fitT;
  const deckRelayout = [];
  addEventListener('resize', () => { clearTimeout(fitT); fitT = setTimeout(() => { fitEqs(); deckRelayout.forEach(fn => fn()); }, 120); });
  document.querySelectorAll('details').forEach(d => d.addEventListener('toggle', fitEqs));
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { fitEqs(); deckRelayout.forEach(fn => fn()); });

  // swipable stacked method-card decks with expand-all / collapse-to-stack
  const deckByCardId = new Map();
  document.querySelectorAll('.mgroup').forEach(group => {
    const deck = group.querySelector('[data-deck]');
    if (!deck) return;
    const stage = deck.querySelector('.mcards');
    const cards = [...stage.querySelectorAll('.mcard')];
    const n = cards.length;
    if (!n) return;
    const prevBtn = group.querySelector('.deck-prev');
    const nextBtn = group.querySelector('.deck-next');
    const countEl = group.querySelector('.deck-count');
    const toggleBtn = group.querySelector('.deck-toggle');
    const toggleTxt = toggleBtn ? toggleBtn.querySelector('.lbl-txt') : null;
    const dotsWrap = deck.querySelector('.deck-dots');

    let active = 0;
    let mode = 'stack';
    const dots = [];
    cards.forEach((card, i) => {
      const idxEl = card.querySelector('.mcard-idx');
      if (idxEl) idxEl.textContent = `${i + 1} / ${n}`;
      if (card.id) deckByCardId.set(card.id, { group, go: () => go(i) });
      if (dotsWrap) {
        const title = card.querySelector('h3')?.textContent?.trim() || `Card ${i + 1}`;
        const dot = document.createElement('button');
        dot.type = 'button';
        dot.className = 'deck-dot';
        dot.setAttribute('role', 'tab');
        dot.setAttribute('aria-label', `Show ${title}`);
        dot.addEventListener('click', () => go(i));
        dotsWrap.appendChild(dot);
        dots.push(dot);
      }
    });

    const relPos = i => {
      if (n === 1) return '0';
      if (n === 2) return i === active ? '0' : '1';
      const d = (i - active + n) % n;
      if (d === 0) return '0';
      if (d === 1) return '1';
      if (d === n - 1) return '-1';
      if (d === 2) return '2';
      if (n >= 5 && d === n - 2) return '-2';
      return 'hidden';
    };

    const syncHeight = () => {
      if (mode !== 'stack') { stage.style.height = ''; return; }
      let maxH = 260;
      cards.forEach(c => {
        const prevMin = c.style.minHeight;
        c.style.minHeight = '0px';
        const h = Math.ceil(c.scrollHeight);
        c.style.minHeight = prevMin;
        if (h > maxH) maxH = h;
      });
      stage.style.height = maxH + 'px';
    };

    const render = () => {
      deck.dataset.mode = mode;
      deck.dataset.active = String(active);
      group.dataset.expanded = String(mode === 'grid');
      if (countEl) countEl.textContent = `${active + 1} / ${n}`;
      if (toggleBtn) {
        const expanded = mode === 'grid';
        toggleBtn.setAttribute('aria-expanded', String(expanded));
        if (toggleTxt) toggleTxt.textContent = expanded ? 'Stack view' : `Show all (${n})`;
      }
      cards.forEach((card, i) => {
        const pos = mode === 'stack' ? relPos(i) : '0';
        card.dataset.pos = pos;
        card.style.transform = '';
        card.style.filter = '';
        card.classList.remove('dragging');
        if (mode === 'stack' && pos !== '0') card.setAttribute('aria-hidden', 'true');
        else card.removeAttribute('aria-hidden');
        if (mode === 'grid') card.style.animationDelay = `${Math.min(i * 40, 240)}ms`;
        else card.style.animationDelay = '';
      });
      dots.forEach((dot, i) => dot.setAttribute('aria-selected', String(i === active)));
      syncHeight();
    };

    const go = idx => {
      active = ((idx % n) + n) % n;
      render();
      requestAnimationFrame(() => { fitEqs(); syncHeight(); });
    };

    if (prevBtn) prevBtn.addEventListener('click', () => go(active - 1));
    if (nextBtn) nextBtn.addEventListener('click', () => go(active + 1));
    if (toggleBtn) toggleBtn.addEventListener('click', () => {
      mode = mode === 'stack' ? 'grid' : 'stack';
      render();
      requestAnimationFrame(() => { fitEqs(); syncHeight(); });
    });

    deck.addEventListener('keydown', e => {
      if (mode !== 'stack') return;
      if (e.key === 'ArrowRight') { e.preventDefault(); go(active + 1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(active - 1); }
    });

    // click peeking cards behind the active card to bring them forward
    cards.forEach((card, i) => {
      card.addEventListener('click', e => {
        if (mode !== 'stack' || i === active) return;
        e.preventDefault();
        go(i);
      });
    });

    // pointer / touch swipe gesture on the front card
    let drag = null;
    stage.addEventListener('pointerdown', e => {
      if (mode !== 'stack' || e.button > 0) return;
      if (e.target.closest('a, button')) return;
      const front = cards[active];
      if (!front || !front.contains(e.target)) return;
      drag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, t0: Date.now(), locked: false, dx: 0, front };
    });
    stage.addEventListener('pointermove', e => {
      if (!drag || e.pointerId !== drag.id) return;
      const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0;
      if (!drag.locked) {
        if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
        if (Math.abs(dy) > Math.abs(dx)) { drag = null; return; }
        drag.locked = true;
        drag.front.classList.add('dragging');
        try { stage.setPointerCapture(e.pointerId); } catch (_) {}
      }
      drag.dx = dx;
      const rot = Math.max(-14, Math.min(14, dx * 0.04));
      drag.front.style.transform = `translate3d(${dx}px, ${Math.min(18, Math.abs(dx) * 0.06)}px, 0) rotate(${rot}deg)`;
      const p = Math.min(1, Math.abs(dx) / 150);
      const targetPos = dx < 0 ? '1' : (n === 2 ? '1' : '-1');
      const peek = cards.find(c => c.dataset.pos === targetPos);
      if (peek) {
        const sign = targetPos === '1' ? 1 : -1;
        const tx = sign * (34 * (1 - p * 0.55));
        const ty = 14 * (1 - p * 0.6);
        const r = sign * (3.2 * (1 - p * 0.65));
        const sc = 0.95 + 0.04 * p;
        const bl = Math.max(0, 1.6 * (1 - p));
        peek.style.transform = `translate3d(${tx}px, ${ty}px, 0) rotate(${r}deg) scale(${sc})`;
        peek.style.filter = bl > 0.05 ? `blur(${bl.toFixed(2)}px)` : 'none';
      }
    });
    const endDrag = e => {
      if (!drag || e.pointerId !== drag.id) return;
      const { locked, dx, t0 } = drag;
      drag = null;
      if (!locked) return;
      try { stage.releasePointerCapture(e.pointerId); } catch (_) {}
      const vx = dx / Math.max(1, Date.now() - t0);
      if (dx < -65 || vx < -0.45) go(active + 1);
      else if (dx > 65 || vx > 0.45) go(active - 1);
      else render();
    };
    stage.addEventListener('pointerup', endDrag);
    stage.addEventListener('pointercancel', endDrag);

    deckRelayout.push(syncHeight);
    render();
  });

  // deep-link to a specific method card (methods.html#m-fiedler) rotates its stack to the front
  const openMethodHash = () => {
    const id = location.hash && decodeURIComponent(location.hash.slice(1));
    const entry = id && deckByCardId.get(id);
    if (entry) {
      entry.go();
      entry.group.scrollIntoView({ block: 'start' });
    }
  };
  addEventListener('hashchange', openMethodHash);
  openMethodHash();
})();
