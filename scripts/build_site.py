"""Build the GitHub Pages site in docs/ from results/ (no hand-typed results).

    python scripts/build_site.py

Outputs (docs/ is served as the site root)
    docs/index.html            the findings page: one chapter per research question, each with explorable figures,
                               an open maths panel (formula and glossary, why it works, this study's numbers) and the
                               paper's static figure
    docs/methods.html          every method used, as formula cards in seven groups, linked to the chapters
    docs/map.html              the station map on its own page (D3 SVG)
    docs/slides/               the slide deck, standalone
    docs/paper.pdf             the paper
    docs/assets/               CSS/JS from site_src/, D3 (vendored), site data, subset web fonts, KaTeX, figures, media

Content and numbers
    * The paper is the source of the site's claims: paper/paper_sections.py is run through a recording Doc, so each
      figure caption, finding, equation, Table 4, Table 5, RQ wording and limitation is the paper's own.
    * Site-only prose (SITE, METHODS below) uses the same {{json.key|spec}} placeholders (paper_lib.Results).
    * The explorables compute from results/site_data.json in the browser; scripts/check_site.py checks that they
      reproduce results_summary.json at the study's defaults.
    * Number check (fails the build): every page is also built with every placeholder masked and the maths blanked;
      any digit left in the visible text must be removed by a labelled allow-list rule (check_numbers.ALLOW +
      SITE_ALLOW). Text written by the explorables' scripts is computed, not typed, and is excluded.
"""

from __future__ import annotations

import html as htmlmod
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "paper"))
import project_config as cfg  # noqa: E402
import build_paper  # noqa: E402
import paper_sections  # noqa: E402
from build_slides import SECTIONS  # noqa: E402  (official MTR line colours per section, shared with the slides)
from check_numbers import ALLOW, NUM  # noqa: E402
from paper_lib import Results, render_katex  # noqa: E402

ROOT = cfg.ROOT
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
FIG_OUT = ASSETS / "figures"
SRC = ROOT / "site_src"
SITE_DATA = cfg.RESULTS_JSON.parent / "site_data.json"
NEUTRAL = "#5e5d59"                       # sections that are not an MTR-line section (checks, links)

# site sections in page order: (id, nav label, colour, signage text)
NAV = [
    ("intro", "Intro", SECTIONS["intro"][3], "Introduction"),
    ("model", "Model", SECTIONS["data"][3], SECTIONS["data"][1]),
    *[(k, SECTIONS[k][0], SECTIONS[k][3], SECTIONS[k][1]) for k in ("rq1", "rq2", "rq3", "rq4", "rq5", "rq6")],
    ("verdict", "Verdict", SECTIONS["verdict"][3], "Synthesis · Who carries the burden"),
    ("checks", "Checks", NEUTRAL, "Validation and limitations"),
]
NAV_COLOUR = {sid: c for sid, _, c, _ in NAV}

B = "burden_by_region"
NL = "northern_link"
UP = "northern_link.upgrades_by_key"
RK = "criticality.ranks_by_station"
TS = "validation.tau_sensitivity_headlines"
K10 = "spectral.k_sweep_by_k[10]"              # the chosen k (the notebook asserts k_choice == 10)
OUTER_TIME = "{{derived.outer_mean_cbd_min_low}}–{{derived.outer_mean_cbd_min_high}}"
OUTER_FARE = "{{derived.outer_fare_ratio_low|.1f}}–{{derived.outer_fare_ratio_high|.1f}}"
TW_LOSS = "{{" + NL + ".worst_drop_before_pct|.1f}}"
TW_AFTER = "{{" + NL + ".worst_drop_after_pct|.1f}}"
REGIONS = ["NT West & NW", "NT East & North", "Lantau & Airport", "Kowloon", "Hong Kong Island"]

PITCH = ("A validated, transfer-aware graph model of Hong Kong’s {{commute.n_stations}}-station MTR network — "
         "quantifying who travels longest, who pays most, and which single closure would fracture the city.")

HERO_STATS = [
    ("{{" + B + "[Hong Kong Island].mean_cbd_min}} vs " + OUTER_TIME,
     "minutes to the CBD on average: Hong Kong Island vs the New Territories and Lantau"),
    (TW_LOSS + "%", "of global network efficiency lost if Tai Wai closes — the single weakest point"),
    (OUTER_FARE + "×", "the Hong Kong Island fare per trip, paid by outer-region riders"),
    (TW_LOSS + "% → " + TW_AFTER + "%", "worst single-station closure loss before and after the Northern Link"),
]

BURDENS = [("Time", "Quickest transfer-aware journey from each station to Central or Admiralty."),
           ("Fare", "Adult Octopus fare to Central — separating per-trip cost from per-kilometre rate."),
           ("Fragility", "Share of network-wide global efficiency lost when a single station shuts down.")]


def ex(eid: str, title: str, sub: str, fig: str) -> dict:
    return dict(id=eid, title=title, sub=sub, fig=fig)


