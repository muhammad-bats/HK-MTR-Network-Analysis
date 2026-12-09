"""Paper text, section by section (the template). Built into paper/paper.html by scripts/build_paper.py.

Every result number is a {{json.key}} placeholder filled from results/results_summary.json (scripts/paper_lib.py).
Cross-references: @fig:, @tab:, @eq:, @sec:. Inline math: \\( ... \\). Rankings used to pick table rows or bold
cells are computed from the JSON by name, never typed.
"""

B = "burden_by_region"
FR = "fares.coefficients_by_term"
UP = "northern_link.upgrades_by_key"
RK = "criticality.ranks_by_station"
NL = "northern_link"
TS = "validation.tau_sensitivity_headlines"

REGIONS = [("Hong Kong Island", "Hong Kong Island"), ("Kowloon", "Kowloon"), ("NT West & NW", "New Territories West"),
           ("NT East & North", "New Territories East"), ("Lantau & Airport", "Lantau")]

L2 = "\\(\\lambda_2\\)"
OUTER_TIME = "{{derived.outer_mean_cbd_min_low}}–{{derived.outer_mean_cbd_min_high}}"
OUTER_FARE = "{{derived.outer_fare_ratio_low|.1f}}–{{derived.outer_fare_ratio_high|.1f}}"
ISLAND_TIME = "{{" + B + "[Hong Kong Island].mean_cbd_min}}"
TW_LOSS = "{{" + NL + ".worst_drop_before_pct|.1f}}"
TW_AFTER = "{{" + NL + ".worst_drop_after_pct|.1f}}"
CKT_EFF = "#{{" + RK + "[Che Kung Temple].rank_eff}}"
CKT_PR = "#{{" + RK + "[Che Kung Temple].rank_pr}}"


