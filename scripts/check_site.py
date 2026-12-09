"""Check the built website in a headless browser (fails on any problem).

    python scripts/check_site.py [--screens]

    1. Parity: the explorables' maths (window.MTR.calc), run at the study's defaults, reproduces
       results/results_summary.json -- including all single-station closures and every k of the cluster sweep.
    2. No script errors on any page, and every explorable rendered.
    3. Every KaTeX equation carries MathML.
    4. Text contrast (WCAG AA) for every visible text element and chart label, in the light and the dark theme.
    5. No horizontal overflow at 375, 768 and 1280 px; no chart mark outside its SVG; at 1280 px no display
       equation wider than its column.
    --screens also saves full-page screenshots to build/screens/ for review.
"""

from __future__ import annotations

import functools
import http.server
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_config as cfg  # noqa: E402

DOCS = cfg.ROOT / "docs"
PAGES = ["index.html", "methods.html", "map.html"]
WIDTHS = [375, 768, 1280]
EXPLORABLES = ["ex-tau", "ex-kde", "ex-pagerank", "ex-closure", "ex-fiedler", "ex-clusters", "ex-mc", "ex-fare",
               "ex-gd", "ex-reg", "ex-nol", "ex-map"]

# marks more than a few pixels outside their own <svg> mean a scale has the wrong domain
BOUNDS_JS = r"""
ids => ids.flatMap(id => {
  const out = [];
  document.querySelectorAll(`#${id} svg`).forEach(s => {
    const b = s.getBoundingClientRect(), tol = 6;
    if (!b.width) return;
    for (const e of s.querySelectorAll('path, line, circle, rect, text')) {
      const r = e.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      if (r.left < b.left - tol || r.right > b.right + tol || r.top < b.top - tol || r.bottom > b.bottom + tol) {
        out.push(`${id} (${e.tagName}${e.textContent ? ' "' + e.textContent.slice(0, 30) + '"' : ''})`); break;
      }
    }
  });
  return out;
})
"""

