"""Flask app for Tab 1 "Official comparison" and Tab 2 "Color Lab". Binds to 127.0.0.1 only.

One run at a time: a background thread executes runner.run_all() while
/status is polled every 2s by app.js. /run refuses a second run while one
is in progress (409). Never fakes a PASS: any real failure is shown as-is.
"""
import csv
import io
import os
import threading

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory

import colorlab
import runner
from colorize_route import colorize_bp

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = colorlab.MAX_UPLOAD_BYTES + 1024 * 1024
app.register_blueprint(colorize_bp, url_prefix="/colorize")


class ColorLabState:
    """Thread-safe holder for the last uploaded image in Tab 2 Color Lab."""

    def __init__(self):
        self.lock = threading.Lock()
        self.upload_path = None

    def set_upload(self, path):
        with self.lock:
            self.upload_path = path

    def get_upload(self):
        with self.lock:
            return self.upload_path


colorlab_state = ColorLabState()


class RunState:
    """Holds everything about the current / last run. One instance, one lock."""

    def __init__(self):
        self.lock = threading.Lock()
        self.status = "idle"          # idle | running | done | error
        self.log_lines = []           # short text lines for the UI to show live
        self.table = []               # the last completed result table
        self.error = None
        self.cancel_event = threading.Event()
        self.thread = None

    def reset_for_new_run(self):
        self.status = "running"
        self.log_lines = []
        self.table = []
        self.error = None
        self.cancel_event = threading.Event()

    def add_log(self, text):
        with self.lock:
            self.log_lines.append(text)

    def snapshot(self):
        with self.lock:
            return dict(status=self.status, log_lines=list(self.log_lines),
                        table=list(self.table), error=self.error)


state = RunState()


def _on_step(version, result):
    """Called by runner.run_all() after each version finishes."""
    first_line = (result["stdout"].strip().splitlines() or [""])[-1]
    state.add_log(f"{version}: exit={result['returncode']}  {first_line}")


def _background_run(preset, width, height, max_iter, workers, batch):
    try:
        summary = runner.run_all(preset, width, height, max_iter, workers, batch,
                                 cancel_event=state.cancel_event, on_step=_on_step)
    except Exception as exc:                      # never crash the thread silently
        with state.lock:
            state.status = "error"
            state.error = str(exc)
        return

    with state.lock:
        if summary.get("cancelled"):
            state.status = "idle"
            state.error = "cancelled by user"
        elif summary["ok"]:
            state.status = "done"
            state.table = summary["table"]
        else:
            state.status = "error"
            state.error = summary.get("error", "unknown failure")
            state.table = summary.get("table", [])   # whatever rows completed before the failure


def _parse_optional_int(form, name):
    value = form.get(name, "").strip()
    return int(value) if value else None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/run", methods=["POST"])
def run():
    with state.lock:
        if state.status == "running":
            return jsonify(error="a run is already in progress"), 409

    preset = request.form.get("preset", "official")
    try:
        width = _parse_optional_int(request.form, "width")
        height = _parse_optional_int(request.form, "height")
        max_iter = _parse_optional_int(request.form, "max_iter")
        workers = int(request.form.get("workers", "2"))
        batch = int(request.form.get("batch", "8"))
        runner.validate_params(preset, width, height, max_iter, workers, batch)
    except (ValueError, runner.BadParams) as exc:
        return jsonify(error=str(exc)), 400

    state.reset_for_new_run()
    state.thread = threading.Thread(
        target=_background_run, args=(preset, width, height, max_iter, workers, batch),
        daemon=True)
    state.thread.start()
    return jsonify(status="started")


@app.route("/status")
def status():
    return jsonify(state.snapshot())


@app.route("/cancel", methods=["POST"])
def cancel():
    with state.lock:
        if state.status != "running":
            return jsonify(error="nothing is running"), 409
        state.cancel_event.set()
    return jsonify(status="cancelling")


