"""
Main experiments: 5 traffic scenarios x schedulers x 10 random seeds.
Outputs (in ./results): summary.csv, results.json and the figures used in the report.
Run:  python3 experiments.py
"""
import os, csv, json
from simulator import (CLASSES, SCHEDULERS, CONTROL, generate_packets, simulate,
                       run_many, summarize)
import plotstyle as ps
plt = ps.plt

SEEDS = range(1, 11)   # 10 different random traffic patterns
SCENARIOS = {
    "Load 0.6": (0.6, None),
    "Load 1.0": (1.0, None),
    "Load 1.4": (1.4, None),
    "Load 2.0": (2.0, None),
    "Greedy video": (1.0, {"video": 3.0}),
}
ALL = {**SCHEDULERS, **CONTROL}
os.makedirs("results", exist_ok=True)


def run_all():
    out = {}
    for sc, (lf, boost) in SCENARIOS.items():
        for sname, S in ALL.items():
            out[(sc, sname)] = summarize(run_many(lf, boost, S, SEEDS))
            print(f"done: {sc} / {sname}")
    return out


def save_outputs(out):
    with open("results/summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "scheduler", "class", "delay_ms", "delay_std", "p95_ms", "jitter_ms",
                    "max_ms", "thr_kbps", "thr_std", "drop_pct", "drop_std",
                    "jain_wmm", "jain_demand"])
        for (sc, s), r in out.items():
            for c, m in r["cls"].items():
                w.writerow([sc, s, c, round(m["delay_ms"][0], 2), round(m["delay_ms"][1], 2),
                            round(m["p95_ms"][0], 2), round(m["jitter_ms"][0], 2),
                            round(m["max_ms"][0], 1), round(m["thr_kbps"][0], 1),
                            round(m["thr_kbps"][1], 1), round(m["drop_pct"][0], 2),
                            round(m["drop_pct"][1], 2), round(r["jain"][0], 3),
                            round(r["jain_dem"][0], 3)])
    with open("results/results.json", "w") as f:
        json.dump({f"{sc}|{s}": r for (sc, s), r in out.items()}, f)


def vals(out, key, c, scheds, scs=None):
    scs = scs or list(SCENARIOS)
    mean = {s: [out[(sc, s)]["cls"][c][key][0] for sc in scs] for s in scheds}
    std = {s: [out[(sc, s)]["cls"][c][key][1] for sc in scs] for s in scheds}
    return mean, std


def per_class_figure(out, key, ylabel, fname, log=False):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9), sharey=False)
    for ax, c in zip(axes, CLASSES):
        m, sd = vals(out, key, c, SCHEDULERS)
        ps.grouped_bars(ax, list(SCENARIOS), list(SCHEDULERS), m, sd, ylabel, c.capitalize(), log)
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(f"results/{fname}.png", dpi=170)
    plt.close(fig)


def fairness_figure(out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    for ax, k, title in zip(axes, ("jain", "jain_dem"),
                            ("Jain index vs weighted max-min share", "Jain index of delivered / offered load")):
        m = {s: [out[(sc, s)][k][0] for sc in SCENARIOS] for s in SCHEDULERS}
        sd = {s: [out[(sc, s)][k][1] for sc in SCENARIOS] for s in SCHEDULERS}
        ps.grouped_bars(ax, list(SCENARIOS), list(SCHEDULERS), m, sd, "Fairness (1.0 = ideal)", title)
        ax.set_ylim(0, 1.28)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    axes[0].legend(loc="upper center", ncol=3)
    fig.tight_layout()
    fig.savefig("results/fairness.png", dpi=170)
    plt.close(fig)


def voice_figure(out):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    for ax, key, title, lg in zip(axes, ("p95_ms", "jitter_ms"),
                                  ("Voice: 95th-percentile delay (ms, log)", "Voice: jitter (ms)"),
                                  (True, False)):
        m, sd = vals(out, key, "voice", SCHEDULERS)
        ps.grouped_bars(ax, list(SCENARIOS), list(SCHEDULERS), m, sd, "ms", title, log=lg)
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig("results/voice_qos.png", dpi=170)
    plt.close(fig)


def control_figure(out):
    scs = ["Load 1.4", "Load 2.0", "Greedy video"]
    scheds = ["FIFO", "FIFO-PC", "Priority", "WFQ"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    m, sd = vals(out, "delay_ms", "voice", scheds, scs)
    ps.grouped_bars(axes[0], scs, scheds, m, sd, "ms", "Voice: average delay (ms, log)", log=True)
    m, sd = vals(out, "drop_pct", "voice", scheds, scs)
    ps.grouped_bars(axes[1], scs, scheds, m, sd, "%", "Voice: packet drop (%)")
    axes[0].set_ylim(top=4000)
    axes[0].legend(loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig("results/control.png", dpi=170)
    plt.close(fig)


def traces():
    """Queue depth over time and voice delay CDF for the Greedy-video scenario (seed 1)."""
    lf, boost = SCENARIOS["Greedy video"]
    fig, axes = plt.subplots(3, 1, figsize=(10, 7.2), sharex=True)
    cdf = {}
    for ax, (sname, S) in zip(axes, SCHEDULERS.items()):
        tr = []
        done, _ = simulate(generate_packets(lf, seed=1, boost=boost), S(), trace=tr)
        for c in CLASSES:
            pts = [(t, d[c]) for t, d in tr if t <= 10]
            ax.step([p[0] for p in pts], [p[1] for p in pts], where="post", lw=1.4,
                    color=ps.CLASS_COLORS[c], label=c)
        ax.set_title(sname, loc="left")
        ax.set_ylabel("packets queued")
        ax.set_ylim(0, 52 if sname == "FIFO" else 18)
        ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        cdf[sname] = sorted(1000 * (p.finish - p.arrival) for p in done if p.cls == "voice")
    axes[-1].set_xlabel("simulated time (s)")
    axes[0].legend(ncol=3, loc="upper right")
    fig.tight_layout()
    fig.savefig("results/timeseries.png", dpi=170)
    plt.close(fig)

    done, _ = simulate(generate_packets(lf, seed=1, boost=boost), CONTROL["FIFO-PC"]())
    cdf["FIFO-PC"] = sorted(1000 * (p.finish - p.arrival) for p in done if p.cls == "voice")
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for s, d in cdf.items():
        ax.plot(d, [(i + 1) / len(d) for i in range(len(d))], color=ps.COLORS[s], lw=2,
                ls="--" if s == "FIFO-PC" else "-", label=s)
    ax.set_xscale("log")
    ax.set_xlabel("voice packet delay (ms, log)")
    ax.set_ylabel("fraction of voice packets delivered within delay")
    ax.set_title("Voice delay CDF - Greedy video, seed 1")
    ax.grid(axis="x", color=ps.GRID, lw=0.6)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig("results/cdf.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    out = run_all()
    save_outputs(out)
    per_class_figure(out, "delay_ms", "Average delay (ms, log scale)", "delay", log=True)
    per_class_figure(out, "drop_pct", "Packet drop (%)", "drops")
    per_class_figure(out, "thr_kbps", "Throughput (kbps)", "throughput")
    fairness_figure(out)
    voice_figure(out)
    control_figure(out)
    traces()
    print("Saved figures, summary.csv and results.json in the results folder")