# Site-only prose per chapter.
#   title    short, high-impact sans-bold main heading
#   deck     larger serif sub-heading directly under the main heading
#   explore  explorable figures (the JS module that fills each id lives in site_src/charts/)
#   math     the open maths panel: eqs (paper labels or ("tex", ...)), gloss [(symbol, meaning)], why [paragraphs],
#            live [(label, value)] and the method cards it draws on (methods.html anchors)
SITE = {
    "model": dict(
        title="A Transfer-Aware Network Model",
        deck="Pricing every line change reproduces official timetable journeys across all regions with high fidelity.",
        figs=["network"],
        explore=[ex("ex-tau", "Calibrate the transfer penalty",
                    "Every line change costs τ minutes. Sweep τ across the candidate grid to see how modelled journeys "
                    "track official MTR timings — error reaches its minimum at the chosen value.", "network")],
        explain=("Stations form the nodes and rail links the edges, weighted by scheduled ride time. Because each line "
                 "at an interchange is modelled as its own node, every transfer incurs a penalty τ = "
                 "{{validation.tau_chosen}} min — estimated by leave-one-out cross-validation against "
                 "{{validation.n_benchmarks}} official MTR journey times rather than assumed."),
        math=dict(
            title="Shortest journeys and global efficiency",
            eqs=[("tex", r"d_{ij} = \min_{P:\, i \to j} \sum_{e \in P} w_e, \qquad "
                         r"w_e = \begin{cases} t_e & \text{ride} \\ \tau & \text{change of line} \end{cases}"),
                 "eff"],
            gloss=[(r"d_{ij}", "quickest modelled journey from station i to station j, in minutes"),
                   (r"t_e", "ride time of a link: dwell time plus distance over the line’s cruise speed"),
                   (r"\tau", "transfer penalty paid at every change of line"),
                   (r"E(G)", "global efficiency: the mean of the inverse journey times over all ordered pairs")],
            why=["Expanding each interchange into one node per line turns every transfer into a directed edge of cost "
                 "\\(\\tau\\), ensuring Dijkstra’s algorithm charges every line change exactly once and never permits "
                 "zero-cost transfers.",
                 "Global efficiency averages \\(1/d_{ij}\\) rather than \\(d_{ij}\\), so disconnected station pairs "
                 "contribute \\(0\\) instead of infinity. This allows network-splitting closures to be scored on a "
                 "continuous, finite scale.",
                 "\\(\\tau\\) is selected over a candidate grid by leave-one-out cross-validation: each benchmark route "
                 "is predicted using the \\(\\tau\\) calibrated on the remaining routes, keeping the reported error "
                 "strictly out of sample."],
            live=[("Transfer penalty τ", "{{validation.tau_chosen}} min"),
                  ("Cross-validated mean abs. error", "{{validation.mae_loocv}} min"),
                  ("Cross-validated RMSE", "{{validation.rmse_loocv}} min"),
                  ("R² against official times", "{{validation.r2|.3f}}"),
                  ("Stations and links", "{{commute.n_stations}} and {{commute.n_edges}}")],
            cards=["m-dijkstra", "m-efficiency", "m-loocv"]),
        finding=("<b>Validated against the official timetable.</b> Across {{validation.n_benchmarks}} published MTR "
                 "routes, the transfer-aware graph achieves a leave-one-out mean absolute error of "
                 "{{validation.mae_loocv}} min (R² = {{validation.r2|.3f}}).")),
    "rq1": dict(
        title="The Outer Commute Gap",
        deck="Travel times to the CBD shift sharply by region, bounded by a hard urban floor and a light upper tail.",
        figs=["commute"],
        explore=[ex("ex-kde", "Explore the CBD commute distribution",
                    "Each station contributes one kernel of width h. Vary the bandwidth or kernel shape, or switch to "
                    "normal Q-Q and P-P diagnostics to inspect departures in the tails.", "commute")],
        explain=("Each station’s commute time is its fastest transfer-aware journey to Central or Admiralty. The "
                 "distribution is bounded below near the harbour and tapers lightly at the top — tail departures "
                 "exposed clearly by the Q-Q plot yet compressed into the corners of the P-P plot. Long commutes are "
                 "not isolated outliers; they follow geography across the New Territories and Lantau."),
        math=dict(
            title="Kernel density estimation and normal probability plots",
            eqs=[("tex", r"\hat f_h(x) = \frac{1}{nh}\sum_{i=1}^{n} K\!\left(\frac{x - x_i}{h}\right), \qquad "
                         r"K_{\mathrm{G}}(u) = \tfrac{1}{\sqrt{2\pi}} e^{-u^2/2}, \quad K_{\mathrm{E}}(u) = \tfrac34 (1-u^2)_+"),
                 ("tex", r"h_{\mathrm{S}} = 1.06\, s\, n^{-1/5}, \qquad p_i = \frac{i - 0.5}{n}, \quad z_i = \Phi^{-1}(p_i)")],
            gloss=[(r"x_i", "CBD time of the i-th station (CBD stations themselves are excluded)"),
                   (r"K", "kernel function: Gaussian or Epanechnikov, each integrating to one"),
                   (r"h", "bandwidth controlling the smoothness of the density estimate"),
                   (r"s", "sample standard deviation"),
                   (r"\Phi", "standard normal cumulative distribution function")],
            why=["Because the estimate averages unit-area kernels, it integrates to one for any \\(h\\). Narrow \\(h\\) "
                 "tracks local station clusters (high variance); wide \\(h\\) blurs regional structure (high bias).",
                 "Silverman’s rule minimises asymptotic integrated squared error under normality. With a hard urban "
                 "floor and distant outer branches, it can over-smooth, so the half-bandwidth sensitivity is audited "
                 "alongside it.",
                 "A Q-Q plot compares quantiles directly, magnifying departures in the tails; a P-P plot compares "
                 "cumulative probabilities, compressing tail behaviour into its corners."],
            live=[("Silverman bandwidth", "{{kde.bandwidth_silverman_min}} min"),
                  ("Peaks at Silverman’s h", "{{kde.n_modes.h_silverman}}"),
                  ("Peaks at half that h", "{{kde.n_modes.h_half}}"),
                  ("Mean and median", "{{commute.mean_cbd_min|.1f}} and {{commute.median_cbd_min|.1f}} min"),
                  ("Skewness, excess kurtosis", "{{commute.skew_cbd|.2f}}, {{kde.excess_kurtosis|.2f}}")],
            cards=["m-kde", "m-silverman", "m-qq", "m-moments"])),
    "rq2": dict(
        title="Local Centrality Misses Structural Bridges",
        deck="PageRank converges toward weighted degree, overlooking bottleneck stations whose removal fractures the network.",
        figs=["criticality"],
        explore=[ex("ex-pagerank", "Sweep the PageRank damping factor",
                    "Power iteration recomputes station rankings live as you vary d. Watch scores collapse onto "
                    "weighted-degree share while iteration counts rise sharply.", "criticality"),
                 ex("ex-closure", "Simulate station closures live",
                    "Select one or more stations on the map to close them and recompute every shortest path on the "
                    "transfer-aware graph directly in your browser.", "criticality")],
        explain=("PageRank and weighted degree capture local connectivity, whereas single-station closure tests "
                 "measure systemic damage to network-wide efficiency. The two rankings diverge most sharply at "
                 "structural bridges such as Che Kung Temple — modest on local centrality, yet devastating when "
                 "removed."),
        math=dict(
            title="PageRank, its limit, and the cost of a closure",
            eqs=["pagerank", "stationary",
                 ("tex", r"\Delta E_s = 100 \times \frac{E(G) - E(G \setminus s)}{E(G)}")],
            gloss=[(r"\mathbf{x}", "PageRank vector, one share per station, summing to one"),
                   (r"d", "damping factor: the probability of following a link rather than teleporting"),
                   (r"A = W D^{-1}", "column-stochastic transition matrix built from link conductances 1/t"),
                   (r"\pi_i", "station i’s share of weighted degree"),
                   (r"G \setminus s", "the network with station s and all its line-nodes removed")],
            why=["Each power-iteration step contracts L1 error by a factor \\(d\\): "
                 "\\(\\lVert \\mathbf{x}_{t+1} - \\mathbf{x}_t \\rVert_1 \\le d\\, \\lVert \\mathbf{x}_t - \\mathbf{x}_{t-1} \\rVert_1\\), "
                 "so convergence scales as \\(\\log(\\varepsilon)/\\log d\\) and slows sharply as \\(d \\to 1\\).",
                 "Without teleportation, a random walk on an undirected weighted graph obeys detailed balance, "
                 "\\(\\pi_i A_{ji} = \\pi_j A_{ij}\\), whose unique stationary distribution is weighted-degree share. "
                 "PageRank therefore remains fundamentally local regardless of how many iterations it runs.",
                 "A station closure is inherently global: it forces every path passing through the node to reroute or "
                 "sever. Global efficiency loss therefore surfaces bridge bottlenecks that local rankings overlook."],
            live=[("Power iterations at \\(d = 0.85\\)", "{{criticality.pr_iters_d85}}"),
                  ("Spearman ρ with degree, \\(d = 0.85\\)", "{{criticality.spearman_d85_wdeg|.2f}}"),
                  ("Spearman ρ with degree, \\(d = 0.99\\)", "{{criticality.spearman_d99_wdeg|.2f}}"),
                  ("Closing Tai Wai", "−{{" + RK + "[Tai Wai].eff_drop_pct|.1f}}% efficiency, "
                   "{{" + RK + "[Tai Wai].n_components|word}} pieces")],
            cards=["m-pagerank", "m-stationary", "m-spearman", "m-betweenness"])),
    "rq3": dict(
        title="Natural Seams Along the Rail Lines",
        deck="Spectral partitioning exposes a {{spectral.fiedler_edges|lenword}}-link divide and corridors that follow actual tracks rather than geography.",
        figs=["fiedler", "corridors"],
        explore=[ex("ex-fiedler", "Sweep the Fiedler bisection threshold",
                    "Stations are ordered by their Fiedler eigenvector coordinate. Slide the threshold to inspect how "
                    "links cut, cut weight, and ratio cut respond across the network.", "fiedler"),
                 ex("ex-clusters", "Partition the network into k corridors",
                    "Compare normalised spectral clustering against geographic k-means across any k, scored by rail "
                    "links severed and rail-time silhouette.", "corridors")],
        explain=("The Fiedler vector — the eigenvector of the second-smallest Laplacian eigenvalue — identifies the "
                 "network’s weakest structural seam. It bisects Hong Kong into a western/urban side of "
                 "{{spectral.fiedler_neg}} stations and an eastern/north-eastern side of {{spectral.fiedler_pos}} "
                 "stations linked by only {{spectral.fiedler_edges|lenword}} connections. At k = {{spectral.k_choice}}, "
                 "normalised spectral clustering aligns with rail corridors, whereas geographic k-means slices across "
                 "them."),
        math=dict(
            title="The graph Laplacian and spectral partitioning",
            eqs=["cut", ("tex", r"\lambda_2 = \min_{\mathbf{v} \perp \mathbf{1},\ \mathbf{v} \neq \mathbf{0}} "
                                r"\frac{\mathbf{v}^{\top} L\, \mathbf{v}}{\mathbf{v}^{\top}\mathbf{v}}, \qquad "
                                r"\mathbf{v}^{\top} L\, \mathbf{v} = \sum_{(i,j)} w_{ij}\,(v_i - v_j)^2"),
                 "lsym"],
            gloss=[(r"W,\ D", "link conductances 1/t, and the diagonal matrix of weighted degrees"),
                   (r"\mathbf{y}", "partition indicator: plus one on one side of the cut, minus one on the other"),
                   (r"\lambda_2,\ \mathbf{v}_2", "algebraic connectivity and the Fiedler vector"),
                   (r"L_{\mathrm{sym}}", "normalised graph Laplacian used for k-way spectral clustering")],
            why=["Each edge contributes \\(w_{ij}(y_i - y_j)^2\\), equalling \\(4 w_{ij}\\) when severed and "
                 "\\(0\\) when intact — yielding the exact \\(\\tfrac14\\) factor in the cut identity.",
                 "Optimising directly over \\(\\pm 1\\) assignments is combinatorial. Relaxing \\(\\mathbf{y}\\) to "
                 "real vectors orthogonal to \\(\\mathbf{1}\\) produces a Rayleigh quotient minimised by "
                 "\\(\\mathbf{v}_2\\), whose sign pattern defines the spectral bisection.",
                 "For k corridors, each station is embedded via the first k eigenvectors of \\(L_{\\mathrm{sym}}\\), "
                 "row-normalised to unit length, and clustered by k-means (Ng, Jordan and Weiss). A prominent eigengap "
                 "\\(\\lambda_{k+1} - \\lambda_k\\) indicates a natural partition scale."],
            live=[("Algebraic connectivity λ₂", "{{spectral.lambda2_LG|.4f}}"),
                  ("Cut weight of the Fiedler split", "{{spectral.fiedler_cut|.3f}}"),
                  ("Sides of the split", "{{spectral.fiedler_neg}} and {{spectral.fiedler_pos}} stations"),
                  ("Links cut at the chosen k", "{{" + K10 + ".cut_edges_sp}} spectral vs {{" + K10 + ".cut_edges_km}} k-means"),
                  ("Rail silhouette at the chosen k", "{{" + K10 + ".sil_rail_sp|.3f}} vs {{" + K10 + ".sil_rail_km|.3f}}")],
            cards=["m-laplacian", "m-fiedler", "m-njw", "m-eigengap"])),
    "rq4": dict(
        title="Random Failures vs Targeted Attacks",
        deck="The network absorbs random disruptions smoothly, but collapses rapidly when central hubs fail in sequence.",
        figs=["resilience"],
        explore=[ex("ex-mc", "Monte Carlo failure trajectories vs targeted attacks",
                    "Adjust the closure count and sample size N. The shaded envelope captures the spread of random "
                    "outcomes while the readout tracks how standard error shrinks as N grows.", "resilience")],
        explain=("Removing stations sequentially — either at random across {{resilience.n_mc|,}} Monte Carlo trials or "
                 "deliberately by centrality rank — exposes a stark structural asymmetry. Random disruptions erode "
                 "global efficiency gradually, leaving {{resilience.m5.mc_mean}}% intact after five closures, whereas "
                 "targeted attacks cut remaining efficiency to {{resilience.m5.deg_atk}}–{{resilience.m5.pr_atk}}%."),
        math=dict(
            title="Monte Carlo estimation",
            eqs=[("tex", r"\hat\mu_m = \frac{1}{N}\sum_{r=1}^{N} E_r(m), \qquad "
                         r"\mathrm{SE}(\hat\mu_m) = \frac{s_m}{\sqrt{N}}"),
                 ("tex", r"\text{band}_m = \big[\, q_{0.05}(E_{1..N}(m)),\ q_{0.95}(E_{1..N}(m)) \,\big]")],
            gloss=[(r"E_r(m)", "efficiency remaining, as a share of baseline, after m random closures in run r"),
                   (r"N", "number of independent Monte Carlo runs"),
                   (r"s_m", "sample standard deviation across runs at m closures"),
                   (r"q_p", "the p-th empirical quantile across runs")],
            why=["Because runs are independent draws, the central limit theorem governs the sample mean with standard "
                 "error \\(s_m/\\sqrt N\\): quadrupling the simulation budget halves estimation error.",
                 "The percentile envelope is not a confidence interval. It captures the intrinsic spread of random "
                 "closure outcomes, so its width stays stable as \\(N\\) grows while uncertainty in the mean narrows.",
                 "Targeted attacks remove stations sequentially by centrality rank. Comparing those trajectories "
                 "against the random band quantifies how sharply vulnerability concentrates in a handful of hubs."],
            live=[("Runs", "{{resilience.n_mc|,}}"),
                  ("Mean efficiency left, five closures", "{{resilience.m5.mc_mean}}%"),
                  ("5th–95th percentile of runs", "{{resilience.m5.mc_p05}}–{{resilience.m5.mc_p95}}%"),
                  ("Standard error at all runs", "{{resilience.se_m5_by_N[1000]}} points"),
                  ("Targeted, PageRank order", "{{resilience.m5.pr_atk}}%")],
            cards=["m-mc", "m-band", "m-attack"])),
    "rq5": dict(
        title="Tapering Fares, Steep Surcharges",
        deck="Sub-linear distance scaling masks high per-trip outer fares while harbour and border premiums dominate the schedule.",
        figs=["fares"],
        explore=[ex("ex-fare", "Inspect the fare taper and surcharges",
                    "Every marker is an origin–destination pair. Scrub along rail distance to compare fitted adult "
                    "Octopus fares across same-side, cross-harbour, and border trips.", "fares"),
                 ex("ex-gd", "Fit the model by gradient descent",
                    "The same least-squares objective solved iteratively. Adjust the learning rate to inspect the "
                    "stable convergence regime and the instability threshold above \\(2/L\\).", "fares"),
                 ex("ex-reg", "Shrink a high-degree model with Ridge and Lasso",
                    "A degree-ten polynomial in log distance regularised by L2 or L1 penalties. Sweep λ to observe "
                    "smooth shrinkage under Ridge versus exact variable selection under Lasso.", "fares")],
        explain=("A log-log regression separates the distance taper from discrete surcharges for crossing the harbour, "
                 "crossing the border, and travelling to Lantau. Because fares scale sub-linearly with distance "
                 "(elasticity {{fares.elasticity_km|.2f}}), long journeys appear cheaper per kilometre even though "
                 "outer-region riders still pay " + OUTER_FARE + "× the Island fare per trip — a direct consequence "
                 "of concavity, not a targeted subsidy."),
        math=dict(
            title="Log-log regression, gradient descent and regularisation",
            eqs=["fare",
                 ("tex", r"\mathbf{b}_{t+1} = \mathbf{b}_t - \eta\, (H\mathbf{b}_t - \tfrac{1}{n} Z^{\top}\mathbf{y}), "
                         r"\qquad H = \tfrac{1}{n} Z^{\top} Z, \quad \eta = 1/L"),
                 ("tex", r"\widehat{V}_{\mathrm{CR1}} = c\, (X^{\top}X)^{-1} \Big(\sum_{g} X_g^{\top} \hat{\mathbf{e}}_g "
                         r"\hat{\mathbf{e}}_g^{\top} X_g\Big) (X^{\top}X)^{-1}"),
                 "penalty"],
            gloss=[(r"F_{ij},\ k_{ij}", "adult Octopus fare and rail distance between stations i and j"),
                   (r"\beta_1", "distance elasticity: doubling the distance multiplies the fare by \\(2^{\\beta_1}\\)"),
                   (r"\mathrm{XH},\ \mathrm{Border},\ \mathrm{Lantau}", "surcharge indicators; each adds \\(e^{\\beta} - 1\\) to the fare"),
                   (r"L", "largest eigenvalue of H (maximum curvature); κ is the condition number"),
                   (r"g", "origin station: pairs sharing an origin correlate, so standard errors are clustered by g")],
            why=["Log transformation linearises a power law \\(F \\propto k^{\\beta_1}\\) and turns multiplicative "
                 "surcharges into constant vertical shifts; \\(\\beta_1 < 1\\) directly encodes a distance taper.",
                 "Ordinary least squares is a strictly convex quadratic bowl. At step size \\(1/L\\), error contracts "
                 "at least by \\((1 - 1/\\kappa)\\) per step, while steps above \\(2/L\\) diverge; feature "
                 "standardisation keeps \\(\\kappa\\) well conditioned.",
                 "Ridge shrinks all coefficients smoothly toward zero; the sharp corners of the L1 ball drive "
                 "redundant Lasso coefficients to exact zero. λ is chosen via the one-standard-error rule under "
                 "origin-grouped cross-validation."],
            live=[("Distance elasticity β₁", "{{fares.elasticity_km|.2f}}"),
                  ("Doubling the distance", "+{{derived.distance_doubling_pct}}% fare"),
                  ("Cross-harbour and border premiums", "+{{fares.xh_premium_pct|.0f}}% and +{{fares.border_premium_pct|.0f}}%"),
                  ("Gradient descent", "{{fares.gd.iterations}} steps, κ = {{fares.gd.condition_number}}"),
                  ("Lasso keeps", "{{fares.regularisation.lasso_n_nonzero}} of {{fares.regularisation.lasso_n_terms}} terms")],
            cards=["m-ols", "m-premium", "m-cluster", "m-gd", "m-cv", "m-ridge"])),
    "rq6": dict(
        title="Robustness Over Average Speed",
        deck="The Northern Link relieves the network’s single weakest point and cuts north-to-north journeys, even where an urban link lifts the mean more.",
        figs=["nol"],
        explore=[ex("ex-nol", "Compare journeys before and after the Northern Link",
                    "Select any origin station to inspect travel-time savings across the entire network once the "
                    "planned corridor opens.", "nol")],
        explain=("The planned Northern Link joins Kam Sheung Road in the north-west to Kwu Tung in the north-east "
                 "(using published approximate station alignments). Evaluating it alongside two urban alternatives on "
                 "the transfer-aware graph exposes a fundamental planning trade-off between average efficiency and "
                 "worst-case resilience."),
        math=dict(
            title="Why a long link barely moves λ₂",
            eqs=[("tex", r"w_{\mathrm{link}} = \Big(\sum_{e \in \mathrm{link}} t_e\Big)^{-1}"),
                 ("tex", r"\Delta\lambda_2 \approx w_{ab}\, (v_{2,a} - v_{2,b})^2")],
            gloss=[(r"t_e", "ride time of each segment along the proposed corridor"),
                   (r"w_{\mathrm{link}}", "effective conductance of the link: segments in series add like resistors"),
                   (r"a,\ b", "the two existing stations joined by the link"),
                   (r"v_{2,a}", "Fiedler eigenvector coordinate of station a")],
            why=["Inserting a link of conductance \\(w_{ab}\\) adds the rank-one update "
                 "\\(w_{ab}(\\mathbf{e}_a - \\mathbf{e}_b)(\\mathbf{e}_a - \\mathbf{e}_b)^{\\top}\\) to \\(L\\). "
                 "First-order perturbation shows \\(\\lambda_2\\) rises appreciably only when the link is both "
                 "fast (high conductance) and spans opposite ends of \\(\\mathbf{v}_2\\).",
                 "Although the Northern Link bridges the Fiedler cut, four sequential segments keep its effective "
                 "conductance modest, so \\(\\lambda_2\\) barely shifts. Its decisive contribution lies in tail "
                 "robustness: Tai Wai ceases to be a single point of failure between the two halves."],
            live=[("Link conductance", "{{" + NL + ".nol_conductance_per_min|.3f}} per min"),
                  ("Share of today’s cut weight", "{{" + NL + ".nol_share_of_cut_weight_pct}}%"),
                  ("λ₂ gain", "+{{" + NL + ".lambda2_gain_pct}}%"),
                  ("Largest saving on one trip", "{{" + NL + ".max_minutes_saved}} min"),
                  ("Worst single closure", TW_LOSS + "% → " + TW_AFTER + "%")],
            cards=["m-efficiency", "m-perturb", "m-fiedler"]),
        tradeoff=("By average network efficiency, an urban Kai Tak–North Point link leads (+{{" + UP +
                  "[kai_tak_north_point].eff97_gain_pct|.2f}}% vs +{{" + UP + "[northern_link].eff97_gain_pct|.2f}}%). "
                  "By worst-case resilience, only the Northern Link relieves the bottleneck: closing Tai Wai then "
                  "splits the network into {{" + NL + ".tai_wai_components_after|word}} components instead of "
                  "{{" + RK + "[Tai Wai].n_components|word}}. Mean efficiency and tail robustness favour different "
                  "investments.")),
}