@app.route("/download/csv")
def download_csv():
    snapshot = state.snapshot()
    if snapshot["status"] != "done" or not snapshot["table"]:
        return jsonify(error="no completed run to download yet"), 400

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["version", "workers", "ranks", "time_s", "speedup",
                     "efficiency", "imbalance", "baseline", "pass"])
    for row in snapshot["table"]:
        writer.writerow([row["version"], row["workers"], row["ranks"],
                         f"{row['total_s']:.4f}", f"{row.get('speedup', 1.0):.3f}",
                         f"{row.get('efficiency', 1.0):.3f}", f"{row['imbalance']:.3f}",
                         row.get("baseline", "serial"), "PASS" if row["passed"] else "FAIL"])

    mem = io.BytesIO(buffer.getvalue().encode("utf-8"))
    return send_file(mem, mimetype="text/csv", as_attachment=True,
                     download_name="fractal_mafia_results.csv")


@app.errorhandler(413)
def handle_too_large(_exc):
    return jsonify(error="File exceeds the 5 MB size limit."), 413


# ---- Tab 2: Color Lab (post-computation only, never timed or graded) ----

@app.route("/colorlab/upload", methods=["POST"])
def colorlab_upload():
    file_storage = request.files.get("image")
    try:
        palette_size = int(request.form.get("palette_size", "8"))
    except ValueError:
        return jsonify(error="palette_size must be an integer."), 400

    try:
        upload_path = colorlab.save_upload(file_storage)
        palette_rgb = colorlab.extract_palette(upload_path, n_colors=palette_size)
    except (colorlab.UploadError, ValueError) as exc:
        return jsonify(error=str(exc)), 400

    colorlab_state.set_upload(upload_path)
    filename = os.path.basename(upload_path)
    return jsonify(
        upload_url=f"/colorlab/uploads/{filename}",
        palette=[colorlab.rgb_to_hex(rgb) for rgb in palette_rgb],
    )


@app.route("/colorlab/palette", methods=["POST"])
def colorlab_palette():
    upload_path = colorlab_state.get_upload()
    if not upload_path or not os.path.exists(upload_path):
        return jsonify(error="Please upload an image first."), 400

    payload = request.get_json(silent=True) or {}
    try:
        palette_size = int(payload.get("palette_size", 8))
        palette_rgb = colorlab.extract_palette(upload_path, n_colors=palette_size)
    except (ValueError, OSError) as exc:
        return jsonify(error=str(exc)), 400

    return jsonify(palette=[colorlab.rgb_to_hex(rgb) for rgb in palette_rgb])


@app.route("/colorlab/apply_palette", methods=["POST"])
def colorlab_apply_palette():
    payload = request.get_json(silent=True) or {}
    hex_palette = payload.get("palette")
    if not isinstance(hex_palette, list) or not hex_palette:
        return jsonify(error="Please extract a color palette from an uploaded image first."), 400

    try:
        rgb_palette = [colorlab.hex_to_rgb(c) for c in hex_palette]
    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    try:
        before_rel, after_rel = colorlab.recolor_mandelbrot_with_palette(rgb_palette)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 500

    return jsonify(before_url=f"/static/{before_rel}", after_url=f"/static/{after_rel}")


@app.route("/colorlab/tint", methods=["POST"])
def colorlab_tint():
    upload_path = colorlab_state.get_upload()
    if not upload_path or not os.path.exists(upload_path):
        return jsonify(error="Please upload an image first."), 400

    payload = request.get_json(silent=True) or {}
    colormap = payload.get("colormap", "mandelbrot")
    try:
        after_rel = colorlab.tint_image(upload_path, colormap)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 500

    filename = os.path.basename(upload_path)
    return jsonify(
        before_url=f"/colorlab/uploads/{filename}",
        after_url=f"/static/{after_rel}",
    )


@app.route("/colorlab/uploads/<path:filename>")
def colorlab_uploads(filename):
    return send_from_directory(colorlab.UPLOAD_DIR, filename)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)