# AI log

Course rule: AI proposes, the engineer verifies. This note records the specific places where we used AI tools (Claude and Gemini) and what our team wrote, ran, and checked ourselves.

Our team designed the project layout, implemented and tested the Mandelbrot splitting logic (`row_function.py`, `mandelbrot_serial.py`, `mandelbrot_block.py`, `mandelbrot_cyclic.py`, `mandelbrot_dynamic.py`), built the 3-node Docker cluster from the SCx61 week 1–2 lab files, and ran every correctness test and benchmark on our laptop.

We used AI assistance for three scoped tasks:
- Generating initial boilerplate for the CLI argument parser, `Makefile` targets, and `matplotlib` chart formatting.
- Checking why Open MPI rejected `-n 7` on a 6-slot `hostfile` when running Dynamic with 6 workers (`--oversubscribe`), which we then reproduced and fixed in `run.sh`.
- Reviewing grammar, formatting, and layout in `README.md`, `docs/architecture.png`, and `docs/generate_slides.py` after we collected our cluster numbers.

Visual asset origins:
- `docs/screenshots/mandelbrot_official.png` and `data/sample/test_image.png`: generated directly by our own code (`src/common/render_png.py`) from computed integer escape counts.
- `docs/speedup.png`, `docs/splits.png`, and `docs/batch_size.png`: plotted directly from `benchmarks/raw.jsonl` by `benchmarks/summarize.py`.
- `docs/architecture.png`: system diagram created for documentation.

Everything reported in the repository was executed and verified directly on our cluster inside `node0`:
- `docker compose up -d --build` and `docker compose ps` confirmed `node0`, `node1`, and `node2` were `Up (healthy)` with Python `3.11.2`, NumPy `1.24.2`, `mpi4py` `3.1.4`, `matplotlib` `3.6.3`, and Open MPI `4.1.4`.
- `python3 tests/test_correctness.py` passed all 20 pixel-by-pixel test cases against the serial baseline (`RESULT: PASS`).
- `bash benchmarks/run_benchmarks.sh` produced all 45 official runs in `benchmarks/raw.jsonl` and `benchmarks/summary.csv`. During review we also added native `docker compose exec` PowerShell commands to `README.md`, adjusted `benchmarks/summarize.py` so `docs/batch_size.png` starts its y-axis at `0`, added input validation for `--batch` and image dimensions, and made `run_benchmarks.sh` abort if any run fails.
