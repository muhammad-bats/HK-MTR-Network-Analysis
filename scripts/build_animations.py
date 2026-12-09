"""Animation for slide 6: PageRank power iteration on the physical graph (d = 0.85), ending on the d = 0.99 result.

    python scripts/build_animations.py

Output: slides/anim_pagerank.mp4 (1920x1080, 30 fps, about 14 s, H.264 -preset veryfast, no audio), played by
slides/slides.html; docs/assets/pagerank.gif (800 px wide, 15 fps, looping, <= 6 MB), the README hero image;
three preview frames go to build/ (scratch).
The graph is rebuilt from the derived CSVs exactly as in the notebook (W_ij = 1 / t_ij on the physical graph), and the
script asserts that the iteration count and both Spearman correlations match results/results_summary.json before
rendering, so the animation cannot show a different result from the paper. The end-frame numbers come from the JSON.
Palette and fonts match the figures and slides (Source Sans 3, Okabe-Ito vermilion accent, muted grey context);
no in-image title (the slide title carries the claim).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from scipy import stats  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_config as cfg  # noqa: E402

ROOT = cfg.ROOT
OUT = cfg.SLIDES_DIR / "anim_pagerank.mp4"
GIF = cfg.DOCS_ASSETS / "pagerank.gif"
GIF_W, GIF_FPS, GIF_MAX_MB = 800, 15, 6.0
INK, MUTED, LIGHT, ACCENT = "#1F2937", "#9CA3AF", "#E5E7EB", "#D55E00"     # same as the notebook design system
W_PX, H_PX, FPS, DPI = 1920, 1080, 30, 100

for ttf in sorted((cfg.ASSETS_DIR / "fonts").glob("SourceSans3-*.ttf")):
    font_manager.fontManager.addfont(str(ttf))
plt.rcParams.update({"font.family": "Source Sans 3", "mathtext.fontset": "custom", "mathtext.it": "Source Sans 3:italic",
                     "mathtext.rm": "Source Sans 3", "axes.edgecolor": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


def pagerank_history(W: np.ndarray, d: float, tol: float = 1e-12, max_iter: int = 2000):
    """Same power iteration as the notebook (pagerank_power), keeping every iterate."""
    A = W / W.sum(axis=0)[None, :]
    n = W.shape[0]
    x = np.full(n, 1.0 / n)
    xs, errs = [x], []
    for _ in range(max_iter):
        x_new = (1.0 - d) / n + d * (A @ x)
        err = float(np.abs(x_new - x).sum())
        xs.append(x_new)
        errs.append(err)
        x = x_new
        if err < tol:
            break
    return np.array(xs), np.array(errs)


def main() -> None:
    res = json.loads(cfg.RESULTS_JSON.read_text())
    st = pd.read_csv(cfg.PROCESSED_DIR / "mtr_stations_clean.csv")
    ed = pd.read_csv(cfg.PROCESSED_DIR / "mtr_edges_clean.csv")
    names = st["station"].tolist()
    idx = {s: i for i, s in enumerate(names)}
    n = len(names)
    W = np.zeros((n, n))
    for _, r in ed.iterrows():
        i, j = idx[r["source"]], idx[r["target"]]
        W[i, j] = W[j, i] = r["weight_inv_min"]
    pi = W.sum(axis=1) / W.sum()

    xs85, errs85 = pagerank_history(W, 0.85)
    xs99, _ = pagerank_history(W, 0.99)
    rho = lambda x: float(stats.spearmanr(x, pi).statistic)
    crit = res["criticality"]
    # guard: the animation must reproduce the paper's numbers
    assert len(errs85) == crit["pr_iters_d85"], (len(errs85), crit["pr_iters_d85"])
    assert round(rho(xs85[-1]), 4) == crit["spearman_d85_wdeg"], rho(xs85[-1])
    assert round(rho(xs99[-1]), 4) == crit["spearman_d99_wdeg"], rho(xs99[-1])
    rho85_json, rho99_json = crit["spearman_d85_wdeg"], crit["spearman_d99_wdeg"]
    n_iter = len(errs85)

    lon, lat = st["lon"].to_numpy(), st["lat"].to_numpy()
    xmax = float(max(xs85.max(), xs99[-1].max()))
    size = lambda x: 10 + 1100 * (x / xmax)          # bubble AREA proportional to the score (points^2)

    # timeline (seconds): hold uniform -> iterate (eased: early iterations slow) -> hold -> morph to d = 0.99 -> hold
    T_HOLD0, T_ITER, T_HOLD1, T_MORPH, T_END = 1.0, 8.0, 1.2, 1.3, 2.5
    total = T_HOLD0 + T_ITER + T_HOLD1 + T_MORPH + T_END
    n_frames = int(round(total * FPS))

    fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI, facecolor="white")
    axm = fig.add_axes([0.02, 0.02, 0.50, 0.80])
    axe = fig.add_axes([0.60, 0.46, 0.37, 0.44])
    axm.set_aspect(1.0 / np.cos(np.radians(22.30)))
    axm.axis("off")
    for _, r in ed.iterrows():
        a, b = idx[r["source"]], idx[r["target"]]
        axm.plot([lon[a], lon[b]], [lat[a], lat[b]], color=LIGHT, lw=3.0, zorder=1, solid_capstyle="round")
    pad = 0.012
    axm.set_xlim(lon.min() - pad, lon.max() + pad)
    axm.set_ylim(lat.min() - pad, lat.max() + pad)
    sc = axm.scatter(lon, lat, s=size(xs85[0]), color=ACCENT, alpha=0.85, edgecolors="white", linewidths=1.2, zorder=3)
    lab = {}
    import matplotlib.patheffects as pe
    halo = [pe.withStroke(linewidth=6, foreground="white")]
    for name, off in [("Ho Man Tin", (60, -40)), ("Admiralty", (-50, -55)), ("Tai Wai", (70, 10))]:
        i = idx[name]
        lab[name] = axm.annotate(name, xy=(lon[i], lat[i]), xytext=off, textcoords="offset points", fontsize=26,
                                 color=INK, ha="left" if off[0] > 0 else "right", va="center", zorder=5,
                                 path_effects=halo, arrowprops=dict(arrowstyle="-", color=INK, lw=1.2, shrinkA=2, shrinkB=6))
    t_txt = fig.text(0.03, 0.95, "", fontsize=34, color=INK, va="top", fontweight="bold")
    fig.text(0.03, 0.885, "bubble area = PageRank score", fontsize=26, color="#4d545c", va="top")

    axe.set_yscale("log")
    axe.set_xlim(0, n_iter + 2)
    axe.set_ylim(errs85.min() * 0.3, errs85.max() * 3)
    axe.set_xlabel("Iteration t", fontsize=28)
    axe.set_ylabel("L1 change ‖x$_{t}$ − x$_{t-1}$‖$_1$", fontsize=28)
    axe.tick_params(labelsize=24, width=1.2, length=6)
    for s_ in ("left", "bottom"):
        axe.spines[s_].set_linewidth(1.2)
    line, = axe.plot([], [], color=ACCENT, lw=3.5)
    axe.text(0.98, 0.97, "power iteration, d = 0.85", transform=axe.transAxes, ha="right", va="top", fontsize=24,
             color=ACCENT, fontweight="bold")
    dot, = axe.plot([], [], "o", color=ACCENT, ms=12)
    rho_txt = fig.text(0.60, 0.30, "", fontsize=46, color=INK, fontweight="bold", va="top")
    sub_txt = fig.text(0.60, 0.19, "", fontsize=28, color="#4d545c", va="top")
    end_txt = fig.text(0.60, 0.11, "", fontsize=30, color=INK, va="top")

    ff = shutil.which("ffmpeg") or sys.exit("ffmpeg not found (conda install -c conda-forge ffmpeg)")
    OUT.parent.mkdir(exist_ok=True)
    cfg.BUILD_DIR.mkdir(exist_ok=True)
    proc = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W_PX}x{H_PX}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
    for f in range(n_frames):
        t = f / FPS
        if t < T_HOLD0 + T_ITER:
            u = min(max((t - T_HOLD0) / T_ITER, 0.0), 1.0)
            k = int(round(n_iter * u ** 2.2))                  # iteration shown (slow start, fast tail)
            x = xs85[k]
            t_txt.set_text(f"d = 0.85   ·   iteration t = {k}")
            line.set_data(np.arange(1, k + 1), errs85[:k])
            dot.set_data([k], [errs85[k - 1]] if k else [])
            if k == 0:
                rho_txt.set_text("ρ = —")
                sub_txt.set_text("start: uniform, every score = 1/n")
            else:
                rho_txt.set_text(f"ρ = {rho(x):.2f}")
                sub_txt.set_text("Spearman ρ with weighted degree")
        elif t < T_HOLD0 + T_ITER + T_HOLD1:
            x = xs85[-1]
            t_txt.set_text(f"d = 0.85   ·   converged after {n_iter} iterations")
            line.set_data(np.arange(1, n_iter + 1), errs85)
            dot.set_data([n_iter], [errs85[-1]])
            rho_txt.set_text(f"ρ = {rho85_json:.2f}")
            sub_txt.set_text("Spearman ρ with weighted degree")
        else:
            v = min((t - T_HOLD0 - T_ITER - T_HOLD1) / T_MORPH, 1.0)
            v = v * v * (3 - 2 * v)                            # smoothstep
            x = (1 - v) * xs85[-1] + v * xs99[-1]
            t_txt.set_text("d = 0.99   ·   damping close to 1" if v > 0.5 else
                           f"d = 0.85   ·   converged after {n_iter} iterations")
            if v >= 1.0:
                rho_txt.set_text(f"ρ = {rho99_json:.2f}")
                sub_txt.set_text("Spearman ρ with weighted degree, d = 0.99")
                end_txt.set_text(f"was ρ = {rho85_json:.2f} at d = 0.85")
        sc.set_sizes(size(x))
        fig.canvas.draw()
        proc.stdin.write(fig.canvas.buffer_rgba().tobytes())
        if f in (0, int(n_frames * 0.42), n_frames - 1):
            fig.savefig(cfg.BUILD_DIR / f"anim_pagerank_frame{f:03d}.png", dpi=DPI)
    proc.stdin.close()
    proc.wait()
    if proc.returncode:
        sys.exit("ffmpeg failed")
    print(f"Wrote {OUT.relative_to(ROOT)}: {n_frames} frames, {total:.1f} s at {FPS} fps; "
          f"{n_iter} iterations; rho(d=0.85) = {rho85_json}, rho(d=0.99) = {rho99_json} (asserted against the JSON)")
    make_gif(ff)


def make_gif(ff: str) -> None:
    """README hero: the same animation as a looping GIF (two-pass palette for clean flat colours)."""
    GIF.parent.mkdir(parents=True, exist_ok=True)
    vf = (f"fps={GIF_FPS},scale={GIF_W}:-1:flags=lanczos,split[a][b];"
          "[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")
    subprocess.run([ff, "-v", "error", "-y", "-i", str(OUT), "-vf", vf, "-loop", "0", str(GIF)], check=True)
    mb = GIF.stat().st_size / 1e6
    if mb > GIF_MAX_MB:
        sys.exit(f"{GIF.relative_to(ROOT)} is {mb:.1f} MB > {GIF_MAX_MB} MB")
    print(f"Wrote {GIF.relative_to(ROOT)}: {GIF_W} px wide, {GIF_FPS} fps, looping, {mb:.2f} MB")


if __name__ == "__main__":
    main()