VERDICT = ("Under our regional benchmark, a region bears the <i>time</i> burden when its mean CBD commute exceeds "
           "the network average, the <i>fare</i> burden when its mean fare to Central exceeds the network average, "
           "and the <i>fragility</i> burden when it houses one of the two most damaging single-station closures. "
           "New Territories East is the only region carrying all {{derived.burden_count_by_region[NT East & North]|word}}; "
           "Kowloon carries none — leaving the triple-burden hypothesis only partly confirmed.")

ALT = {
    "network": "Three panels: a map of the MTR network with stations coloured by minutes to the CBD; modelled against "
               "official journey times, close to the diagonal; and the cross-validated error against the transfer "
               "penalty, lowest at the chosen value.",
    "commute": "Three panels: kernel density estimates of travel time to the CBD, a normal Q-Q plot and a normal P-P plot.",
    "criticality": "Two panels: PageRank against weighted-degree share for every station, and a slope chart comparing "
                   "station ranks under four importance measures.",
    "fiedler": "Two panels: a map coloured by the sign of the Fiedler vector with the few cut links labelled, and the "
               "weighted adjacency matrix sorted by Fiedler value, showing two blocks.",
    "corridors": "Three panels: corridor maps from k-means and from spectral clustering, and a strip of rail silhouette "
                 "and eigengap across k.",
    "resilience": "Three panels: global efficiency as stations close, with a Monte Carlo band for random closures and "
                  "lines for targeted closures; the Monte Carlo standard error against the number of runs; and the "
                  "ten worst single-station closures.",
    "fares": "Four panels: fare against distance with the fitted taper; training and cross-validated error by "
             "polynomial degree; Ridge and Lasso coefficient paths; and travel time against fare to Central by station.",
    "nol": "Three panels: the Northern Link alignment with two urban alternatives; minutes saved to north-eastern "
           "stations; and efficiency loss per station before and after the link.",
}

