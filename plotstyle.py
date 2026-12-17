"""Shared matplotlib style (colours from a colour-blind-validated palette)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLORS = {"FIFO": "#2a78d6", "Priority": "#eb6834", "WFQ": "#1baf7a", "FIFO-PC": "#8a8a85"}
HATCH = {"FIFO": "", "Priority": "//", "WFQ": "", "FIFO-PC": ".."}
CLASS_COLORS = {"voice": "#6250d6", "video": "#e87ba4", "data": "#eda100"}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e3e2dd"

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "axes.edgecolor": MUTED, "axes.labelcolor": MUTED, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlecolor": INK,
    "axes.titleweight": "bold", "axes.titlesize": 11, "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.grid.axis": "y", "legend.frameon": False, "font.family": "DejaVu Sans",
})

def grouped_bars(ax, scenarios, schedulers, mean, std, ylabel, title, log=False):
    """mean/std: dict scheduler -> list over scenarios."""
    n = len(schedulers)
    width = 0.8 / n
    xs = range(len(scenarios))
    for i, s in enumerate(schedulers):
        pos = [x + (i - (n - 1) / 2) * width for x in xs]
        ax.bar(pos, mean[s], width * 0.92, label=s, color=COLORS[s], hatch=HATCH[s],
               edgecolor="white", linewidth=0.5)
        ax.errorbar(pos, mean[s], yerr=std[s], fmt="none", ecolor=INK, elinewidth=0.7,
                    capsize=1.5, alpha=0.7)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(scenarios, rotation=20, ha="right")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    if log:
        ax.set_yscale("log")
