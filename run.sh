#!/usr/bin/env bash
# One entry point for everything. Run it on your laptop (Git Bash, WSL, Linux or Mac):
#   bash run.sh up | check | versions | serial | static | cyclic | dynamic | run | test | bench | image | down | clean
# Every command except "up" and "down" runs inside node0, where mpirun can reach node1 and node2.
#
# WORKERS_N sets the number of computing workers for static / cyclic / dynamic / run (default 4).
# dynamic uses WORKERS_N + 1 ranks because one rank is the master.
# LOCAL=1 runs the same commands on this machine without Docker (debugging only, not for results).
set -eu
cd "$(dirname "$0")"

export MSYS_NO_PATHCONV=1          # stops Git Bash on Windows from rewriting /home/... paths
N="${WORKERS_N:-4}"
if [ "${LOCAL:-0}" = "1" ]; then
  MPI="${MPIRUN:-mpirun --oversubscribe}"     # no Docker here, so node0..node2 do not exist
else
  MPI="${MPIRUN:-mpirun --hostfile hostfile}"
fi

in_node0() {
  if [ "${LOCAL:-0}" = "1" ]; then
    bash -c "$1"
  else
    docker compose exec -T -u student -w /home/student/work node0 bash -lc "$1"
  fi
}

cmd="${1:-help}"
case "$cmd" in
  up)
    docker compose up -d --build
    docker compose ps
    ;;
  down)
    docker compose down
    ;;
  check)
    in_node0 'for n in node0 node1 node2; do echo -n "$n -> "; ssh $n hostname; done; '"$MPI"' -n 6 hostname'
    ;;
  versions)
    in_node0 'python3 --version; python3 -c "import numpy, mpi4py, matplotlib; print(\"numpy\", numpy.__version__); print(\"mpi4py\", mpi4py.__version__); print(\"matplotlib\", matplotlib.__version__)"; mpirun --version | head -1'
    ;;
  serial)
    in_node0 'mkdir -p results && python3 src/serial/mandelbrot_serial.py --out results/official_serial.npy'
    ;;
  static)
    in_node0 "mkdir -p results && $MPI -n $N python3 src/distributed/mandelbrot_block.py --out results/official_block.npy"
    ;;
  cyclic)
    in_node0 "mkdir -p results && $MPI -n $N python3 src/distributed/mandelbrot_cyclic.py --out results/official_cyclic.npy"
    ;;
  dynamic)
    RANKS=$((N + 1))
    FLAG=""
    if [ "$RANKS" -gt 6 ]; then FLAG="--oversubscribe"; fi
    in_node0 "mkdir -p results && $MPI $FLAG -n $RANKS python3 src/distributed/mandelbrot_dynamic.py --batch 8 --out results/official_dynamic.npy"
    ;;
  run)
    # the whole demo: serial, three MPI versions, and a PASS/FAIL for each
    bash "$0" serial
    bash "$0" static
    bash "$0" cyclic
    bash "$0" dynamic
    for v in block cyclic dynamic; do
      in_node0 "python3 tests/compare_images.py results/official_serial.npy results/official_$v.npy"
    done
    bash "$0" image
    ;;
  test)
    in_node0 'python3 tests/test_correctness.py'
    ;;
  bench)
    in_node0 'bash benchmarks/run_benchmarks.sh'
    ;;
  image)
    in_node0 'mkdir -p docs/screenshots && python3 src/common/render_png.py results/official_serial.npy docs/screenshots/mandelbrot_official.png'
    ;;
  clean)
    in_node0 'rm -f results/*.npy benchmarks/raw.jsonl'
    ;;
  *)
    sed -n '2,3p' "$0"
    ;;
esac