# methods.html: (group title, group lead, [(anchor, name, tex or paper eq label, plain reading, numbers, chapters)])
METHODS = [
    ("The network model", "Turning a rail map into distances.", [
        ("m-haversine", "Haversine distance",
         r"d = 2r \arcsin\sqrt{\sin^2\tfrac{\Delta\phi}{2} + \cos\phi_1 \cos\phi_2 \sin^2\tfrac{\Delta\lambda}{2}}",
         "Great-circle distance between two stations from their latitude and longitude.",
         "{{commute.n_edges}} rail links measured", ["model"]),
        ("m-segment", "Ride time of a link",
         r"t_e = c_0 + \frac{d_e}{v_{\ell}}",
         "A fixed dwell and acceleration time plus distance over the cruise speed of the line’s rolling stock.",
         "", ["model"]),
        ("m-dijkstra", "Line-expanded graph and Dijkstra",
         r"d_{ij} = \min_{P:\, i \to j} \sum_{e \in P} w_e",
         "Each line at an interchange is its own node, so a change of line costs the penalty τ exactly once.",
         "τ = {{validation.tau_chosen}} min", ["model", "rq2", "rq6"]),
        ("m-efficiency", "Global efficiency", "eff",
         "The mean inverse journey time; an unreachable pair counts as zero, so closures that split the network register.",
         "Closing Tai Wai costs {{" + RK + "[Tai Wai].eff_drop_pct|.1f}}%", ["model", "rq2", "rq4", "rq6"]),
    ]),
    ("Validation", "Checking the model against the timetable.", [
        ("m-errors", "Error metrics",
         r"\begin{gathered}\mathrm{MAE} = \tfrac{1}{R}\sum_r |\hat t_r - t_r|, \quad \mathrm{RMSE} = \sqrt{\tfrac{1}{R}\sum_r (\hat t_r - t_r)^2} \\ "
         r"R^2 = 1 - \frac{\sum_r (t_r - \hat t_r)^2}{\sum_r (t_r - \bar t)^2}\end{gathered}",
         "Average, squared and explained error of modelled against official journey times.",
         "MAE {{validation.mae_loocv}} min · RMSE {{validation.rmse_loocv}} min · R² {{validation.r2|.3f}}", ["model"]),
        ("m-loocv", "Leave-one-out cross-validation of τ",
         r"\hat\tau_{(-r)} = \arg\min_{\tau} \frac{1}{R-1}\sum_{q \neq r} |\hat t_q(\tau) - t_q|",
         "Each route is predicted with the penalty that fits the other routes best, so the error is out of sample.",
         "Grid of {{validation.tau_grid|len}} values", ["model"]),
    ]),
    ("Distributions", "Describing who travels how far.", [
        ("m-kde", "Kernel density estimate",
         r"\hat f_h(x) = \frac{1}{nh}\sum_{i} K\!\left(\frac{x - x_i}{h}\right)",
         "A smooth histogram: the average of one kernel bump per station.", "", ["rq1"]),
        ("m-silverman", "Silverman’s bandwidth", r"h = 1.06\, s\, n^{-1/5}",
         "The bandwidth that minimises the integrated squared error for normal data.",
         "h = {{kde.bandwidth_silverman_min}} min", ["rq1"]),
        ("m-qq", "Q-Q and P-P plots", r"p_i = \frac{i - 0.5}{n}, \qquad z_i = \Phi^{-1}(p_i)",
         "Hazen plotting positions compare the sample with a normal distribution on the quantile or probability scale.",
         "", ["rq1"]),
        ("m-moments", "Skewness and kurtosis", r"g_1 = \frac{m_3}{m_2^{3/2}}, \qquad g_2 = \frac{m_4}{m_2^{2}} - 3",
         "Standardised third and fourth central moments: asymmetry, and tail weight relative to the normal.",
         "Skewness {{commute.skew_cbd|.2f}} · excess kurtosis {{kde.excess_kurtosis|.2f}}", ["rq1"]),
    ]),
    ("Centrality", "Ranking stations, and where ranking fails.", [
        ("m-pagerank", "PageRank by power iteration", "pagerank",
         "Rank flows along links in proportion to their strength, with a teleport share that keeps it unique.",
         "{{criticality.pr_iters_d85}} iterations to converge", ["rq2"]),
        ("m-stationary", "The limit \\(d \\to 1\\)", "stationary",
         "Without teleporting, the stationary walk on an undirected graph is the weighted-degree share.",
         "L1 distance at the highest damping {{criticality.l1_d99_stationary|.3f}}", ["rq2"]),
        ("m-spearman", "Spearman rank correlation", r"\rho = \operatorname{corr}\big(\operatorname{rank}(x), \operatorname{rank}(y)\big)",
         "Pearson correlation of the ranks: agreement in order, whatever the scale.",
         "ρ = {{criticality.spearman_d85_wdeg|.2f}} and {{criticality.spearman_d99_wdeg|.2f}}", ["rq2"]),
        ("m-betweenness", "Betweenness centrality",
         r"c_B(v) = \frac{2}{(n-1)(n-2)} \sum_{s \neq v \neq t} \frac{\sigma_{st}(v)}{\sigma_{st}}",
         "The share of quickest routes between other stations that pass through v.",
         "Tai Wai ranks {{" + RK + "[Tai Wai].rank_bc|word}} by betweenness", ["rq2", "rq4"]),
    ]),
    ("Spectral graph theory", "Finding the network’s natural seams.", [
        ("m-laplacian", "Laplacian and the cut identity", "cut",
         "The Laplacian’s quadratic form counts the weight of the links a partition cuts.",
         "Fiedler cut weight {{spectral.fiedler_cut|.3f}}", ["rq3"]),
        ("m-fiedler", "Fiedler vector", r"\lambda_2 = \min_{\mathbf{v} \perp \mathbf{1}} \frac{\mathbf{v}^{\top} L \mathbf{v}}{\mathbf{v}^{\top}\mathbf{v}}",
         "The relaxed minimum cut; the signs of its eigenvector split the network in two.",
         "λ₂ = {{spectral.lambda2_LG|.4f}} · {{spectral.fiedler_neg}} and {{spectral.fiedler_pos}} stations", ["rq3", "rq6"]),
        ("m-njw", "Normalised spectral clustering", "lsym",
         "Embed stations by the first k eigenvectors, normalise each row, then run k-means.",
         "k = {{spectral.k_choice}} cuts {{" + K10 + ".cut_edges_sp}} links", ["rq3"]),
        ("m-eigengap", "Eigengap and silhouette",
         r"\lambda_{k+1} - \lambda_k, \qquad s_i = \frac{b_i - a_i}{\max(a_i, b_i)}",
         "Two independent signals for k: a jump in the spectrum, and how much closer stations are to their own cluster.",
         "Rail silhouette {{" + K10 + ".sil_rail_sp|.3f}}", ["rq3"]),
        ("m-perturb", "Perturbation of λ₂", r"\Delta\lambda_2 \approx w_{ab}\,(v_{2,a} - v_{2,b})^2",
         "A new link raises connectivity only if it is strong and joins stations far apart in the Fiedler vector.",
         "Northern Link: +{{" + NL + ".lambda2_gain_pct}}%", ["rq6"]),
    ]),
    ("Simulation", "Stress-testing the network.", [
        ("m-mc", "Monte Carlo standard error", r"\mathrm{SE} = \frac{s}{\sqrt{N}}",
         "The error of a simulated mean falls with the square root of the number of runs.",
         "{{resilience.se_m5_by_N[1000]}} points at {{resilience.n_mc|,}} runs", ["rq4"]),
        ("m-band", "Percentile band", r"\big[\, q_{0.05},\ q_{0.95} \,\big]",
         "Where ninety per cent of random outcomes fall; a spread, not a confidence interval.",
         "{{resilience.m5.mc_p05}}–{{resilience.m5.mc_p95}}% after five closures", ["rq4"]),
        ("m-attack", "Targeted attack", r"s_m = \arg\max_{s \notin S_{m-1}} c(s)",
         "Close the most central remaining station by a fixed ranking, one at a time.",
         "PageRank order leaves {{resilience.m5.pr_atk}}%", ["rq4"]),
    ]),
    ("Regression and learning", "Explaining fares, without fooling ourselves.", [
        ("m-ols", "Log-log least squares", "fare",
         "A power law becomes a straight line; the slope is the distance elasticity.",
         "β₁ = {{fares.elasticity_km|.2f}} · R² {{fares.r2_ols|.3f}}", ["rq5"]),
        ("m-premium", "Elasticity and premiums", r"\frac{F(2k)}{F(k)} = 2^{\beta_1}, \qquad 100\,(e^{\beta_j} - 1)\%",
         "Back-transforming the coefficients into effects on the fare itself.",
         "+{{derived.distance_doubling_pct}}% per doubling", ["rq5"]),
        ("m-cluster", "Clustered standard errors and VIF",
         r"\widehat{V}_{\mathrm{CR1}} = c\,(X^{\top}X)^{-1}\Big(\sum_g X_g^{\top}\hat{\mathbf{e}}_g\hat{\mathbf{e}}_g^{\top}X_g\Big)(X^{\top}X)^{-1}, "
         r"\quad \mathrm{VIF}_j = \frac{1}{1 - R_j^2}",
         "Errors are allowed to correlate within an origin station; VIF checks that predictors are not redundant.",
         "{{fares.n_origin_clusters}} clusters · largest VIF {{fares.max_vif}}", ["rq5"]),
        ("m-gd", "Gradient descent", r"\mathbf{b}_{t+1} = \mathbf{b}_t - \tfrac{1}{L}\, \nabla J(\mathbf{b}_t)",
         "Step downhill on the quadratic loss; the step 1/L is set by the loss’s curvature.",
         "{{fares.gd.iterations}} steps · κ = {{fares.gd.condition_number}}", ["rq5"]),
        ("m-cv", "Grouped cross-validation and the one-SE rule",
         r"\widehat{\mathrm{CV}} = \frac{1}{K}\sum_{k} \mathrm{MSE}_k, \qquad \text{choose the simplest model within one SE}",
         "Folds keep all pairs from one origin together, so the test error is honest; ties go to the simpler model.",
         "Typical held-out error {{fares.cv_typical_error_pct}}%", ["rq5"]),
        ("m-ridge", "Ridge and Lasso", "penalty",
         "Penalise large coefficients: L2 shrinks them, L1 sets some to exactly zero.",
         "Lasso keeps {{fares.regularisation.lasso_n_nonzero}} of {{fares.regularisation.lasso_n_terms}}", ["rq5"]),
    ]),
]

# Extra allow-list for the site (labels and design values); applied after check_numbers.ALLOW.
SITE_ALLOW = [
    ("licence names", r"CC BY 4\.0|CC0"),
    ("font names", r"Source (?:Sans 3|Serif 4)"),
    ("table labels", r"Table [45]\b"),
    ("equation labels in the maths panels", r"^\s*\(\d\)\s*$"),
]


# ---------------------------------------------------------------- recording Doc: the paper's own content
class Capture(build_paper.Doc):
    def __init__(self, res: Results):
        super().__init__(res)
        self.sec: str | None = None
        self.figs, self.eqs, self.tabs, self.findings = {}, {}, {}, {}
        self.lists, self.rqs = defaultdict(list), []

    def h2(self, number, title, label=None):
        super().h2(number, title, label)
        self.sec = label

    def h3(self, number, title, label=None):
        super().h3(number, title, label)
        self.sec = label

    def fig(self, label, file, caption, half=False):
        super().fig(label, file, caption, half)
        self.figs[label] = dict(n=self.num.labels[f"fig:{label}"][1], file=file, caption=self._text(caption))

    def eq(self, label, tex):
        super().eq(label, tex)
        self.eqs[label] = dict(n=self.num.labels[f"eq:{label}"][1], tex=tex)

    def tab(self, label, caption, header, rows, num_cols=(), note=""):
        super().tab(label, caption, header, rows, num_cols, note)
        self.tabs[label] = dict(n=self.num.labels[f"tab:{label}"][1], caption=self._text(caption),
                                header=[self._text(h) for h in header],
                                rows=[[self._text(c) for c in r] for r in rows], num_cols=num_cols,
                                note=self._text(note) if note else "")

    def finding(self, s):
        super().finding(s)
        self.findings[self.sec] = self._text(s)

    def ul(self, items, cls=""):
        super().ul(items, cls)
        self.lists[self.sec].append([self._text(i) for i in items])

    def rq_list(self, items):
        super().rq_list(items)
        self.rqs = [(k, self._text(v)) for k, v in items]


def split_claim(caption: str) -> tuple[str, str]:
    """First sentence of a paper caption (the claim) and the rest (panel descriptions)."""
    m = re.search(r"\.\s+(?=[A-Z(])", caption)
    return (caption[:m.start() + 1], caption[m.end():]) if m else (caption, "")


def headline(claim: str) -> str:
    """A caption's claim sentence as a heading: no trailing full stop."""
    return re.sub(r"\.\s*$", "", claim.strip())


def first_number(text: str):
    m = re.search(r"[−-]?\d[\d,]*(?:\.\d+)?", re.sub(r"<[^>]+>", "", text))
    return m.group(0).replace(",", "").replace("−", "-") if m else ""


def esc(s: str) -> str:
    return htmlmod.escape(s, quote=True)


THEME_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/>'
              '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>')

BRAND_MARK = ('<svg class="brand-mark" viewBox="0 0 24 24" aria-hidden="true">'
              '<circle cx="12" cy="12" r="9.2" fill="none" stroke="currentColor" stroke-width="1.8"/>'
              '<path d="M5.5 12h13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'
              '<circle cx="12" cy="12" r="3.4" fill="#ED1D24" stroke="currentColor" stroke-width="1.5"/>'
              '</svg>')

ICON_GRID = ('<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="2" width="5" height="5" rx="1"/>'
             '<rect x="9" y="2" width="5" height="5" rx="1"/><rect x="2" y="9" width="5" height="5" rx="1"/>'
             '<rect x="9" y="9" width="5" height="5" rx="1"/></svg>')

ICON_STACK = ('<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="4.5" width="9.5" height="9.5" rx="1.5"/>'
              '<path d="M5.5 2.5h7a1.5 1.5 0 0 1 1.5 1.5v7"/></svg>')

ICON_ARROW_L = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10.5 3.5L6 8l4.5 4.5"/></svg>'
ICON_ARROW_R = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5.5 3.5L10 8l-4.5 4.5"/></svg>'
ICON_MAP = ('<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5l4-1.3 4 1.6 4-1.3v10l-4 1.3-4-1.6-4 1.3z"/>'
            '<path d="M6 2.2v10M10 3.8v10"/></svg>')

Q_MOTIF = ('<svg class="q-motif" viewBox="0 0 52 16" aria-hidden="true">'
           '<line x1="7" y1="8" x2="45" y2="8" stroke="currentColor" stroke-width="1.5"/>'
           '<circle cx="7" cy="8" r="3" fill="var(--canvas)" stroke="currentColor" stroke-width="1.5"/>'
           '<circle cx="26" cy="8" r="4.2" fill="var(--c)" stroke="var(--keyline)" stroke-width="1.2"/>'
           '<circle cx="45" cy="8" r="3" fill="var(--canvas)" stroke="currentColor" stroke-width="1.5"/>'
           '</svg>')

