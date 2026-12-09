"""Build the 16:9 slide deck from results/results_summary.json.

    python scripts/build_slides.py [--no-render]

Outputs
    slides/slides.html          the deck (open in a browser: arrow keys / space / click to move, F for full screen)
    build/slides_png/NN.png     every slide rendered at 1920 x 1080 (checked for overflow and text contrast; scratch)
PDF: python scripts/export_pdf.py slides/slides.html slides/slides.pdf --format slides

Rules
    * Every result number is a {{json.key}} placeholder (named lookup, paper_lib.Results). check_numbers.py covers
      the slides.
    * Official MTR line colours mark the sections, ONLY as bands, dots and rules; all text is dark ink.
      Hex codes: Wikipedia, "Module:Adjacent stations/MTR" (Lua table `c`), read 27 Nov 2026,
      https://en.wikipedia.org/w/index.php?title=Module:Adjacent_stations/MTR&action=raw
    * No MTR logo, wordmark or official branding. The team comes from project_config.TEAM only.
    * Figures are single panels cropped from the paper composites by the notebook (figures/slides/, 300 dpi).
    * Slide 6 plays slides/anim_pagerank.mp4 (scripts/build_animations.py); without it the slide shows the still.
"""

from __future__ import annotations

import argparse
import html as htmlmod
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_config as cfg  # noqa: E402
from paper_lib import Results, render_katex  # noqa: E402

ROOT = cfg.ROOT
JSON_PATH = cfg.RESULTS_JSON
OUT_HTML = cfg.SLIDES_DIR / "slides.html"
PNG_DIR = cfg.BUILD_DIR / "slides_png"
FIGS = cfg.FIG_DIR / "slides"

# ---------------------------------------------------------------- sections: official MTR line colours
SECTIONS = {   # key: (route-map label, signage name, line, hex)
    "intro":   ("Intro", "Introduction", "Tsuen Wan line", "#ED1D24"),
    "data":    ("Data", "Data and model", "Island line", "#007DC5"),
    "rq1":     ("RQ1", "RQ1 · Commute burden", "Kwun Tong line", "#00AB4E"),
    "rq2":     ("RQ2", "RQ2 · Critical stations", "Tseung Kwan O line", "#7D499D"),
    "rq3":     ("RQ3", "RQ3 · Natural splits", "Tung Chung line", "#F7943E"),
    "rq4":     ("RQ4", "RQ4 · Resilience", "East Rail line", "#53B7E8"),
    "rq5":     ("RQ5", "RQ5 · Fare equity", "Tuen Ma line", "#923011"),
    "rq6":     ("RQ6", "RQ6 · Northern Link", "Airport Express", "#00888A"),
    "verdict": ("Verdict", "Verdict", "South Island line", "#BAC429"),
}
SEC_KEYS = list(SECTIONS)

# ---------------------------------------------------------------- slide content
NL = "northern_link"
UP = "northern_link.upgrades_by_key"
RK = "criticality.ranks_by_station"
BR = "burden_by_region"
K10 = "spectral.k_sweep_by_k[10]"


def fig(name: str, alt: str, cls: str = "") -> str:
    path = FIGS / name
    if not path.exists():
        raise FileNotFoundError(f"slide panel missing: {path} (run the notebook)")
    return f'<img class="fig {cls}" src="../figures/slides/{name}" alt="{alt}">'


def anim(video: str, still: str, alt: str) -> str:
    """Video (slides/<video>, made by scripts/build_animations.py) played by the deck's JS when the slide opens: muted,
    once, no controls. The static panel is the poster and the print/PDF/export fallback."""
    return (f'<div class="anim"><video class="fig" muted playsinline preload="auto" '
            f'poster="../figures/slides/{still}" src="{video}"></video>{fig(still, alt, "still")}</div>')


def stat(value: str, label: str, cls: str = "") -> str:
    return f'<div class="stat {cls}"><div class="v">{value}</div><div class="l">{label}</div></div>'


def note(text: str) -> str:
    return f'<p class="note">{text}</p>'


