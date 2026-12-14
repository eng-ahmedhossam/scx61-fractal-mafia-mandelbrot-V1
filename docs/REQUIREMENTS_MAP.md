# Requirements map

Every TA requirement, where the repo covers it, and its current status.

| TA requirement | Where | Status |
|---|---|---|
| Public repo, exact folder structure | this repo | done (ready to push to GitHub) |
| Every member commits from own account | `CONTRIBUTIONS.md`, Git history | done (4 authors: `b3f137d` Mahgoub, `ae97f21`/`97c33fc` Toka, `c539a12`/`8330bd0` Shanab, `5fd01ee` leader) |
| `docker compose up` starts the cluster | `docker-compose.yml`, `docker/` | done (`node0`, `node1`, `node2` Up healthy) |
| E1 serial baseline | `src/serial/mandelbrot_serial.py` | done (30.316 s median on official grid) |
| E2 correctness, PASS / FAIL | `tests/test_correctness.py`, `tests/compare_images.py` | done (20/20 PASS on `node0`) |
| E3 benchmark 1, 2, 4, 6 workers x 3 runs, median | `benchmarks/run_benchmarks.sh`, `benchmarks/results.csv`, `benchmarks/summary.csv` | done (45 official runs recorded) |
| E4 speedup chart + explanation | `docs/speedup.png`, README section 7 | done |
| E5 one real failure | `docs/FAILURE_LOG.md` | done (fix commit `c539a12` linked in the log) |
| Our extension named in README | README section 7 | done |
| Addition 1: cyclic version | `src/distributed/mandelbrot_cyclic.py` | done (7.023s at 4w, 6.271s at 6w) |
| Addition 2: imbalance = max / mean busy time | all versions, `docs/splits.png`, `benchmarks/summary.csv` | done |
| Addition 3: batch k = 1, 8, 64 | `--batch`, `docs/batch_size.png` | done |
| Addition 4: one shared row function | `src/common/row_function.py` | done |
| Addition 5: image at least 2000 x 2000, max_iter at least 1000 | `src/common/config.py` (`official` preset) | done |
| Addition 6: same number of computing workers | `benchmarks/run_benchmarks.sh` (`-n W+1`), README tables | done |
| Addition 7: "Read first" list in README | README section 7 | done (3 sources summarized) |
| Makefile or run.sh: up, run, bench, test, down, serial, static, cyclic, dynamic | `run.sh`, `Makefile` | done (`--oversubscribe` patched for `W > 5`) |
| 12 README sections, first screen answers what / works / how to check | `README.md` | done |
| `docs/architecture.png` | `docs/architecture.png` | done |
| No secrets, no datasets, no Docker image tars or `.npy` outputs in the repo | `.gitignore` | done (`results/` clean; only docs charts & sample PNG kept) |
| `docs/slides.pdf` (10 slides) | `docs/slides.pdf`, `docs/generate_slides.py` | done |
| Demo video 3-5 min, link in README | README section 3 | pending video link |
| Optional: small website (upload an image, run the system, serial vs parallel) | `webapp/` Tab 1, `docs/COLORIZE.md` | done (Tab 1 comparison + Tab 2 Color Lab) |
| Fresh clone on another laptop runs Quick start | Quick start commands | pending fresh-clone check |
| Tag v1.0 before 14/12 11:59 PM | Git tag | pending freeze |
| LinkedIn post, link in README, by 26/12 | README section 3 | pending post |