CHECKS_ITEMS = [
    ("Single source", "One JSON file drives every output.",
     "The notebook writes every result to a single JSON file; the paper, the slides, the README and this page are "
     "built from it, with no hand-typed results."),
    ("PDF audit", "Every published digit is matched automatically.",
     "An automated check reads both PDFs and matches every number against the JSON within its shown rounding; this "
     "page is built with the same rule."),
    ("Browser parity", "Interactive charts recompute the study live.",
     "The interactive figures recompute their results in the browser from the notebook’s intermediate data; a "
     "headless-browser check confirms that, at the study’s settings, they reproduce the published numbers, including "
     "every single-station closure."),
    ("Model guards", "Headline rules are asserted in code.",
     "The notebook asserts its key modelling rules (for example, the choice of k), so an upstream change cannot "
     "silently move a headline."),
    ("Reproducibility", "One command rebuilds the entire study.",
     "The whole pipeline reruns from the raw data with one command and reproduces the results file byte for byte."),
]

LIMITATION_META = [
    ("Model", "Modelled travel times"),
    ("Demand", "Equal station-pair weights"),
    ("Operations", "Headways and crowding omitted"),
    ("Interchanges", "One penalty across all transfers"),
    ("Alignment", "Approximate Northern Link stations"),
    ("Inference", "Descriptive fare regression"),
    ("Geography", "Coarse regional boundaries"),
]


def brand_html(href: str) -> str:
    return (f'<a class="brand" href="{href}">{BRAND_MARK}<span class="brand-txt">'
            '<span class="brand-name">HK Rail Network</span>'
            '<span class="brand-sub">MTR Research Study</span></span></a>')


def page_switcher(active: str) -> str:
    items = [("index", "index.html", "Findings"), ("methods", "methods.html", "Methods"), ("map", "map.html", "Map")]
    out = []
    for key, href, label in items:
        cur = ' class="pg cur" aria-current="page"' if key == active else ' class="pg"'
        out.append(f'<a{cur} href="{href}">{label}</a>')
    return f'<div class="pg-switch" role="navigation" aria-label="Site pages">{"".join(out)}</div>'


def nav_html(page: str) -> str:
    if page == "index":
        items = "".join(f'<li><a href="#{sid}" data-sec="{sid}" style="--c:{c}"><i aria-hidden="true"></i>'
                        f'<span>{label}</span></a></li>' for sid, label, c, _ in NAV)
        mobile_pages = ('<li class="route-sep" aria-hidden="true"></li>'
                        '<li class="route-pg"><a href="methods.html"><span>Methods</span></a></li>'
                        '<li class="route-pg"><a href="map.html"><span>Interactive Map</span></a></li>')
        menu = ('<button type="button" class="route-menu" id="route-menu" aria-expanded="false" aria-controls="route-list">'
                f'<span class="dot" style="--c:{NAV[0][2]}" aria-hidden="true"></span><span class="cur-name">{NAV[0][1]}</span>'
                '<span aria-hidden="true">▾</span><span class="vh">: sections menu</span></button>')
        sub_links = '<div class="pg-switch compact"><a class="pg" href="methods.html">Methods</a><a class="pg" href="map.html">Map</a></div>'
        return (f'<nav class="route" aria-label="Sections"><div class="route-in">{brand_html("#intro")}'
                f'{menu}<ol id="route-list">{items}{mobile_pages}</ol>{sub_links}'
                f'<button type="button" class="theme-btn" id="theme-btn">{THEME_ICON}</button></div></nav>')
    return (f'<nav class="route route-sub" aria-label="Pages"><div class="route-in">{brand_html("index.html")}'
            f'{page_switcher(page)}'
            f'<button type="button" class="theme-btn" id="theme-btn">{THEME_ICON}</button></div></nav>')


def footer_html() -> str:
    lead = cfg.display_name(cfg.LEAD)
    others = [cfg.display_name(i) for i in range(len(cfg.TEAM)) if i != cfg.LEAD]
    return (f'<footer class="site-foot"><div class="wrap">'
            f'<p>Originated as a team course project (AMA2233 Data Analytics and Visualization, PolyU, Nov 2026) by '
            f'{lead} (project lead), {" and ".join(others)}. This site and its repository are an independently '
            f'maintained edition by {lead}.</p>'
            '<p>Developed with AI assistance (Anthropic’s Claude), as allowed by the course’s AI-use policy. Every '
            'result is computed by the notebook and verified by automated checks.</p>'
            '<p>Data: MTR lines, stations and fares © MTR Corporation Limited, via '
            '<a href="https://data.gov.hk/">DATA.GOV.HK</a> under its '
            '<a href="https://data.gov.hk/en/terms-and-conditions">terms of use</a>; station coordinates from '
            '<a href="https://www.wikidata.org/">Wikidata</a> (CC0). Not affiliated with or endorsed by MTR '
            'Corporation; MTR line colours only mark sections.</p>'
            f'<p>Code: <a href="{cfg.REPO_URL}/blob/main/LICENSE">MIT</a>. Paper, figures, slides and text: '
            f'<a href="{cfg.REPO_URL}/blob/main/LICENSE-CONTENT.md">CC BY 4.0</a>. Fonts: Source Serif 4, Source '
            'Sans 3 and IBM Plex Mono (SIL Open Font License). KaTeX (MIT) and D3 (ISC). Design adapted from a '
            'getdesign.md analysis.</p></div></footer>')