def slides(math: list[str]) -> list[dict]:
    """The 16 slides. `math` holds pre-rendered KaTeX HTML: [Eq. 3, cut identity]."""
    eq3, eqcut = math
    outer_time = "{{derived.outer_mean_cbd_min_low}}–{{derived.outer_mean_cbd_min_high}}"
    outer_ratio = "{{derived.outer_fare_ratio_low|.1f}}–{{derived.outer_fare_ratio_high|.1f}}"
    team_rows = "".join(f'<div class="who"><b>{fam} {giv}</b></div>' for fam, giv in cfg.TEAM)
    strip = "".join(f'<div class="seg" style="--c:{SECTIONS[k][3]}"><span>{SECTIONS[k][0]}</span></div>'
                    for k in SEC_KEYS)
    rq = [("rq1", "How unequal is the commute to the CBD?"),
          ("rq2", "Which stations does the network depend on?"),
          ("rq3", "Where does the network naturally split?"),
          ("rq4", "How does it cope with closures?"),
          ("rq5", "How are fares structured, and who pays more?"),
          ("rq6", "What does the Northern Link change?")]
    rq_html = "".join(f'<li><i class="dot" style="--c:{SECTIONS[k][3]}"></i><b>{SECTIONS[k][0]}</b>{q}</li>'
                      for k, q in rq)
    burdens = "".join(f'<div class="card"><h3>{h}</h3><p>{t}</p></div>' for h, t in [
        ("Time", "How long a trip to the CBD takes"),
        ("Fare", "What a trip to Central costs"),
        ("Fragility", "What one station closure does to the network")])

    def cand(label, key, hi=False):
        eff = "{{" + UP + "[" + key + "].eff97_gain_pct|.2f}}"
        worst = "{{" + UP + "[" + key + "].worst_drop_pct|.1f}}"
        return (label, eff, worst, hi, key)

    cands = [cand("Northern Link", "northern_link", True), cand("Kai Tak–North Point", "kai_tak_north_point"),
             cand("Olympic–HKU", "olympic_hku")]

    def bars(res: Results) -> str:
        eff_max = max(res.get(f"{UP}[{c[4]}].eff97_gain_pct") for c in cands)
        rows_e, rows_w = [], []
        for label, eff, worst, hi, key in cands:
            e = res.get(f"{UP}[{key}].eff97_gain_pct") / eff_max * 100
            w = res.get(f"{UP}[{key}].worst_drop_pct") / 25 * 100
            c = " hi" if hi else ""
            rows_e.append(f'<div class="brow{c}"><span class="bl">{label}</span><span class="bt"><i style="width:{e:.1f}%"></i></span>'
                          f'<span class="bv">+{eff}%</span></div>')
            rows_w.append(f'<div class="brow{c}"><span class="bl">{label}</span><span class="bt"><i style="width:{w:.1f}%"></i>'
                          f'<em style="left:{res.get(NL + ".worst_drop_before_pct") / 25 * 100:.1f}%"></em></span>'
                          f'<span class="bv">{worst}%</span></div>')
        return ('<div class="bars"><h4>Average efficiency gain</h4>' + "".join(rows_e) +
                '<h4>Worst single-station loss after the link <small>(tick = today, {{' + NL +
                '.worst_drop_before_pct|.1f}}%)</small></h4>' + "".join(rows_w) + "</div>")

    def burden_rows(res: Results) -> str:
        regions = [("NT East & North", "New Territories East"), ("NT West & NW", "New Territories West"),
                   ("Lantau & Airport", "Lantau"), ("Kowloon", "Kowloon"), ("Hong Kong Island", "Hong Kong Island")]
        out = []
        for key, name in regions:
            f = lambda kind: res.get(f"derived.burden_flags_by_region[{key}].{kind}")
            dot = lambda on: '<span class="bd on">●</span>' if on else '<span class="bd">–</span>'
            n = res.get(f"derived.burden_count_by_region[{key}]")
            cls = ' class="hi"' if n == 3 else ""
            out.append(f"<tr{cls}><td>{name}</td>"
                       f'<td class="num">{{{{{BR}[{key}].mean_cbd_min}}}} min {dot(f("time"))}</td>'
                       f'<td class="num">{{{{fares.fare_ratio_vs_hk_island[{key}].per_trip_to_central|.1f}}}}× {dot(f("fare"))}</td>'
                       f'<td>{{{{{BR}[{key}].top_fragile_station}}}} ({{{{{BR}[{key}].max_single_hub_drop_pct|.1f}}}}%) {dot(f("fragility"))}</td>'
                       f'<td class="num big">{{{{derived.burden_count_by_region[{key}]}}}}</td></tr>')
        return "".join(out)

    return [
        # 1 ------------------------------------------------------------------------------------------
        dict(sec="intro", layout="title", title=cfg.TITLE,
             body=f'<p class="subtitle">{cfg.SUBTITLE}</p><div class="strip">{strip}</div>'
                  f'<div class="team">{team_rows}</div>'
                  f'<p class="course">{cfg.PROJECT_LINE}</p>'),
        # 2 ------------------------------------------------------------------------------------------
        dict(sec="intro", title="A map shows connections, not burdens",
             body=f'<div class="col"><div class="cards">{burdens}</div>'
                  '<p class="hyp"><b>Hypothesis:</b> the outer New Territories carry all three burdens.</p></div>'
                  f'<ol class="rqs">{rq_html}</ol>'),
        # 3 ------------------------------------------------------------------------------------------
        dict(sec="data",
             title="A transfer-aware model matches official times to within {{validation.mae_loocv|.1f}} min",
             body='<div class="figrow">' + fig("fig01_b.png", "Model vs official journey times") +
                  fig("fig01_c.png", "Mean absolute error against the transfer penalty") + "</div>" +
                  note("Changing lines costs τ = {{validation.tau_chosen|.0f}} min, chosen by leave-one-out CV on "
                       "{{validation.n_benchmarks}} official journeys; R² = {{validation.r2|.2f}}.")),
        # 4 ------------------------------------------------------------------------------------------
        dict(sec="rq1", title="RQ1: The commute burden is regional",
             body='<div class="figmain">' + fig("fig01_a.png", "Map of minutes to the CBD") + "</div>"
                  '<div class="side">' +
                  stat("{{" + BR + "[Hong Kong Island].mean_cbd_min}} min", "mean time to the CBD, Hong Kong Island") +
                  stat(outer_time + " min", "New Territories and Lantau regions") +
                  note("CBD = Central or Admiralty, whichever is quicker. Longest: Tuen Mun, "
                       "{{commute.longest_cbd_by_station[Tuen Mun]|.0f}} min.") + "</div>"),
        # 5 ------------------------------------------------------------------------------------------
        dict(sec="rq1", title="Q-Q plots expose tails that P-P plots hide",
             body='<div class="figrow">' + fig("fig02_b.png", "Hazen Q-Q plot") + fig("fig02_c.png", "P-P plot") +
                  "</div>" +
                  note("Q-Q compares values in minutes: a floor near {{kde.lower_floor_min|.0f}} min and a light upper "
                       "tail (excess kurtosis {{kde.excess_kurtosis|.2f}}). P-P compares probabilities and squeezes the tails.")),
        # 6 ------------------------------------------------------------------------------------------
        dict(sec="rq2", title="RQ2: On an undirected network, PageRank becomes weighted degree",
             body='<div class="side mid">' + f'<div class="eqbox">{eq3}</div>' +
                  note("Links run both ways, so as the damping d → 1 each station's score is its share of the total link weight.") +
                  stat("ρ = {{criticality.spearman_d85_wdeg|.2f}}", "rank correlation with weighted degree at d&nbsp;=&nbsp;0.85") +
                  stat("ρ = {{criticality.spearman_d99_wdeg|.2f}}", "at d&nbsp;=&nbsp;0.99") + "</div>"
                  '<div class="figmain">' + anim("anim_pagerank.mp4", "fig03_a.png",
                                                 "PageRank against weighted-degree share") + "</div>"),
        # 7 ------------------------------------------------------------------------------------------
        dict(sec="rq2", title="Tai Wai is the weakest point; PageRank misses bridge stations",
             body='<div class="figmain">' + fig("fig03_b.png", "Station ranks by four measures") + "</div>"
                  '<div class="side">' +
                  stat("−{{" + RK + "[Tai Wai].eff_drop_pct|.1f}}%", "network efficiency if Tai Wai closes; it splits into "
                       "{{" + RK + "[Tai Wai].n_components|word}} parts") +
                  note("Che Kung Temple: #{{" + RK + "[Che Kung Temple].rank_eff}} by efficiency loss, "
                       "#{{" + RK + "[Che Kung Temple].rank_pr}} by PageRank.") + "</div>"),
        # 8 ------------------------------------------------------------------------------------------
        dict(sec="rq3", title="RQ3: Only {{spectral.fiedler_edges|lenword}} links hold the network together",
             body='<div class="figmain">' + fig("fig04_a.png", "Fiedler vector map with the four cut links") + "</div>"
                  '<div class="side">' + f'<div class="eqbox">{eqcut}</div>' +
                  note("y = ±1 marks each side of the split; L is the graph Laplacian. The Fiedler vector gives the "
                       "weakest balanced cut.") +
                  stat("{{spectral.fiedler_neg}} | {{spectral.fiedler_pos}}", "stations on each side, joined by "
                       "{{spectral.fiedler_edges|lenword}} links") + "</div>"),
        # 9 ------------------------------------------------------------------------------------------
        dict(sec="rq3", title="Spectral corridors follow the rails; k-means cuts across them",
             body='<div class="figrow">' + fig("fig05_a.png", "k-means corridors") +
                  fig("fig05_b.png", "Spectral corridors") + "</div>" +
                  note("<b>{{spectral.k_choice_cut_reduction_pct|.0f}}% fewer rail links cut at k = {{spectral.k_choice}}</b>, "
                       "and fewer at every k from 2 to 15. k = {{spectral.k_choice}}: silhouette peak and largest "
                       "interior eigengap.")),
        # 10 -----------------------------------------------------------------------------------------
        dict(sec="rq4", title="RQ4: Robust to chance, fragile to targeting",
             body='<div class="figmain">' + fig("fig06_a.png", "Efficiency as stations close") + "</div>"
                  '<div class="side">' +
                  stat("{{resilience.m5.mc_mean}}%", "efficiency left after 5 random closures "
                       "(5th–95th: {{resilience.m5.mc_p05}}–{{resilience.m5.mc_p95}}%)") +
                  stat("{{resilience.m5.deg_atk}}–{{resilience.m5.pr_atk}}%", "after 5 targeted closures") +
                  note("{{resilience.n_mc|,}} Monte Carlo runs; the band shows outcomes, not a confidence interval.") + "</div>"),
        # 11 -----------------------------------------------------------------------------------------
        dict(sec="rq5", title="RQ5: Fares taper; the surcharges dominate",
             body='<div class="figmain">' + fig("fig07_a.png", "Fare against rail distance with fitted taper") + "</div>"
                  '<div class="side">' +
                  stat("{{fares.elasticity_km|.2f}}", "distance elasticity: twice the distance, "
                       "+{{derived.distance_doubling_pct|.0f}}% fare") +
                  stat("+{{fares.xh_premium_pct|.0f}}%", "cross-harbour surcharge") +
                  stat("+{{fares.border_premium_pct|.0f}}%", "border surcharge") + "</div>"),
        # 12 -----------------------------------------------------------------------------------------
        dict(sec="rq5", title="Outer regions pay " + outer_ratio + "× per trip",
             body='<div class="figmain">' + fig("fig07_d.png", "Fare to Central against travel time") + "</div>"
                  '<div class="side">' +
                  stat(outer_ratio + "×", "fare per trip to Central, New Territories and Lantau vs Hong Kong Island") +
                  note("<b>Per km they pay less</b>, but that is the taper (a fixed part plus elasticity below 1), "
                       "not a subsidy.") + "</div>"),
        # 13 -----------------------------------------------------------------------------------------
        dict(sec="rq6", title="RQ6: The Northern Link saves up to {{" + NL + ".max_minutes_saved}} min",
             body='<div class="figrow">' + fig("fig08_a.png", "Northern Link alignment") +
                  fig("fig08_b.png", "Minutes saved to the north-east") + "</div>" +
                  note("Kam Sheung Road to Kwu Tung, {{" + UP + "[northern_link].end_to_end_min|.0f}} min; "
                       "interchanges priced with τ. Station positions are approximate.")),
        # 14 -----------------------------------------------------------------------------------------
        dict(sec="rq6", title="Average efficiency and robustness pick different upgrades",
             body=lambda res: '<div class="side wide">' + bars(res) + "</div>"
                  '<div class="figmain">' + fig("fig08_c.png", "Worst station losses before and after") + "</div>"),
        # 15 -----------------------------------------------------------------------------------------
        dict(sec="verdict", title="Verdict: Only New Territories East carries all three burdens",
             body=lambda res: '<table class="verdict"><thead><tr><th>Region</th><th class="num">Time to CBD</th>'
                  '<th class="num">Fare per trip vs Island</th><th>Worst hub closure</th><th class="num">Burdens</th>'
                  "</tr></thead><tbody>" + burden_rows(res) + "</tbody></table>" +
                  note("● = mean above the non-CBD station mean ({{derived.network_mean_cbd_min}} min) or the mean fare "
                       "to Central (HK${{derived.network_mean_fare_central}}), or contains Tai Wai or Admiralty.")),
        # 16 -----------------------------------------------------------------------------------------
        dict(sec="verdict", title="Limitations and conclusion",
             body='<div class="col"><ul class="lims">'
                  "<li>Travel times are modelled (validated on {{validation.n_benchmarks}} official journeys).</li>"
                  "<li>No passenger demand: every station pair counts equally.</li>"
                  "<li>The fare regression is descriptive, not causal.</li>"
                  "<li>Northern Link station positions are approximate.</li></ul>"
                  '<p class="answer">Hong Kong’s rail burden is regional, and the upgrade that raises average '
                  "efficiency is not the one that protects the weakest point.</p>"
                  f'<p class="small">{cfg.TITLE}: {cfg.SUBTITLE} · Full paper and notebook submitted</p></div>'),
    ]


