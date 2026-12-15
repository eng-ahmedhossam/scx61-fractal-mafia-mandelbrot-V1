# Fractal Mafia: Mandelbrot on a 3-node MPI cluster

We render the Mandelbrot set across three Docker containers with MPI and compare three row-scheduling methods: static block, round-robin cyclic, and dynamic master-worker. Every parallel output matches the single-process run pixel for pixel. On our official 2000 x 2000 grid (`max_iter = 1000`), MPI Cyclic cuts runtime from 30.316s to **7.023s** on 4 computing workers (4.32x speedup) and 6.271s on 6 workers (4.83x), bringing load imbalance down from 1.19 (Block) to 1.01 without extra messages.

## 2. Team

Team Fractal Mafia — SCx61 Distributed Computing, Faculty of Computers and AI (BFCAI), Benha University, Fall 2026.

| Role | Member | GitHub |
|---|---|---|
| Member 1 (Serial + Correctness) | Ahmed Mohamed Ahmed Mahgoub | [@ahmedasaker05](https://github.com/ahmedasaker05) |
| Member 2 (Block + Cyclic + Benchmarks) | Toqa Essam Morteda | [@Toka-bella](https://github.com/Toka-bella) |
| Member 3 (Dynamic + Failure log & slides) | Mohamed El-Sayed Mohamed | [@shanab5555](https://github.com/shanab5555) |
| Member 4 (Integrator & Leader) | Ahmed Hossam Ibrahim Mohamed | [@eng-ahmedhossam](https://github.com/eng-ahmedhossam) |

File ownership and agreed shares are listed in [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

## 3. Demo

- Demo video (3–5 min): [https://drive.google.com/drive/folders/16tjtWkH6kQ84VcI2TtuCWaNOBt2VXPD_?usp=sharing]
- Slides (10 pages, 10-minute talk): [docs/slides.pdf](docs/slides.pdf)
- Web app (Tab 1 runs the comparison, Tab 2 colours a photo): [webapp/](webapp/), commands in section 6
- LinkedIn post: [FILL: link by 26/12]
- Official 2000 x 2000 image rendered by our code:

![Mandelbrot, official image](docs/screenshots/mandelbrot_official.png)

## 4. The problem

Each pixel in the Mandelbrot set is independent, so rows can be split across MPI ranks. The difficulty is that rows do not take equal time to compute: points inside the set run all 1000 iterations, while points outside escape after a few steps.

On one Python process, our 2000 x 2000 zoom region takes 30.316s (median of 3 runs). Giving every rank the same number of contiguous rows leaves ranks assigned to the dense interior working while outer ranks sit idle. We wanted to measure how much cyclic and dynamic scheduling reduce that imbalance, and what they cost in communication.

## 5. Architecture

![Architecture](docs/architecture.png)

Three Docker containers (`node0`, `node1`, `node2`) form the cluster (`docker-compose.yml`), with 2 MPI slots per node in `hostfile` (6 slots total). We launch `mpirun` from `node0` over SSH as the non-root user `student`, and all containers mount the repository at `/home/student/work`.

Every version imports `mandelbrot_row()` from `src/common/row_function.py`, so only row assignment differs:
- Block and Cyclic (`-n W`): all `W` ranks compute their assigned rows and send them to rank 0 in one `comm.gather`.
- Dynamic (`-n W+1`): rank 0 acts as a master and computes no pixels; workers request batches of `k` rows via `comm.send()`/`comm.recv()` (`MPI.ANY_SOURCE`) until rank 0 sends `TAG_STOP`.

## 6. Quick start

You need Docker Desktop and Git. If another lab cluster using `node0`, `node1`, `node2` is already running, stop it first with `docker compose down`.

```bash
git clone https://github.com/eng-ahmedhossam/scx61-fractal-mafia-mandelbrot-V1.git
cd scx61-fractal-mafia-mandelbrot-V1
docker compose up -d --build
make run          # runs serial, block, cyclic, dynamic and checks pixel equality
make test         # runs all 20 correctness cases on the 300x203 preset
make bench        # runs the full benchmark suite and regenerates charts
docker compose down
```

On Windows PowerShell without `make` or WSL, run commands directly inside `node0`:

```powershell
docker compose up -d --build
docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 6 hostname
docker compose exec -T -u student -w /home/student/work node0 python3 tests/test_correctness.py
docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 4 python3 src/distributed/mandelbrot_cyclic.py --out results/official_cyclic.npy
```

### Web app (the TA's "small website" idea)

`webapp/` is a small Flask app for the demo, and it runs on your laptop, not inside a container.

**Tab 1, Official comparison.** Pick the preset and the worker count, press run, and the app starts serial, block, cyclic and dynamic the same way `run.sh` does, then shows the time, speedup, efficiency and imbalance of each one with a PASS/FAIL against the serial image and both images side by side.

![The web app, Tab 1 Official comparison](docs/screenshots/webapp_tabs.png)

**Tab 2, Color Lab.** Upload an image, the app extracts its colour palette, and it recolours the Mandelbrot array with that palette. The four routes are `/colorlab/upload` (check and save the image, return its palette), `/colorlab/palette` (extract again at another palette size), `/colorlab/apply_palette` (recolour the Mandelbrot) and `/colorlab/tint` (a colormap filter on the uploaded image).

![Color Lab after an upload, with the extracted palette](docs/screenshots/colorlab_palette.png)

![Before and after: the same iteration counts in the default colours, then recoloured with the palette](docs/screenshots/colorlab_before_after.png)

Run it (the cluster must be up, `docker compose up -d`, because the app runs the scripts through `docker compose exec`):

```bash
python3 -m pip install -r webapp/requirements.txt
python3 webapp/app.py
```

On Windows use `py -m pip install -r webapp\requirements.txt` then `py webapp\app.py`, and open http://127.0.0.1:5000. If Docker is not running you can start it with `LOCAL=1 python3 webapp/app.py`, which runs the scripts straight on your machine (that needs Open MPI and `mpi4py` installed locally).

**The honest boundary:** colouring happens after the computation. It never changes the iteration counts, it is never inside a timing, and it is not part of any PASS/FAIL. The note strip under the tab says so, and `docs/COLORIZE.md` explains both colouring modes (the pretrained model and our own rules).

Slides for the 10-minute talk: [docs/slides.pdf](docs/slides.pdf). Requirement-by-requirement status: [docs/REQUIREMENTS_MAP.md](docs/REQUIREMENTS_MAP.md).

Other targets in `run.sh`: `check`, `versions`, `serial`, `static`, `cyclic`, `dynamic`, `image`, and `clean`. Set `WORKERS_N` to change the worker count (for example, `WORKERS_N=2 make cyclic`). Do not report timings from `--preset test`.

## 7. Results

We ran all benchmarks on a Lenovo LOQ 15IAX9 laptop (12 logical threads, Windows with Docker Desktop), where `node0`, `node1`, and `node2` share the same host CPU and memory bus. All numbers below use the official 2000 x 2000 grid (`max_iter = 1000`, `x in [-1.0, 0.3]`, `y in [-0.15, 0.95]`) and report the median of 3 runs. Speedup is `T_serial / T_N` and efficiency is `Speedup / W`, where `W` is the number of computing workers (`Dynamic` runs with `-n W+1` ranks so the master is excluded from worker count and imbalance).

Serial baseline: 30.316 s (individual runs: 32.77s, 29.75s, 30.32s).

| Version | Computing workers | MPI ranks (-n) | Median time (s) | Speedup | Efficiency | Imbalance |
|---|---|---|---|---|---|---|
| serial | 1 | 1 | 30.316 | 1.00x | 1.00 | 1.00 |
| block | 1 | 1 | 30.792 | 0.98x | 0.98 | 1.00 |
| block | 2 | 2 | 15.699 | 1.93x | 0.97 | 1.19 |
| block | 4 | 4 | 8.152 | 3.72x | 0.93 | 1.19 |
| block | 6 | 6 | 7.342 | 4.13x | 0.69 | 1.21 |
| cyclic | 1 | 1 | 30.389 | 1.00x | 1.00 | 1.00 |
| cyclic | 2 | 2 | 13.085 | 2.32x | 1.16 | 1.00 |
| cyclic | 4 | 4 | **7.023** | 4.32x | 1.08 | 1.01 |
| cyclic | 6 | 6 | 6.271 | 4.83x | 0.81 | 1.03 |
| dynamic (k=8) | 1 | 2 | 25.791 | 1.18x | 1.18 | 1.00 |
| dynamic (k=8) | 2 | 3 | 12.995 | 2.33x | 1.17 | 1.00 |
| dynamic (k=8) | 4 | 5 | 8.017 | 3.78x | 0.95 | 1.01 |
| dynamic (k=8) | 6 | 7 | 6.787 | 4.47x | 0.74 | 1.01 |

![Speedup](docs/speedup.png)

At 2 and 4 workers, Cyclic shows efficiency slightly above 1.0 (1.16 and 1.08), and Dynamic with 1 worker finished in 25.791s even though the master computes no pixels. Looking at the raw serial runs (32.77s, 29.75s, 30.32s), single-process execution varied by roughly 10%, which likely reflects OS thread scheduling and frequency scaling across Performance and Efficiency cores on this hybrid laptop CPU. This efficiency > 1.0 should be read as a measurement-noise artifact from the serial baseline rather than a guaranteed superlinear speedup.

Pushing to 6 workers (`-n 7` with `--oversubscribe` for Dynamic) drops efficiency to 0.69–0.81 because all three containers compete for the same physical laptop CPU alongside the serial `gather` step at the end. Across all worker counts, Cyclic outperforms Dynamic (7.023s vs 8.017s at 4 workers) because it reaches `imbalance = 1.01` with zero control messages, whereas Dynamic dedicates rank 0 to dispatching batches on the same shared CPU.

Imbalance is `max(busy_time) / mean(busy_time)` across computing workers only (`1.00` = perfectly even split).

![Splits](docs/splits.png)

### Batch size experiment (`k = 1, 8, 64` at 4 workers, `-n 5`)

| k (rows per batch) | Individual runs (s) | Median time (s) | Speedup | Imbalance |
|---|---|---|---|---|
| 1 | 8.15, 7.79, 7.60 | **7.787** | 3.89x | 1.00 |
| 8 | 7.79, 8.40, 8.02 | 8.017 | 3.78x | 1.01 |
| 64 | 8.12, 8.25, 8.29 | 8.248 | 3.68x | 1.05 |

![Batch size](docs/batch_size.png)

Across `k = 1, 8, 64`, the median times sit within ~6% of each other (7.787s to 8.248s) and the individual run ranges overlap (7.60–8.15s vs 7.79–8.40s). Because all containers communicate over local Docker bridge networking on one laptop, message latency is small compared to computing a heavy row (~15 ms), so small batches (`k = 1`) do not incur a large network penalty while `k = 64` introduces slight tail imbalance (1.05).

### Extension additions and reading list

| Addition | Location |
|---|---|
| Cyclic split (`rank r` takes rows `r, r+p, ...`) | `src/distributed/mandelbrot_cyclic.py` |
| Imbalance metric (`max / mean` busy time) | printed by all versions, `docs/splits.png`, `benchmarks/summary.csv` |
| Batch size sweep (`k = 1, 8, 64`) | `--batch` in `mandelbrot_dynamic.py`, `docs/batch_size.png` |
| Shared row function | `src/common/row_function.py` |
| Official grid `>= 2000 x 2000`, `max_iter >= 1000` | `src/common/config.py` (`official` preset) |
| Fair comparison by computing workers | worker counts in all tables, `benchmarks/run_benchmarks.sh` |

Sources we read before building the extension:
1. LLNL, *Introduction to Parallel Computing* ("Load Balancing" & "Granularity"): covers why uneven workloads stall static blocks and explains the tradeoff between fine-grained tasks (more messages, even load) and coarse tasks (fewer messages, tail stalls like our `k = 64` run). https://hpc.llnl.gov/training/tutorials/introduction-parallel-computing-tutorial
2. A. Bhatele, *Load Balancing* (UMD CMSC416 slides, 2023): defines load imbalance as `max load / mean load` across workers, which we used to compare Block (1.19) against Cyclic (1.01). https://www.cs.umd.edu/class/fall2023/cmsc416/slides/10-cmsc416-load-balance.pdf
3. C. Polychronopoulos and D. Kuck, *Guided Self-Scheduling* (IEEE Trans. Computers, 1987, doi `10.1109/TC.1987.5009495`): introduces shrinking batch sizes so early batches cut overhead while late small batches avoid tail stalls. We tested fixed batches (`1, 8, 64`); shrinking batches is a next step.

## 8. Correctness

`mandelbrot_row()` returns deterministic `int32` escape counts with no randomness, so every distributed version must match the serial array bit for bit (`numpy.array_equal`).

`tests/test_correctness.py` checks 20 cases on the `300 x 203` preset (chosen because `203` is not divisible by `2, 3, 4,` or `6`): Block and Cyclic on `1, 2, 3, 4, 6` ranks; Dynamic (`--batch 8`) on `2, 3, 4, 5, 6` ranks; Dynamic with `--batch 1` and `--batch 64`; and an edge case with `height = 5` on `6` ranks where at least one worker receives zero rows and must exit cleanly without deadlock.

Output inside `node0`:
```text
RESULT: PASS (all 20 cases match the serial image)
```

## 9. What broke and how we fixed it

Running Dynamic Master-Worker with 6 computing workers (`WORKERS_N=6`) failed with Open MPI's `There are not enough slots available in the system to satisfy the 7 slots` because `hostfile` defines 6 total slots across `node0..node2` while Dynamic needs `W + 1 = 7` ranks (1 master + 6 workers) and `run.sh` lacked `--oversubscribe`. We reproduced the error on the cluster, added automatic `--oversubscribe` when `ranks > 6` in `run.sh`, and verified a clean 7-rank run (`time=0.171s`, `imbalance=1.10`). Full debugging log: [docs/FAILURE_LOG.md](docs/FAILURE_LOG.md).

## 10. Limitations and next steps

- Single-laptop container cluster: `node0`, `node1`, and `node2` share one physical CPU and memory bus, keeping local latency artificially low and causing core contention at 6–7 ranks.
- Pickled Python objects: `comm.gather` and `comm.send` serialize Python objects; switching to lowercase `Gatherv`/`Send` on NumPy buffers would lower serialization overhead.
- Dedicated master rank: Dynamic spends one rank on coordination, reducing available compute threads at small worker counts.
- Fixed batch size: implementing Guided Self-Scheduling (shrinking `k`) is a direct next step.

## 11. Tech stack

Verified inside `node0` (`Debian bookworm-slim`): Python `3.11.2`, NumPy `1.24.2`, `mpi4py` `3.1.4`, `matplotlib` `3.6.3`, Open MPI `4.1.4`, and Docker Compose.

## 12. Acknowledgements

SCx61 Distributed Computing, Faculty of Computers and AI, Benha University. Thanks to the course instructor and TA Nourhan for the lab cluster template and project structure.

We used AI assistants lightly during development for initial CLI/plotting boilerplate and troubleshooting the Open MPI `--oversubscribe` slot flag; our team wrote the core Mandelbrot logic, ran all cluster tests, and verified every benchmark number ourselves (see [docs/AI_LOG.md](docs/AI_LOG.md)).