# ---------------------------------------------------------------- index page
def build_page(res: Results, render) -> tuple[str, Capture]:
    """Return (index.html, capture). `render` turns [(tex, display)] into HTML (KaTeX, or blanks for the check)."""
    cap = Capture(res)
    paper_sections.build(cap)
    T = cap._text
    M = cap._math
    rq_text = dict(cap.rqs)
    shown_figs = {lab for s in SITE.values() for lab in s["figs"]}
    shown_eqs: set[str] = set()

    def figure(lab: str) -> str:
        d = cap.figs[lab]
        claim, rest = split_claim(d["caption"])
        stem = Path(d["file"]).stem
        w, h = FIG_SIZES.get(stem, (1600, 900))
        panels = "".join(
            f'<a class="zoom panel" href="assets/figures/panels/{pid}.png" aria-label="Enlarge panel ({pid[-1]}) of '
            f'Figure {d["n"]}"><span class="plab" aria-hidden="true">({pid[-1]})</span><img src="assets/figures/'
            f'panels/{pid}.webp" width="{pw}" height="{ph}" loading="lazy" decoding="async" alt="Panel ({pid[-1]})"></a>'
            for pid, (pw, ph) in PANELS.get(stem, []))
        panels_html = f'<div class="panels mat" role="group" aria-label="{esc(ALT[lab])}">{panels}</div>' if panels else ""
        return (f'<details class="paper-fig"><summary><span class="lab">Figure {d["n"]}</span> {headline(claim)}'
                f'</summary><figure class="fig{" has-panels" if panels else ""}" id="fig-{lab}">{panels_html}'
                f'<a class="zoom whole" href="assets/figures/{stem}.png" aria-label="Enlarge Figure {d["n"]}">'
                f'<div class="mat"><img src="assets/figures/{stem}-1600.webp" srcset="assets/figures/{stem}-960.webp 960w, '
                f'assets/figures/{stem}-1600.webp 1600w" sizes="(min-width: 1180px) 1100px, 94vw" width="{w}" '
                f'height="{h}" loading="lazy" decoding="async" alt="{esc(ALT[lab])}"></div></a>'
                f'<figcaption><span class="lab">Figure {d["n"]}.</span> {rest}</figcaption></figure></details>')

    def equation(e) -> str:
        if isinstance(e, tuple):
            return f'<div class="eq"><div class="body">{M(e[1], True)}</div></div>'
        d = cap.eqs[e]
        anchor = "" if e in shown_eqs else f' id="eq-{e}"'
        shown_eqs.add(e)
        return f'<div class="eq"{anchor}><div class="body">{M(d["tex"], True)}</div><div class="no">({d["n"]})</div></div>'

    def section_open(sid: str) -> str:
        _, _, colour, sign = next(n for n in NAV if n[0] == sid)
        return (f'<section id="{sid}" class="sec" style="--c:{colour}" aria-labelledby="{sid}-h">'
                f'<div class="wrap"><p class="sign"><span class="band" aria-hidden="true"></span>{sign}</p>')

    def explorable(e: dict) -> str:
        return (f'<div class="explore" id="{e["id"]}" role="group" aria-labelledby="{e["id"]}-t">'
                f'<p class="ex-title" id="{e["id"]}-t">{T(e["title"])}</p><p class="ex-sub">{T(e["sub"])}</p>'
                f'<div class="ex-body"><p class="ex-fallback">This interactive figure needs JavaScript; '
                f'@fig:{e["fig"]} in the paper shows the same result.</p></div></div>')

    def math_panel(sid: str, m: dict) -> str:
        eqs = "".join(equation(e) for e in m["eqs"])
        gloss = "".join(f"<dt>{M(sym, False)}</dt><dd>{T(txt)}</dd>" for sym, txt in m["gloss"])
        why = "".join(f"<p>{T(p)}</p>" for p in m["why"])
        live = "".join(f"<div><dt>{T(k)}</dt><dd>{T(v)}</dd></div>" for k, v in m["live"])
        cards = "".join(f'<a class="route-btn chip" href="methods.html#{c}"><span>{T(card_name(c))}</span>'
                        '<span class="arr" aria-hidden="true">→</span></a>' for c in m["cards"])
        return (f'<section class="math" aria-labelledby="{sid}-mh"><div class="math-h"><p class="kicker">The mathematics</p>'
                f'<h3 id="{sid}-mh">{T(m["title"])}</h3></div><div class="math-grid">'
                f'<div class="layer layer-formula"><p class="kicker">Formula</p>{eqs}<dl class="gloss">{gloss}</dl></div>'
                f'<div class="layer layer-why"><p class="kicker">Why it works</p>{why}</div>'
                f'<div class="layer layer-live"><p class="kicker">In this study</p><dl class="live">{live}</dl>'
                f'<div class="more-m"><span class="kicker">Method cards</span><div class="btn-row">{cards}</div></div></div></div></section>')

    def finding_box(text: str) -> str:
        return f'<aside class="finding" aria-label="Finding"><span class="label">Finding</span><p>{text}</p></aside>'

    def lead_finding(text: str) -> str:
        """Paper finding as a sans-to-serif statement: first clause bold, the rest serif."""
        if "<b>" in text:
            return text
        m = re.match(r"(.+?[:;.])(\s.+)", text, flags=re.S)
        return f"<b>{m.group(1)}</b>{m.group(2)}" if m and len(m.group(1)) < 140 else text

    def table(lab: str, sortable: bool = False) -> str:
        t = cap.tabs[lab]
        nums = set(t["num_cols"])
        ths = []
        for i, h in enumerate(t["header"]):
            cls = ' class="num"' if i in nums else ""
            if sortable:
                kind = "num" if i in nums or i == 5 else "text"
                ths.append(f'<th scope="col"{cls} aria-sort="none"><button type="button" data-col="{i}" '
                           f'data-kind="{kind}">{h}<span class="arrow" aria-hidden="true"></span></button></th>')
            else:
                ths.append(f'<th scope="col"{cls}>{h}</th>')
        body = []
        for r in t["rows"]:
            tds = []
            for i, c in enumerate(r):
                cls = ' class="num"' if i in nums else ""
                key = first_number(c) if (i in nums or i == 5) else re.sub(r"<[^>]+>", "", c)
                sort = f' data-sort="{esc(key)}"' if sortable else ""
                tag = "th" if i == 0 else "td"
                scope = ' scope="row"' if i == 0 else ""
                tds.append(f"<{tag}{scope}{cls}{sort}>{c}</{tag}>")
            body.append("<tr>" + "".join(tds) + "</tr>")
        note = f'<p class="table-note">{t["note"]}</p>' if t["note"] else ""
        hint = '<p class="table-hint">Select a column heading to sort.</p>' if sortable else ""
        return (f'<div class="table-wrap" id="tab-{lab}"><p class="tcap" id="tab-{lab}-cap"><span class="lab">'
                f'Table {t["n"]}.</span> {t["caption"]}</p><p class="swipe">Swipe sideways to see every column.</p>'
                f'<div class="tscroll"><table{" class=sortable" if sortable else ""} aria-labelledby="tab-{lab}-cap">'
                f'<thead><tr>{"".join(ths)}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{note}{hint}</div>')

    def sec_head(hid: str, title: str, deck: str, tag: str = "h2") -> str:
        return (f'<div class="sec-head"><{tag} class="head-main" id="{hid}">{T(title)}</{tag}>'
                f'<p class="head-deck">{T(deck)}</p></div>')

    def nol_compare() -> str:
        ba = ('<div class="ba" role="group" aria-label="Worst single-station loss before and after the Northern Link">'
              '<div class="ba-col"><span class="k">Today</span><span class="v">' + T(TW_LOSS) + '%</span>'
              '<span class="l">' + T("{{" + NL + ".worst_station_before}}") + ' closes — the single most damaging closure'
              '</span></div><div class="ba-arrow" aria-hidden="true">→</div>'
              '<div class="ba-col after"><span class="k">With the Northern Link</span><span class="v">' + T(TW_AFTER)
              + '%</span><span class="l">' + T("{{" + NL + ".worst_station_after}}") + ' remains the critical bottleneck, '
              'but northern rerouting sharply cuts the loss</span></div></div>')
        return (f'{ba}<p class="tradeoff">{T(SITE["rq6"]["tradeoff"])}</p>{table("upgrades")}')

    def chapter(sid: str) -> str:
        s = SITE[sid]
        rq_code = SECTIONS.get(sid, ("",))[0]
        q = rq_text.get(rq_code, "")
        parts = [section_open(sid), sec_head(f"{sid}-h", s["title"], s["deck"])]
        if q:
            parts.append(
                f'<div class="question" role="note" aria-label="Research question {rq_code}">'
                f'<div class="q-meta"><span class="q-code"><span class="dot" aria-hidden="true"></span>{rq_code}</span>'
                f'<span class="q-tag">Inquiry</span></div>'
                f'<p class="q-text">{q}</p>{Q_MOTIF}</div>'
            )
        parts.append(f'<div class="prose"><p class="lead-in">{T(s["explain"])}</p></div>')
        for e in s["explore"]:
            parts.append(explorable(e))
        if sid == "rq6":
            parts.append(nol_compare())
        parts.append(math_panel(sid, s["math"]))
        for lab in s["figs"]:
            parts.append(figure(lab))
        finding = T(s["finding"]) if "finding" in s else cap.findings.get(sid, "")
        parts.append(finding_box(lead_finding(finding)))
        parts.append("</div></section>")
        return "\n".join(parts)

    # ---- hero + question
    stats = "".join(f'<div class="stat" role="listitem"><span class="v">{T(v)}</span><span class="l">{T(l)}</span></div>'
                    for v, l in HERO_STATS)
    hero = (f'<header id="intro" class="hero" style="--c:{NAV[0][2]}"><div class="wrap hero-grid"><div class="hero-text">'
            f'<p class="kicker">A network analysis of the Hong Kong MTR</p><h1 id="intro-h">{cfg.TITLE}</h1>'
            f'<p class="subtitle">{cfg.SUBTITLE}</p><p class="pitch">{T(PITCH)}</p>'
            '<p class="cta"><a class="btn" href="#question">Start reading</a><a class="btn ghost" href="paper.pdf">'
            'Paper (PDF)</a><a class="btn ghost" href="methods.html">The methods</a></p></div>'
            '<figure class="hero-media"><div class="media-card"><video id="hero-video" muted loop playsinline '
            'preload="metadata" poster="assets/media/pagerank-poster.webp" width="1280" height="720" '
            'aria-describedby="hero-cap"><source src="assets/media/pagerank.webm" type="video/webm">'
            '<source src="assets/media/pagerank.mp4" type="video/mp4"></video></div>'
            '<figcaption id="hero-cap"><button type="button" class="vbtn" id="hero-toggle" aria-pressed="false">'
            'Pause</button><span>' + T("PageRank converging on the MTR graph. At d = 0.85 its rank correlation with "
            "weighted degree is only ρ = {{criticality.spearman_d85_wdeg|.2f}}; as \\(d \\to 1\\) it collapses to "
            "weighted degree (ρ = {{criticality.spearman_d99_wdeg|.2f}} at d = 0.99), so it tends to miss bridge "
            "stations.") + f'</span></figcaption></figure></div><div class="wrap stats" role="list">{stats}</div></header>')
    burden_cards = "".join(f'<div class="card"><h3>{h}</h3><p>{t}</p></div>' for h, t in BURDENS)
    rq_items = "".join(f'<li><a href="#{k.lower()}"><b><span class="dot" style="--c:{SECTIONS[k.lower()][3]}" '
                       f'aria-hidden="true"></span>{k}</b><span>{v}</span></a></li>' for k, v in cap.rqs)
    question = (f'<section id="question" class="sec" style="--c:{NAV[0][2]}" aria-labelledby="question-h">'
                f'<div class="wrap"><p class="sign"><span class="band" aria-hidden="true"></span>The question</p>'
                + sec_head("question-h", "A Rail Map Hides the Real Burden",
                           "Connections alone do not show who travels longest, who pays most, or which single closure splits the city.")
                + '<div class="prose"><p>'
                "A transit diagram maps topology, not lived cost. By placing commute time, fare structure, and "
                "closure fragility onto one validated graph model, this study tests whether Hong Kong’s rail burdens "
                "compound on the same outer communities — with every chart interactive and every derivation open.</p></div>"
                f'<div class="cards">{burden_cards}</div>'
                '<p class="hyp"><b>Working hypothesis:</b> the outer New Territories carry all three burdens at once.</p>'
                f'<ol class="rqs">{rq_items}</ol></div></section>')

    chapters = "\n".join(chapter(k) for k in ("model", "rq1", "rq2", "rq3", "rq4", "rq5", "rq6"))

    # ---- verdict: burden grid, map, sortable Table 5
    flags = res.get("derived.burden_flags_by_region")
    cells = ['<div class="bh">Region</div><div class="bh">Time</div><div class="bh">Fare</div>'
             '<div class="bh">Fragility</div><div class="bh cnt">All</div>']
    for reg in REGIONS:
        k = f"{B}[{reg}]"
        f = flags[reg]
        vals = {"time": T("{{" + k + ".mean_cbd_min}} min"), "fare": T("HK${{" + k + ".mean_fare_central|.1f}}"),
                "fragility": T("{{" + k + ".top_fragile_station}}")}
        cells.append(f'<div class="rg"><button type="button" class="act" data-region="{esc(reg)}" '
                     f'aria-label="Highlight {esc(reg)} on the map">{esc(reg)}</button></div>')
        for b in ("time", "fare", "fragility"):
            word = "carries" if f[b] else "does not carry"
            cells.append(f'<div class="{"on" if f[b] else "off"}"><span class="vh">{esc(reg)} {word} the {b} burden: '
                         f'</span><small>{vals[b]}</small></div>')
        cells.append('<div class="cnt">' + T("{{derived.burden_count_by_region[" + reg + "]}}") + "</div>")
    bgrid = (f'<div class="bgrid" role="table" aria-label="Burdens carried by each region">{"".join(cells)}</div>'
             '<p class="ex-note">A filled dot marks a burden the region carries. Select a region to highlight its '
             'stations on the map.</p>')
    verdict = "\n".join([
        section_open("verdict"),
        sec_head("verdict-h", "Who Carries Hong Kong’s Rail Burden?",
                 "Outer regions absorb both time and fare burdens, while systemic fragility concentrates where the network narrows."),
        f'<div class="prose"><p class="lead-in">{T(VERDICT)}</p></div>', bgrid,
        '<div class="explore" id="ex-map" role="group" aria-labelledby="ex-map-t">'
        '<div class="ex-head"><div class="ex-head-txt"><p class="ex-title" id="ex-map-t">'
        'Every station: time to the CBD and the cost of losing it</p><p class="ex-sub">Colour is the quickest journey '
        'to the CBD; size is the efficiency the network loses if the station closes. Zoom with the buttons, a pinch, '
        'or Ctrl and scroll; ordinary scrolling moves the page.</p></div>'
        f'<a class="route-btn primary" href="map.html">{ICON_MAP}<span>Open full-page map</span>'
        '<span class="arr" aria-hidden="true">→</span></a></div>'
        '<div class="ex-body"><p class="ex-fallback">The map needs JavaScript; Table 5 below lists the same '
        'results by region.</p></div></div>',
        table("burden", sortable=True), "</div></section>"])

    # ---- checks
    sens_rows = []
    for key in res.get(TS):
        k = f"{TS}[{key}]"
        sens_rows.append("<tr>" + "".join(f'<td class="num">{T(c)}</td>' for c in [
            "{{" + k + ".tau|.1f}}", "{{" + k + ".tai_wai_loss_pct|.1f}}%", "{{" + k + ".worst_loss_after_nol_pct|.1f}}%",
            "{{" + k + ".nol_max_saving_min}}", "{{" + k + ".mean_cbd_min_by_region[NT East & North]}}"]) + "</tr>")
    sens = ('<div class="table-wrap"><p class="tcap" id="sens-cap">How the headlines move with the transfer penalty '
            'τ (the chosen value is ' + T("{{validation.tau_chosen}}") + ' min).</p><p class="swipe">Swipe sideways '
            'to see every column.</p><div class="tscroll"><table aria-labelledby="sens-cap"><thead><tr>'
            '<th scope="col" class="num">τ (min)</th><th scope="col" class="num">Tai Wai closure loss</th>'
            '<th scope="col" class="num">Worst loss with the Northern Link</th><th scope="col" class="num">Largest '
            'Northern Link saving (min)</th><th scope="col" class="num">Mean CBD time, NT East (min)</th></tr>'
            '</thead><tbody>' + "".join(sens_rows) + "</tbody></table></div></div>")
    vstats = "".join(f'<div class="stat"><span class="v">{T(v)}</span><span class="l">{l}</span></div>' for v, l in [
        ("{{validation.n_benchmarks}}", "official MTR journey times used for validation"),
        ("{{validation.mae_loocv}} min", "leave-one-out cross-validated mean absolute error"),
        ("{{validation.r2|.3f}}", "R² of modelled against official times"),
        ("{{validation.tau_chosen}} min", "transfer penalty τ, chosen by LOOCV")])
    sentence = lambda i: (i[:1].upper() + i[1:]).rstrip(";.") + "."      # paper list fragments -> full sentences
    check_cards = "".join(
        f'<article class="check-card"><p class="kicker">{tag}</p><h4>{lead}</h4><p>{body}</p></article>'
        for tag, lead, body in CHECKS_ITEMS)
    lim_items = cap.lists["discussion"][0]
    lim_cards = "".join(
        f'<article class="lim-card"><p class="kicker">{LIMITATION_META[idx][0] if idx < len(LIMITATION_META) else "Scope"}</p>'
        f'<h4>{LIMITATION_META[idx][1] if idx < len(LIMITATION_META) else "Methodological limit"}</h4>'
        f'<p>{sentence(item)}</p></article>'
        for idx, item in enumerate(lim_items))
    checks = "\n".join([
        section_open("checks"),
        sec_head("checks-h", "Validated, Stress-Tested, and Audited",
                 "Every figure on this page is generated from one results file and checked automatically in headless Chromium."),
        f'<div class="stats compact">{vstats}</div>',
        '<div class="prose"><p>' + T("The transfer penalty τ is selected by leave-one-out cross-validation across a grid "
        "of {{validation.tau_grid|len}} candidates; sweeping τ across the plausible range leaves every headline conclusion stable:")
        + "</p></div>", sens,
        '<div class="checks-block"><div class="sub-head"><p class="kicker">Provenance &amp; verification</p>'
        '<h3>Every number is generated, then checked</h3>'
        '<p class="sub-lead">Five automated gates sit between the raw data and every figure on this page.</p></div>'
        f'<div class="check-grid">{check_cards}</div></div>',
        '<div class="checks-block"><div class="sub-head"><p class="kicker">Scope &amp; caveats</p>'
        '<h3>Limitations</h3>'
        '<p class="sub-lead">What the transfer-aware model leaves out, and how each boundary affects interpretation.</p></div>'
        f'<div class="lim-grid">{lim_cards}</div></div>', "</div></section>"])

    # ---- links
    authors_apa = ", ".join(f"{fam.title()}, {'. '.join(p[0] for p in giv.split())}." for fam, giv in cfg.TEAM[:-1])
    fam, giv = cfg.TEAM[-1]
    authors_apa += f", & {fam.title()}, {'. '.join(p[0] for p in giv.split())}."
    citation = f"{authors_apa} (2026). <i>{cfg.TITLE}: {cfg.SUBTITLE}</i>. {cfg.REPO_URL}"
    links = (f'<section id="links" class="sec links" style="--c:{NEUTRAL}" aria-labelledby="links-h"><div class="wrap">'
             + sec_head("links-h", "Read, Explore, Reproduce",
                        "Inspect the full formula decks, interactive slide presentation, typeset paper, and reproducible research notebook.")
             + '<div class="link-grid">'
             '<a class="lcard" href="methods.html"><b>The methods</b><span>Every formula used, with what it means and '
             'where it appears.</span></a>'
             '<a class="lcard" href="slides/"><b>Web slides</b><span>The slide deck; arrow keys to move, F for full '
             'screen.</span></a>'
             '<a class="lcard" href="paper.pdf"><b>Paper (PDF)</b><span>The full study: methods, results, '
             'references.</span></a>'
             f'<a class="lcard" href="{cfg.REPO_URL}/blob/main/notebooks/mtr_network_analysis.ipynb"><b>Notebook on '
             'GitHub</b><span>Every figure and number, reproducible with one command.</span></a>'
             f'<a class="lcard" href="{cfg.REPO_URL}/blob/main/CITATION.cff"><b>Cite this work</b>'
             '<span>CITATION.cff, also shown by GitHub’s “Cite this repository”.</span></a></div>'
             f'<div class="cite"><p class="cite-text" id="cite-text">{citation}</p>'
             '<button type="button" class="vbtn" id="cite-copy">Copy citation</button></div></div></section>')

    body = "\n".join([nav_html("index"), '<main id="main">', hero, question, chapters, verdict, checks, links,
                      "</main>", footer_html(), LIGHTBOX])
    rendered = render(cap.math)
    body = re.sub(r"@@MATH(\d+)@@", lambda m: rendered[int(m.group(1))], body)

    def ref(m):                                         # paper cross-references: link when the target is on this page
        kind, lab = m.group(1), m.group(2)
        k, n = cap.num.labels[f"{kind}:{lab}"]
        text = {"fig": f"Figure&nbsp;{n}", "tab": f"Table&nbsp;{n}", "eq": f"Eq.&nbsp;{n}", "sec": f"Section&nbsp;{n} of the paper"}[kind]
        on_page = (kind == "fig" and lab in shown_figs) or (kind == "tab" and lab in ("upgrades", "burden")) or \
                  (kind == "eq" and lab in shown_eqs)
        return f'<a href="#{kind}-{lab}">{text}</a>' if on_page else text
    body = re.sub(r"@(fig|tab|eq|sec):([A-Za-z0-9_-]+)", ref, body)
    desc = esc(re.sub(r"<[^>]+>", "", res.fill(PITCH)))
    return shell(f"{cfg.TITLE}: {cfg.SUBTITLE}", desc, body, explore=True), cap


