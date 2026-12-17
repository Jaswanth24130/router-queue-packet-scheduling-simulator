# Router Queue & Packet Scheduling Simulator

Event-driven simulation of a **1 Mbps router output port** comparing **FIFO**, **Strict Priority Queueing (PQ)**, and **Weighted Fair Queuing (WFQ / SCFQ)**—along with a **FIFO-per-class (FIFO-PC)** buffer-layout control—across **Voice** (200 B), **Video** (1000 B), and **Data** (1500 B) traffic classes.

## Overview

* **Traffic Model & Scenarios:** Poisson arrivals replayed across 10 random seeds (60 s simulated time) covering light load (`Load 0.6`, 456 kbps), base case (`Load 1.0`, 760 kbps), mild overload (`Load 1.4`, 1064 kbps), heavy overload (`Load 2.0`, 1520 kbps), and a greedy video scenario (`3x` video rate, 1360 kbps).
* **Queues & Weights:** Shared 50-packet buffer for FIFO; three 16-packet class queues (48 packets total) for PQ and WFQ/SCFQ with weights `voice : video : data = 4 : 3 : 1`.
* **Evaluation Metrics:** Mean, p95, and max delay, jitter, delivered throughput, packet drop rate, queue occupancy, and Jain fairness indices (weighted max-min share and delivered/offered load).

## Repository Contents

* **Simulation & Analysis Scripts:**
  * `simulator.py` — Event-driven router queue, packet serialization, and scheduler implementations (`FIFO`, `Priority`, `WFQ/SCFQ`, `FIFO-PC`).
  * `experiments.py` — Runs the five traffic scenarios across 10 seeds and writes summary outputs.
  * `sweeps.py` — Sensitivity sweeps across greedy video rate multipliers, buffer sizes, and WFQ weight settings.
  * `validation.py` — Queueing-theory (`M/D/1` and `M/M/1`) delay checks and scheduler behavior stress tests.
  * `plotstyle.py` — Shared styling and plotting utilities for generated figures.
* **Documentation:**
  * `Router_Queue_Packet_Scheduling_Simulator_Report.pdf` — Detailed project report.
  * `Router_Queue_Packet_Scheduling_Project_Presentation (1).pptx` — Project presentation deck.
* **Results & Figures (`results/` and `summary.csv`):**
  * Data files: `summary.csv`, `results/summary.csv`, `results/results.json`, `results/sweeps.json`, `results/validation.csv`, `results/validation.json`.
  * Charts: `cdf.png`, `control.png`, `delay.png`, `drops.png`, `fairness.png`, `sweep_buffer.png`, `sweep_greedy.png`, `throughput.png`, `timeseries.png`, `voice_qos.png`.

## Running Locally

```bash
python validation.py
python experiments.py
python sweeps.py
