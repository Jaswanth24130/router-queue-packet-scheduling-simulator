"""
Validation of the simulator against theory (run this BEFORE trusting any result).
  1. FIFO + Poisson arrivals + fixed packet size      -> M/D/1 queue
  2. FIFO + Poisson arrivals + exponential sizes       -> M/M/1 queue
  3. WFQ with two saturated classes                    -> throughput ratio = weight ratio
  4. Priority with two saturated classes               -> high class takes everything
Run:  python3 validation.py
"""
import csv, json, random, os
os.makedirs("results", exist_ok=True)
import simulator as sim
from simulator import Packet, FIFO, WFQ, PriorityQueue, simulate, LINK_RATE

T = 2000          # seconds of traffic per run
SEEDS = range(1, 6)
PKT = 1000        # bytes -> service time 8 ms, mu = 125 packets/s
MU = LINK_RATE / (PKT * 8)


def poisson_stream(rate, seed, exp_size=False, cls="data"):
    rng, t, out = random.Random(seed), 0.0, []
    while True:
        t += rng.expovariate(rate)
        if t > T:
            return out
        size = rng.expovariate(1 / PKT) if exp_size else PKT
        out.append(Packet(cls, max(size, 1.0), t))


def mean_sojourn(rho, exp_size):
    vals = []
    for seed in SEEDS:
        pk = poisson_stream(rho * MU, seed, exp_size)
        done, dropped = simulate(pk, FIFO(limit=10**9))
        assert not dropped
        warm = 0.05 * T
        d = [p.finish - p.arrival for p in done if p.arrival > warm]
        vals.append(1000 * sum(d) / len(d))
    return sum(vals) / len(vals)


def queue_validation():
    rows = []
    for rho in (0.3, 0.5, 0.7, 0.8, 0.9):
        lam = rho * MU
        md1 = 1000 * (1 / MU + rho / (2 * MU * (1 - rho)))
        mm1 = 1000 / (MU - lam)
        s_d, s_m = mean_sojourn(rho, False), mean_sojourn(rho, True)
        rows.append({"rho": rho, "md1_theory": md1, "md1_sim": s_d, "md1_err": 100 * (s_d - md1) / md1,
                     "mm1_theory": mm1, "mm1_sim": s_m, "mm1_err": 100 * (s_m - mm1) / mm1})
        print(f"rho={rho}: M/D/1 theory {md1:7.2f} sim {s_d:7.2f} ({rows[-1]['md1_err']:+.1f}%) | "
              f"M/M/1 theory {mm1:7.2f} sim {s_m:7.2f} ({rows[-1]['mm1_err']:+.1f}%)")
    return rows


def saturated(sched, spec, seed=1):
    """spec: list of (class, size_bytes). Every class offers ~2x the link rate."""
    pk = []
    rng = random.Random(seed)
    for cls, size in spec:
        t, rate = 0.0, 2 * LINK_RATE / (size * 8)
        while True:
            t += rng.expovariate(rate)
            if t > 200:
                break
            pk.append(Packet(cls, size, t))
    pk.sort(key=lambda p: p.arrival)
    done, _ = simulate(pk, sched)
    bits = {}
    for p in done:
        if p.finish <= 200:
            bits[p.cls] = bits.get(p.cls, 0) + p.size * 8
    return {c: b / 200 / 1000 for c, b in bits.items()}


def share_validation():
    rows = []
    cases = [("WFQ, equal sizes (1000 B)", WFQ(), [("video", 1000), ("data", 1000)], "video", "data", 3.0),
             ("WFQ, unequal sizes (200 B vs 1500 B)", WFQ(), [("voice", 200), ("data", 1500)], "voice", "data", 4.0)]
    for name, s, spec, a, b, expected in cases:
        thr = saturated(s, spec)
        rows.append({"case": name, "a": a, "b": b, "thr_a": thr[a], "thr_b": thr[b],
                     "ratio": thr[a] / thr[b], "expected": expected})
        print(f"{name}: {a}={thr[a]:.1f} kbps, {b}={thr[b]:.1f} kbps, ratio {thr[a]/thr[b]:.2f} (expected {expected})")
    thr = saturated(PriorityQueue(), [("video", 1000), ("data", 1000)])
    rows.append({"case": "Priority, two saturated classes", "a": "video", "b": "data",
                 "thr_a": thr["video"], "thr_b": thr.get("data", 0.0), "ratio": float("inf"),
                 "expected": float("inf")})
    print(f"Priority: video={thr['video']:.1f} kbps, data={thr.get('data', 0.0):.1f} kbps (expected data ~ 0)")
    return rows


if __name__ == "__main__":
    q = queue_validation()
    s = share_validation()
    with open("results/validation.json", "w") as f:
        json.dump({"queue": q, "share": s}, f)
    with open("results/validation.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(q[0]))
        w.writeheader()
        w.writerows(q)
    print("Saved results/validation.json and validation.csv")