def card_name(anchor: str) -> str:
    return next(c[1] for _, _, cards in METHODS for c in cards if c[0] == anchor)


# ---------------------------------------------------------------- methods page
def build_methods(res: Results, render) -> str:
    cap = Capture(res)
    paper_sections.build(cap)
    T, M = cap._text, cap._math
    chap = {sid: (label, c) for sid, label, c, _ in NAV}
    groups, toc = [], []
    for gi, (title, lead, cards) in enumerate(METHODS, 1):
        gid = f"g{gi}"
        toc.append(f'<li><a href="#{gid}">{title}</a></li>')
        html_cards = []
        for ci, (anchor, name, tex, reading, numbers, used) in enumerate(cards):
            if tex in cap.eqs:
                d = cap.eqs[tex]
                eq = f'<div class="eq"><div class="body">{M(d["tex"], True)}</div><div class="no">({d["n"]})</div></div>'
            else:
                eq = f'<div class="eq"><div class="body">{M(tex, True)}</div></div>'
            used_html = "".join(f'<a class="route-btn chip" href="index.html#{u}"><span class="dot" style="--c:{chap[u][1]}" '
                                f'aria-hidden="true"></span><span>{chap[u][0]}</span>'
                                '<span class="arr" aria-hidden="true">→</span></a>' for u in used)
            num = f'<p class="num-line">{T(numbers)}</p>' if numbers else ""
            pos = ci if ci < 3 else 3
            html_cards.append(
                f'<article class="mcard" id="{anchor}" data-index="{ci}" data-pos="{pos}">'
                f'<div class="mcard-top"><p class="kicker">{title}</p><span class="mcard-idx" aria-hidden="true"></span></div>'
                f'<h3>{T(name)}</h3>{eq}<p>{T(reading)}</p>{num}'
                f'<div class="used"><span class="used-lbl">Used in</span><div class="btn-row">{used_html}</div></div></article>')
        controls = (
            '<div class="deck-bar">'
            '<div class="deck-nav">'
            f'<button type="button" class="deck-btn deck-prev" aria-label="Previous card in {esc(title)}">{ICON_ARROW_L}</button>'
            '<span class="deck-count" aria-live="polite"></span>'
            f'<button type="button" class="deck-btn deck-next" aria-label="Next card in {esc(title)}">{ICON_ARROW_R}</button>'
            '</div>'
            f'<button type="button" class="deck-toggle" aria-expanded="false">'
            f'<span class="ico-expand">{ICON_GRID}</span><span class="ico-collapse">{ICON_STACK}</span>'
            '<span class="lbl-txt">Show all</span></button>'
            '</div>'
        )
        groups.append(
            f'<section class="mgroup" id="{gid}" aria-labelledby="{gid}-h"><div class="wrap">'
            f'<div class="mgroup-head"><h2 id="{gid}-h"><b>{title}.</b> {lead}</h2>{controls}</div>'
            f'<div class="mdeck" data-deck data-mode="stack" data-active="0" tabindex="0" '
            f'aria-label="{esc(title)} method cards">'
            f'<div class="mcards">{"".join(html_cards)}</div>'
            '<div class="deck-foot"><div class="deck-dots" role="tablist" aria-label="Select card"></div>'
            '<p class="deck-hint">Swipe, click a card behind, or use arrow keys</p></div>'
            '</div></div></section>')
    hero = ('<header class="m-hero"><div class="wrap">'
            '<div class="page-back"><a class="route-btn back" href="index.html">'
            '<span class="arr" aria-hidden="true">←</span><span>Back to Findings</span></a></div>'
            '<p class="kicker">Methods</p><h1>The mathematics behind the '
            'findings</h1><p>Every method the study uses, grouped by topic. Swipe through each category stack or expand '
            'all cards to compare formulas side by side, with plain-language readings, live study numbers, and direct '
            'links back to the chapters.</p><ul class="toc">'
            + "".join(toc) + "</ul></div></header>")
    back_foot = ('<section class="page-outro"><div class="wrap"><div class="outro-bar">'
                 '<a class="route-btn back" href="index.html"><span class="arr" aria-hidden="true">←</span>'
                 '<span>Back to Findings</span></a>'
                 f'<a class="route-btn primary" href="map.html">{ICON_MAP}<span>Explore the station map</span>'
                 '<span class="arr" aria-hidden="true">→</span></a></div></div></section>')
    body = "\n".join([nav_html("methods"), '<main id="main">', hero, *groups, back_foot, "</main>", footer_html()])
    rendered = render(cap.math)
    body = re.sub(r"@@MATH(\d+)@@", lambda m: rendered[int(m.group(1))], body)
    body = re.sub(r"@(fig|tab|eq|sec):([A-Za-z0-9_-]+)",
                  lambda m: {"fig": "Figure", "tab": "Table", "eq": "Eq.", "sec": "Section"}[m.group(1)] + "&nbsp;"
                  + str(cap.num.labels[f"{m.group(1)}:{m.group(2)}"][1]), body)
    return shell(f"Methods · {cfg.TITLE}", "Every method used in the HK MTR network study, as formula cards.", body)


# ---------------------------------------------------------------- map page
def build_map_page() -> str:
    body = "\n".join([nav_html("map"), '<main id="main" class="wrap" style="padding-top:28px;padding-bottom:40px">',
        '<div class="page-back"><a class="route-btn back" href="index.html#verdict">'
        '<span class="arr" aria-hidden="true">←</span><span>Back to Findings</span></a></div>',
        '<p class="kicker">Interactive map</p>'
        '<div class="sec-head"><h1 class="head-main">Commute Burden &amp; Closure Fragility</h1>'
        '<p class="head-deck">Every Hong Kong MTR station mapped by quickest journey to the CBD and network efficiency lost if closed.</p></div>',
        '<div class="explore" id="ex-map" role="group" aria-labelledby="ex-map-t"><p class="ex-title" id="ex-map-t">'
        'Time to the CBD and the cost of losing each station</p><p class="ex-sub">Colour is the quickest journey to '
        'the CBD (Central or Admiralty); size is the efficiency the network loses if the station closes. Zoom with '
        'the buttons, a pinch, or Ctrl and scroll.</p><div class="ex-body"><p class="ex-fallback">The map needs '
        'JavaScript. The same results are on the <a href="index.html#verdict">findings page</a>.</p></div></div>',
        '<div class="outro-bar" style="margin-top:24px"><a class="route-btn back" href="index.html#verdict">'
        '<span class="arr" aria-hidden="true">←</span><span>Back to Findings</span></a>'
        '<a class="route-btn primary" href="methods.html"><span>Browse all method cards</span>'
        '<span class="arr" aria-hidden="true">→</span></a></div></main>', footer_html()])
    return shell(f"Interactive map · {cfg.TITLE}", "Map of every MTR station: commute time and closure fragility.",
                 body, explore=True)


LIGHTBOX = ('<dialog id="lightbox" aria-label="Enlarged figure"><form method="dialog"><button class="lb-close" '
            'aria-label="Close enlarged figure">×</button></form><img alt=""><p class="lb-cap"></p></dialog>')

PAGE = """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>@@TITLE@@</title>
<meta name="description" content="@@DESC@@">
<meta name="color-scheme" content="light dark">
<script>try { var t = sessionStorage.getItem('theme'); if (t) document.documentElement.dataset.theme = t; } catch (e) {}</script>
<link rel="preload" href="assets/fonts/source-serif-4-regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/source-sans-3-bold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/katex/katex.min.css">
<link rel="stylesheet" href="assets/site.css">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Ccircle cx='8' cy='8' r='6' fill='none' stroke='%23ED1D24' stroke-width='3'/%3E%3C/svg%3E">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
@@BODY@@
@@SCRIPTS@@<script src="assets/site.js" defer></script>
</body>
</html>
"""
EXPLORE_SCRIPTS = ('<script src="assets/vendor/d3/d3.min.js" defer></script>\n'
                   '<script src="assets/data/site-data.js" defer></script>\n'
                   '<script src="assets/explore.js" defer></script>\n')


