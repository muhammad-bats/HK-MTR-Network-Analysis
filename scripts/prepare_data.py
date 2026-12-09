"""Prepare validated MTR graph, line-expanded transfer model, official benchmark validation, and fare dataset."""

import json
import math
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"              # official inputs (read-only)
PROCESSED_DIR = ROOT / "data" / "processed"  # derived outputs written by main()

# Raw official inputs: read-only. main() refuses to write to any of these.
RAW_FILES = frozenset({"mtr_lines_and_stations.csv", "mtr_lines_fares.csv", "station_coordinates.json"})


def derived_path(name: str) -> Path:
    """Path for a derived output in data/processed/; raises if `name` is a raw input file."""
    if name in RAW_FILES:
        raise PermissionError(f"Refusing to write raw input file {name}")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    return PROCESSED_DIR / name

# 20 published official MTR platform-to-platform journey times (minutes) across all 10 lines + interchanges
OFFICIAL_BENCHMARKS = [
    ("Kennedy Town", "Chai Wan", 37.0, "ISL end-to-end"),
    ("Central", "Chai Wan", 24.0, "ISL urban"),
    ("Central", "Tsuen Wan", 30.0, "TWL end-to-end"),
    ("Admiralty", "Tsim Sha Tsui", 4.0, "TWL cross-harbour"),
    ("Central", "Mong Kok", 11.0, "TWL urban"),
    ("Whampoa", "Tiu Keng Leng", 36.0, "KTL end-to-end"),
    ("Tuen Mun", "Wu Kai Sha", 75.0, "TML end-to-end"),
    ("Tuen Mun", "Hung Hom", 40.0, "TML west corridor"),
    ("Admiralty", "Lo Wu", 44.0, "EAL cross-harbour to border"),
    ("Sha Tin", "Admiralty", 17.0, "EAL direct"),
    ("Hung Hom", "Kowloon Tong", 6.5, "EAL urban"),
    ("Hong Kong", "Tung Chung", 28.0, "TCL end-to-end"),
    ("Hong Kong", "Airport", 24.0, "AEL express"),
    ("Kowloon", "Airport", 22.0, "AEL express"),
    ("Admiralty", "South Horizons", 12.0, "SIL end-to-end"),
    ("North Point", "Po Lam", 17.0, "TKL end-to-end"),
    ("Sunny Bay", "Disneyland Resort", 4.0, "DRL shuttle"),
    ("Central", "Tung Chung", 32.0, "Walkway + TCL"),
    ("Admiralty", "Wu Kai Sha", 33.0, "EAL + TML transfer"),
    ("Tseung Kwan O", "Central", 23.0, "TKL + ISL transfer"),
]

