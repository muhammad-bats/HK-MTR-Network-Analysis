<!-- Template for README.md, built by scripts/build_readme.py. Edit this file, never README.md.
     {{json.key|spec}} = a value from results/results_summary.json (scripts/paper_lib.py specs);
     <<TOKEN>> = a value from scripts/project_config.py. Hand-typed result numbers fail the build. -->
<div align="center">

<sub>A NETWORK ANALYSIS OF THE HONG KONG MTR</sub>

# <<TITLE>>

### *<<SUBTITLE>>*

A transfer-aware graph model of Hong Kong’s {{commute.n_stations}}-station MTR network that measures who travels longest, who pays most, and which single closure would split the city.

[![Interactive Journal](https://img.shields.io/badge/Interactive_Journal-Live_Site-D55E00?style=flat-square)](<<PAGES_URL>>)
[![Methods](https://img.shields.io/badge/Methods-Formula_Cards-141413?style=flat-square)](<<PAGES_URL>><<SITE_METHODS>>)
[![Station Map](https://img.shields.io/badge/Station_Map-Interactive-0072B2?style=flat-square)](<<PAGES_URL>><<SITE_MAP>>)
[![Paper PDF](https://img.shields.io/badge/Paper-PDF-5e5d59?style=flat-square)](<<PAGES_URL>><<SITE_PAPER>>)
[![Reproducible](https://img.shields.io/badge/Pipeline-run__all.sh-009E73?style=flat-square)](#reproduce)
[![Code: MIT](https://img.shields.io/badge/Code-MIT-5e5d59?style=flat-square)](LICENSE)
[![Content: CC BY 4.0](https://img.shields.io/badge/Content-CC_BY_4.0-5e5d59?style=flat-square)](LICENSE-CONTENT.md)

[Read the interactive site](<<PAGES_URL>>) · [Browse the methods](<<PAGES_URL>><<SITE_METHODS>>) · [Open the station map](<<PAGES_URL>><<SITE_MAP>>) · [View web slides](<<PAGES_URL>><<SITE_SLIDES>>) · [Download paper (PDF)](<<PAGES_URL>><<SITE_PAPER>>)

</div>

---

| **{{burden_by_region[Hong Kong Island].mean_cbd_min}} vs {{derived.outer_mean_cbd_min_low}}–{{derived.outer_mean_cbd_min_high}} min** | **−{{northern_link.worst_drop_before_pct|.1f}}%** | **{{derived.outer_fare_ratio_low|.1f}}–{{derived.outer_fare_ratio_high|.1f}}×** | **{{northern_link.worst_drop_before_pct|.1f}}% → {{northern_link.worst_drop_after_pct|.1f}}%** |
| :---: | :---: | :---: | :---: |
| Mean commute to the CBD:<br>HK Island vs New Territories & Lantau | Network efficiency lost if<br>**Tai Wai** closes (splits in {{criticality.ranks_by_station[Tai Wai].n_components|word}}) | Outer-region fare per trip<br>relative to Hong Kong Island | Worst single-station loss before<br>and after the **Northern Link** |

<br>

<p align="center">
  <img src="docs/assets/pagerank.gif" width="840" alt="Animation: PageRank power iteration on the MTR network graph, bubbles growing as scores converge, then the damping factor moving from 0.85 to 0.99.">
</p>

<p align="center">
  <em>PageRank converging on the MTR graph. At damping d = 0.85 it requires {{criticality.pr_iters_d85}} iterations and correlates only moderately with weighted degree (ρ = {{criticality.spearman_d85_wdeg|.2f}}). As d → 1 it collapses onto weighted degree (ρ = {{criticality.spearman_d99_wdeg|.2f}} at d = 0.99), systematically missing bridge stations whose closure splits the network.</em>
</p>

---

## The Question & Research Programme

A schematic transit map shows which stations connect; it conceals **who travels longest**, **who pays most**, and **where one closure splits the city**. This study places three burdens — **Time**, **Fare**, and **Fragility** — onto a single validated, transfer-aware graph model (`{{commute.n_stations}}` stations, `{{commute.n_edges}}` physical links, LOOCV-estimated transfer penalty τ = {{validation.tau_chosen}} min) to test whether the outer New Territories carry all three burdens simultaneously.

| Chapter | Research Question | Method | Headline Result | Interactive |
| :--- | :--- | :--- | :--- | :---: |
| **Model** | How long does each trip take when transfers are priced? | Line-expanded Dijkstra; τ by LOOCV over {{validation.tau_grid|len}} values | LOOCV MAE **{{validation.mae_loocv}} min**, R² = {{validation.r2|.3f}} on {{validation.n_benchmarks}} official routes | [Model](<<PAGES_URL>>#model) |
| **RQ1** | How unequal is commute time to the CBD across regions? | Gaussian KDE (Silverman *h* = {{kde.bandwidth_silverman_min}} min), Hazen Q-Q & P-P | HK Island **{{burden_by_region[Hong Kong Island].mean_cbd_min}} min** vs outer regions **{{derived.outer_mean_cbd_min_low}}–{{derived.outer_mean_cbd_min_high}} min** (skew {{commute.skew_cbd|.2f}}) | [RQ1](<<PAGES_URL>>#rq1) |
| **RQ2** | Do local centrality metrics identify the most critical stations? | Damped PageRank vs weighted degree & single-station global efficiency loss | **Tai Wai** costs **−{{northern_link.worst_drop_before_pct|.1f}}%**; Che Kung Temple is #{{criticality.ranks_by_station[Che Kung Temple].rank_eff}} by loss but #{{criticality.ranks_by_station[Che Kung Temple].rank_pr}} by PageRank | [RQ2](<<PAGES_URL>>#rq2) |
| **RQ3** | Where are the network’s natural seams and corridors? | Fiedler bisection & normalised spectral clustering vs geographic *k*-means | {{spectral.fiedler_neg}} \| {{spectral.fiedler_pos}} split across {{spectral.fiedler_edges|lenword}} links; at *k* = {{spectral.k_choice}}, spectral cuts **{{spectral.k_choice_cut_reduction_pct|.0f}}% fewer links** | [RQ3](<<PAGES_URL>>#rq3) |
| **RQ4** | How does efficiency decay under random vs targeted closures? | {{resilience.n_mc|,}} Monte Carlo runs (5th–95th percentile band) vs degree/PageRank/betweenness attacks | After five closures: **{{resilience.m5.mc_mean}}%** left if random, **{{resilience.m5.deg_atk}}%** if targeted by degree | [RQ4](<<PAGES_URL>>#rq4) |
| **RQ5** | How are fares structured, and who pays more per trip vs per km? | Log-log OLS (closed-form & GD), origin-clustered SEs, grouped CV, Ridge & Lasso | Distance elasticity **{{fares.elasticity_km|.2f}}**; cross-harbour **+{{fares.xh_premium_pct}}%**, border **+{{fares.border_premium_pct}}%**; CV error **{{fares.cv_typical_error_pct}}%** | [RQ5](<<PAGES_URL>>#rq5) |
| **RQ6** | Does the Northern Link protect the weakest point or lift average speed? | Counterfactual links evaluated on the transfer-aware graph & λ₂ perturbation | Saves up to **{{northern_link.max_minutes_saved}} min** ({{northern_link.max_saved_origin}} → {{northern_link.max_saved_destination}}); cuts worst loss **{{northern_link.worst_drop_before_pct|.1f}}% → {{northern_link.worst_drop_after_pct|.1f}}%** | [RQ6](<<PAGES_URL>>#rq6) |

---

## Regional Verdict: Who Carries Hong Kong’s Rail Burden?

The triple-burden hypothesis is **only partly confirmed**. Outer regions bear time and fare burdens together, whereas structural fragility concentrates at narrow bottlenecks. **NT East & North** is the sole region carrying all three burdens; **Hong Kong Island** carries fragility alone (Admiralty); **Kowloon** carries none.

| Region | Stations | Mean CBD Time | Mean Fare (Central) | Mean Fare / km | Weakest Station (Closure Loss) | Burdens Carried |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: |
| **NT East & North** | {{burden_by_region[NT East & North].n_stations}} | **{{burden_by_region[NT East & North].mean_cbd_min}} min** | **HK\${{burden_by_region[NT East & North].mean_fare_central|.2f}}** | HK\${{burden_by_region[NT East & North].mean_fare_per_km|.2f}} | **{{burden_by_region[NT East & North].top_fragile_station}}** (−{{burden_by_region[NT East & North].max_single_hub_drop_pct|.1f}}%) | **{{derived.burden_count_by_region[NT East & North]}}** *(Time · Fare · Fragility)* |
| **NT West & NW** | {{burden_by_region[NT West & NW].n_stations}} | **{{burden_by_region[NT West & NW].mean_cbd_min}} min** | **HK\${{burden_by_region[NT West & NW].mean_fare_central|.2f}}** | HK\${{burden_by_region[NT West & NW].mean_fare_per_km|.2f}} | {{burden_by_region[NT West & NW].top_fragile_station}} (−{{burden_by_region[NT West & NW].max_single_hub_drop_pct|.1f}}%) | **{{derived.burden_count_by_region[NT West & NW]}}** *(Time · Fare)* |
| **Lantau & Airport** | {{burden_by_region[Lantau & Airport].n_stations}} | **{{burden_by_region[Lantau & Airport].mean_cbd_min}} min** | **HK\${{burden_by_region[Lantau & Airport].mean_fare_central|.2f}}** | HK\${{burden_by_region[Lantau & Airport].mean_fare_per_km|.2f}} | {{burden_by_region[Lantau & Airport].top_fragile_station}} (−{{burden_by_region[Lantau & Airport].max_single_hub_drop_pct|.1f}}%) | **{{derived.burden_count_by_region[Lantau & Airport]}}** *(Time · Fare)* |
| **Hong Kong Island** | {{burden_by_region[Hong Kong Island].n_stations}} | {{burden_by_region[Hong Kong Island].mean_cbd_min}} min | HK\${{burden_by_region[Hong Kong Island].mean_fare_central|.2f}} | HK\${{burden_by_region[Hong Kong Island].mean_fare_per_km|.2f}} | **{{burden_by_region[Hong Kong Island].top_fragile_station}}** (−{{burden_by_region[Hong Kong Island].max_single_hub_drop_pct|.1f}}%) | **{{derived.burden_count_by_region[Hong Kong Island]}}** *(Fragility)* |
| **Kowloon** | {{burden_by_region[Kowloon].n_stations}} | {{burden_by_region[Kowloon].mean_cbd_min}} min | HK\${{burden_by_region[Kowloon].mean_fare_central|.2f}} | HK\${{burden_by_region[Kowloon].mean_fare_per_km|.2f}} | {{burden_by_region[Kowloon].top_fragile_station}} (−{{burden_by_region[Kowloon].max_single_hub_drop_pct|.1f}}%) | **{{derived.burden_count_by_region[Kowloon]}}** *(None)* |

> **Upgrade trade-off:** The **Northern Link** is the only tested link that reduces worst-case single-station loss ({{northern_link.worst_drop_before_pct|.1f}}% → {{northern_link.worst_drop_after_pct|.1f}}%), though it barely moves algebraic connectivity (λ₂ +{{northern_link.lambda2_gain_pct}}%). Conversely, an urban **Kai Tak–North Point** link lifts network-wide average efficiency more (+{{northern_link.upgrades_by_key[kai_tak_north_point].eff97_gain_pct|.2f}}% vs +{{northern_link.upgrades_by_key[northern_link].eff97_gain_pct|.2f}}%). Average efficiency and worst-case robustness point to different investments.

---

## Selected Figures

**Figure 1 · Modelled CBD commute times and timetable validation.** Travel time rises steeply with distance from the harbour, and the transfer-aware graph reproduces {{validation.n_benchmarks}} published MTR journey times (LOOCV MAE {{validation.mae_loocv}} min, R² = {{validation.r2|.3f}}).

![Map of modelled travel time to the CBD and model-versus-official journey-time scatter](figures/fig01_network_and_validation.png)

**Figure 3 · Local centrality vs global closure loss.** Local importance measures miss structural bridges: Che Kung Temple ranks #{{criticality.ranks_by_station[Che Kung Temple].rank_eff}} by efficiency loss when closed, yet only #{{criticality.ranks_by_station[Che Kung Temple].rank_pr}} by PageRank.

![PageRank against weighted degree, and a rank slope chart of station importance](figures/fig03_pagerank_vs_criticality_slope.png)

**Figure 5 · Spectral rail corridors vs geographic clustering.** Normalised spectral clustering follows the rail lines, cutting {{spectral.k_choice_cut_reduction_pct|.0f}}% fewer links than geographic *k*-means at *k* = {{spectral.k_choice}}.

![k-means and spectral corridor maps at k = {{spectral.k_choice}}, with silhouette and eigengap across k](figures/fig05_corridors_and_k_sweep.png)

**Figure 8 · Northern Link alignment and travel-time savings.** The planned link saves up to {{northern_link.max_minutes_saved}} min between north-west and north-east New Territories and is the only candidate that lowers worst single-station closure loss.

![Northern Link alignment map and minutes saved between the north-west and north-east New Territories](figures/fig08_northern_link.png)

<details>
<summary><strong>View remaining paper figures (distribution diagnostics, Fiedler cut, Monte Carlo &amp; fares)</strong></summary>

<br>

**Figure 2 · Commute distribution diagnostics (KDE, Q-Q & P-P).** Mildly right-skewed (skewness {{commute.skew_cbd|.2f}}) with a hard lower floor and a light upper tail.

![Commute time KDE, Q-Q, and P-P diagnostics](figures/fig02_commute_kde_qq_pp.png)

**Figure 4 · Fiedler bisection and reordered adjacency matrix.** The weakest structural cut separates {{spectral.fiedler_neg}} and {{spectral.fiedler_pos}} stations across {{spectral.fiedler_edges|lenword}} links.

![Fiedler cut map and reordered adjacency matrix](figures/fig04_fiedler_cut_and_matrix.png)

**Figure 6 · Monte Carlo closures vs targeted attacks.** Across {{resilience.n_mc|,}} random closure runs, {{resilience.m5.mc_mean}}% of efficiency survives five random closures versus {{resilience.m5.deg_atk}}% under degree-targeted attacks.

![Monte Carlo resilience curve and targeted attack comparison](figures/fig06_monte_carlo_resilience.png)

**Figure 7 · Fare taper, surcharges, and regularisation.** Distance elasticity is {{fares.elasticity_km|.2f}}; gradient descent matches closed-form OLS within {{fares.gd.max_abs_gap_vs_ols|sci}}.

![Fare equity, surcharge premiums, and regularisation paths](figures/fig07_fare_equity.png)

</details>

---

## Validation, Sensitivity & Automated Verification

Every headline result is tested against the transfer penalty τ and guarded by automated checks across the entire publication stack.

### Transfer-Penalty (τ) Sensitivity

| τ (min) | Tai Wai Closure Loss | Worst Loss w/ Northern Link | Max Northern Link Saving | Mean CBD Time, NT East |
| :---: | :---: | :---: | :---: | :---: |
| {{validation.tau_sensitivity_headlines[3.5].tau|.1f}} | {{validation.tau_sensitivity_headlines[3.5].tai_wai_loss_pct|.1f}}% | {{validation.tau_sensitivity_headlines[3.5].worst_loss_after_nol_pct|.1f}}% | {{validation.tau_sensitivity_headlines[3.5].nol_max_saving_min}} min | {{validation.tau_sensitivity_headlines[3.5].mean_cbd_min_by_region[NT East & North]}} min |
| **{{validation.tau_sensitivity_headlines[4].tau|.1f}} *(chosen)*** | **{{validation.tau_sensitivity_headlines[4].tai_wai_loss_pct|.1f}}%** | **{{validation.tau_sensitivity_headlines[4].worst_loss_after_nol_pct|.1f}}%** | **{{validation.tau_sensitivity_headlines[4].nol_max_saving_min}} min** | **{{validation.tau_sensitivity_headlines[4].mean_cbd_min_by_region[NT East & North]}} min** |
| {{validation.tau_sensitivity_headlines[4.5].tau|.1f}} | {{validation.tau_sensitivity_headlines[4.5].tai_wai_loss_pct|.1f}}% | {{validation.tau_sensitivity_headlines[4.5].worst_loss_after_nol_pct|.1f}}% | {{validation.tau_sensitivity_headlines[4.5].nol_max_saving_min}} min | {{validation.tau_sensitivity_headlines[4.5].mean_cbd_min_by_region[NT East & North]}} min |
| {{validation.tau_sensitivity_headlines[5].tau|.1f}} | {{validation.tau_sensitivity_headlines[5].tai_wai_loss_pct|.1f}}% | {{validation.tau_sensitivity_headlines[5].worst_loss_after_nol_pct|.1f}}% | {{validation.tau_sensitivity_headlines[5].nol_max_saving_min}} min | {{validation.tau_sensitivity_headlines[5].mean_cbd_min_by_region[NT East & North]}} min |

### Zero-Hand-Typed-Numbers Architecture

- **Single source of truth:** The notebook writes every numerical result to [`results/results_summary.json`](results/results_summary.json) and browser datasets to [`results/site_data.json`](results/site_data.json). The paper, slide deck, website, and this README are generated strictly from templates.
- **PDF & template auditing:** [`scripts/check_numbers.py`](scripts/check_numbers.py) masks every template placeholder to reject hand-typed digits, then extracts text from both PDFs (`paper.pdf`, `slides.pdf`) and matches every printed number against `results_summary.json` within its displayed rounding.
- **Browser-side mathematical parity:** [`scripts/check_site.py`](scripts/check_site.py) launches headless Chromium across light and dark themes at 375 / 768 / 1280 px to verify that `window.MTR.calc` (recomputing Dijkstra, KDE, PageRank, spectral cuts, Monte Carlo, OLS/GD/Ridge/Lasso, and all {{commute.n_stations}} single-station closures live in JavaScript) reproduces `results_summary.json`, alongside MathML presence, WCAG AA text contrast, and zero layout overflow.
- **In-notebook assertions & privacy gate:** Key modelling decisions (such as the choice of *k* = {{spectral.k_choice}}) are asserted directly in the notebook, and `run_all.sh` finishes with a full repository & PDF metadata privacy scan.

---

## Explore the Deliverables

| Deliverable | Hosted on the Website | In This Repository |
| :--- | :--- | :--- |
| **Interactive Journal** *(Findings + live D3 explorables)* | [Open the site](<<PAGES_URL>>) | [`docs/index.html`](docs/index.html) · built from [`site_src/`](site_src/) & [`scripts/build_site.py`](scripts/build_site.py) |
| **Methods Reference** *(Interactive formula card stacks)* | [Browse methods](<<PAGES_URL>><<SITE_METHODS>>) | [`docs/methods.html`](docs/methods.html) |
| **Interactive Station Map** *(Commute time & closure fragility)* | [Open the map](<<PAGES_URL>><<SITE_MAP>>) | [`docs/map.html`](docs/map.html) · [`figures/interactive_commute_and_fragility.html`](figures/interactive_commute_and_fragility.html) |
| **Presentation Deck** *(Standalone web slides & PDF)* | [Open the slides](<<PAGES_URL>><<SITE_SLIDES>>) | [`slides/slides.pdf`](slides/slides.pdf) · [`slides/slides.html`](slides/slides.html) |
| **Research Paper** *(A4 typeset PDF)* | [Read the paper](<<PAGES_URL>><<SITE_PAPER>>) | [`paper/paper.pdf`](paper/paper.pdf) · [`paper/paper_sections.py`](paper/paper_sections.py) |
| **Analysis Notebook** *(Full computation & figures)* | — | [`notebooks/mtr_network_analysis.ipynb`](notebooks/mtr_network_analysis.ipynb) |

---

## Reproduce

```bash
conda env create -f environment.yml
conda activate hk-mtr-network-analysis
python -m playwright install chromium
./run_all.sh
```

`run_all.sh` executes the full pipeline from raw data in roughly **<<RUNTIME>>** on an Apple-silicon laptop: data preparation → notebook execution → PageRank animation rendering → paper & slide PDF export → README regeneration → static site build → Playwright browser parity & contrast checks → PDF number audit → privacy scan.

To run against an existing Conda environment without activating it first:

```bash
CONDA_ENV=<name> ./run_all.sh
```

The paper PDF embeds system **Times New Roman** when available; otherwise it falls back cleanly to the bundled metric-compatible **TeX Gyre Termes** and prints a warning.

---

## Repository Structure

```text
HK-MTR-Network-Analysis/
├── DESIGN.md                  # Editorial design system tokens, contrast table & rules
├── run_all.sh                 # End-to-end 10-step reproducible build & verification pipeline
├── environment.yml            # Conda environment specification
├── data/
│   ├── raw/                   # Official MTR & Wikidata inputs (read-only)
│   └── processed/             # Cleaned station, edge, validation & fare tables
├── notebooks/
│   └── mtr_network_analysis.ipynb   # Primary analysis; writes results/ and figures/
├── results/
│   ├── results_summary.json   # Single source of truth for every published number
│   └── site_data.json         # Structured graph & model arrays for live browser math
├── site_src/
│   ├── site.css               # Journal stylesheet (light/dark tokens, route nav, card stacks)
│   ├── site.js                # Theme toggle, route-map spy, swipeable Methods decks, lightbox
│   └── charts/                # Modular D3 explorables + window.MTR.calc (00_core..09_map)
├── paper/                     # paper_sections.py template, paper.html, paper.pdf
├── slides/                    # slides.html, slides.pdf, anim_pagerank.mp4
├── figures/                   # 300-dpi paper figures & cropped single panels for slides
├── scripts/                   # prepare_data, build_paper, build_slides, build_animations,
│                              # build_readme, build_site, export_pdf, check_site, check_numbers
├── docs/                      # Built GitHub Pages site (index, methods, map, slides, paper.pdf)
└── assets/                    # Bundled fonts (Source Serif 4, Source Sans 3, IBM Plex Mono,
                               # TeX Gyre Termes), offline KaTeX, and vendored D3
```

---

## Limitations

- **Modelled travel times:** Journey times are estimated from the transfer-aware graph rather than observed passenger taps, though validated against {{validation.n_benchmarks}} official journeys (LOOCV MAE {{validation.mae_loocv}} min).
- **No passenger demand data:** Every station pair carries equal weight, so closure losses measure network topology rather than ridership volume.
- **Unmodelled operational dynamics:** Headways, platform dwell variations, crowding, and peak-hour bottlenecks are excluded.
- **Uniform transfer penalty:** One τ applies system-wide — conservative at walkways like Central–Hong Kong, optimistic across paid-area gate transfers such as Tsim Sha Tsui–East Tsim Sha Tsui.
- **Descriptive fare model:** Log-log regression captures the structure of a formula-set fare table; coefficients are descriptive associations, not causal effects.
- **Approximate Northern Link geometry:** Planned station coordinates and journey times follow published MTR and Highways Department alignment documents.

---

## Authorship, Data & Licences

Originated as a team course project (*AMA2233 Data Analytics and Visualization*, The Hong Kong Polytechnic University, Nov 2026) by **<<LEAD>>** (project lead), <<COAUTHORS_AND>>. This repository and its interactive journal site are independently maintained by **<<LEAD>>**, who designed the analysis plan, rebuilt the transfer-aware validation pipeline, engineered the automated paper/slide/site generators with browser and PDF number checks, and built the interactive web edition.

- **MTR datasets** (lines, stations, fares) © MTR Corporation Limited, obtained via [DATA.GOV.HK](https://data.gov.hk/) under its [terms of use](https://data.gov.hk/en/terms-and-conditions).
- **Station coordinates** from [Wikidata](https://www.wikidata.org/) (property P625), released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- **Typography & libraries:** Source Sans 3, Source Serif 4, and IBM Plex Mono (SIL Open Font License); TeX Gyre Termes (GUST Font License); KaTeX (MIT); D3 (ISC); design system adapted from a `getdesign.md` analysis.
- **Project licences:** Code under the [MIT License](LICENSE); paper, figures, slides, and prose under [CC BY 4.0](LICENSE-CONTENT.md). Not affiliated with or endorsed by MTR Corporation.

## Citation

If you reference this study, please cite it using [`CITATION.cff`](CITATION.cff) (or GitHub’s **“Cite this repository”** button).