def shell(title: str, desc: str, body: str, explore: bool = False) -> str:
    return (PAGE.replace("@@TITLE@@", esc(title)).replace("@@DESC@@", desc).replace("@@BODY@@", body)
            .replace("@@SCRIPTS@@", EXPLORE_SCRIPTS if explore else ""))


# ---------------------------------------------------------------- number check (masked build)
def visible_text(page: str) -> str:
    text = re.sub(r"<(style|script|svg)\b.*?</\1>", " ", page, flags=re.S)
    text = re.sub(r"<head>.*?</head>", " ", text, flags=re.S)
    alts = re.findall(r'\s(?:alt|aria-label)="([^"]*)"', text)                    # alt and aria text are checked too
    text = re.sub(r"<[^>]+>", "\n", text) + "\n" + "\n".join(alts)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"https?://\S+", " ", text)


def number_check() -> list[str]:
    class Marked(Results):
        def fmt(self, key, spec=None):
            super().fmt(key, spec)
            return "§"
    blank = lambda items: [""] * len(items)
    res = Marked(cfg.RESULTS_JSON)
    pages = {"index.html": build_page(res, blank)[0], "methods.html": build_methods(res, blank),
             "map.html": build_map_page()}
    problems = []
    for name, page in pages.items():
        for ln in visible_text(page).splitlines():
            c = ln
            for _, pat in ALLOW + SITE_ALLOW:
                c = re.sub(pat, " ", c, flags=re.M)
            problems += [f"{name}: hand-typed number '{m.group(0)}': {ln.strip()[:110]}" for m in NUM.finditer(c)]
    return problems


# ---------------------------------------------------------------- assets
FIG_SIZES: dict[str, tuple[int, int]] = {}
PANELS: dict[str, list[tuple[str, tuple[int, int]]]] = {}     # composite stem -> [(panel id, (w, h))]


def build_figures() -> None:
    from PIL import Image
    FIG_OUT.mkdir(parents=True, exist_ok=True)
    for png in sorted(cfg.FIG_DIR.glob("fig0*.png")):
        shutil.copy2(png, FIG_OUT / png.name)                      # full resolution, opened by "enlarge"
        im = Image.open(png).convert("RGB")
        for w in (960, 1600):
            h = round(im.height * w / im.width)
            im.resize((w, h), Image.LANCZOS).save(FIG_OUT / f"{png.stem}-{w}.webp", "WEBP", quality=90, method=6)
        FIG_SIZES[png.stem] = (1600, round(im.height * 1600 / im.width))
    (FIG_OUT / "panels").mkdir(exist_ok=True)
    for png in sorted((cfg.FIG_DIR / "slides").glob("fig0*_*.png")):  # single panels cropped by the notebook
        stem = next(f.stem for f in cfg.FIG_DIR.glob(png.stem.split("_")[0] + "_*.png"))
        shutil.copy2(png, FIG_OUT / "panels" / png.name)
        im = Image.open(png).convert("RGB")
        w = min(900, im.width)
        h = round(im.height * w / im.width)
        im.resize((w, h), Image.LANCZOS).save(FIG_OUT / "panels" / f"{png.stem}.webp", "WEBP", quality=90, method=6)
        PANELS.setdefault(stem, []).append((png.stem, (w, h)))


def build_media() -> None:
    from PIL import Image
    ff = shutil.which("ffmpeg") or sys.exit("ffmpeg not found (conda install -c conda-forge ffmpeg)")
    src = cfg.SLIDES_DIR / "anim_pagerank.mp4"
    if not src.exists():
        sys.exit(f"{src.relative_to(ROOT)} missing: run scripts/build_animations.py")
    out = ASSETS / "media"
    out.mkdir(parents=True, exist_ok=True)
    q = ["-v", "error", "-y", "-i", str(src), "-an", "-vf", "scale=1280:-2"]
    subprocess.run([ff, *q, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "40", "-row-mt", "1", str(out / "pagerank.webm")],
                   check=True)
    subprocess.run([ff, *q, "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags",
                    "+faststart", str(out / "pagerank.mp4")], check=True)
    tmp = cfg.BUILD_DIR / "poster.png"
    cfg.BUILD_DIR.mkdir(exist_ok=True)
    subprocess.run([ff, "-v", "error", "-y", "-sseof", "-0.1", "-i", str(src), "-frames:v", "1", "-vf", "scale=1280:-2",
                    str(tmp)], check=True)
    Image.open(tmp).convert("RGB").save(out / "pagerank-poster.webp", "WEBP", quality=88, method=6)


FONT_SETS = {
    "source-serif-4-regular": "SourceSerif4SmText-Regular.ttf",
    "source-serif-4-italic": "SourceSerif4SmText-It.ttf",
    "source-serif-4-semibold": "SourceSerif4SmText-Semibold.ttf",
    "source-sans-3-regular": "SourceSans3-Regular.ttf",
    "source-sans-3-semibold": "SourceSans3-Semibold.ttf",
    "source-sans-3-bold": "SourceSans3-Bold.ttf",
    "ibm-plex-mono-regular": "IBMPlexMono-Regular.ttf",
    "ibm-plex-mono-medium": "IBMPlexMono-Medium.ttf",
}
FONT_LICENCES = ("LICENSE-SourceSans3.md", "LICENSE-SourceSerif4.md", "LICENSE-IBMPlexMono.txt")
UNICODES = ("U+0000-00FF,U+0131,U+0152-0153,U+02C6,U+02DA,U+02DC,U+0370-03FF,U+2000-206F,U+2070-209F,U+20AC,"
            "U+2122,U+2190-21FF,U+2212,U+221A,U+2264-2265,U+25CF,U+25BE,U+27F2")


def build_fonts() -> None:
    from fontTools import subset
    out = ASSETS / "fonts"
    out.mkdir(parents=True, exist_ok=True)
    for name, ttf in FONT_SETS.items():
        subset.main([str(cfg.ASSETS_DIR / "fonts" / ttf), f"--unicodes={UNICODES}", "--flavor=woff2",
                     "--layout-features=kern,liga,lnum,tnum,onum,pnum", f"--output-file={out / (name + '.woff2')}"])
    for lic in FONT_LICENCES:
        shutil.copy2(cfg.ASSETS_DIR / "fonts" / lic, out / lic)


def copy_katex(dest: Path) -> None:
    (dest / "fonts").mkdir(parents=True, exist_ok=True)
    src = cfg.ASSETS_DIR / "katex"
    shutil.copy2(src / "LICENSE-KaTeX.txt", dest / "LICENSE-KaTeX.txt")
    css = (src / "katex.min.css").read_text()           # only .woff2 is shipped: drop the .woff / .ttf fallbacks
    css = re.sub(r',url\(fonts/[\w-]+\.(?:woff|ttf)\) format\("(?:woff|truetype)"\)', "", css)
    if re.search(r"\.(?:woff|ttf)\)", css):
        sys.exit("KaTeX CSS still refers to .woff/.ttf fonts")
    (dest / "katex.min.css").write_text(css)
    for f in (src / "fonts").glob("*.woff2"):
        shutil.copy2(f, dest / "fonts" / f.name)


def build_scripts() -> None:
    """site_src/ -> docs/assets: site.css, site.js, explore.js (the chart modules in order), D3 and the site data."""
    shutil.copy2(SRC / "site.css", ASSETS / "site.css")
    shutil.copy2(SRC / "site.js", ASSETS / "site.js")
    mods = sorted((SRC / "charts").glob("*.js"))
    (ASSETS / "explore.js").write_text("\n".join(f"/* {m.name} */\n{m.read_text()}" for m in mods))
    vend = ASSETS / "vendor" / "d3"
    vend.mkdir(parents=True, exist_ok=True)
    for f in ("d3.min.js", "LICENSE"):
        shutil.copy2(cfg.ASSETS_DIR / "vendor" / "d3" / f, vend / f)
    if not SITE_DATA.exists():
        sys.exit(f"{SITE_DATA.relative_to(ROOT)} missing: run the notebook")
    data = json.loads(SITE_DATA.read_text())
    (ASSETS / "data").mkdir(parents=True, exist_ok=True)
    (ASSETS / "data" / "site-data.js").write_text(
        "window.SITE_DATA = " + json.dumps(data, separators=(",", ":"), allow_nan=False) + ";\n")


def build_slides_copy() -> None:
    """docs/slides/: the deck with its own copies of every referenced file, all paths relative to the folder."""
    out = DOCS / "slides"
    if out.exists():
        shutil.rmtree(out)
    (out / "figures").mkdir(parents=True)
    deck = (cfg.SLIDES_DIR / "slides.html").read_text()
    panels = sorted(set(re.findall(r'\.\./figures/slides/([\w.-]+\.png)', deck)))
    fonts = sorted(set(re.findall(r'\.\./assets/fonts/([\w.-]+\.ttf)', deck)))
    for p in panels:
        shutil.copy2(cfg.FIG_DIR / "slides" / p, out / "figures" / p)
    (out / "assets" / "fonts").mkdir(parents=True)
    for f in fonts:
        shutil.copy2(cfg.ASSETS_DIR / "fonts" / f, out / "assets" / "fonts" / f)
    shutil.copy2(cfg.ASSETS_DIR / "fonts" / "LICENSE-SourceSans3.md", out / "assets" / "fonts")
    copy_katex(out / "assets" / "katex")
    for m in re.findall(r'src="([\w.-]+\.mp4)"', deck):
        shutil.copy2(cfg.SLIDES_DIR / m, out / m)
    deck = deck.replace("../figures/slides/", "figures/").replace("../assets/", "assets/")
    if "../" in deck:
        sys.exit("slides copy still refers outside docs/slides/")
    (out / "index.html").write_text(deck)


# ---------------------------------------------------------------- main
def main() -> None:
    problems = number_check()
    if problems:
        print("FAILED (number check):\n  " + "\n  ".join(problems))
        sys.exit(1)
    for d in ("figures", "media", "fonts", "katex", "vendor", "data"):
        if (ASSETS / d).exists():
            shutil.rmtree(ASSETS / d)
    ASSETS.mkdir(parents=True, exist_ok=True)
    build_figures()
    build_media()
    build_fonts()
    copy_katex(ASSETS / "katex")
    build_scripts()
    res = Results(cfg.RESULTS_JSON)
    render = lambda items: render_katex(items, output="htmlAndMathml")
    page, cap = build_page(res, render)
    methods = build_methods(res, render)
    pages = {"index.html": page, "methods.html": methods, "map.html": build_map_page()}
    for name, html in pages.items():
        if "{{" in html or "@@" in html:
            sys.exit(f"unfilled placeholder left in docs/{name}")
        (DOCS / name).write_text(html)
    build_slides_copy()
    shutil.copy2(cfg.PAPER_DIR / "paper.pdf", DOCS / "paper.pdf")
    (DOCS / ".nojekyll").write_text("")
    print(f"Wrote docs/index.html ({len(page) / 1e3:.0f} kB), docs/methods.html, docs/map.html, docs/slides/, "
          f"docs/paper.pdf; {len(res.used)} distinct JSON keys; number check: 0 hand-typed numbers; docs/ total "
          f"{sum(f.stat().st_size for f in DOCS.rglob('*') if f.is_file()) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