def build(doc):
    res = doc.res
    # ------------------------------------------------------------------ abstract + keywords
    abstract = (
        "A schematic rail map hides where a network is fragile, who faces long journeys and who pays most. We build a "
        "transfer-aware model of Hong Kong’s {{commute.n_stations}}-station heavy-rail network, validated against "
        "{{validation.n_benchmarks}} official journey times (cross-validated error {{validation.mae_loocv}} min), and "
        "combine graph spectra, PageRank, Monte Carlo closure simulation and regularised fare regression. Four findings "
        "stand out. First, the burden is regional: mean travel time to the central business district (CBD: Central or Admiralty) is "
        + ISLAND_TIME + " min on Hong Kong Island but " + OUTER_TIME + " min in the New Territories and Lantau. "
        "Second, Tai Wai is the weakest point (" + TW_LOSS + "% efficiency loss; its closure splits the network in "
        "{{" + RK + "[Tai Wai].n_components|word}}), and local measures miss such bridge stations: Che Kung Temple ranks "
        + CKT_EFF + " by efficiency loss but " + CKT_PR + " by PageRank. Third, fares taper with distance (elasticity "
        "{{fares.elasticity_km|.2f}}), so outer-region riders pay " + OUTER_FARE + " times the Island fare per trip but "
        "less per kilometre, and the harbour and border surcharges dominate. Fourth, the planned Northern Link saves up "
        "to {{" + NL + ".max_minutes_saved}} min and is the only candidate link that lowers the worst single-station "
        "loss (" + TW_LOSS + "% → " + TW_AFTER + "%), while an urban link raises average efficiency more. Average "
        "efficiency and robustness point to different upgrades.")
    keywords = ["network resilience", "spectral clustering", "PageRank", "fare equity", "Monte Carlo simulation",
                "Hong Kong MTR"]

    # ------------------------------------------------------------------ 1 Introduction
    doc.h2("1", "Introduction", "intro")
    doc.p("A schematic rail map shows which stations connect. It does not show how long riders travel, how much they "
          "pay, or what happens when one station closes. These questions matter in Hong Kong, where a harbour and steep "
          "terrain divide the city and new lines are planned for the northern New Territories (Highways Department, "
          "n.d.; MTR Corporation, n.d.).")
    doc.p("Commute burden, fare burden and network fragility are usually studied separately, with different data and "
          "different network models. We put all three on one validated model of the MTR heavy-rail network and ask "
          "whether they fall on the same places. We ask six research questions:")
    doc.rq_list([
        ("RQ1", "How is rail travel time to the CBD distributed across stations and regions?"),
        ("RQ2", "Which stations matter most when they close, and do local importance measures find them?"),
        ("RQ3", "Where is the network’s weakest cut, and do rail-based corridors differ from geographic clusters?"),
        ("RQ4", "How fast does the network degrade under random and targeted station closures?"),
        ("RQ5", "How do fares depend on distance and surcharges, and who pays more per trip and per kilometre?"),
        ("RQ6", "What does the planned Northern Link change in travel time and robustness?"),
    ])
    doc.p("Our contributions are:")
    doc.ul([
        "a transfer-aware travel-time model validated against {{validation.n_benchmarks}} official MTR journey times, "
        "with the transfer penalty chosen by leave-one-out cross-validation (LOOCV);",
        "a numerical check that PageRank on an undirected network converges to weighted degree, and evidence that this "
        "makes it miss bridge stations;",
        "a fare model that separates the distance taper from fixed surcharges, with clustered standard errors and "
        "regularisation;",
        "an evaluation of the real Northern Link alignment, showing that efficiency and robustness rank candidate "
        "upgrades differently."])
    doc.p("@sec:data describes the data and models, @sec:results answers RQ1–RQ6 in turn, @sec:synthesis combines the "
          "results by region, and @sec:discussion and @sec:conclusion discuss limitations and conclude.")

    # ------------------------------------------------------------------ 2 Data and Methods
    doc.h2("2", "Data and Methods", "data")
    doc.h3("2.1", "Data", "sources")
    doc.p("Station sequences for each line and adult Octopus fares come from the MTR routes and fares dataset on "
          "DATA.GOV.HK (MTR Corporation Limited, n.d.); station coordinates come from Wikidata (property P625; Wikidata, n.d.). We model the "
          "{{commute.n_stations}} heavy-rail stations in daily service, joined by {{commute.n_edges}} links; the official "
          "count is one higher because Racecourse opens only on race days (Transport and Logistics Bureau, 2025). Of the "
          "{{fares.n_pairs_total|,}} station pairs, {{fares.n_pairs_used|,}} have a paid fare in the open fare table: "
          "the open fare table covers all lines except the Airport Express, so the {{fares.n_pairs_excluded_ael}} pairs "
          "involving the two Airport Express-only stations have no fare, and "
          "{{fares.n_pairs_excluded_zero_fare}} pairs are priced at HK$0 (Central–Hong Kong, one shared paid area; "
          "Tsim Sha Tsui–East Tsim Sha Tsui, a free walkway). Fares are symmetric, so each pair counts once. The Northern Link alignment and its journey time of about "
          "{{" + UP + ".northern_link.end_to_end_min|.0f}} min follow the MTR and Highways Department project pages (MTR "
          "Corporation, n.d.; Highways Department, n.d.); the positions of its new stations are approximate.")
    doc.h3("2.2", "Network model", "model")
    doc.p("We use two graphs. The <i>physical graph</i> has one node per station and one edge per rail link, with weight "
          "\\(w_{ij} = 1/t_{ij}\\), where \\(t_{ij}\\) is the modelled running time in minutes: a fixed dwell-and-acceleration "
          "allowance plus the straight-line distance between the stations divided by a cruising speed for the line "
          "type (urban metro, suburban, Tung Chung line or Airport Express). The <i>transfer-aware "
          "graph</i> splits each station into one node per line: riding costs running time and changing lines costs a "
          "transfer penalty τ. The travel time between two stations is the shortest path between any of their line "
          "nodes. Walkway interchanges (Central–Hong Kong, Tsim Sha Tsui–East Tsim Sha Tsui) cost walking time plus τ. "
          "<b>Graph rule:</b> journey-time metrics (travel times, efficiency, closure losses, Northern Link savings) use "
          "the transfer-aware graph; structural metrics (PageRank, betweenness, the Laplacian, clustering) use the "
          "physical graph. @fig:network shows the resulting travel times to the CBD and their validation.")
    doc.fig("network", "fig01_network_and_validation.png",
            "Travel time to the CBD rises steeply with distance from the harbour, and the model reproduces official "
            "journey times. CBD = Central or Admiralty, whichever is quicker to reach. (a) Modelled time from each of "
            "the {{commute.n_stations}} stations to the CBD on the transfer-aware graph at "
            "τ = {{validation.tau_chosen}} min. (b) Model against the {{validation.n_benchmarks}} official MTR journey "
            "times; routes with a transfer in orange (MAE {{validation.mae_in_sample}} min). (c) Mean absolute error over "
            "the τ grid; the LOOCV choice is marked.")
    doc.p("We choose τ by LOOCV over a grid of {{validation.tau_grid|len}} values from 0 to 6 min: each official "
          "journey is predicted with the τ that fits the other journeys best. The chosen τ = {{validation.tau_chosen}} "
          "min gives a LOOCV mean absolute error of {{validation.mae_loocv}} min and R² = {{validation.r2|.3f}} "
          "(@fig:network). The headline results barely move for τ between {{" + TS + "[3.5].tau}} and {{" + TS + "[5].tau}} "
          "min: Tai Wai’s efficiency loss, for example, stays between {{" + TS + "[5].tai_wai_loss_pct|.1f}}% and "
          "{{" + TS + "[3.5].tai_wai_loss_pct|.1f}}%. A station’s CBD time is its travel time to the quicker of Central "
          "and Admiralty. Network performance is measured by global efficiency (Latora &amp; "
          "Marchiori, 2001), where \\(d_{ij}\\) is the travel time between stations \\(i\\) and \\(j\\):")
    doc.eq("eff", r"E(G) = \frac{1}{n(n-1)} \sum_{i \neq j} \frac{1}{d_{ij}}")
    doc.p("The efficiency loss of a station is the percentage drop in \\(E\\) when it closes; closing a station removes "
          "all of its line nodes.")
    doc.h3("2.3", "Methods", "methods")
    doc.p("@tab:methods maps each method to its AMA2233 chapter (The Hong Kong Polytechnic University, Department of "
          "Applied Mathematics, 2026), research question and section. The figures follow Bertin (1983) and Tufte "
          "(1983): direct labels, little non-data ink and colour-blind-safe palettes (Okabe &amp; Ito, 2008).")
    doc.tab("methods", "Methods map: AMA2233 chapter, research question and section for each method.",
            ["Method", "Chapter", "RQ", "Section"],
            [["Visual encoding and colour", "Ch. 1", "All", "All figures"],
             ["Kernel density estimation; Hazen Q-Q and P-P plots", "Ch. 2", "RQ1", "@sec:rq1"],
             ["PageRank by power iteration", "Ch. 6", "RQ2", "@sec:rq2"],
             ["Graph Laplacian, Fiedler vector; spectral clustering vs k-means; silhouette", "Ch. 5–6", "RQ3", "@sec:rq3"],
             ["Monte Carlo simulation with percentile bands", "Ch. 2–3", "RQ4", "@sec:rq4"],
             ["OLS, gradient descent, polynomial capacity, Ridge and Lasso, grouped CV", "Ch. 4", "RQ5", "@sec:rq5"],
             [L2 + " and efficiency what-if analysis", "Ch. 6", "RQ6", "@sec:rq6"]])

    # ------------------------------------------------------------------ 3 Results
    doc.h2("3", "Results", "results")
    doc.h3("3.1", "RQ1: Commute burden", "rq1")
    doc.p("How is travel time to the CBD distributed? We estimate its density with Gaussian and Epanechnikov kernels "
          "at the Silverman (1986) bandwidth \\(h\\), and compare the sample with a normal distribution in a Hazen Q-Q "
          "plot (plotting positions \\((i-0.5)/n\\)) and a P-P plot (@fig:commute).")
    doc.fig("commute", "fig02_commute_kde_qq_pp.png",
            "Travel times to the CBD are mildly right-skewed with a light upper tail and a hard floor. (a) Gaussian KDE "
            "at the Silverman bandwidth h = {{kde.bandwidth_silverman_min}} min (one mode), at h/2, and an Epanechnikov "
            "kernel. (b) Hazen normal Q-Q plot: the floor and the light upper tail. (c) Normal P-P plot, where the same "
            "extremes are squeezed into the corners (n = {{commute.n_non_cbd}} non-CBD stations).")
    doc.p("Across the {{commute.n_non_cbd}} non-CBD stations, the mean CBD time is {{commute.mean_cbd_min|.1f}} min and "
          "the median {{commute.median_cbd_min|.1f}} min (skewness {{commute.skew_cbd|.2f}}). The density at "
          "\\(h\\) = {{kde.bandwidth_silverman_min}} min has a single mode. At \\(h/2\\) two bumps appear, near "
          "{{kde.mode_locations_min.h_half.low|.0f}} and {{kde.mode_locations_min.h_half.high|.0f}} min: a hint of a "
          "city group and a New Territories group, but not robust at the Silverman bandwidth. The upper tail is light "
          "(excess kurtosis {{kde.excess_kurtosis|.2f}}): the longest trips, from Tuen Mun "
          "({{commute.longest_cbd_by_station[Tuen Mun]}} min) and Siu Hong ({{commute.longest_cbd_by_station[Siu Hong]}} "
          "min), lie close to the normal line. The Q-Q plot also exposes a hard floor near {{kde.lower_floor_min|.0f}} "
          "min, which the P-P plot squeezes into its corner; for tails and floors, Q-Q is the better tool.")
    doc.p("The burden is therefore a regional shift, not a few outliers: mean CBD time is " + ISLAND_TIME + " min on "
          "Hong Kong Island, {{" + B + "[Kowloon].mean_cbd_min}} min in Kowloon and " + OUTER_TIME + " min in the New "
          "Territories and Lantau (@tab:burden).")
    doc.finding("CBD travel time shifts by region (" + ISLAND_TIME + " min on the Island, " + OUTER_TIME + " min in the "
                "New Territories and Lantau); it is not driven by a few extreme stations.")

    doc.h3("3.2", "RQ2: Which stations matter most", "rq2")
    doc.p("Which stations matter most when they close? PageRank (Page et al., 1999) scores stations by a damped random "
          "walk on the physical graph (@eq:pagerank). On an undirected graph its limit as \\(d \\to 1\\) is the "
          "weighted-degree share (@eq:stationary), so PageRank behaves like a local measure.")
    doc.eq("pagerank", r"\mathbf{x} = \frac{1-d}{n}\,\mathbf{1} + d\, A\, \mathbf{x}, \qquad A = W D^{-1}")
    doc.eq("stationary", r"\lim_{d \to 1} x_i \;=\; \pi_i \;=\; \frac{d_i^{(w)}}{\sum_k d_k^{(w)}}")
    doc.p("Power iteration converges in {{criticality.pr_iters_d85}} steps at \\(d = 0.85\\). PageRank then tracks "
          "weighted degree only loosely (Spearman ρ = {{criticality.spearman_d85_wdeg|.2f}}), but closely at "
          "\\(d = 0.99\\) (ρ = {{criticality.spearman_d99_wdeg|.2f}}), which confirms @eq:stationary numerically "
          "(@fig:criticality).")
    doc.fig("criticality", "fig03_pagerank_vs_criticality_slope.png",
            "Local importance measures miss the stations whose closure hurts the network most. (a) PageRank "
            "(d = 0.85) against weighted-degree share. (b) Station ranks under four measures for the five stations with "
            "the largest efficiency loss and five contrasting hubs: Tai Wai (orange) ranks first by efficiency loss; "
            "Che Kung Temple ranks " + CKT_EFF + " by efficiency loss but " + CKT_PR + " by PageRank; Ho Man Tin shows "
            "the reverse.")
    doc.p("Closure tells a different story (@tab:critical). Closing Tai Wai cuts global efficiency by " + TW_LOSS + "% "
          "and splits the network into {{" + RK + "[Tai Wai].n_components|word}} parts, because it is the only rail "
          "connection from the urban core to both the northern East Rail line and the Ma On Shan section of the "
          "Tuen Ma line. Che "
          "Kung Temple ranks " + CKT_EFF + " by efficiency loss but only " + CKT_PR + " by PageRank: its closure cuts "
          "off the rest of the Ma On Shan section, yet it has few links. Ho Man Tin shows the reverse, "
          "#{{" + RK + "[Ho Man Tin].rank_wdeg}} by weighted degree because of its short, fast links (weights are "
          "1/<i>t</i>), but #{{" + RK + "[Ho Man Tin].rank_eff}} by "
          "efficiency loss: its closure splits the network into {{" + RK + "[Ho Man Tin].n_components|word}} parts, but "
          "one is only the Whampoa terminus, so its efficiency loss is just {{" + RK + "[Ho Man Tin].eff_drop_pct|.1f}}%. "
          "Betweenness, a path-based measure, does better for "
          "Tai Wai (#{{" + RK + "[Tai Wai].rank_bc}}) but still ranks Che Kung Temple only "
          "#{{" + RK + "[Che Kung Temple].rank_bc}}. Local, degree-like measures therefore miss bridge stations whose "
          "loss disconnects whole branches.")
    top5 = sorted((s for s, r in res.get(RK).items() if r["rank_eff"] <= 5), key=lambda s: res.get(RK)[s]["rank_eff"])
    doc.tab("critical", "The five stations whose closure costs the most network efficiency (transfer-aware graph), "
            "with their structural ranks on the physical graph.",
            ["Station", "Efficiency loss (%)", "Components after closure", "PageRank rank", "Betweenness rank", "Region"],
            [[s, f"{{{{{RK}[{s}].eff_drop_pct|.1f}}}}", f"{{{{{RK}[{s}].n_components}}}}",
              f"{{{{{RK}[{s}].rank_pr}}}}", f"{{{{{RK}[{s}].rank_bc}}}}",
              f"{{{{criticality.fragile_by_station[{s}].region}}}}"] for s in top5],
            num_cols=(1, 2, 3, 4))
    doc.finding("Tai Wai is the weakest point (" + TW_LOSS + "% efficiency loss); PageRank underrates bridge stations "
                "such as Che Kung Temple (" + CKT_EFF + " by loss, " + CKT_PR + " by PageRank).")

    doc.h3("3.3", "RQ3: The weakest cut and rail corridors", "rq3")
    doc.p("Where is the network’s weakest cut? For a split of the stations into \\(S\\) and its complement, coded "
          "\\(y_i = \\pm 1\\), the cut weight is a quadratic form in the graph Laplacian \\(L\\) (@eq:cut; von Luxburg, "
          "2007); the notebook verifies this identity numerically. The Fiedler vector, the eigenvector of the "
          "second-smallest eigenvalue " + L2 + ", relaxes the problem to real values and marks the weakest balanced "
          "split.")
    doc.eq("cut", r"\operatorname{cut}(S) = \sum_{i \in S,\ j \notin S} w_{ij} = \tfrac14\, \mathbf{y}^{\top} L\, \mathbf{y}, "
           r"\qquad L = D - W")
    doc.p("The Fiedler vector splits the network into a western and urban side of {{spectral.fiedler_neg}} stations "
          "and an eastern and north-eastern side of {{spectral.fiedler_pos}} (@fig:fiedler). Only "
          "{{spectral.fiedler_edges|lenword}} links cross the cut (Prince Edward–Shek Kip Mei, Hung Hom–Mong Kok East, Ho Man "
          "Tin–To Kwa Wan and North Point–Quarry Bay), with total weight {{spectral.fiedler_cut|.2f}} min<sup>−1</sup> "
          "and " + L2 + " = {{spectral.lambda2_LG|.4f}}; the sorted adjacency matrix shows two blocks joined by these "
          "few entries. Every trip between the two sides must use one of these links, so they are where a disruption "
          "would separate the network most cheaply.")
    doc.fig("fiedler", "fig04_fiedler_cut_and_matrix.png",
            "The Fiedler vector splits the network into a western and urban side and an eastern and north-eastern "
            "side. (a) Sign of the Fiedler vector on the map, with the {{spectral.fiedler_edges|lenword}} cut links "
            "labelled. (b) Weighted adjacency matrix with stations sorted by their Fiedler value: two blocks joined by "
            "only a few links.")
    doc.p("Do rail corridors differ from geographic clusters? Normalised spectral clustering uses the leading "
          "eigenvectors of \\(L_{\\mathrm{sym}}\\) (@eq:lsym); we compare it with k-means on coordinates.")
    doc.eq("lsym", r"L_{\mathrm{sym}} = I - D^{-1/2}\, W\, D^{-1/2}")
    doc.p("We choose k = {{spectral.k_choice}} as the peak of the rail-distance silhouette; within the sweep k = 2–15 "
          "the eigengap is also largest at k = {{spectral.k_gap_interior}} (k = 15 is the sweep’s edge). At this k, "
          "spectral clustering cuts {{spectral.k_sweep_by_k[10].cut_edges_sp}} rail links against "
          "{{spectral.k_sweep_by_k[10].cut_edges_km}} for k-means ({{spectral.k_choice_cut_reduction_pct|.0f}}% fewer) "
          "and has a higher rail silhouette ({{spectral.k_sweep_by_k[10].sil_rail_sp|.2f}} against "
          "{{spectral.k_sweep_by_k[10].sil_rail_km|.2f}}, @fig:corridors). The price is compactness: spectral clusters "
          "spread {{spectral.k_choice_extra_spread_km}} km further. The result holds at every k from 2 to 15, with "
          "{{spectral.cuts_fewer_than_kmeans.pct_fewer_min|.0f}}–{{spectral.cuts_fewer_than_kmeans.pct_fewer_max|.0f}}% "
          "fewer links cut. The smallest spectral cluster, Airport and AsiaWorld-Expo, is a genuine weakly coupled "
          "corridor: its link to Tsing Yi weighs {{spectral.airport_tsing_yi_weight}} against a median link weight of "
          "{{spectral.median_link_weight}}. k-means sees only coordinates, so it groups stations that are close on the map "
          "but far apart by rail, hence its lower rail silhouette ({{spectral.k_sweep_by_k[10].sil_rail_km|.2f}} against "
          "{{spectral.k_sweep_by_k[10].sil_rail_sp|.2f}}).")
    doc.fig("corridors", "fig05_corridors_and_k_sweep.png",
            "Spectral clustering follows the rail lines; geographic k-means cuts across them. (a) k-means and "
            "(b) normalised spectral clustering at k = {{spectral.k_choice}}; dotted links are cut. (c) Rail silhouette "
            "and eigengap for k = 2–15; k = {{spectral.k_choice}} is the silhouette peak and the largest interior "
            "eigengap (k = 15 is the edge of the sweep).")
    doc.finding("The weakest cut crosses only {{spectral.fiedler_edges|lenword}} links; spectral clustering follows the "
                "rail lines and cuts {{spectral.k_choice_cut_reduction_pct|.0f}}% fewer links than k-means at "
                "k = {{spectral.k_choice}}.")

    doc.h3("3.4", "RQ4: Resilience to closures", "rq4")
    doc.p("How fast does the network degrade? We close m = 1 to 12 stations at random in {{resilience.n_mc|,}} Monte "
          "Carlo runs and record global efficiency. The band in @fig:resilience is the 5th–95th percentile of outcomes, "
          "not a confidence interval for the mean; the standard error of the mean falls as \\(N^{-1/2}\\), to "
          "{{resilience.se_m5_by_N[1000]}} percentage points at N = {{resilience.n_mc|,}}. We compare random closures "
          "with closures in order of PageRank, betweenness and degree.")
    doc.fig("resilience", "fig06_monte_carlo_resilience.png",
            "The network degrades gradually under random closures but quickly under targeted ones. (a) Global "
            "efficiency as stations close: Monte Carlo mean and 5th–95th percentile band over {{resilience.n_mc|,}} "
            "runs, against closures ordered by PageRank, betweenness and degree. (b) The Monte Carlo standard error at "
            "m = 5 falls as \\(N^{-1/2}\\). (c) The ten worst single-station closures.")
    doc.p("After five random closures the network keeps {{resilience.m5.mc_mean}}% of its efficiency on average "
          "(5th–95th percentile {{resilience.m5.mc_p05}}–{{resilience.m5.mc_p95}}%). Targeted closures do far more "
          "damage: {{resilience.m5.pr_atk}}% remains after PageRank-ordered closures, {{resilience.m5.bc_atk}}% after "
          "betweenness-ordered and {{resilience.m5.deg_atk}}% after degree-ordered ones. After ten closures, random "
          "failures leave {{resilience.m10.mc_mean}}% against {{resilience.m10.pr_atk}}–{{resilience.m10.bc_atk}}% for "
          "the targeted orders. The network is robust to chance but fragile to targeting, and early on a degree-based "
          "attack does the most damage. Because efficiency weights every station pair equally, these losses describe "
          "the structure of the network, not the number of passengers affected.")
    doc.finding("Random closures degrade efficiency gradually ({{resilience.m5.mc_mean}}% left after five); targeted "
                "closures leave only {{resilience.m5.deg_atk}}–{{resilience.m5.pr_atk}}%.")

    doc.h3("3.5", "RQ5: Fare equity", "rq5")
    doc.p("How do fares depend on distance? We fit the log-fare model (@eq:fare) to the {{fares.n_pairs_used|,}} paid "
          "station pairs, where \\(k_{ij}\\) is rail distance and XH, Border and Lantau mark cross-harbour, "
          "Lo Wu/Lok Ma Chau and Lantau pairs.")
    doc.eq("fare", r"\ln F_{ij} = \beta_0 + \beta_1 \ln k_{ij} + \beta_2\, \mathrm{XH}_{ij} + \beta_3\, \mathrm{Border}_{ij} "
           r"+ \beta_4\, \mathrm{Lantau}_{ij} + \varepsilon_{ij}")
    doc.p("The closed-form OLS estimate \\(\\hat{\\boldsymbol\\beta} = (X^{\\top}X)^{-1}X^{\\top}\\mathbf{y}\\) is matched "
          "by batch gradient descent to within {{fares.gd.max_abs_gap_vs_ols|sci}} after {{fares.gd.iterations}} "
          "iterations, with step size 1/<i>L</i> = {{fares.gd.learning_rate|.2f}} on standardised features (condition "
          "number {{fares.gd.condition_number}}; the convergence plot is in the notebook). Pairs that share a station share its place in the "
          "fare formula, so standard errors are clustered by origin station ({{fares.n_origin_clusters}} clusters). The "
          "model gives R² = {{fares.r2_ols|.2f}} and a grouped cross-validated typical error of "
          "{{fares.cv_typical_error_pct}}% (@tab:fare). The distance elasticity is {{fares.elasticity_km|.2f}}: doubling "
          "the distance raises the fare by about {{derived.distance_doubling_pct|.0f}}%. The surcharges are large: the "
          "harbour adds {{fares.xh_premium_pct}}%, the border {{fares.border_premium_pct}}% and the Lantau corridor "
          "{{fares.lantau_premium_pct}}%.")
    doc.tab("fare", "Fare model (@eq:fare) fitted to {{fares.n_pairs_used|,}} station pairs. Standard errors are "
            "clustered by origin station ({{fares.n_origin_clusters}} clusters); the regression is descriptive.",
            ["Term", "β̂", "Clustered SE", "95% CI", "Implied effect (95% CI)"],
            [fare_row("ln(rail km)", "ln(Rail km)", "elasticity"),
             fare_row("Cross-harbour", "Cross-Harbour", "+{{fares.xh_premium_pct}}% [{{fares.premium_ci95_pct.xh.low}}, "
                      "{{fares.premium_ci95_pct.xh.high}}]"),
             fare_row("Lo Wu / Lok Ma Chau border", "Lo Wu / LMC Border", "+{{fares.border_premium_pct}}% "
                      "[{{fares.premium_ci95_pct.border.low}}, {{fares.premium_ci95_pct.border.high}}]"),
             fare_row("Lantau corridor", "Lantau Corridor", "+{{fares.lantau_premium_pct}}% "
                      "[{{fares.premium_ci95_pct.lantau.low}}, {{fares.premium_ci95_pct.lantau.high}}]")],
            num_cols=(1, 2, 3, 4),
            note="R² = {{fares.r2_ols|.3f}}; grouped 5-fold CV typical error {{fares.cv_typical_error_pct}}%; max VIF "
                 "{{fares.max_vif}}. Intercept not shown. Implied effect = exp(β̂) − 1.")
    doc.p("Is a richer model better? We add powers of \\(\\ln k\\) up to degree {{fares.regularisation.degree}} and "
          "compare training error with grouped five-fold cross-validated error, with folds split by origin station "
          "(@fig:fares b). "
          "Cross-validated error falls sharply up to degree {{fares.capacity.degree_1se}} and is flat after it; the one-standard-error rule "
          "(Hastie et al., 2009) picks degree {{fares.capacity.degree_1se}}, which lies within one standard error of the "
          "minimum at degree {{fares.capacity.selected_degree}}. Ridge and Lasso on the degree-"
          "{{fares.regularisation.degree}} model (@eq:penalty), at their one-standard-error penalties "
          "(λ = {{fares.regularisation.ridge_lambda_cv}} and {{fares.regularisation.lasso_lambda_cv}}), agree: Ridge "
          "shrinks every term, and Lasso keeps {{fares.regularisation.lasso_n_nonzero}} of "
          "{{fares.regularisation.lasso_n_terms}}, including the linear and quadratic terms and all three surcharges.")
    doc.eq("penalty", r"\hat{\boldsymbol\beta}_\lambda = \arg\min_{\boldsymbol\beta}\; \frac{1}{2n}\,"
           r"\lVert \mathbf{y} - X\boldsymbol\beta \rVert_2^2 + \lambda\, P(\boldsymbol\beta), \qquad "
           r"P_{\mathrm{Ridge}} = \tfrac12 \lVert \boldsymbol\beta \rVert_2^2, \quad P_{\mathrm{Lasso}} = \lVert \boldsymbol\beta \rVert_1")
    doc.fig("fares", "fig07_fare_equity.png",
            "Fares taper with distance; the surcharges separate the pair types. (a) Fare against rail distance with the "
            "fitted model. (b) Training and grouped-CV error by polynomial degree in ln(km); the one-standard-error "
            "rule picks degree {{fares.capacity.degree_1se}}. (c) Ridge and Lasso coefficient paths (@eq:penalty); "
            "dashed lines mark the one-standard-error λ. (d) Travel time against fare to Central for "
            "{{fares.n_stations_fare_to_central}} stations, by region.")
    doc.p("Who pays more? Per trip to Central, riders in the New Territories and Lantau pay " + OUTER_FARE + " times "
          "the Hong Kong Island fare, but per kilometre they pay less: in New Territories East, "
          "{{fares.fare_ratio_vs_hk_island[NT East & North].per_km|.2f}} times the Island rate (@fig:fares d). The lower "
          "per-kilometre fare is a mechanical property of the taper, an elasticity below one plus a fixed component, "
          "not a targeted subsidy; per trip, the outer regions pay most.")
    doc.finding("Fares taper with distance (elasticity {{fares.elasticity_km|.2f}}); the harbour "
                "(+{{fares.xh_premium_pct}}%) and border (+{{fares.border_premium_pct}}%) surcharges dominate, and "
                "outer-region riders pay " + OUTER_FARE + " times the Island fare per trip.")

    doc.h3("3.6", "RQ6: The Northern Link", "rq6")
    doc.p("What does the Northern Link change? We add the planned alignment Kam Sheung Road–Au Tau–Ngau Tam Mei–San "
          "Tin–Kwu Tung ({{" + UP + ".northern_link.dist_km}} km, {{" + UP + ".northern_link.end_to_end_min|.0f}} min "
          "end to end), price both interchanges at τ, and compare it with two urban links (@tab:upgrades).")
    doc.p("The link saves up to {{" + NL + ".max_minutes_saved}} min, from {{" + NL + ".max_saved_origin}} to "
          "{{" + NL + ".max_saved_destination}} ({{" + NL + ".max_saved_before_min}} → {{" + NL + ".max_saved_after_min}} "
          "min, @fig:nol). Tuen Mun, Tin Shui Wai and Yuen Long all save the same "
          "{{" + NL + ".nw_ne_savings_via_ksr[Lok Ma Chau]}} min to Lok Ma Chau, because all three pass through Kam "
          "Sheung Road; riders starting at Kam Sheung Road save τ more because they board without a transfer. Yuen Long "
          "to Sheung Shui falls from {{" + NL + ".yl_to_shs_before_min}} to {{" + NL + ".yl_to_shs_after_min}} min.")
    doc.fig("nol", "fig08_northern_link.png",
            "The Northern Link saves up to {{" + NL + ".max_minutes_saved}} min between the north-west and north-east "
            "New Territories and is the only candidate that lowers the worst single-station loss. (a) Alignment from "
            "Kam Sheung Road to Kwu Tung (positions approximate) and two urban alternatives. (b) Minutes saved to "
            "north-east stations from Tuen Mun, Tin Shui Wai or Yuen Long (bars) and from Kam Sheung Road (ticks). "
            "(c) Efficiency loss if a station closes, before and after the link.")
    doc.p("The link is the only candidate that lowers the worst single-station loss, from " + TW_LOSS + "% to "
          + TW_AFTER + "%; Tai Wai remains the weakest point after all {{" + NL + ".worst_after_checked_n_stations}} "
          "stations are rechecked. Kai Tak–North Point raises average efficiency more "
          "(+{{" + UP + ".kai_tak_north_point.eff97_gain_pct|.2f}}% against +{{" + UP + ".northern_link.eff97_gain_pct}}%) "
          "but leaves Tai Wai’s loss at {{" + UP + ".kai_tak_north_point.tai_wai_drop_pct|.1f}}%.")
    doc.tab("upgrades", "Candidate links compared. Efficiency on the transfer-aware graph (fixed {{commute.n_stations}}-station basis); "
            + L2 + " on the physical graph; worst loss checked over every station of each scenario.",
            ["Link", "Length (km)", "End to end (min)", "\\(\\Delta\\lambda_2\\) (%)", "ΔE (%)", "Worst single-station loss"],
            [up_row("Northern Link", "northern_link"),
             up_row("Olympic–HKU", "olympic_hku"),
             up_row("Kai Tak–North Point", "kai_tak_north_point")],
            num_cols=(1, 2, 3, 4),
            note="Baseline worst loss: " + TW_LOSS + "% ({{" + NL + ".worst_station_before}}).")
    doc.p("Algebraic connectivity barely moves (" + L2 + " +{{" + NL + ".lambda2_gain_pct}}%). We expected both ends of "
          "the link to lie on the same side of the Fiedler cut, so that it would add no capacity across the cut; this was "
          "rejected: Kam Sheung Road lies on the western "
          "side and Kwu Tung’s neighbours on the north-eastern side, so the link crosses the cut. "
          "The reason is conductance: four short segments in series conduct only "
          "{{" + NL + ".nol_conductance_per_min|.3f}} min<sup>−1</sup>, {{" + NL + ".nol_share_of_cut_weight_pct}}% of "
          "the existing cut weight. Links of the same conductance that cross the cut raise " + L2 + " by "
          "{{" + NL + ".crossing_link_lambda2_gain_pct.median}}% at the median, against "
          "{{" + NL + ".same_side_link_lambda2_gain_pct.median}}% for links that do not; the best crossing link of this "
          "conductance would raise it by {{" + NL + ".crossing_link_lambda2_gain_pct.max}}%. For planning, the comparison "
          "matters more than any single number: judged by average efficiency the urban link wins, but judged by the "
          "worst case only the Northern Link helps: after the link, closing Tai Wai splits the network into "
          "{{" + NL + ".tai_wai_components_after|word}} parts instead of {{" + RK + "[Tai Wai].n_components|word}}. Average efficiency and robustness point to different upgrades.")
    doc.finding("The Northern Link saves up to {{" + NL + ".max_minutes_saved}} min and is the only candidate that "
                "lowers the worst single-station loss (" + TW_LOSS + "% → " + TW_AFTER + "%); " + L2 + " barely moves "
                "(+{{" + NL + ".lambda2_gain_pct}}%) because the long chain conducts weakly.")

    # ------------------------------------------------------------------ 4 Synthesis
    doc.h2("4", "Synthesis: Who Carries Hong Kong’s Rail Burden?", "synthesis")
    doc.p("We say a region carries the <i>time</i> burden if its mean CBD time exceeds the mean over the "
          "{{derived.network_mean_cbd_n_stations}} non-CBD stations ({{derived.network_mean_cbd_min}} min, as in "
          "@sec:rq1), the <i>fare</i> burden if its mean fare to Central exceeds the mean over the "
          "{{derived.network_mean_fare_n_stations}} stations with a fare to Central "
          "(HK${{derived.network_mean_fare_central}}), and the <i>fragility</i> burden if it contains one of the two "
          "stations with the largest efficiency loss (Tai Wai and Admiralty). By this rule (@tab:burden), New "
          "Territories East is the only region that carries all {{derived.burden_count_by_region[NT East & North]|word}}: "
          "long trips ({{" + B + "[NT East & North].mean_cbd_min}} min on average), a high fare per trip "
          "({{fares.fare_ratio_vs_hk_island[NT East & North].per_trip_to_central|.1f}} times the Island’s) and the "
          "network’s weakest station, Tai Wai. New Territories West and Lantau carry "
          "{{derived.burden_count_by_region[NT West & NW]|word}} each, time and fare, with the longest trips "
          "({{" + B + "[NT West & NW].mean_cbd_min}} and {{" + B + "[Lantau & Airport].mean_cbd_min}} min) and the "
          "highest fares per trip. Hong Kong Island carries {{derived.burden_count_by_region[Hong Kong Island]|word}}, "
          "fragility (Admiralty, {{" + B + "[Hong Kong Island].max_single_hub_drop_pct|.1f}}%), and Kowloon carries none.")
    burden_table(doc, res)
    doc.p("The Northern Link mainly helps New Territories West and East. The triple-burden hypothesis is therefore "
          "only partly confirmed: one region carries all three burdens, two carry two, one carries one and Kowloon "
          "none.")

    # ------------------------------------------------------------------ 5, 6
    doc.h2("5", "Discussion and Limitations", "discussion")
    doc.p("Two implications follow, within the limits of this model. Robustness should be an explicit criterion when "
          "upgrades are compared, because the link that raises average efficiency most is not the one that protects "
          "the weakest point. Fare debates should focus on per-trip cost and surcharges, not on per-kilometre rates, "
          "which the taper makes look favourable to long trips. The main limitations are:")
    doc.ul([
        "travel times are modelled, not measured, although they match {{validation.n_benchmarks}} official journeys "
        "(LOOCV error {{validation.mae_loocv}} min);",
        "there are no passenger demand data, so every station pair counts equally in efficiency and closure losses;",
        "headways, dwell times and crowding are not modelled;",
        "one τ applies to all interchanges: pessimistic where a trip ends through the Central–Hong Kong walkway, "
        "optimistic at the Tsim Sha Tsui–East Tsim Sha Tsui gates, whose gate time is ignored;",
        "the Northern Link station positions are approximate, and its journey time is taken from project information;",
        "the fare regression describes a formula-set fare table: its coefficients are associations, not causal effects;",
        "regions are coarse: Lai King, an interchange at the urban edge, counts as New Territories West."])
    doc.h2("6", "Conclusion", "conclusion")
    doc.p("Hong Kong’s rail burden is regional. Trips to the CBD take " + OUTER_TIME + " min on average in the New "
          "Territories and Lantau against " + ISLAND_TIME + " min on the Island (RQ1). Tai Wai is the weakest point, and "
          "PageRank misses bridge stations (RQ2). The weakest cut crosses only {{spectral.fiedler_edges|lenword}} links, and "
          "spectral corridors follow the rail lines (RQ3). The network is robust to random closures but fragile to "
          "targeted ones (RQ4). Fares taper with distance, so outer-region riders pay more per trip but less per "
          "kilometre (RQ5). The Northern Link is the only candidate that lowers the worst single-station loss, while an "
          "urban link raises average efficiency more (RQ6): average efficiency and robustness point to different "
          "upgrades.")

    # ------------------------------------------------------------------ references (APA 7, as supplied by the user)
    doc.references([
        "Bertin, J. (1983). <i>Semiology of graphics: Diagrams, networks, maps</i> (W. J. Berg, Trans.). University of Wisconsin Press.",
        "Hastie, T., Tibshirani, R., &amp; Friedman, J. (2009). <i>The elements of statistical learning: Data mining, inference, and prediction</i> (2nd ed.). Springer.",
        "Highways Department. (n.d.). <i>Northern Link</i>. Retrieved November 27, 2026, from https://hyd.gov.hk/en/our_projects/railway_projects/nol/index.html",
        "Latora, V., &amp; Marchiori, M. (2001). Efficient behavior of small-world networks. <i>Physical Review Letters, 87</i>(19), 198701. https://doi.org/10.1103/PhysRevLett.87.198701",
        "MTR Corporation. (n.d.). <i>Northern Link</i>. Retrieved November 27, 2026, from https://www.mtr.com.hk/en/corporate/projects/northern_link.html",
        "MTR Corporation Limited. (n.d.). <i>MTR routes, fares and barrier-free facilities</i> [Data set]. DATA.GOV.HK. Retrieved November 27, 2026, from https://data.gov.hk/en-data/dataset/mtr-data-routes-fares-barrier-free-facilities",
        "Okabe, M., &amp; Ito, K. (2008). <i>Color universal design (CUD): How to make figures and presentations that are friendly to colorblind people</i>. https://jfly.uni-koeln.de/color/",
        "Page, L., Brin, S., Motwani, R., &amp; Winograd, T. (1999). <i>The PageRank citation ranking: Bringing order to the web</i> (Technical Report 1999-66). Stanford InfoLab.",
        "Silverman, B. W. (1986). <i>Density estimation for statistics and data analysis</i>. Chapman &amp; Hall.",
        "The Hong Kong Polytechnic University, Department of Applied Mathematics. (2026). <i>AMA2233 Data analytics and visualization: Lecture notes, Chapters 1–6</i> [Unpublished lecture notes].",
        "Transport and Logistics Bureau. (2025). <i>Hong Kong: The facts — Railway network</i>. https://www.tlb.gov.hk/eng/publications/transport/publications/railwaynetworkSep2025.html",
        "Tufte, E. R. (1983). <i>The visual display of quantitative information</i>. Graphics Press.",
        "von Luxburg, U. (2007). A tutorial on spectral clustering. <i>Statistics and Computing, 17</i>(4), 395–416. https://doi.org/10.1007/s11222-007-9033-z",
        "Wikidata. (n.d.). <i>Property P625: Coordinate location</i>. Retrieved November 27, 2026, from https://www.wikidata.org/wiki/Property:P625",
    ])
    return abstract, keywords


