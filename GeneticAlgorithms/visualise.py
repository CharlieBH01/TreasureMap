"""
Interactive visualiser for GA runs.

Usage:
    python visualise.py                    # reads ga_log.csv in the current directory
    python visualise.py path/to/ga_log.csv

Slider scrubs through logged generations. Red points = Pareto-front (rank 1),
blue = dominated. "Reload" button re-reads the CSV so the window can stay open
while the GA is still running.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.widgets import Slider, Button


CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else "ga_log.csv"

def load(path: str) -> pd.DataFrame:
    return pd.read_csv(path)


def pareto_ranks(f1: np.ndarray, f2: np.ndarray, f3: np.ndarray) -> np.ndarray:
    """Return rank array (1 = non-dominated) for 3-objective minimisation."""
    n = len(f1)
    ranks = np.ones(n, dtype=int)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if (f1[j] <= f1[i] and f2[j] <= f2[i] and f3[j] <= f3[i] and
                    (f1[j] < f1[i] or f2[j] < f2[i] or f3[j] < f3[i])):
                ranks[i] = 2
                break
    return ranks

def plot_population_surface(ax, f1: np.ndarray, f2: np.ndarray, f3: np.ndarray) -> None:
    """Translucent Delaunay-triangulated surface through all population points."""
    # plot_trisurf needs ≥ 3 points that are not all collinear in the xy-plane
    if len(f1) < 3 or len(np.unique(np.column_stack([f1, f2]), axis=0)) < 3:
        return
    ax.plot_trisurf(
        f1, f2, f3,
        color="steelblue", alpha=0.15, linewidth=0.2, edgecolor="lightblue",
    )

def draw(gen: int, df: pd.DataFrame, ax, fig, xmin, xmax, ymin, ymax, zmin, zmax) -> None:
    subset = df[df["gen"] == gen]
    # Drop penalised rows — penalty appears as ±1e6; physical values are always small positive
    subset = subset[
        (subset["U_total"] > 0) & (subset["U_total"] < 10) &
        (subset["I_Util"]  > 0) & (subset["I_Util"]  < 10) &
        (subset["EC"]      > 0) & (subset["EC"]      < 1e5)
    ].copy()
    f1 = subset["U_total"].to_numpy()
    f2 = subset["I_Util"].to_numpy()
    f3 = subset["EC"].to_numpy()

    # Use pre-computed rank from GA if available, otherwise recompute
    if "rank" in subset.columns:
        ranks = subset["rank"].to_numpy()
    else:
        ranks = pareto_ranks(f1, f2, f3)
    mask_dom   = ranks != 1
    mask_front = ranks == 1

    ax.cla()
    plot_population_surface(ax, f1, f2, f3)
    if mask_dom.any():
        ax.scatter(f1[mask_dom], f2[mask_dom], f3[mask_dom],
                   c="steelblue", s=15, alpha=0.6, label="Dominated")
    if mask_front.any():
        ax.scatter(f1[mask_front], f2[mask_front], f3[mask_front],
                   c="red", s=35, alpha=1.0, label="Pareto front")

    ax.set_xlabel("U_total (W/m²K)")
    ax.set_ylabel("I_Utilisation")
    ax.set_zlabel("EC (kgCO2e/m²)")

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_zlim(zmin, zmax)

    n_front = int(mask_front.sum())
    ax.set_title(f"Generation {gen}  |  Pareto front: {n_front} / {len(subset)}")

    legend_handles = [
        mpatches.Patch(color="steelblue", alpha=0.15, label="Population surface"),
        mpatches.Patch(color="steelblue", alpha=0.6,  label="Dominated"),
        mpatches.Patch(color="red",       alpha=1.0,  label="Pareto front"),
    ]
    ax.legend(handles=legend_handles, loc="upper left", fontsize=8)
    fig.canvas.draw_idle()


def main() -> None:
    df = load(CSV_PATH)
    gens = sorted(df["gen"].unique())

    if len(gens) < 2:
        step = 1
    else:
        step = int(gens[1] - gens[0])

    fig = plt.figure(figsize=(11, 8))
    fig.canvas.manager.set_window_title("GA Visualiser")
    ax = fig.add_subplot(111, projection="3d")
    fig.subplots_adjust(bottom=0.18)

    ax_slider = fig.add_axes([0.12, 0.08, 0.62, 0.03])
    slider = Slider(
        ax_slider, "Generation",
        valmin=gens[0], valmax=gens[-1],
        valinit=gens[0], valstep=step,
        color="steelblue",
    )

    ax_btn = fig.add_axes([0.80, 0.065, 0.12, 0.05])
    btn_reload = Button(ax_btn, "Reload CSV", color="0.85", hovercolor="0.7")

    # Compute axis limits from feasible data only (exclude penalised rows ±1e6)
    feas = df[
        (df["U_total"] > 0) & (df["U_total"] < 10) &
        (df["I_Util"]  > 0) & (df["I_Util"]  < 10) &
        (df["EC"]      > 0) & (df["EC"]      < 1e5)
    ]
    xmin, xmax = feas["U_total"].min(), feas["U_total"].max()
    ymin, ymax = feas["I_Util"].min(),  feas["I_Util"].max()
    zmin, zmax = feas["EC"].min(),      feas["EC"].max()

    draw(gens[0], df, ax, fig, xmin, xmax, ymin, ymax, zmin, zmax)

    def on_change(val):
        draw(int(slider.val), df, ax, fig, xmin, xmax, ymin, ymax, zmin, zmax)
        


    def on_reload(_):
        nonlocal df, gens, step, xmin, xmax, ymin, ymax, zmin, zmax
        df = load(CSV_PATH)
        gens = sorted(df["gen"].unique())
        if len(gens) >= 2:
            step = int(gens[1] - gens[0])
        slider.valmax = gens[-1]
        slider.valstep = step
        slider.ax.set_xlim(slider.valmin, slider.valmax)
        # Recompute axis limits from fresh feasible data
        feas = df[
            (df["U_total"] > 0) & (df["U_total"] < 10) &
            (df["I_Util"]  > 0) & (df["I_Util"]  < 10) &
            (df["EC"]      > 0) & (df["EC"]      < 1e5)
        ]
        xmin, xmax = feas["U_total"].min(), feas["U_total"].max()
        ymin, ymax = feas["I_Util"].min(),  feas["I_Util"].max()
        zmin, zmax = feas["EC"].min(),      feas["EC"].max()
        # jump to latest generation on reload
        slider.set_val(gens[-1])
        draw(int(slider.val), df, ax, fig, xmin, xmax, ymin, ymax, zmin, zmax)

    slider.on_changed(on_change)
    btn_reload.on_clicked(on_reload)

    plt.show()


if __name__ == "__main__":
    main()
