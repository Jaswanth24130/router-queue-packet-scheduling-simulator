"""
Router Queue & Packet Scheduling Simulator
23CSE302 Computer Networks - course project

A discrete-event model of ONE router output port (a 1 Mbps link) that serves
three traffic classes (voice, video, data) under different scheduling policies.
"""
import random
import heapq
import statistics
from collections import deque
from dataclasses import dataclass

LINK_RATE = 1_000_000   # bits per second (1 Mbps)
BUFFER_LIMIT = 50       # total packets the router can hold
SIM_TIME = 60           # seconds of simulated traffic

# packets per second, packet size in bytes, priority (0 = highest), WFQ weight
CLASSES = {
    "voice": {"pps": 50, "size": 200,  "prio": 0, "weight": 4},
    "video": {"pps": 40, "size": 1000, "prio": 1, "weight": 3},
    "data":  {"pps": 30, "size": 1500, "prio": 2, "weight": 1},
}


@dataclass
class Packet:
    cls: str
    size: float          # bytes
    arrival: float
    start: float = 0.0
    finish: float = 0.0


def class_rate(name, load_factor, boost):
    return CLASSES[name]["pps"] * load_factor * boost.get(name, 1.0)


def generate_packets(load_factor=1.0, seed=42, boost=None):
    boost = boost or {}
    rng = random.Random(seed)          # same seed = identical traffic for every scheduler
    packets = []
    for name, c in CLASSES.items():
        t = 0.0
        rate = class_rate(name, load_factor, boost)
        while True:
            t += rng.expovariate(rate)  # random gaps (Poisson arrivals)
            if t > SIM_TIME:
                break
            packets.append(Packet(name, c["size"], t))
    packets.sort(key=lambda p: p.arrival)
    return packets


# ---------------------------------------------------------------- Schedulers
# Every scheduler offers: enqueue(p) -> bool, dequeue() -> Packet, depths(), len().

class FIFO:
    """One shared queue and one shared buffer, first come first served."""
    def __init__(self, limit=BUFFER_LIMIT):
        self.q = deque()
        self.limit = limit
    def enqueue(self, p):
        if len(self.q) >= self.limit:
            return False                      # tail drop
        self.q.append(p)
        return True
    def dequeue(self):
        return self.q.popleft()
    def depths(self):
        d = {n: 0 for n in CLASSES}
        for p in self.q:
            d[p.cls] += 1
        return d
    def __len__(self):
        return len(self.q)


class FIFOPerClass:
    """CONTROL scheduler. Service order is plain FIFO (one queue), but the buffer
    is partitioned per class exactly like Priority and WFQ. Comparing it with FIFO
    separates the effect of the buffer layout from the effect of the scheduling rule."""
    def __init__(self, limit=BUFFER_LIMIT):
        self.per_class = limit // len(CLASSES)
        self.q = deque()
        self.count = {n: 0 for n in CLASSES}
    def enqueue(self, p):
        if self.count[p.cls] >= self.per_class:
            return False
        self.q.append(p)
        self.count[p.cls] += 1
        return True
    def dequeue(self):
        p = self.q.popleft()
        self.count[p.cls] -= 1
        return p
    def depths(self):
        return dict(self.count)
    def __len__(self):
        return len(self.q)


class PriorityQueue:
    """Strict (non-preemptive) priority with a separate buffer per class."""
    def __init__(self, limit=BUFFER_LIMIT):
        self.per_class = limit // len(CLASSES)
        self.qs = {name: deque() for name in CLASSES}
    def enqueue(self, p):
        if len(self.qs[p.cls]) >= self.per_class:
            return False
        self.qs[p.cls].append(p)
        return True
    def dequeue(self):
        for name in sorted(CLASSES, key=lambda n: CLASSES[n]["prio"]):
            if self.qs[name]:
                return self.qs[name].popleft()
    def depths(self):
        return {n: len(q) for n, q in self.qs.items()}
    def __len__(self):
        return sum(len(q) for q in self.qs.values())


class WFQ:
    """Weighted Fair Queuing, implemented as Self-Clocked Fair Queueing (SCFQ,
    Golestani 1994): an approximation of WFQ/GPS in which the virtual clock is set
    to the finish tag of the packet currently in service. Separate buffer per class."""
    def __init__(self, limit=BUFFER_LIMIT):
        self.per_class = limit // len(CLASSES)
        self.heap = []
        self.count = {name: 0 for name in CLASSES}
        self.vtime = 0.0
        self.last_finish = {name: 0.0 for name in CLASSES}
        self.seq = 0
    def enqueue(self, p):
        if self.count[p.cls] >= self.per_class:
            return False
        w = CLASSES[p.cls]["weight"]
        start_tag = max(self.vtime, self.last_finish[p.cls])
        finish_tag = start_tag + p.size / w
        self.last_finish[p.cls] = finish_tag
        heapq.heappush(self.heap, (finish_tag, self.seq, p))
        self.seq += 1
        self.count[p.cls] += 1
        return True
    def dequeue(self):
        finish_tag, _, p = heapq.heappop(self.heap)
        self.vtime = finish_tag
        self.count[p.cls] -= 1
        return p
    def depths(self):
        return dict(self.count)
    def __len__(self):
        return len(self.heap)


# ----------------------------------------------------------------- Simulator

def simulate(packets, scheduler, trace=None):
    """Serve `packets` (sorted by arrival) through `scheduler` on a LINK_RATE link.
    If `trace` is a list, (time, per-class queue depth) is appended whenever a
    packet starts service (used for the queue-length-over-time figure)."""
    t, i, done, dropped = 0.0, 0, [], []
    while i < len(packets) or len(scheduler) > 0:
        while i < len(packets) and packets[i].arrival <= t:
            p = packets[i]; i += 1
            if not scheduler.enqueue(p):
                dropped.append(p)
        if len(scheduler) == 0:
            if i < len(packets):
                t = packets[i].arrival
                continue
            break
        if trace is not None:
            trace.append((t, scheduler.depths()))
        p = scheduler.dequeue()
        p.start = t
        t += p.size * 8 / LINK_RATE
        p.finish = t
        done.append(p)
    return done, dropped


