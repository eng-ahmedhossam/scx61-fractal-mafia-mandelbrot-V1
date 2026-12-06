#!/usr/bin/env bash
# Runs serial, block, cyclic and dynamic with different worker counts, 3 runs each,
# then the batch-size experiment, then builds results.csv and the charts.
#
# Compare with the SAME number of computing workers:
#   block / cyclic use -n W ranks, dynamic uses -n W+1 (one extra rank is the master).
#
# Settings (environment variables):
#   WORKERS="1 2 4 6"   RUNS=3   BATCH=8   BATCHES="1 8 64"   BATCH_WORKERS=4
#   PRESET=official     (use PRESET=test for a quick dry run, never report those numbers)
set -u
cd "$(dirname "$0")/.."

MPIRUN="${MPIRUN:-mpirun --hostfile hostfile}"
WORKERS="${WORKERS:-1 2 4 6}"
RUNS="${RUNS:-3}"
BATCH="${BATCH:-8}"
BATCHES="${BATCHES:-1 8 64}"
BATCH_WORKERS="${BATCH_WORKERS:-4}"
PRESET="${PRESET:-official}"
RAW=benchmarks/raw.jsonl

: > "$RAW"
FAILED=0

# run a program on n ranks; more than 6 ranks needs --oversubscribe (hostfile has 6 slots)
launch() {
  n="$1"; shift
  flag=""
  if [ "$n" -gt 6 ]; then flag="--oversubscribe"; fi
  if ! $MPIRUN $flag -n "$n" "$@" > /dev/null; then
    echo "ERROR: run failed: n=$n $*" >&2
    FAILED=$((FAILED + 1))
  fi
}

for run in $(seq 1 "$RUNS"); do
  echo "== run $run of $RUNS"
  echo "serial"
  if ! python3 src/serial/mandelbrot_serial.py --preset "$PRESET" --run "$run" --json "$RAW" > /dev/null; then
    echo "ERROR: serial run failed (run=$run)" >&2
    FAILED=$((FAILED + 1))
  fi
  for w in $WORKERS; do
    echo "block   workers=$w"
    launch "$w" python3 src/distributed/mandelbrot_block.py  --preset "$PRESET" --run "$run" --json "$RAW"
    echo "cyclic  workers=$w"
    launch "$w" python3 src/distributed/mandelbrot_cyclic.py --preset "$PRESET" --run "$run" --json "$RAW"
    echo "dynamic workers=$w (ranks=$((w + 1)), batch=$BATCH)"
    launch "$((w + 1))" python3 src/distributed/mandelbrot_dynamic.py --preset "$PRESET" \
        --batch "$BATCH" --run "$run" --json "$RAW"
  done
done

echo "== batch size experiment (dynamic, workers=$BATCH_WORKERS)"
for k in $BATCHES; do
  # the default batch at this worker count was already measured in the main loop
  case " $WORKERS " in *" $BATCH_WORKERS "*) [ "$k" = "$BATCH" ] && continue ;; esac
  for run in $(seq 1 "$RUNS"); do
    echo "dynamic batch=$k run=$run"
    launch "$((BATCH_WORKERS + 1))" python3 src/distributed/mandelbrot_dynamic.py --preset "$PRESET" \
        --batch "$k" --run "$run" --json "$RAW"
  done
done

if [ "$FAILED" -gt 0 ]; then
  echo "ERROR: $FAILED benchmark run(s) failed; aborting before summarize.py" >&2
  exit 1
fi

python3 benchmarks/summarize.py