# ---------------------------------------------------------------- page
CSS = """
@font-face { font-family: "Source Sans 3"; src: url("../assets/fonts/SourceSans3-Regular.ttf"); font-weight: 400; }
@font-face { font-family: "Source Sans 3"; src: url("../assets/fonts/SourceSans3-It.ttf"); font-weight: 400; font-style: italic; }
@font-face { font-family: "Source Sans 3"; src: url("../assets/fonts/SourceSans3-Semibold.ttf"); font-weight: 600; }
@font-face { font-family: "Source Sans 3"; src: url("../assets/fonts/SourceSans3-Bold.ttf"); font-weight: 700; }
@page { size: 13.333in 7.5in; margin: 0; }
:root { --ink: #16191d; --muted: #4d545c; --rule: #d5d8dc; --bg: #ffffff; --panel: #f2f2ef; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { background: #111; color: var(--ink); font-family: "Source Sans 3", "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing: antialiased; }
.slide { width: 1280px; height: 720px; position: relative; overflow: hidden; background: var(--bg);
  break-after: page; page-break-after: always; }
.band { position: absolute; top: 0; left: 0; right: 0; height: 12px; background: var(--c); }
.sign { position: absolute; top: 30px; left: 56px; display: flex; align-items: center; gap: 12px;
  font-size: 16px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--ink); }
.sign::before { content: ""; width: 40px; height: 10px; border-radius: 5px; background: var(--c); }
h1 { position: absolute; top: 60px; left: 56px; right: 56px; font-size: 36px; line-height: 1.12; font-weight: 700;
  letter-spacing: -.01em; }
.content { position: absolute; top: 146px; left: 56px; right: 56px; bottom: 100px; display: flex; gap: 36px;
  align-items: center; justify-content: center; }
.content.stack { flex-direction: column; gap: 14px; }
.figrow { display: flex; gap: 40px; justify-content: center; align-items: center; min-height: 0; flex: 1 1 auto;
  width: 100%; }
.figrow .fig { max-height: 100%; max-width: 48%; }
.figmain { flex: 1 1 auto; height: 100%; display: flex; align-items: center; justify-content: center; min-width: 0; }
.figmain .fig { max-height: 100%; max-width: 100%; }
.fig { display: block; object-fit: contain; }
.side { flex: 0 0 340px; display: flex; flex-direction: column; gap: 18px; justify-content: center; }
.side.wide { flex: 0 0 470px; }
.side.mid { flex: 0 0 390px; }
.anim { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; }
.anim video { width: 100%; max-height: 100%; background: #fff; }
.anim img.still { display: none; }
html.export .anim video { display: none; }
html.export .anim img.still { display: block; }
@media print { .anim video { display: none; } .anim img.still { display: block; } }
.small { font-size: 16px; color: var(--muted); }
.stat { border-left: 6px solid var(--c); padding: 2px 0 2px 16px; }
.stat .v { font-size: 52px; font-weight: 700; line-height: 1.0; letter-spacing: -.01em; }
.stat .l { font-size: 19px; line-height: 1.25; color: var(--muted); margin-top: 6px; }
.note { font-size: 20px; line-height: 1.3; color: var(--ink); }
.content.stack .note { flex: 0 0 auto; text-align: center; max-width: 1060px; }
.eqbox { background: var(--panel); border-left: 6px solid var(--c); padding: 16px 20px; font-size: 26px; }
.eqbox .katex-display { margin: 0; }
/* route map */
.route { position: absolute; left: 56px; right: 56px; bottom: 38px; height: 36px; }
.route .line { position: absolute; left: 0; right: 0; top: 7px; height: 4px; background: var(--rule); border-radius: 2px; }
.route .stn { position: absolute; top: 0; transform: translateX(-50%); display: flex; flex-direction: column;
  align-items: center; gap: 4px; }
.route .stn i { width: 18px; height: 18px; border-radius: 50%; background: var(--bg); border: 3px solid #9aa0a6; }
.route .stn.done i { background: #9aa0a6; }
.route .stn.cur i { background: var(--c); border-color: var(--ink); width: 20px; height: 20px; margin-top: -1px; }
.route .stn span { font-size: 13px; color: var(--muted); font-weight: 600; }
.route .stn.cur span { color: var(--ink); font-weight: 700; }
.foot { position: absolute; left: 56px; right: 56px; bottom: 9px; display: flex; justify-content: space-between;
  font-size: 13px; color: var(--muted); letter-spacing: .04em; }
/* title slide */
.slide.title h1 { top: 150px; font-size: 60px; line-height: 1.05; }
.slide.title .content { top: 236px; flex-direction: column; align-items: flex-start; justify-content: flex-start; gap: 26px; }
.subtitle { font-size: 28px; color: var(--muted); font-weight: 600; }
.strip { display: flex; width: 100%; gap: 4px; }
.strip .seg { flex: 1; border-top: 10px solid var(--c); padding-top: 8px; font-size: 15px; font-weight: 700; }
.team { display: flex; gap: 48px; }
.who { display: flex; flex-direction: column; font-size: 24px; }
.who span { font-size: 18px; color: var(--muted); }
.course { font-size: 18px; color: var(--muted); }
/* slide 2 */
.col { display: flex; flex-direction: column; gap: 22px; flex: 1 1 0; }
.cards { display: flex; flex-direction: column; gap: 14px; }
.card { background: var(--panel); border-left: 6px solid var(--c); padding: 12px 18px; }
.card h3 { font-size: 26px; font-weight: 700; }
.card p { font-size: 19px; color: var(--muted); }
.hyp { font-size: 21px; }
.rqs { list-style: none; flex: 1 1 0; display: flex; flex-direction: column; gap: 14px; }
.rqs li { display: flex; align-items: center; gap: 14px; font-size: 22px; }
.rqs b { flex: 0 0 52px; }
.dot { flex: 0 0 18px; width: 18px; height: 18px; border-radius: 50%; background: var(--c); border: 2px solid var(--ink); }
/* slide 14 bars */
.bars h4 { font-size: 19px; margin: 6px 0 8px; }
.bars h4 small { font-weight: 400; color: var(--muted); font-size: 16px; }
.bars h4 + .brow { margin-top: 0; }
.brow { display: flex; align-items: center; gap: 10px; font-size: 18px; margin: 6px 0; }
.brow .bl { flex: 0 0 165px; }
.brow .bt { flex: 1 1 auto; height: 22px; position: relative; background: transparent; }
.brow .bt i { position: absolute; left: 0; top: 0; bottom: 0; background: #9aa0a6; }
.brow.hi .bt i { background: var(--c); }
.brow .bt em { position: absolute; top: -4px; bottom: -4px; width: 3px; background: var(--ink); }
.brow .bv { flex: 0 0 64px; text-align: right; font-weight: 600; }
.brow.hi .bl, .brow.hi .bv { font-weight: 700; }
.bars h4:nth-of-type(2) { margin-top: 22px; }
/* slide 15 table */
table.verdict { border-collapse: collapse; font-size: 22px; width: 100%; }
.verdict th { font-size: 17px; text-align: left; color: var(--muted); font-weight: 600; padding: 6px 12px;
  border-top: 2px solid var(--ink); border-bottom: 1px solid var(--ink); }
.verdict td { padding: 11px 12px; border-bottom: 1px solid var(--rule); }
.verdict tbody tr:last-child td { border-bottom: 2px solid var(--ink); }
.verdict .num { text-align: right; }
.verdict td.big { font-weight: 700; font-size: 26px; }
.verdict tr.hi td { background: var(--panel); font-weight: 700; }
.verdict tr.hi td:first-child { box-shadow: inset 8px 0 0 var(--c); padding-left: 22px; }
.bd { display: inline-block; width: 22px; text-align: center; color: var(--muted); }
.bd.on { color: var(--ink); }
/* slide 16 */
.lims { font-size: 24px; line-height: 1.3; padding-left: 28px; display: flex; flex-direction: column; gap: 10px; }
.answer { font-size: 28px; font-weight: 700; line-height: 1.25; border-left: 8px solid var(--c); background: var(--panel);
  padding: 16px 22px; }
/* screen: one slide at a time, scaled to the window */
@media screen {
  html:not(.export) body { overflow: hidden; height: 100vh; }
  html:not(.export) .slide { display: none; position: absolute; left: 50%; top: 50%;
    transform: translate(-50%, -50%) scale(var(--s, 1)); }
  html:not(.export) .slide.active { display: block; }
  html.export body { background: var(--bg); }
}
@media print { html, body { background: var(--bg); } }
"""

