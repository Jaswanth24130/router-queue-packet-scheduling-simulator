"""
Sensitivity studies (all use the same 10 seeds):
  A. greedy-video sweep : how big must the video flow get before Priority starves data?
  B. buffer-size sweep  : how does total buffer size change voice delay / loss?
  C. WFQ weight sweep   : how do the weights change the shares?
Run:  python3 sweeps.py
"""
import json, os
os.makedirs("results", exist_ok=True)
from simulator import (CLASSES, SCHEDULERS, run_many, summarize, demands_bps, fair_shares,
                       LINK_RATE)
import plotstyle as ps
plt = ps.plt

SEEDS = range(1, 11)
BOOSTS = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
BUFFERS = [15, 30, 50, 100, 200, 400]
WEIGHT_SETS = {"4:3:1 (default)": (4, 3, 1), "4:1:1": (4, 1, 1), "4:1:3": (4, 1, 3), "4:6:1": (4, 6, 1)}


def sweep_boost():
    res = {}
    for s, S in SCHEDULERS.items():
        res[s] = [summarize(run_many(1.0, {"video": b}, S, SEEDS)) for b in BOOSTS]
        print("boost sweep", s)
    ideal = []
    w = {n: c["weight"] for n, c in CLASSES.items()}
    for b in BOOSTS:
        ideal.append(fair_shares(demands_bps(1.0, {"video": b}), w, LINK_RATE)["data"] / 1000)
    return res, ideal


def sweep_buffer():
    res = {}
    for s, S in SCHEDULERS.items():
        res[s] = [summarize(run_many(1.0, {"video": 3.0}, lambda S=S, n=n: S(limit=n), SEEDS))
                  for n in BUFFERS]
        print("buffer sweep", s)
    return res


def sweep_weights():
    res = {}
    saved = {n: c["weight"] for n, c in CLASSES.items()}
    try:
        for label, ws in WEIGHT_SETS.items():
            for n, w in zip(CLASSES, ws):
                CLASSES[n]["weight"] = w
            res[label] = summarize(run_many(1.0, {"video": 3.0}, SCHEDULERS["WFQ"], SEEDS))
            w = {n: c["weight"] for n, c in CLASSES.items()}
            res[label]["ideal"] = {k: v / 1000 for k, v in
                                   fair_shares(demands_bps(1.0, {"video": 3.0}), w, LINK_RATE).items()}
            print("weights", label)
    finally:
        for n, w in saved.items():
            CLASSES[n]["weight"] = w
    return res


def plot_boost(res, ideal):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    for s in SCHEDULERS:
        axes[0].errorbar(BOOSTS, [r["cls"]["data"]["thr_kbps"][0] for r in res[s]],
                         yerr=[r["cls"]["data"]["thr_kbps"][1] for r in res[s]],
                         color=ps.COLORS[s], marker="o", ms=5, lw=1.8, capsize=2, label=s)
        axes[1].plot(BOOSTS, [r["cls"]["voice"]["delay_ms"][0] for r in res[s]],
                     color=ps.COLORS[s], marker="o", ms=5, lw=1.8, label=s)
    axes[0].plot(BOOSTS, ideal, color="#52514e", ls="--", lw=1.4, label="ideal (weighted max-min)")
    axes[0].axvline(2.875, color="#52514e", lw=0.8, ls=":")
    axes[0].text(2.95, 385, "voice + video offered\nload reaches link rate", fontsize=7, color=ps.MUTED, va="top")
    axes[0].set_xlabel("video rate multiplier")
    axes[0].set_ylabel("data throughput (kbps)")
    axes[0].set_title("Data throughput vs greedy video")
    axes[0].grid(axis="x", color=ps.GRID, lw=0.6)
    axes[0].legend(loc="lower left")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("video rate multiplier")
    axes[1].set_ylabel("voice average delay (ms, log)")
    axes[1].set_title("Voice delay vs greedy video")
    axes[1].grid(axis="x", color=ps.GRID, lw=0.6)
    fig.tight_layout()
    fig.savefig("results/sweep_greedy.png", dpi=170)
    plt.close(fig)


def plot_buffer(res):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    for s in SCHEDULERS:
        axes[0].plot(BUFFERS, [r["cls"]["voice"]["delay_ms"][0] for r in res[s]],
                     color=ps.COLORS[s], marker="o", ms=5, lw=1.8, label=s)
        axes[1].plot(BUFFERS, [r["cls"]["voice"]["drop_pct"][0] for r in res[s]],
                     color=ps.COLORS[s], marker="o", ms=5, lw=1.8, label=s)
    for ax, yl, t in zip(axes, ("voice average delay (ms, log)", "voice drop (%)"),
                         ("Voice delay vs buffer size", "Voice loss vs buffer size")):
        ax.set_xscale("log")
        ax.set_xticks(BUFFERS)
        ax.set_xticklabels(BUFFERS)
        ax.xaxis.set_minor_locator(plt.NullLocator())
        ax.set_xlabel("total buffer (packets)")
        ax.set_ylabel(yl)
        ax.set_title(t)
        ax.grid(axis="x", color=ps.GRID, lw=0.6)
    axes[0].set_yscale("log")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig("results/sweep_buffer.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    b, ideal = sweep_boost()
    bu = sweep_buffer()
    w = sweep_weights()
    plot_boost(b, ideal)
    plot_buffer(bu)
    with open("results/sweeps.json", "w") as f:
        json.dump({"boosts": BOOSTS, "buffers": BUFFERS, "boost": b, "ideal_data": ideal,
                   "buffer": bu, "weights": w}, f)
    print("Saved sweep figures and sweeps.json")
