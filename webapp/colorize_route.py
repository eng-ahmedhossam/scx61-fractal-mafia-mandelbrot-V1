"""The colouring page for black and white photos.

The page uses the pretrained colouring model (src/advanced/colorize_ai.py). Our
own rules (src/common/colorize.py) are the fallback: when torch or the model is
not available, the page says so and colours the picture with the rules instead,
so the feature never breaks.

It is a Flask blueprint so the whole feature is one file plus one template.
Two lines in webapp/app.py switch it on:

    from colorize_route import colorize_bp
    app.register_blueprint(colorize_bp, url_prefix="/colorize")
"""
import io
import os
import secrets
import sys
import time

import numpy as np
from flask import Blueprint, jsonify, render_template, request, send_from_directory
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
from common import colorize as cz

UPLOAD_DIR = os.path.join(REPO_ROOT, "webapp", "uploads")
GENERATED_DIR = os.path.join(REPO_ROOT, "webapp", "static", "generated")
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".webp")

colorize_bp = Blueprint("colorize", __name__, template_folder="templates")


def advanced_ready():
    """Is the pretrained model usable here? Returns (ready, reason)."""
    try:
        import torch  # noqa: F401
    except ImportError:
        return False, ("torch is not installed, run: "
                       "pip install -r webapp/requirements-advanced.txt")
    return True, ""


def _save_upload(file_storage):
    """Store the upload under a random name and return the host path."""
    name = (file_storage.filename or "").lower()
    ext = os.path.splitext(name)[1]
    if ext not in ALLOWED_EXT:
        raise ValueError("Please upload a PNG, JPG, BMP or WEBP picture.")
    data = file_storage.stream.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("The picture is bigger than 5 MB.")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    path = os.path.join(UPLOAD_DIR, f"bw_{secrets.token_hex(8)}{ext}")
    with open(path, "wb") as f:
        f.write(data)
    return path


def _form_float(form, name, low, high, default):
    raw = form.get(name, "").strip()
    value = float(raw) if raw else default
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value


@colorize_bp.route("/")
def index():
    ready, reason = advanced_ready()
    return render_template("colorize.html", advanced=ready, reason=reason)


@colorize_bp.route("/status")
def status():
    ready, reason = advanced_ready()
    return jsonify(advanced=ready, reason=reason)


@colorize_bp.route("/run", methods=["POST"])
def run():
    upload = request.files.get("image")
    if upload is None or not upload.filename:
        return jsonify(error="Choose a black and white picture first."), 400

    try:
        sky_min = _form_float(request.form, "sky_min_brightness", 40, 240,
                              cz.DEFAULTS["sky_min_brightness"])
        grass_tex = _form_float(request.form, "grass_min_texture", 1, 80,
                                cz.DEFAULTS["grass_min_texture"])
        detail_min = _form_float(request.form, "detail_min", 0.2, 1.0,
                                 cz.DEFAULTS["detail_min"])
        params = dict(sky_min_brightness=sky_min, grass_min_texture=grass_tex,
                      detail_min=detail_min)
        cz.validate_params(params)
        restore = request.form.get("restore") == "1"
        mode = request.form.get("mode", "ai")
        if mode not in ("ai", "rules"):
            raise ValueError("unknown colouring mode")
        path = _save_upload(upload)
    except (ValueError, OSError) as exc:
        return jsonify(error=str(exc)), 400

    try:
        with Image.open(path) as img:
            gray = np.array(img.convert("L"))
    except (OSError, ValueError):
        return jsonify(error="That file is not a readable picture."), 400

    fallback = ""
    coloured = None
    started = time.perf_counter()
    if mode == "ai":
        try:
            from advanced import colorize_ai as ai
            source = gray
            if restore:
                source = np.rint(cz.restore_specks(cz.to_gray(gray))).astype(np.uint8)
            coloured = ai.colorize_ai(source)
        except ImportError:
            mode = "rules"
            fallback = ("the pretrained model is not installed here, so the "
                        "built-in rules coloured the picture")
        except Exception as exc:
            mode = "rules"
            fallback = f"the pretrained model could not run ({exc}), so the built-in rules did it"
    if coloured is None:
        mode = "rules"
        coloured = cz.colorize(gray, params=params, restore=restore)
        regions = cz.regions_summary(gray, params=params)
    else:
        regions = dict(sky=0, cloud=0, water=0, grass=0, ground=0,
                       horizon=0, height=int(gray.shape[0]))
    seconds = time.perf_counter() - started

    os.makedirs(GENERATED_DIR, exist_ok=True)
    stem = secrets.token_hex(6)
    before_name = f"bw_before_{stem}.png"
    after_name = f"bw_after_{stem}.png"
    Image.fromarray(gray).save(os.path.join(GENERATED_DIR, before_name))
    Image.fromarray(coloured).save(os.path.join(GENERATED_DIR, after_name))

    return jsonify(
        mode=mode,
        fallback=fallback,
        before_url=f"/static/generated/{before_name}",
        after_url=f"/static/generated/{after_name}",
        seconds=round(seconds, 3),
        horizon=regions["horizon"],
        height=regions["height"],
        regions={k: regions[k] for k in ("sky", "cloud", "water", "grass", "ground")},
    )


@colorize_bp.route("/uploads/<path:filename>")
def uploads(filename):
    return send_from_directory(UPLOAD_DIR, filename)
