"""Runs serial + block + cyclic + dynamic the same way run.sh does, by building
subprocess argument lists (never shell strings) and calling docker compose exec.

Used by app.py (Step 3). Can also be run directly for a quick manual test:
    python3 webapp/runner.py

IMPORTANT: every path that gets passed into a command (--out, --json, script
paths) must use "/" even on Windows, because that command runs INSIDE the
Linux container. os.path.join() would use "\" on Windows and silently break
there. Host-side file checks (os.path.exists, open(), mkdir) use normal
os.path.join since those run directly on this machine.
"""
import json
import os
import subprocess

# ---- fixed limits (SAFETY: every number is checked before it reaches a command) ----
WIDTH_RANGE = (50, 4000)
HEIGHT_RANGE = (50, 4000)
MAX_ITER_RANGE = (10, 5000)
WORKERS_CHOICES = (2, 3, 4)
BATCH_CHOICES = (1, 8, 64)
PRESET_CHOICES = ("official", "test")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS_DIR = os.path.join(REPO_ROOT, "results")          # host-side only
JSON_LOG_REL = "results/web_run.jsonl"                    # container-side path, forward slash always

SCRIPTS = {
    "serial": "src/serial/mandelbrot_serial.py",
    "block": "src/distributed/mandelbrot_block.py",
    "cyclic": "src/distributed/mandelbrot_cyclic.py",
    "dynamic": "src/distributed/mandelbrot_dynamic.py",
}


def _posix(*parts):
    """Join path parts with '/' no matter what OS we run on (for container args)."""
    return "/".join(parts)


class BadParams(ValueError):
    """Raised when a form value is outside its allowed range or set."""


def _check_int(name, value, low, high):
    if not isinstance(value, int) or not (low <= value <= high):
        raise BadParams(f"{name} must be an integer between {low} and {high}")


def validate_params(preset, width, height, max_iter, workers, batch):
    """Check every number before it is allowed into any command. Raises BadParams."""
    if preset not in PRESET_CHOICES:
        raise BadParams(f"preset must be one of {PRESET_CHOICES}")
    if width is not None:
        _check_int("width", width, *WIDTH_RANGE)
    if height is not None:
        _check_int("height", height, *HEIGHT_RANGE)
    if max_iter is not None:
        _check_int("max_iter", max_iter, *MAX_ITER_RANGE)
    if workers not in WORKERS_CHOICES:
        raise BadParams(f"workers must be one of {WORKERS_CHOICES}")
    if batch not in BATCH_CHOICES:
        raise BadParams(f"batch must be one of {BATCH_CHOICES}")


def _image_flags(preset, width, height, max_iter):
    """Build the --preset/--width/--height/--max-iter part shared by every script."""
    flags = ["--preset", preset]
    if width is not None:
        flags += ["--width", str(width)]
    if height is not None:
        flags += ["--height", str(height)]
    if max_iter is not None:
        flags += ["--max-iter", str(max_iter)]
    return flags


def _hostfile_flags():
    """LOCAL=1 runs on this machine, where node0..node2 do not resolve."""
    if os.environ.get("LOCAL") == "1":
        return ["--oversubscribe"]
    return ["--hostfile", "hostfile"]


def _wrap_for_node(inner_argv):
    """Run inner_argv inside node0 (default), or straight on this machine if LOCAL=1."""
    if os.environ.get("LOCAL") == "1":
        return inner_argv
    return ["docker", "compose", "exec", "-T", "-u", "student",
            "-w", "/home/student/work", "node0"] + inner_argv


def build_command(version, preset, width, height, max_iter, workers, batch, out_path):
    """Build the exact command for one version. out_path must already be a
    forward-slash container path (e.g. "results/web_serial.npy")."""
    image_flags = _image_flags(preset, width, height, max_iter)
    common_tail = ["--out", out_path, "--json", JSON_LOG_REL]

    if version == "serial":
        inner = ["python3", SCRIPTS["serial"]] + image_flags + common_tail
        return _wrap_for_node(inner)

    if version in ("block", "cyclic"):
        ranks = workers
        inner = (["mpirun"] + _hostfile_flags() + ["-n", str(ranks),
                  "python3", SCRIPTS[version]] + image_flags + common_tail)
        return _wrap_for_node(inner)

    if version == "dynamic":
        ranks = workers + 1
        mpi = ["mpirun"] + _hostfile_flags()
        if ranks > 6 and os.environ.get("LOCAL") != "1":   # same rule as run.sh
            mpi.append("--oversubscribe")
        inner = (mpi + ["-n", str(ranks), "python3", SCRIPTS["dynamic"],
                        "--batch", str(batch)] + image_flags + common_tail)
        return _wrap_for_node(inner)

    raise BadParams(f"unknown version: {version}")