# returns [{what, got, want}] for every mismatch; R is results_summary.json
PARITY_JS = r"""
R => {
  const c = MTR.calc, bad = [], idx = MTR.idx;
  const r = (v, d) => Math.round(v * 10 ** d) / 10 ** d;
  const eq = (what, got, want, tol = 1e-9) => {
    if (typeof want === 'number' ? !(Math.abs(got - want) <= tol) : got !== want) bad.push({ what, got, want });
  };
  const V = R.validation, ts = c.tauStats(V.tau_chosen);
  eq('tau chosen by in-sample MAE', c.tauChosen(), V.tau_chosen);
  eq('MAE at tau', r(ts.mae, 2), V.mae_in_sample); eq('RMSE at tau', r(ts.rmse, 2), V.rmse); eq('R2 at tau', r(ts.r2, 4), V.r2);
  V.tau_grid.forEach(t => eq(`MAE at tau=${t}`, r(c.tauStats(t).mae, 2), V.mae_by_tau[String(t)], 0.0051));

  const K = R.kde, C = R.commute;
  eq('Silverman bandwidth', r(c.silverman(), 2), K.bandwidth_silverman_min);
  eq('KDE peaks at h', c.kdeModes(c.silverman()).length, K.n_modes.h_silverman);
  eq('KDE peaks at h/2', c.kdeModes(c.silverman() / 2).length, K.n_modes.h_half);
  eq('skewness', r(c.skew(), 3), C.skew_cbd); eq('excess kurtosis', r(c.exKurt(), 3), K.excess_kurtosis);

  const P = R.criticality, p85 = c.prStats(0.85), p99 = c.prStats(0.99);
  eq('PageRank iterations at d=0.85', p85.iters, P.pr_iters_d85);
  eq('Spearman at d=0.85', r(p85.rho, 4), P.spearman_d85_wdeg); eq('Spearman at d=0.99', r(p99.rho, 4), P.spearman_d99_wdeg);
  eq('L1 to pi at d=0.99', r(p99.l1, 5), P.l1_d99_stationary);
  for (const [st, v] of Object.entries(P.ranks_by_station)) {
    const cl = c.closure(new Set([idx[st]]));
    eq(`closure loss ${st}`, cl.lossPct, v.eff_drop_pct, 0.0051); eq(`closure pieces ${st}`, cl.pieces, v.n_components);
  }

  const S = R.spectral;
  eq('Fiedler cut weight', r(c.cutWeight(c.fiedlerSign()), 6), S.fiedler_cut, 2e-6);
  eq('Fiedler links cut', c.cutLinks(c.fiedlerSign()), S.fiedler_edges.length);
  eq('Fiedler west side', c.fiedlerSign().filter(v => v === 0).length, S.fiedler_neg);
  for (const row of S.k_sweep) {
    const k = row.k, st = c.kStats(k);
    eq(`k=${k} links cut, spectral`, st.cutSp, row.cut_edges_sp); eq(`k=${k} links cut, k-means`, st.cutKm, row.cut_edges_km);
    eq(`k=${k} eigengap`, r(st.gap, 4), row.eigengap, 1.01e-4);
    eq(`k=${k} rail silhouette, spectral`, r(st.silSp, 4), row.sil_rail_sp, 1.01e-4);
    eq(`k=${k} rail silhouette, k-means`, r(st.silKm, 4), row.sil_rail_km, 1.01e-4);
  }

  const Rs = R.resilience, m5 = c.mcStats(5, Rs.n_mc);
  eq('MC mean m=5', r(m5.mean, 1), Rs.m5.mc_mean); eq('MC median m=5', r(m5.median, 1), Rs.m5.mc_median);
  eq('MC p05 m=5', r(m5.p05, 1), Rs.m5.mc_p05); eq('MC p95 m=5', r(m5.p95, 1), Rs.m5.mc_p95);
  const m10 = c.mcStats(10, Rs.n_mc);
  eq('MC mean m=10', r(m10.mean, 1), Rs.m10.mc_mean);
  for (const [N, se] of Object.entries(Rs.se_m5_by_N)) eq(`MC SE m=5 N=${N}`, r(c.mcStats(5, +N).se, 3), se);
  eq('PageRank attack m=5', r(MTR.D.resilience.attacks.pagerank.curve[5], 1), Rs.m5.pr_atk);

  const F = R.fares, gi = c.gdInfo(), run = c.gdRun(1);
  eq('GD learning rate 1/L', r(gi.lr, 4), F.gd.learning_rate); eq('condition number', r(gi.kappa, 2), F.gd.condition_number);
  eq('GD iterations at 1/L', run.iters, F.gd.iterations, 1);
  eq('GD diverges above 2/L', c.gdRun(2.05).diverged, true);
  eq('doubling the distance', r(c.doublingPct(), 1), R.derived.distance_doubling_pct);
  const lg = MTR.D.fares.reg.lam_grid, Rr = F.regularisation;
  eq('Ridge lambda (1-SE)', lg[c.oneSE('ridge')], Rr.ridge_lambda_cv, Rr.ridge_lambda_cv * 1e-3);
  eq('Lasso lambda (1-SE)', lg[c.oneSE('lasso')], Rr.lasso_lambda_cv, Rr.lasso_lambda_cv * 1e-3);
  eq('Lasso non-zero terms', c.nonzero('lasso', c.oneSE('lasso')), Rr.lasso_n_nonzero);

  eq('Northern Link max saving', r(c.nolMax(), 1), R.northern_link.max_minutes_saved);
  return { bad, checked: Object.keys(P.ranks_by_station).length };
}
"""