JS = """
const S = [...document.querySelectorAll('.slide')]; let cur = 0;
function fit() { document.documentElement.style.setProperty('--s', Math.min(innerWidth / 1280, innerHeight / 720)); }
function show(k) { cur = Math.max(0, Math.min(S.length - 1, k)); S.forEach((e, j) => e.classList.toggle('active', j === cur));
  document.querySelectorAll('video').forEach(v => { v.pause(); });
  S[cur].querySelectorAll('video').forEach(v => { v.currentTime = 0; v.play().catch(() => {}); });
  history.replaceState(null, '', '#' + (cur + 1)); }
addEventListener('resize', fit);
addEventListener('keydown', e => {
  if (['ArrowRight', 'PageDown', ' ', 'Enter', 'n'].includes(e.key)) { show(cur + 1); e.preventDefault(); }
  else if (['ArrowLeft', 'PageUp', 'Backspace', 'p'].includes(e.key)) { show(cur - 1); e.preventDefault(); }
  else if (e.key === 'Home') show(0); else if (e.key === 'End') show(S.length - 1);
  else if (e.key === 'f' || e.key === 'F') { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }
});
addEventListener('click', () => show(cur + 1));
fit(); show((parseInt(location.hash.slice(1)) || 1) - 1);
"""


def route_map(sec: str) -> str:
    i = SEC_KEYS.index(sec)
    out = ['<div class="route"><div class="line"></div>']
    for j, k in enumerate(SEC_KEYS):
        cls = "cur" if j == i else ("done" if j < i else "")
        left = 100 * j / (len(SEC_KEYS) - 1)
        out.append(f'<div class="stn {cls}" style="left:{left:.3f}%"><i></i><span>{SECTIONS[k][0]}</span></div>')
    return "".join(out) + "</div>"