def run_one(version, preset, width, height, max_iter, workers, batch, cancel_event=None):
    """Run one version. Returns a dict with cmd, returncode, stdout, stderr, out_path."""
    os.makedirs(RESULTS_DIR, exist_ok=True)                    # host-side mkdir
    out_path = _posix("results", f"web_{version}.npy")         # container-side arg
    cmd = build_command(version, preset, width, height, max_iter, workers, batch, out_path)

    proc = subprocess.Popen(cmd, cwd=REPO_ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
    while proc.poll() is None:
        if cancel_event is not None and cancel_event.is_set():
            proc.terminate()
            proc.wait(timeout=10)
            return dict(cmd=cmd, returncode=-1, stdout="", stderr="cancelled by user",
                        out_path=out_path, cancelled=True)
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            continue
    stdout, stderr = proc.communicate()
    return dict(cmd=cmd, returncode=proc.returncode, stdout=stdout, stderr=stderr,
                out_path=out_path, cancelled=False)


def compare_to_serial(version):
    """Run tests/compare_images.py serial vs this version. Returns (passed, message)."""
    serial_path = _posix("results", "web_serial.npy")
    other_path = _posix("results", f"web_{version}.npy")
    inner = ["python3", "tests/compare_images.py", serial_path, other_path]
    cmd = _wrap_for_node(inner)
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    message = (result.stdout or result.stderr).strip()
    return result.returncode == 0, message


def render_png(version):
    """Render results/web_<version>.npy to webapp/static/generated/<version>.png."""
    os.makedirs(os.path.join(REPO_ROOT, "webapp", "static", "generated"), exist_ok=True)
    npy_path = _posix("results", f"web_{version}.npy")                     # container arg
    png_path_container = _posix("webapp", "static", "generated", f"{version}.png")  # container arg
    inner = ["python3", "src/common/render_png.py", npy_path, png_path_container]
    cmd = _wrap_for_node(inner)
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    # host-side path, for Flask/templates to reference the same file via the bind mount
    png_path_static = _posix("generated", f"{version}.png")
    return result.returncode == 0, png_path_static, (result.stdout or result.stderr).strip()


def read_json_metrics():
    """Read results/web_run.jsonl into a dict keyed by version.
    Each run truncates this file first, so every line belongs to the current run."""
    path = os.path.join(REPO_ROOT, "results", "web_run.jsonl")   # host-side read, os.path is fine here
    metrics = {}
    if not os.path.exists(path):
        return metrics
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                record = json.loads(line)
                metrics[record["version"]] = record
    return metrics


def reset_json_log():
    """Delete the previous run's JSON log so read_json_metrics only sees this run."""
    path = os.path.join(REPO_ROOT, "results", "web_run.jsonl")
    if os.path.exists(path):
        os.remove(path)


def speedup_and_efficiency(serial_record, version_record, workers):
    """speedup = T(serial) / T(version), efficiency = speedup / workers.
    baseline is always "serial" here because this app never runs a 1-worker
    parallel version (workers are restricted to 2..4)."""
    speedup = serial_record["total_s"] / version_record["total_s"]
    efficiency = speedup / workers
    return speedup, efficiency, "serial"


def run_all(preset, width, height, max_iter, workers, batch, cancel_event=None, on_step=None):
    """Run serial, block, cyclic, dynamic in order, compare each to serial, render PNGs.

    on_step(name, result_dict) is called after each version finishes, so app.py can
    update a shared status object for the /status endpoint. Stops at the first failure
    or mismatch (never fakes a PASS).
    """
    validate_params(preset, width, height, max_iter, workers, batch)
    reset_json_log()
    versions = ["serial", "block", "cyclic", "dynamic"]
    runs = {}

    for version in versions:
        if cancel_event is not None and cancel_event.is_set():
            return dict(ok=False, cancelled=True, runs=runs)

        result = run_one(version, preset, width, height, max_iter, workers, batch, cancel_event)
        runs[version] = result
        if on_step:
            on_step(version, result)

        if result.get("cancelled"):
            return dict(ok=False, cancelled=True, runs=runs)
        if result["returncode"] != 0:
            return dict(ok=False, cancelled=False, runs=runs,
                        error=f"{version} failed (exit {result['returncode']})")

    metrics = read_json_metrics()
    serial_record = metrics.get("serial")
    table = []

    for version in versions:
        record = metrics.get(version)
        if record is None:
            return dict(ok=False, cancelled=False, runs=runs,
                        error=f"{version} produced no --json line (check its stdout/stderr)")

        if version == "serial":
            passed, message = True, "oracle run, nothing to compare"
        else:
            passed, message = compare_to_serial(version)
        ok_png, png_path, png_message = render_png(version)

        row = dict(version=version, workers=record["workers"], ranks=record["ranks"],
                   total_s=record["total_s"], imbalance=record["imbalance"],
                   passed=passed, compare_message=message,
                   png_path=png_path if ok_png else None, png_message=png_message)

        if version != "serial" and serial_record is not None:
            speedup, efficiency, baseline = speedup_and_efficiency(
                serial_record, record, record["workers"])
            row.update(speedup=speedup, efficiency=efficiency, baseline=baseline)
        else:
            row.update(speedup=1.0, efficiency=1.0, baseline="serial")

        table.append(row)
        if not passed:
            return dict(ok=False, cancelled=False, runs=runs, table=table,
                        error=f"{version} does not match serial - see compare_message")

    return dict(ok=True, cancelled=False, runs=runs, table=table)


if __name__ == "__main__":
    print("Running a quick test-preset sequence (serial, block, cyclic, dynamic)...")
    summary = run_all(preset="test", width=None, height=None, max_iter=None,
                      workers=2, batch=8)
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"}, indent=2, default=str))
    if not summary["ok"]:
        print("\nFull stdout/stderr per version:")
        for version, result in summary["runs"].items():
            print(f"--- {version} ---")
            print("cmd:", " ".join(result["cmd"]))
            print("stdout:", result["stdout"][-1000:])
            print("stderr:", result["stderr"][-1000:])