# every visible text node's colour against its effective background; returns failures
CONTRAST_JS = r"""
() => {
  const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const bgOf = el => {
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage !== 'none' && !cs.backgroundImage.startsWith('linear-gradient')) return null;  // over media: skip
      const c = parse(cs.backgroundColor); if (c && c[3] > 0.5) return c;
    }
    return parse(getComputedStyle(document.body).backgroundColor);
  };
  const fails = []; let n = 0;
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    if (!t.textContent.trim()) continue;
    const el = t.parentElement;
    if (!el || seen.has(el)) continue; seen.add(el);
    if (el.closest('.katex-mathml, .vh, .skip, noscript, details:not([open]) > :not(summary), .tip, dialog:not([open]), .route ol')) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || +cs.opacity === 0) continue;
    const inSvg = el instanceof SVGElement;
    const fg = parse(inSvg ? cs.fill : cs.color); const bg = bgOf(inSvg ? el.closest('.chart') || el : el);
    if (!fg || !bg || fg[3] < 0.5) continue;
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 700;
    const need = size >= 24 || (bold && size >= 18.66) ? 3 : 4.5;
    const k = ratio(fg, bg); n++;
    if (k < need - 0.01) fails.push(`${k.toFixed(2)} < ${need}: "${t.textContent.trim().slice(0, 40)}" (${el.tagName.toLowerCase()}.${(el.getAttribute('class') || '').split(' ')[0]})`);
  }
  return { n, fails: [...new Set(fails)].slice(0, 40) };
}
"""


def serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    handler = functools.partial(Quiet, directory=str(DOCS))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/"


def main() -> None:
    from playwright.sync_api import sync_playwright
    screens = "--screens" in sys.argv
    shots = cfg.ROOT / "build" / "screens"
    if screens:
        shots.mkdir(parents=True, exist_ok=True)
    R = json.loads(cfg.RESULTS_JSON.read_text())
    srv, base = serve()
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for theme in ("light", "dark"):
            for w in WIDTHS:
                ctx = browser.new_context(viewport={"width": w, "height": 900}, color_scheme=theme, reduced_motion="reduce")
                page = ctx.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                for name in PAGES:
                    page.goto(base + name, wait_until="networkidle")
                    page.wait_for_timeout(300)
                    where = f"{name} ({theme}, {w}px)"
                    for e in errors:
                        problems.append(f"{where}: script error: {e}")
                    errors.clear()
                    if name != "methods.html":
                        missing = page.evaluate("ids => ids.filter(id => { const e = document.getElementById(id); "
                                                "return e && (e.dataset.error || !e.querySelector('svg')); })", EXPLORABLES)
                        problems += [f"{where}: explorable {m} did not render" for m in missing]
                        problems += [f"{where}: {m} draws outside its chart" for m in page.evaluate(BOUNDS_JS, EXPLORABLES)]
                    over = page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
                    if over > 0:
                        problems.append(f"{where}: page is {over}px wider than the viewport")
                    page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
                    page.wait_for_timeout(100)
                    con = page.evaluate(CONTRAST_JS)
                    problems += [f"{where}: contrast {f}" for f in con["fails"]]
                    if theme == "light" and w == 1280:
                        no_mml = page.evaluate("() => [...document.querySelectorAll('.katex')].filter(k => "
                                               "!k.querySelector('.katex-mathml math')).length")
                        n_eq = page.evaluate("() => document.querySelectorAll('.katex').length")
                        if no_mml:
                            problems.append(f"{where}: {no_mml} of {n_eq} equations have no MathML")
                        page.wait_for_timeout(300)
                        clipped = page.evaluate("() => [...document.querySelectorAll('.eq .body')].filter(b => "
                                                "b.clientWidth && b.scrollWidth > b.clientWidth + 2)"
                                                ".map(b => b.closest('[id]')?.id || '?')")
                        problems += [f"{where}: display equation in #{i} is wider than its column" for i in clipped]
                        print(f"  {name}: {n_eq} equations with MathML, {con['n']} text elements contrast-checked")
                        if name == "index.html":
                            out = page.evaluate(PARITY_JS, R)
                            problems += [f"parity: {b['what']}: browser {b['got']} vs results {b['want']}" for b in out["bad"]]
                            print(f"  parity: {out['checked']} single closures and every headline recomputed in the browser")
                    if screens:
                        page.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = false)")
                        page.screenshot(path=str(shots / f"{name.split('.')[0]}-{theme}-{w}.png"), full_page=True)
                ctx.close()
        browser.close()
    srv.shutdown()
    if problems:
        print("FAILED (site check):\n  " + "\n  ".join(problems[:80]))
        sys.exit(1)
    print(f"Site check passed: {len(PAGES)} pages x {len(WIDTHS)} widths x 2 themes; parity, MathML, contrast, overflow.")


if __name__ == "__main__":
    main()