def burden_table(doc, res):
    """Table 5. A dot marks a burden under the Section 4 rule (derived.burden_flags_by_region): time = regional
    mean above the non-CBD station mean; fare = regional mean above the mean over stations with a fare to Central; fragility = contains one of the two stations with the
    largest efficiency loss."""
    flag = lambda r, kind: res.get(f"derived.burden_flags_by_region[{r}].{kind}")
    dot = lambda on: ' <span class="burden">●</span>' if on else ""
    rows = []
    for key, name in REGIONS:
        k = f"{B}[{key}]"
        rows.append([
            name,
            "{{" + k + ".mean_cbd_min}}" + dot(flag(key, "time")),
            "{{" + k + ".max_cbd_min}}",
            "{{" + k + ".mean_fare_central|.1f}}" + dot(flag(key, "fare")),
            "{{fares.fare_ratio_vs_hk_island[" + key + "].per_trip_to_central|.1f}}×",
            "{{" + k + ".top_fragile_station}} ({{" + k + ".max_single_hub_drop_pct|.1f}}%)" + dot(flag(key, "fragility")),
            "{{derived.burden_count_by_region[" + key + "]}}",
            "{{" + k + ".nol_network_min_saved|.2f}}"])
    doc.tab("burden", "Who carries the burden, by region. ● marks a burden: mean CBD time above the non-CBD station "
            "mean ({{derived.network_mean_cbd_min}} min), mean fare to Central above the mean over stations with a "
            "fare to Central (HK${{derived.network_mean_fare_central}}), "
            "or one of the two stations with the largest efficiency loss. CBD = Central or Admiralty, whichever is "
            "quicker to reach; fare ratio relative to Hong Kong Island; Northern Link saving averaged over all destinations.",
            ["Region", "Mean time to CBD (min)", "Max time to CBD (min)", "Mean fare to Central (HK$)",
             "Fare per trip vs Island", "Worst hub closure (efficiency loss)", "Burdens", "Mean Northern Link saving (min)"],
            rows, num_cols=(1, 2, 3, 4, 6, 7))


def fare_row(label, term, effect):
    t = f"{FR}[{term}]"
    return [label, "{{" + t + ".ols_beta|.3f}}", "{{" + t + ".se_cluster|.3f}}",
            "[{{" + t + ".ci95_low|.3f}}, {{" + t + ".ci95_high|.3f}}]", effect]


def up_row(label, key):
    u = f"{UP}.{key}"
    return [label, "{{" + u + ".dist_km|.1f}}", "{{" + u + ".end_to_end_min|.1f}}", "+{{" + u + ".lambda2_gain_pct|.1f}}",
            "+{{" + u + ".eff97_gain_pct|.2f}}", "{{" + u + ".worst_drop_pct|.1f}}% ({{" + u + ".worst_station}})"]