# ------------------------------------------------------------------- Metrics

def fair_shares(demands, weights, capacity):
    """Weighted max-min fair allocation: the ideal share each class should get."""
    alloc = {k: 0.0 for k in demands}
    active, cap = set(demands), capacity
    while active and cap > 1e-9:
        wsum = sum(weights[k] for k in active)
        satisfied = None
        for k in active:
            if demands[k] <= cap * weights[k] / wsum:
                satisfied = k
                break
        if satisfied:
            alloc[satisfied] = demands[satisfied]
            cap -= demands[satisfied]
            active.remove(satisfied)
        else:
            for k in active:
                alloc[k] = cap * weights[k] / wsum
            break
    return alloc


def jain(xs):
    """Jain's fairness index of a list of non-negative numbers."""
    s, sq = sum(xs), sum(x * x for x in xs)
    return (s * s) / (len(xs) * sq) if sq else 0.0


def percentile(sorted_vals, q):
    """q in [0,1], linear interpolation on an already sorted list."""
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * q
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def demands_bps(load_factor, boost=None):
    boost = boost or {}
    return {n: class_rate(n, load_factor, boost) * CLASSES[n]["size"] * 8 for n in CLASSES}


def metrics(done, dropped, load_factor, boost=None):
    """Returns (per-class results, jain_wmm, jain_demand).

    delay   = finish - arrival  (queuing + transmission; no propagation delay)
    jitter  = mean |delay_i - delay_(i-1)| over consecutive delivered packets of a class
    thr     = bits delivered within the 60 s window / 60 s (packets still being
              drained after t = SIM_TIME are NOT counted)
    jain_wmm    = Jain index of (throughput / weighted max-min ideal share)
    jain_demand = Jain index of (throughput / offered load), independent of the weights
    """
    demands = demands_bps(load_factor, boost)
    weights = {n: c["weight"] for n, c in CLASSES.items()}
    ideal = fair_shares(demands, weights, LINK_RATE)
    res, ratio_wmm, ratio_dem = {}, [], []
    for name in CLASSES:
        mine = [p for p in done if p.cls == name]          # already in finish order
        d = [p.finish - p.arrival for p in mine]
        ds = sorted(d)
        n_drop = sum(1 for p in dropped if p.cls == name)
        total = len(d) + n_drop
        thr = sum(p.size * 8 for p in mine if p.finish <= SIM_TIME) / SIM_TIME
        jit = (sum(abs(d[k] - d[k - 1]) for k in range(1, len(d))) / (len(d) - 1)) if len(d) > 1 else 0.0
        res[name] = {
            "delay_ms": 1000 * sum(d) / len(d) if d else 0,
            "p95_ms": 1000 * percentile(ds, 0.95),
            "max_ms": 1000 * (ds[-1] if ds else 0),
            "jitter_ms": 1000 * jit,
            "thr_kbps": thr / 1000,
            "drop_pct": 100 * n_drop / total if total else 0,
        }
        ratio_wmm.append(thr / ideal[name] if ideal[name] > 0 else 0)
        ratio_dem.append(thr / demands[name] if demands[name] > 0 else 0)
    return res, jain(ratio_wmm), jain(ratio_dem)


KEYS = ("delay_ms", "p95_ms", "max_ms", "jitter_ms", "thr_kbps", "drop_pct")


def run_many(lf, boost, factory, seeds):
    """Run one scenario for several seeds; `factory` builds a fresh scheduler."""
    runs = []
    for seed in seeds:
        done, dropped = simulate(generate_packets(lf, seed=seed, boost=boost), factory())
        runs.append(metrics(done, dropped, lf, boost))
    return runs


def _ms(xs):
    return (statistics.mean(xs), statistics.stdev(xs) if len(xs) > 1 else 0.0)


def summarize(runs):
    """Mean and sample standard deviation over seeds."""
    return {
        "cls": {c: {k: _ms([r[0][c][k] for r in runs]) for k in KEYS} for c in CLASSES},
        "jain": _ms([r[1] for r in runs]),
        "jain_dem": _ms([r[2] for r in runs]),
    }


SCHEDULERS = {"FIFO": FIFO, "Priority": PriorityQueue, "WFQ": WFQ}
CONTROL = {"FIFO-PC": FIFOPerClass}


# ------------------------------------------------------------ Quick demo run

def run_scenario(title, lf, boost=None):
    print(f"\n=== {title} ===")
    for sname, S in {**SCHEDULERS, **CONTROL}.items():
        done, dropped = simulate(generate_packets(lf, boost=boost), S())
        res, j1, j2 = metrics(done, dropped, lf, boost)
        print(f"{sname:9s} fairness(wmm)={j1:.3f}  fairness(demand)={j2:.3f}")
        for cname, r in res.items():
            print(f"   {cname:6s} delay={r['delay_ms']:8.2f} ms  p95={r['p95_ms']:8.2f} ms  "
                  f"jitter={r['jitter_ms']:7.2f} ms  thr={r['thr_kbps']:7.1f} kbps  "
                  f"drop={r['drop_pct']:5.2f}%")


if __name__ == "__main__":
    for lf in (0.6, 1.0, 1.4, 2.0):
        run_scenario(f"load factor {lf}", lf)
    run_scenario("greedy video (video x3, others normal)", 1.0, boost={"video": 3.0})
