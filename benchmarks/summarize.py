"""Turns benchmarks/raw.jsonl into results.csv, summary.csv and the three charts.

results.csv  : every single run (raw timings)
summary.csv  : median per (version, workers, batch) with speedup and efficiency
speedup = serial median time / median time with N workers, efficiency = speedup / N
"""
import csv
import json
import os
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(HERE, "raw.jsonl")
DOCS = os.path.join(ROOT, "docs")

rows = [json.loads(line) for line in open(RAW) if line.strip()]
if not rows:
    raise SystemExit("raw.jsonl is empty: run benchmarks/run_benchmarks.sh first")

# ---- results.csv: raw timings ----
with open(os.path.join(HERE, "results.csv"), "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["version", "workers", "ranks", "batch", "run", "total_s", "imbalance"])
    for r in rows:
        w.writerow([r["version"], r["workers"], r["ranks"], r["batch"], r["run"],
                    f"{r['total_s']:.4f}", f"{r['imbalance']:.3f}"])

# ---- medians ----
groups = defaultdict(list)
for r in rows:
    groups[(r["version"], r["workers"], r["batch"])].append(r)

serial_times = [r["total_s"] for r in rows if r["version"] == "serial"]
serial_median = statistics.median(serial_times) if serial_times else None

summary = []
for (version, workers, batch), items in sorted(groups.items()):
    t = statistics.median(i["total_s"] for i in items)
    imb = statistics.median(i["imbalance"] for i in items)
    speedup = serial_median / t if serial_median else float("nan")
    summary.append(dict(version=version, workers=workers, batch=batch, runs=len(items),
                        median_s=t, speedup=speedup, efficiency=speedup / workers,
                        imbalance=imb))

with open(os.path.join(HERE, "summary.csv"), "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["version", "workers", "batch", "runs", "median_s", "speedup", "efficiency", "imbalance"])
    for s in summary:
        w.writerow([s["version"], s["workers"], s["batch"], s["runs"], f"{s['median_s']:.3f}",
                    f"{s['speedup']:.2f}", f"{s['efficiency']:.2f}", f"{s['imbalance']:.2f}"])

print(f"{'version':8s} {'workers':>7s} {'batch':>5s} {'runs':>4s} {'median s':>9s} "
      f"{'speedup':>8s} {'effic.':>7s} {'imbal.':>7s}")
for s in summary:
    print(f"{s['version']:8s} {s['workers']:>7d} {s['batch']:>5d} {s['runs']:>4d} "
          f"{s['median_s']:>9.3f} {s['speedup']:>7.2f}x {s['efficiency']:>7.2f} {s['imbalance']:>7.2f}")

os.makedirs(DOCS, exist_ok=True)
COLORS = {"block": "tab:red", "cyclic": "tab:blue", "dynamic": "tab:green"}
MAIN_BATCH = None
dyn_batches = sorted({s["batch"] for s in summary if s["version"] == "dynamic"})
if dyn_batches:
    # the default batch used for the main comparison is the one measured at the most worker counts
    counts = defaultdict(int)
    for s in summary:
        if s["version"] == "dynamic":
            counts[s["batch"]] += 1
    MAIN_BATCH = max(counts, key=counts.get)


def series(version, field):
    pts = [s for s in summary if s["version"] == version and
           (version != "dynamic" or s["batch"] == MAIN_BATCH)]
    pts.sort(key=lambda s: s["workers"])
    return [s["workers"] for s in pts], [s[field] for s in pts]


# ---- speedup.png ----
plt.figure(figsize=(6, 4.2))
all_workers = sorted({s["workers"] for s in summary})
plt.plot(all_workers, all_workers, "k--", label="ideal")
for v in ("block", "cyclic", "dynamic"):
    x, y = series(v, "speedup")
    if x:
        plt.plot(x, y, "o-", color=COLORS[v], label=v)
plt.xlabel("computing workers")
plt.ylabel("speedup (serial time / time)")
plt.title("Speedup vs computing workers")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "speedup.png"), dpi=150)
plt.close()

# ---- splits.png: total time and imbalance at 2 and 4 workers ----
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4))
versions = ["block", "cyclic", "dynamic"]
for ax, field, title in ((ax1, "median_s", "Total time (s)"), (ax2, "imbalance", "Imbalance (max / mean busy time)")):
    width = 0.35
    for j, wk in enumerate((2, 4)):
        vals = []
        for v in versions:
            m = [s[field] for s in summary if s["version"] == v and s["workers"] == wk and
                 (v != "dynamic" or s["batch"] == MAIN_BATCH)]
            vals.append(m[0] if m else 0)
        pos = [i + (j - 0.5) * width for i in range(len(versions))]
        ax.bar(pos, vals, width, label=f"{wk} workers")
    ax.set_xticks(range(len(versions)))
    ax.set_xticklabels(versions)
    ax.set_title(title)
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
ax2.axhline(1.0, color="k", linestyle="--", linewidth=1)
plt.tight_layout()
plt.savefig(os.path.join(DOCS, "splits.png"), dpi=150)
plt.close()

# ---- batch_size.png: dynamic, time vs batch at the worker count with most batch sizes ----
by_workers = defaultdict(list)
for s in summary:
    if s["version"] == "dynamic":
        by_workers[s["workers"]].append(s)
if by_workers:
    wk = max(by_workers, key=lambda k: len(by_workers[k]))
    pts = sorted(by_workers[wk], key=lambda s: s["batch"])
    plt.figure(figsize=(5.5, 4))
    plt.plot([s["batch"] for s in pts], [s["median_s"] for s in pts], "o-", color="tab:green")
    plt.xscale("log", base=2)
    max_t = max(s["median_s"] for s in pts)
    plt.ylim(0, max_t * 1.18)
    plt.xlabel("batch size k (rows per message)")
    plt.ylabel("median total time (s)")
    plt.title(f"Dynamic version, {wk} workers")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(DOCS, "batch_size.png"), dpi=150)
    plt.close()

print("wrote benchmarks/results.csv, benchmarks/summary.csv, docs/speedup.png, docs/splits.png, docs/batch_size.png")