def build(res: Results) -> tuple[str, list[dict]]:
    """Return (deck HTML, slide list with filled titles). `res` may be a masked Results (check_numbers)."""
    math = render_katex([
        (r"\lim_{d \to 1} x_i \;=\; \pi_i \;=\; \frac{d_i^{(w)}}{\sum_k d_k^{(w)}}", True),
        (r"\operatorname{cut}(S) = \sum_{i \in S,\ j \notin S} w_{ij} = \tfrac14\, \mathbf{y}^{\top} L\, \mathbf{y}", True)])
    deck = slides(math)
    n = len(deck)
    foot = "AMA2233 · " + " · ".join(fam for fam, _ in cfg.TEAM)
    parts = []
    for i, s in enumerate(deck, 1):
        label, sign, _, colour = SECTIONS[s["sec"]]
        body = s["body"](res) if callable(s["body"]) else s["body"]
        title = res.fill(s["title"])
        s["title_filled"] = re.sub(r"<[^>]+>", "", htmlmod.unescape(title))
        s["n"] = i
        stack = " stack" if ('class="figrow"' in body or 'class="verdict"' in body) else ""
        layout = s.get("layout", "")
        parts.append(
            f'<section class="slide {layout}" id="s{i}" style="--c:{colour}">'
            f'<div class="band"></div><div class="sign">{sign}</div><h1>{title}</h1>'
            f'<div class="content{stack}">{res.fill(body)}</div>'
            f'{route_map(s["sec"])}<div class="foot"><span>{foot}</span><span>{i} / {n}</span></div></section>')
    doc = (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width, initial-scale=1">'
           f"<title>{cfg.TITLE} — slides</title>"
           f'<link rel="stylesheet" href="../assets/katex/katex.min.css"><style>{CSS}</style></head><body>\n'
           + "\n".join(parts) + f"\n<script>{JS}</script></body></html>\n")
    return doc, deck