# Northern Link station positions are APPROXIMATE: planned stations placed by hand from the
# MTR / Highways Department published alignment (Kam Sheung Road - Kwu Tung), not surveyed coordinates.
NORTHERN_LINK_STATIONS = [
    {"station": "Au Tau", "chinese_name": "凹頭", "lat": 22.4485, "lon": 114.0510, "region": "New Territories (NW)"},
    {"station": "Ngau Tam Mei", "chinese_name": "牛潭尾", "lat": 22.4765, "lon": 114.0605, "region": "New Territories (NW)"},
    {"station": "San Tin", "chinese_name": "新田", "lat": 22.4955, "lon": 114.0765, "region": "New Territories (North)"},
    {"station": "Kwu Tung", "chinese_name": "古洞", "lat": 22.5076, "lon": 114.1000, "region": "New Territories (North)"},
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def segment_time_minutes(dist_km: float, line_code: str) -> float:
    """Physical dwell + cruise-speed travel time across MTR's 4 rolling-stock speed tiers."""
    if line_code == "AEL":
        # Airport Express (135 km/h express track, minimal stops)
        return round(0.75 + dist_km / 1.32, 2)
    if line_code == "TCL":
        # Tung Chung Line (135 km/h high-speed suburban rail)
        return round(0.75 + dist_km / 1.28, 2)
    if line_code in ("EAL", "TML"):
        # Suburban commuter rail (110–130 km/h max)
        return round(0.76 + dist_km / 1.12, 2)
    # Urban metro lines (ISL, TWL, KTL, TKL, SIL, DRL): ~45 km/h cruise + 0.78 min dwell/accel
    return round(0.78 + dist_km / 0.74, 2)


def assign_subregion(name: str, lat: float, lon: float, lines: list[str]) -> str:
    """Assign 5 meaningful Hong Kong geographic subregions for equity & burden tables."""
    if any(l in lines for l in ("AEL", "TCL", "DRL")) and lon < 114.08:
        return "Lantau & Airport"
    if lat < 22.293 and lon > 114.11:
        return "Hong Kong Island"
    if lat < 22.345 and 114.135 <= lon <= 114.242 and name not in {"Tseung Kwan O", "Hang Hau", "Po Lam", "LOHAS Park", "Tiu Keng Leng"}:
        return "Kowloon"
    if "EAL" in lines:
        return "NT East & North"
    if lon < 114.142:
        return "NT West & NW"
    return "NT East & North"


def build_line_expanded_graph(raw_df: pd.DataFrame, coords: dict, transfer_penalty: float = 2.5, include_ael_for_urban: bool = False) -> nx.Graph:
    """Build state-expanded graph (station, line) so transfers incur penalty while through-trains do not."""
    G_exp = nx.Graph()
    station_lines: dict[str, set[str]] = {}

    for (lc, direction), grp in raw_df.groupby(["Line Code", "Direction"]):
        lc = str(lc).strip()
        ordered = grp.sort_values("Sequence")["English Name"].astype(str).str.strip().tolist()
        for u, v in zip(ordered[:-1], ordered[1:]):
            if u == v:
                continue
            station_lines.setdefault(u, set()).add(lc)
            station_lines.setdefault(v, set()).add(lc)
            dist = haversine_km(coords[u]["lat"], coords[u]["lon"], coords[v]["lat"], coords[v]["lon"])
            tmin = segment_time_minutes(dist, lc)
            G_exp.add_edge((u, lc), (v, lc), weight=tmin, dist_km=dist * 1.14, edge_kind="ride", line=lc)

    # Same-station line transfers (NO shared portal nodes, preventing zero-cost transfer bypasses!)
    for st, lset in station_lines.items():
        llist = sorted(lset)
        for i in range(len(llist)):
            for j in range(i + 1, len(llist)):
                l1, l2 = llist[i], llist[j]
                if "AEL" in (l1, l2) and not include_ael_for_urban:
                    G_exp.add_edge((st, l1), (st, l2), weight=4.5, dist_km=0.05, edge_kind="transfer")
                else:
                    G_exp.add_edge((st, l1), (st, l2), weight=transfer_penalty, dist_km=0.0, edge_kind="transfer")

    # Walkway interchanges between two named stations. Each one is a change of lines, so it costs walking time
    # PLUS the same transfer penalty as every other interchange (the passenger still waits for a train on the new
    # line): tau, or the fixed 4.5 min used for every Airport Express transfer.
    #   Central <-> Hong Kong: one shared paid area, an in-station interchange with a long walk.
    #   Tsim Sha Tsui <-> East Tsim Sha Tsui: separate stations joined by a free walkway outside the paid area
    #   (exit, walk, re-enter). The extra gate time is ignored, so the model is slightly optimistic there.
    walkways = [("Central", "Hong Kong", 4.5, 0.29), ("Tsim Sha Tsui", "East Tsim Sha Tsui", 4.0, 0.31)]
    for u, v, w_min, w_km in walkways:
        for lu in station_lines[u]:
            for lv in station_lines[v]:
                if "AEL" in (lu, lv) and not include_ael_for_urban:
                    G_exp.add_edge((u, lu), (v, lv), weight=w_min + 4.5, dist_km=w_km, edge_kind="walkway")
                else:
                    G_exp.add_edge((u, lu), (v, lv), weight=w_min + transfer_penalty, dist_km=w_km, edge_kind="walkway")

    G_exp.graph["station_lines"] = station_lines
    return G_exp


def shortest_route_metrics(G_exp: nx.Graph, u: str, v: str) -> tuple[float, float, int]:
    """Return (travel_min, rail_dist_km, n_transfers) between stations u and v without portal shortcuts."""
    if u == v:
        return 0.0, 0.0, 0
    station_lines = G_exp.graph["station_lines"]
    ael_involved = u in ("Airport", "AsiaWorld-Expo") or v in ("Airport", "AsiaWorld-Expo")
    u_lines = [l for l in station_lines[u] if ael_involved or l != "AEL"]
    v_lines = {l for l in station_lines[v] if ael_involved or l != "AEL"}

    # For regular urban trips, iterate on subgraph excluding AEL tracks
    if not ael_involved:
        valid_nodes = [nd for nd in G_exp.nodes if nd[1] != "AEL"]
        H = G_exp.subgraph(valid_nodes)
    else:
        H = G_exp

    best_min = float("inf")
    best_path = None
    lengths, paths = nx.multi_source_dijkstra(H, sources=[(u, l) for l in u_lines], weight="weight")
    for lv in v_lines:
        target = (v, lv)
        if target in lengths and lengths[target] < best_min:
            best_min = lengths[target]
            best_path = paths[target]

    total_km = 0.0
    transfers = 0
    for a, b in zip(best_path[:-1], best_path[1:]):
        ed = H[a][b]
        total_km += ed["dist_km"]
        if ed["edge_kind"] in ("transfer", "walkway"):
            transfers += 1
    return round(best_min, 2), round(total_km, 3), transfers


AEL_ONLY_STATIONS = ("Airport", "AsiaWorld-Expo")


class LineGraphTimes:
    """Station-level all-pairs travel times on a line-expanded graph (graph rule: journey-time metrics use the line-expanded graph).

    Uses scipy.sparse.csgraph.shortest_path on the (station, line) graph. The station-to-station time is the
    minimum over the two stations' line-nodes. Routing follows shortest_route_metrics: a trip that does not start
    or end at an Airport-Express-only station never rides AEL track; a trip that does may use the whole graph.
    Closing stations removes all of their line-nodes; unreachable pairs get +inf.
    """

    def __init__(self, G_exp: nx.Graph, stations: list[str]):
        from scipy.sparse import csr_matrix
        self.stations = list(stations)
        self.nodes = list(G_exp.nodes)
        nid = {nd: i for i, nd in enumerate(self.nodes)}
        rows, cols, vals = [], [], []
        for a, b, d in G_exp.edges(data=True):
            rows += [nid[a], nid[b]]; cols += [nid[b], nid[a]]; vals += [d["weight"], d["weight"]]
        self.W = csr_matrix((vals, (rows, cols)), shape=(len(self.nodes), len(self.nodes)))
        self.node_station = np.array([nd[0] for nd in self.nodes], dtype=object)
        self.is_ael = np.array([nd[1] == "AEL" for nd in self.nodes])
        self.st_nodes = {s: np.where(self.node_station == s)[0] for s in self.stations}
        self.ael_rows = np.array([s in AEL_ONLY_STATIONS for s in self.stations])

    def _node_dist(self, keep: np.ndarray) -> np.ndarray:
        from scipy.sparse.csgraph import shortest_path
        D = np.full((len(self.nodes), len(self.nodes)), np.inf)
        k = np.where(keep)[0]
        if len(k):
            D[np.ix_(k, k)] = shortest_path(self.W[k][:, k], method="D", directed=False)
        return D

    def _station_level(self, D: np.ndarray, allowed: np.ndarray) -> np.ndarray:
        idx = [ix[allowed[ix]] for ix in (self.st_nodes[s] for s in self.stations)]
        R = np.vstack([D[ix].min(axis=0) if len(ix) else np.full(D.shape[1], np.inf) for ix in idx])
        return np.column_stack([R[:, ix].min(axis=1) if len(ix) else np.full(len(idx), np.inf) for ix in idx])

    def times(self, removed=()) -> np.ndarray:
        removed = set(removed)
        keep = np.array([s not in removed for s in self.node_station])
        T_full = self._station_level(self._node_dist(keep), keep)
        keep_no = keep & ~self.is_ael
        T = self._station_level(self._node_dist(keep_no), keep_no)
        T[self.ael_rows, :] = T_full[self.ael_rows, :]
        T[:, self.ael_rows] = T_full[:, self.ael_rows]
        for i, s in enumerate(self.stations):
            T[i, i] = 0.0 if s not in removed else np.inf
        return T


def efficiency_from_times(T: np.ndarray, subset_idx=None, n_norm: int | None = None) -> float:
    """Global efficiency (Latora & Marchiori, 2001): mean of 1/t over ordered pairs, unreachable pairs count 0.
    subset_idx restricts the pairs to those stations; n_norm fixes the normaliser n(n-1) (fixed-basis comparisons)."""
    if subset_idx is not None:
        T = T[np.ix_(subset_idx, subset_idx)]
    n = T.shape[0] if n_norm is None else n_norm
    with np.errstate(divide="ignore"):
        inv = 1.0 / T
    np.fill_diagonal(inv, 0.0)
    inv[~np.isfinite(inv)] = 0.0
    return float(inv.sum() / (n * (n - 1)))


# Transfer penalty grid (minutes) searched by leave-one-out cross-validation over the 20 benchmarks
TAU_GRID = tuple(round(0.5 * i, 1) for i in range(13))   # 0.0, 0.5, ..., 6.0


def select_tau_loocv(raw_df: pd.DataFrame, coords: dict, grid=TAU_GRID) -> dict:
    """Choose the transfer penalty tau by leave-one-out cross-validation on OFFICIAL_BENCHMARKS.

    For each tau in `grid`, model times for the 20 benchmark routes are computed (same rounding as the
    validation table). tau_chosen minimises in-sample MAE over all 20 routes (ties -> smaller tau).
    LOOCV: for each held-out route, tau is chosen on the other 19 by the same rule, and the error on the
    held-out route at that tau is recorded. mae_loocv is the mean absolute held-out error (out-of-sample).
    """
    grid = np.asarray(grid, dtype=float)
    official = np.array([off for _, _, off, _ in OFFICIAL_BENCHMARKS])
    est = np.zeros((len(grid), len(OFFICIAL_BENCHMARKS)))
    for i, tau in enumerate(grid):
        G_tau = build_line_expanded_graph(raw_df, coords, transfer_penalty=float(tau), include_ael_for_urban=False)
        est[i] = [shortest_route_metrics(G_tau, u, v)[0] for u, v, _, _ in OFFICIAL_BENCHMARKS]
    err = est - official[None, :]
    abs_err = np.abs(err)
    mae_curve = abs_err.mean(axis=1)
    i_star = int(np.argmin(mae_curve))              # argmin returns the first (smallest tau) on ties
    loo_tau, loo_err = [], []
    for r in range(len(OFFICIAL_BENCHMARKS)):
        keep = np.arange(len(OFFICIAL_BENCHMARKS)) != r
        j = int(np.argmin(abs_err[:, keep].mean(axis=1)))
        loo_tau.append(float(grid[j]))
        loo_err.append(float(err[j, r]))
    loo_err = np.array(loo_err)
    return {
        "grid": grid.tolist(),
        "est": est,
        "err": err,
        "mae_curve": mae_curve.tolist(),
        "tau_chosen": float(grid[i_star]),
        "mae_in_sample": float(mae_curve[i_star]),
        "loo_tau": loo_tau,
        "loo_err": loo_err.tolist(),
        "mae_loocv": float(np.abs(loo_err).mean()),
        "rmse_loocv": float(np.sqrt((loo_err ** 2).mean())),
    }


def main() -> None:
    raw_df = pd.read_csv(RAW_DIR / "mtr_lines_and_stations.csv").dropna(subset=["Line Code"]).copy()
    fares_df = pd.read_csv(RAW_DIR / "mtr_lines_fares.csv")
    with open(RAW_DIR / "station_coordinates.json") as f:
        coords = json.load(f)

    # Racecourse (98th official heavy-rail station) is already in the raw coordinate file.
    # Guarded in-memory fallback only; the raw file is never rewritten.
    coords.setdefault("Racecourse", {"lat": 22.4004, "lon": 114.2029, "source": "Wikidata"})

    # Build physical 97-station daily graph + line-expanded transfer graph
    station_lines: dict[str, set[str]] = {}
    station_zh: dict[str, str] = {}
    station_code: dict[str, str] = {}
    for _, row in raw_df.iterrows():
        name = str(row["English Name"]).strip()
        lc = str(row["Line Code"]).strip()
        station_lines.setdefault(name, set()).add(lc)
        station_zh[name] = str(row["Chinese Name"]).strip()
        station_code[name] = str(row["Station Code"]).strip()

    edge_lines: dict[tuple[str, str], set[str]] = {}
    for (lc, direction), grp in raw_df.groupby(["Line Code", "Direction"]):
        ordered = grp.sort_values("Sequence")["English Name"].astype(str).str.strip().tolist()
        for u, v in zip(ordered[:-1], ordered[1:]):
            if u != v:
                edge_lines.setdefault(tuple(sorted((u, v))), set()).add(str(lc).strip())

    # Transfer penalty chosen by leave-one-out cross-validation (not by hand); used for every derived file
    tau_sel = select_tau_loocv(raw_df, coords)
    TAU = tau_sel["tau_chosen"]
    print(f"Transfer penalty by LOOCV: tau = {TAU} min (in-sample MAE {tau_sel['mae_in_sample']:.2f}, "
          f"LOOCV MAE {tau_sel['mae_loocv']:.2f})")
    G_exp_base = build_line_expanded_graph(raw_df, coords, transfer_penalty=TAU, include_ael_for_urban=False)

    # Validate against 20 official MTR journey times
    val_rows = []
    for u, v, off_min, desc in OFFICIAL_BENCHMARKS:
        est_min, r_km, n_tr = shortest_route_metrics(G_exp_base, u, v)
        val_rows.append({
            "origin": u,
            "destination": v,
            "route_type": desc,
            "official_min": off_min,
            "estimated_min": est_min,
            "error_min": round(est_min - off_min, 2),
            "abs_error_min": round(abs(est_min - off_min), 2),
            "n_transfers": n_tr,
            "transfer_penalty_min": TAU,
        })
    val_df = pd.DataFrame(val_rows)
    mae = val_df["abs_error_min"].mean()
    rmse = np.sqrt((val_df["error_min"] ** 2).mean())
    r2_val = 1.0 - np.sum((val_df["official_min"] - val_df["estimated_min"]) ** 2) / np.sum((val_df["official_min"] - val_df["official_min"].mean()) ** 2)
    val_df.to_csv(derived_path("travel_time_validation.csv"), index=False)

    print(f"Validation vs 20 Official MTR Times: MAE = {mae:.2f} min, RMSE = {rmse:.2f} min, R^2 = {r2_val:.4f}")
    print(val_df[["origin", "destination", "official_min", "estimated_min", "error_min", "n_transfers"]].to_string(index=False))

    # Build clean station table (97 regular daily stations; Racecourse documented separately as 98th race-day station)
    stations = sorted(station_lines.keys())
    station_rows = []
    for name in stations:
        lat, lon = coords[name]["lat"], coords[name]["lon"]
        lines = sorted(station_lines[name])
        is_inter = len(lines) > 1 or name in {"Central", "Hong Kong", "Tsim Sha Tsui", "East Tsim Sha Tsui"}
        # CBD travel time = minimum time to reach Central or Admiralty
        t_cen, km_cen, tr_cen = shortest_route_metrics(G_exp_base, name, "Central")
        t_adm, km_adm, tr_adm = shortest_route_metrics(G_exp_base, name, "Admiralty")
        cbd_min = min(t_cen, t_adm)
        station_rows.append({
            "station": name,
            "chinese_name": station_zh[name],
            "station_code": station_code[name],
            "lat": lat,
            "lon": lon,
            "lines": ";".join(lines),
            "n_lines": len(lines),
            "is_interchange": is_inter,
            "region": assign_subregion(name, lat, lon, lines),
            "min_to_central": t_cen,
            "km_to_central": km_cen,
            "min_to_cbd": cbd_min,
        })
    stations_df = pd.DataFrame(station_rows)

    # Build clean physical undirected edge table (106 edges)
    fare_lookup = {(str(r["SRC_STATION_NAME"]).strip(), str(r["DEST_STATION_NAME"]).strip()): float(r["OCT_ADT_FARE"]) for _, r in fares_df.iterrows()}
    single_lookup = {(str(r["SRC_STATION_NAME"]).strip(), str(r["DEST_STATION_NAME"]).strip()): float(r["SINGLE_ADT_FARE"]) for _, r in fares_df.iterrows()}

    edge_rows = []
    for (u, v), lines in sorted(edge_lines.items()):
        dist = round(haversine_km(coords[u]["lat"], coords[u]["lon"], coords[v]["lat"], coords[v]["lon"]), 4)
        # Fastest line on shared track determines physical link time
        tmin = min(segment_time_minutes(dist, lc) for lc in lines)
        edge_rows.append({
            "source": u,
            "target": v,
            "lines": ";".join(sorted(lines)),
            "n_lines": len(lines),
            "edge_type": "rail",
            "dist_km": dist,
            "travel_min": tmin,
            "weight_inv_min": round(1.0 / tmin, 6),
            "oct_adult_fare": fare_lookup.get((u, v), float("nan")),
        })

    for u, v in [("Central", "Hong Kong"), ("East Tsim Sha Tsui", "Tsim Sha Tsui")]:
        dist = round(haversine_km(coords[u]["lat"], coords[u]["lon"], coords[v]["lat"], coords[v]["lon"]), 4)
        edge_rows.append({
            "source": u,
            "target": v,
            "lines": "INTERCHANGE",
            "n_lines": 1,
            "edge_type": "interchange",
            "dist_km": dist,
            "travel_min": 4.0,
            "weight_inv_min": 0.25,
            "oct_adult_fare": 0.0,
        })
    edges_df = pd.DataFrame(edge_rows)

    # Build full Ch 4 Fare-Equity Regression Dataset across all regular non-AEL station pairs
    reg_map = dict(zip(stations_df["station"], stations_df["region"]))
    regular_fare_stations = [s for s in stations if s not in ("Airport", "AsiaWorld-Expo")]
    assert len(regular_fare_stations) == 95  # 95 regular daily + Racecourse = 96 in mtr_lines_fares.csv

    pair_rows = []
    for i, u in enumerate(regular_fare_stations):
        for v in regular_fare_stations[i + 1:]:
            oct_f = fare_lookup[(u, v)]
            sng_f = single_lookup[(u, v)]
            if oct_f <= 0:
                continue  # skip the 2 pairs priced HK$0: Central-Hong Kong (shared paid area), TST-East TST (free walkway)
            tmin, r_km, n_tr = shortest_route_metrics(G_exp_base, u, v)
            e_km = round(haversine_km(coords[u]["lat"], coords[u]["lon"], coords[v]["lat"], coords[v]["lon"]), 3)
            is_xh = int((reg_map[u] == "Hong Kong Island") != (reg_map[v] == "Hong Kong Island"))
            is_border = int(u in ("Lo Wu", "Lok Ma Chau") or v in ("Lo Wu", "Lok Ma Chau"))
            is_lantau = int(reg_map[u] == "Lantau & Airport" or reg_map[v] == "Lantau & Airport")
            pair_rows.append({
                "u": u,
                "v": v,
                "region_u": reg_map[u],
                "region_v": reg_map[v],
                "oct_fare": oct_f,
                "single_fare": sng_f,
                "rail_km": max(r_km, 0.35),
                "euclid_km": max(e_km, 0.25),
                "travel_min": tmin,
                "n_transfers": n_tr,
                "cross_harbour": is_xh,
                "boundary_crossing": is_border,
                "lantau_corridor": is_lantau,
                "fare_per_rail_km": round(oct_f / max(r_km, 0.35), 4),
            })
    fare_pairs_df = pd.DataFrame(pair_rows)

    # Also attach fare_to_central to stations_df (using Hong Kong=0 for Central/HK, NaN for Airport/AWE)
    stations_df["oct_fare_to_central"] = [
        fare_lookup.get((s, "Central"), np.nan) if s not in ("Airport", "AsiaWorld-Expo") else np.nan
        for s in stations_df["station"]
    ]

    stations_df.to_csv(derived_path("mtr_stations_clean.csv"), index=False)
    edges_df.to_csv(derived_path("mtr_edges_clean.csv"), index=False)
    fare_pairs_df.to_csv(derived_path("mtr_fare_pairs_clean.csv"), index=False)
    pd.DataFrame(NORTHERN_LINK_STATIONS).to_csv(derived_path("northern_link_stations.csv"), index=False)

    print(f"\nSaved {len(stations_df)} regular stations (+ Racecourse documented = 98 official), "
          f"{len(edges_df)} edges, and {len(fare_pairs_df)} paid OD fare pairs.")
    print("Subregion counts:", stations_df["region"].value_counts().to_dict())


if __name__ == "__main__":
    main()
