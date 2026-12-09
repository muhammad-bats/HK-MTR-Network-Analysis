---
version: "DESIGN.md Pro"
name: MTR Research Journal (adapted from the Anthropic analysis)
analyzedBy: getdesign.md
license: "getdesign.md License — https://getdesign.md/license"
# Adapted from a third-party analysis of Anthropic's site; not affiliated with Anthropic. Keep the analyzedBy and license lines when copying or sharing this file.
description: "A quiet editorial research journal on warm ivory paper for the HK MTR network study. A sans-bold lead phrase runs straight into a serif sentence; controls are small oat pills; the MTR line colours appear only as thin bands and dots beside text; near-black bands frame the hero and footer. Charts are Okabe–Ito with one vermilion accent."

colors:
  canvas: "#faf9f5"
  surface-card: "#f5f4ed"
  surface-strong: "#e8e6dc"
  surface-dark: "#141413"
  hairline: "#dedcd1"
  hairline-strong: "#c2c0b6"
  ink: "#141413"
  ink-muted: "#5e5d59"
  ink-faint: "#b0aea5"
  link: "#1f5fa8"
  accent-text: "#b3460b"
  on-dark: "#faf9f5"
  on-dark-muted: "#b0aea5"

colors-dark:
  canvas: "#1a1917"
  surface-card: "#24231f"
  surface-strong: "#2e2d29"
  hairline: "#3d3d3a"
  hairline-strong: "#55544f"
  ink: "#f0eee6"
  ink-muted: "#b0aea5"
  ink-faint: "#9a988f"
  link: "#8fb8e8"
  accent-text: "#f0905a"

chart:
  light: { accent: "#D55E00", blue: "#0072B2", green: "#009E73", purple: "#A8478A", context: "#8a877d", faint: "#b8b5aa" }
  dark:  { accent: "#F07F3C", blue: "#3D9BE0", green: "#2EBD8F", purple: "#E08DBC", context: "#8f8d84", faint: "#55544f" }

mtr-lines:
  # Identity only. Every line-colour mark carries a 1px ink keyline and sits beside a text label.
  intro:   { line: "Tsuen Wan",        hex: "#ED1D24" }
  data:    { line: "Island",           hex: "#007DC5" }
  rq1:     { line: "Kwun Tong",        hex: "#00AB4E" }
  rq2:     { line: "Tseung Kwan O",    hex: "#7D499D" }
  rq3:     { line: "Tung Chung",       hex: "#F7943E" }
  rq4:     { line: "East Rail",        hex: "#53B7E8" }
  rq5:     { line: "Tuen Ma",          hex: "#923011" }
  rq6:     { line: "Airport Express",  hex: "#00888A" }
  verdict: { line: "South Island",     hex: "#BAC429" }

typography:
  reading:  { fontFamily: "Source Serif 4", fontSize: 19px, lineHeight: 1.6, weight: 400 }
  ui:       { fontFamily: "Source Sans 3", fontSize: 16px, lineHeight: 1.45 }
  label:    { fontFamily: "IBM Plex Mono", fontSize: 12px, letterSpacing: 0.08em, transform: uppercase }
  display:  { fontFamily: "Source Sans 3", fontSize: "clamp(36px, 6vw, 64px)", weight: 700, lineHeight: 1.05 }
  statement-lead: { fontFamily: "Source Sans 3", weight: 700 }
  statement-body: { fontFamily: "Source Serif 4", weight: 400 }
  math:     { fontFamily: KaTeX, output: "htmlAndMathml" }

shape:
  radius-control: 10px
  radius-card: 14px
  radius-pill: 999px
  button-height: 36px
  shadow: none
  rule: "1px solid hairline"

layout:
  measure: 68ch
  wide: 1180px
  gutter: "clamp(16px, 4vw, 40px)"
  breakpoints: { phone: 768px, desk: 1080px }
---

# MTR Research Journal

## Intent
The site reads like a research journal: one long ivory page per argument, serif prose at a
comfortable measure, numbers and figures as the evidence. The mathematics is part of the reading, so
every method appears in the open as a formula, a plain-language reading and live numbers.

## Contrast (checked with `contrast.py`)
| Pair | Ratio |
|---|---|
| ink on canvas, light | 17.50 |
| ink-muted on canvas / card / strong, light | 6.26 / 5.98 / 5.27 |
| link on canvas, light | 6.11 |
| accent-text on canvas, light | 5.25 |
| on-dark / on-dark-muted on surface-dark | 17.50 / 8.29 |
| ink on canvas / card, dark | 15.12 / 13.54 |
| ink-muted on canvas / card / strong, dark | 7.90 / 7.07 / 6.20 |
| ink-faint on canvas, dark | 6.08 |
| link / accent-text on canvas, dark | 8.52 / 7.40 |
| chart accent / blue / green / purple / context on canvas, light | 3.67 / 4.92 / 3.25 / 5.07 / 3.41 |
| chart accent / blue / green / purple / context on canvas, dark | 6.53 / 5.83 / 7.36 / 7.28 / 5.28 |

`chart.faint` is for background structure (unused track, grid lines) only and never carries information.

MTR line colours below 3:1 on a canvas: Kwun Tong 2.87, Tung Chung 2.15, East Rail 2.14 and
South Island 1.81 on light; Tseung Kwan O 2.77 and Tuen Ma 2.22 on dark. They therefore never stand
alone: every band, dot or stroke has a 1px ink keyline and a text label beside it.

## Rules
- **Headlines.** A crisp sans-bold display heading (`head-main`) stacked directly above a larger serif deck (`head-deck`) and followed by normal serif reading copy.
- **Labels.** Uppercase IBM Plex Mono for kicker labels, axis titles and key numbers.
- **Surfaces.** No shadows. Hairline rules and oat cards separate content. Figures sit on `surface-card` in both themes.
- **Controls.** 36px tall, 10px radius, oat fill; the active state is ink fill with ivory text. Cross-page links render as hairline buttons or MTR-line route chips rather than plain underlined links. Sliders show their value in mono.
- **Navigation.** Sticky header with the MTR transit ring emblem (`HK Rail Network`), chapter route-map stops on Findings, and a segmented page switcher (`Findings` / `Methods` / `Map`) accessible at all viewport widths.
- **Method decks.** On `methods.html`, each topic group defaults to a swipable 1-card stack with slanted, blurred cards peeking behind and a `Show all` / `Stack view` toggle; `Limitations` cards on Findings remain static.
- **Charts.** One accent per chart for the finding; everything else in context grey. Direct labels instead of legends where possible.
- **Maths.** KaTeX with MathML. Each method panel has three layers: the formula with a glossary of symbols, a derivation or intuition, and the live numbers from this study.
- **Numbers.** Every number on the page comes from `results/results_summary.json` or `results/site_data.json`; none is typed by hand.
- **Motion.** Subtle cubic-bezier transitions for interactive decks and buttons; all transitions and animations are disabled under `prefers-reduced-motion`.