# ---------------------------------------------------------------- render + checks
CHECK_JS = """() => {
  const lum = c => { const m = c.match(/[\\d.]+/g).map(Number); const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(m[0]) + 0.7152 * f(m[1]) + 0.0722 * f(m[2]); };
  const bgOf = el => { while (el) { const b = getComputedStyle(el).backgroundColor; const a = b.match(/[\\d.]+/g);
      if (a && (a.length < 4 || +a[3] > 0.5)) return b; el = el.parentElement; } return 'rgb(255,255,255)'; };
  const out = [];
  document.querySelectorAll('.slide').forEach((s, si) => {
    const R = s.getBoundingClientRect(); const n = si + 1;
    const h1 = s.querySelector('h1').getBoundingClientRect(); const C = s.querySelector('.content').getBoundingClientRect();
    if (h1.bottom > C.top + 1) out.push(`slide ${n}: title (${Math.round(h1.bottom - R.top)} px) runs into the content (${Math.round(C.top - R.top)} px)`);
    s.querySelectorAll('.content *').forEach(e => { const r = e.getBoundingClientRect(); if (!r.width || e.closest('.katex')) return;
      if (r.bottom > C.bottom + 1 || r.right > C.right + 1 || r.left < C.left - 1 || r.top < C.top - 1)
        out.push(`slide ${n}: ${e.tagName}.${e.className} overflows the content area`); });
    s.querySelectorAll('*').forEach(e => { if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow === 'hidden' && e !== s)
        out.push(`slide ${n}: ${e.tagName}.${e.className} clips its text`); });
    s.querySelectorAll('img').forEach(e => { if (!e.complete || !e.naturalWidth) out.push(`slide ${n}: image not loaded ${e.src}`);
      else if (e.getBoundingClientRect().width * 1.5 > e.naturalWidth * 1.35) out.push(`slide ${n}: ${e.src.split('/').pop()} upscaled > 1.35x at 1080p`); });
    s.querySelectorAll('*').forEach(e => { const t = [...e.childNodes].some(c => c.nodeType === 3 && c.textContent.trim());
      if (!t || e.closest('.katex')) return; const st = getComputedStyle(e);
      const L1 = lum(st.color), L2 = lum(bgOf(e)); const cr = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
      if (cr < 4.5) out.push(`slide ${n}: contrast ${cr.toFixed(2)} < 4.5 for "${e.textContent.trim().slice(0, 30)}"`); });
  });
  return out; }"""


