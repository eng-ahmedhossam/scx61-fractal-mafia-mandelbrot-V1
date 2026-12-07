"""Correctness test: every distributed version must give exactly the serial image.

Run from the repo root (inside node0):   python3 tests/test_correctness.py
Uses the small "test" image, so it takes about a minute.
Set MPIRUN to change the launcher, e.g. MPIRUN="mpirun --hostfile hostfile --oversubscribe".
"""
import os
import shlex
import subprocess
import sys

import numpy as np

from compare_images import compare

MPIRUN = os.environ.get("MPIRUN", "mpirun --hostfile hostfile")
OUT_DIR = "results"
os.makedirs(OUT_DIR, exist_ok=True)

# (version, ranks, extra arguments, label)
# Heights of 203 and 5 do not divide evenly by the rank counts on purpose.
CASES = []
for n in (1, 2, 3, 4, 6):
    CASES.append(("block", n, []))
    CASES.append(("cyclic", n, []))
for n in (2, 3, 4, 5, 6):
    CASES.append(("dynamic", n, ["--batch", "8"]))
CASES.append(("dynamic", 3, ["--batch", "1"]))
CASES.append(("dynamic", 3, ["--batch", "64"]))
# fewer rows than ranks: some ranks get no row, and nothing may hang
CASES.append(("block", 6, ["--height", "5"]))
CASES.append(("cyclic", 6, ["--height", "5"]))
CASES.append(("dynamic", 6, ["--height", "5", "--batch", "8"]))

SCRIPTS = {
    "block": "src/distributed/mandelbrot_block.py",
    "cyclic": "src/distributed/mandelbrot_cyclic.py",
    "dynamic": "src/distributed/mandelbrot_dynamic.py",
}


def run(cmd, timeout=300):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)


def serial_image(extra):
    key = "serial_" + "_".join(extra).replace("-", "") + ".npy"
    path = os.path.join(OUT_DIR, key)
    if not os.path.exists(path):
        cmd = f"python3 src/serial/mandelbrot_serial.py --preset test --out {path} " + " ".join(extra)
        result = run(cmd)
        if result.returncode != 0:
            print(result.stderr)
            sys.exit("serial run failed")
    return np.load(path)


def main():
    failed = 0
    for version, n, extra in CASES:
        # only height/width/max-iter change the serial image, not --batch
        serial_extra = []
        for i, a in enumerate(extra):
            if a in ("--height", "--width", "--max-iter"):
                serial_extra += [a, extra[i + 1]]
        expected = serial_image(serial_extra)

        tag = f"{version}_n{n}_" + "_".join(extra).replace("-", "")
        out = os.path.join(OUT_DIR, f"test_{tag}.npy")
        if os.path.exists(out):
            os.remove(out)
        cmd = (f"timeout 120 {MPIRUN} -n {n} python3 {SCRIPTS[version]} "
               f"--preset test --out {out} " + " ".join(shlex.quote(a) for a in extra))
        result = run(cmd, timeout=180)
        label = f"{version:8s} ranks={n} {' '.join(extra)}".rstrip()

        if result.returncode != 0 or not os.path.exists(out):
            print(f"FAIL  {label}   (run failed or timed out, exit code {result.returncode})")
            print(result.stderr[-500:])
            failed += 1
            continue
        problem = compare(expected, np.load(out))
        if problem:
            print(f"FAIL  {label}   {problem}")
            failed += 1
        else:
            print(f"PASS  {label}")

    print()
    if failed:
        print(f"RESULT: FAIL ({failed} of {len(CASES)} cases)")
        sys.exit(1)
    print(f"RESULT: PASS (all {len(CASES)} cases match the serial image)")


if __name__ == "__main__":
    main()
