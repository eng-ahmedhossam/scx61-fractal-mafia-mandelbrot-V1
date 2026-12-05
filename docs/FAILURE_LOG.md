# Failure log

## Dynamic Master-Worker with 6 computing workers (`WORKERS_N=6`)

When we ran the Dynamic Master-Worker version with 6 computing workers (`WORKERS_N=6`), `mpirun` aborted immediately before starting Python and printed Open MPI's slot error:

```text
$ docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 7 python3 src/distributed/mandelbrot_dynamic.py --preset test
--------------------------------------------------------------------------
There are not enough slots available in the system to satisfy the 7
slots that were requested by the application:

  python3

Either request fewer slots for your application, or make more slots
available for use.
--------------------------------------------------------------------------
```

We reproduced the error on the `test` preset so it would fail fast without waiting for a full grid, though the exact same check happens when running `WORKERS_N=6 make dynamic` on the official `2000 x 2000` preset because `run.sh` invokes `$MPI -n $((N + 1))`.

At first we thought `node2` had stopped or lost its SSH connection, leaving 4 slots instead of 6. We checked `docker compose ps` and ran `mpirun --hostfile hostfile -n 6 hostname` inside `node0`; all three containers showed `Up (healthy)` and all 6 slots answered, so the cluster itself was fine.

Looking back at `hostfile`, we saw that each of the three containers defines 2 slots (`node0 slots=2`, `node1 slots=2`, `node2 slots=2`), giving 6 slots in total. Unlike `block` and `cyclic` where `N` computing workers use `N` MPI ranks, `mandelbrot_dynamic.py` reserves `rank 0` as a dedicated master that only hands out row batches, so 6 computing workers require `6 + 1 = 7` ranks. Checking `benchmarks/run_benchmarks.sh` against `run.sh` showed that the benchmark script already appended `--oversubscribe` whenever `n > 6`, whereas the `dynamic)` branch in `run.sh` did not.

We updated `run.sh` so that the `dynamic)` target checks `RANKS=$((N + 1))` and adds `--oversubscribe` automatically whenever `RANKS > 6` (commit link: https://github.com/eng-ahmedhossam/scx61-fractal-mafia-mandelbrot-V1/commit/c539a123bbc11d04b1380f81664c39b45251f185). After that change, running with 7 ranks (1 master + 6 workers) finished cleanly inside `node0`:

```text
$ docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile --oversubscribe -n 7 python3 src/distributed/mandelbrot_dynamic.py --preset test
rank 5: busy 0.146s
rank 4: busy 0.147s
rank 6: busy 0.144s
rank 2: busy 0.139s
rank 3: busy 0.152s
rank 1: busy 0.164s
dynamic: ranks=7 workers=6 batch=8 time=0.171s imbalance=1.10
```

We asked our AI assistant why `WORKERS_N=6` failed only for `dynamic` while `block` and `cyclic` ran; it pointed out the `W + 1` rank count against the 6 slots in `hostfile` and the `--oversubscribe` flag, which we then verified and patched in `run.sh`.