def render_and_check(out_html: Path) -> list[str]:
    from playwright.sync_api import sync_playwright
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
        page.goto(out_html.resolve().as_uri() + "?export", wait_until="networkidle")
        page.evaluate("document.documentElement.classList.add('export')")
        page.evaluate("document.fonts.ready")
        problems = page.evaluate(CHECK_JS)
        for k, el in enumerate(page.query_selector_all(".slide"), 1):
            el.screenshot(path=str(PNG_DIR / f"{k:02d}.png"))
        browser.close()
    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-render", action="store_true", help="skip the PNG render and layout checks")
    args = ap.parse_args()
    res = Results(JSON_PATH)
    assert res.get("spectral.cuts_fewer_than_kmeans.fewer_at_every_k") is True, "slide 9 claims 'fewer at every k'"
    assert res.get("derived.burden_count_by_region[NT East & North]") == 3, "slide 15 title"
    doc, deck = build(res)
    assert len(deck) == 16
    OUT_HTML.parent.mkdir(exist_ok=True)
    OUT_HTML.write_text(doc)
    print(f"Wrote {OUT_HTML.relative_to(ROOT)}: {len(deck)} slides, {len(res.used)} distinct JSON keys")
    errors = []
    if not args.no_render:
        errors += render_and_check(OUT_HTML)
        print(f"Rendered {len(deck)} slides to {PNG_DIR.relative_to(ROOT)}/ at 1920x1080")
    if errors:
        print("FAILED:\n  " + "\n  ".join(errors))
        sys.exit(1)
    print("Layout and contrast checks passed.")


if __name__ == "__main__":
    main()
