"""Tab 2 ("Color Lab") image processing — post-computation only.

Coloring happens strictly after the Mandelbrot computation finishes. It never
alters iteration counts and is never included in any timing or PASS/FAIL check.
"""
import os
import secrets
import subprocess

import matplotlib
matplotlib.use("Agg")
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, UnidentifiedImageError

import runner

REPO_ROOT = runner.REPO_ROOT
UPLOAD_DIR = os.path.join(REPO_ROOT, "webapp", "uploads")
GENERATED_DIR = os.path.join(REPO_ROOT, "webapp", "static", "generated")

ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
PALETTE_SIZE_RANGE = (4, 16)

SUNSET_RGB = [
    (14, 14, 16),
    (229, 96, 10),
    (255, 122, 26),
    (255, 148, 64),
    (245, 179, 1),
]
SUNSET_CMAP = LinearSegmentedColormap.from_list(
    "sunset",
    [(r / 255.0, g / 255.0, b / 255.0) for r, g, b in SUNSET_RGB],
)

TINT_COLORMAPS = {
    "mandelbrot": "magma",
    "inferno": "inferno",
    "viridis": "viridis",
    "sunset": None,
}


class UploadError(ValueError):
    """Raised when an uploaded image fails validation or decoding."""


def rgb_to_hex(rgb):
    """Convert an (r, g, b) tuple of 0..255 ints into a '#rrggbb' string."""
    if len(rgb) < 3:
        raise ValueError("RGB value must have 3 components.")
    r, g, b = (int(v) for v in rgb[:3])
    if not all(0 <= v <= 255 for v in (r, g, b)):
        raise ValueError(f"RGB components out of range 0..255: {(r, g, b)}")
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(hex_str):
    """Convert a '#rrggbb' (or 'rrggbb') string into an (r, g, b) tuple."""
    if not isinstance(hex_str, str):
        raise ValueError("Hex color must be a string.")
    s = hex_str.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"Invalid hex color: {hex_str!r}")
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError as exc:
        raise ValueError(f"Invalid hex color: {hex_str!r}") from exc


def _get_colormap(colormap_name):
    if colormap_name not in TINT_COLORMAPS:
        allowed = ", ".join(sorted(TINT_COLORMAPS))
        raise ValueError(f"Unknown colormap {colormap_name!r}. Choose from: {allowed}")
    spec = TINT_COLORMAPS[colormap_name]
    if spec is None:
        return SUNSET_CMAP
    if hasattr(matplotlib, "colormaps"):
        return matplotlib.colormaps[spec]
    return plt.get_cmap(spec)


def save_upload(file_storage):
    """Validate, sanitize, and save an uploaded image as a clean PNG.

    Checks extension and <= 5 MB size, verifies via PIL.Image, converts to RGB,
    re-saves with a random hex filename in webapp/uploads/, removes the temp
    file, and returns the absolute path. Raises UploadError on failure.
    """
    if file_storage is None or not getattr(file_storage, "filename", None):
        raise UploadError("No image file provided.")

    ext = os.path.splitext(file_storage.filename)[1].lower()
    if ext not in ALLOWED_EXT:
        allowed = ", ".join(sorted(ALLOWED_EXT))
        raise UploadError(f"Unsupported file type {ext!r}. Allowed: {allowed}")

    stream = file_storage.stream
    try:
        stream.seek(0)          # SpooledTemporaryFile only gained .seekable() in Python 3.11
    except (AttributeError, OSError):
        pass
    data = stream.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise UploadError("Uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise UploadError("File exceeds the 5 MB size limit.")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    tmp_path = os.path.join(UPLOAD_DIR, f"tmp_{secrets.token_hex(8)}{ext}")
    clean_path = os.path.join(UPLOAD_DIR, f"upload_{secrets.token_hex(8)}.png")

    try:
        with open(tmp_path, "wb") as fh:
            fh.write(data)

        try:
            with Image.open(tmp_path) as probe:
                probe.verify()
            with Image.open(tmp_path) as img:
                rgb_img = img.convert("RGB")
                rgb_img.save(clean_path, format="PNG")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
            if os.path.exists(clean_path):
                os.remove(clean_path)
            raise UploadError("Uploaded file is not a valid image.") from exc
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return os.path.abspath(clean_path)


def extract_palette(image_path, n_colors=8):
    """Extract a deduplicated palette of n_colors RGB tuples, sorted darkest-first."""
    lo, hi = PALETTE_SIZE_RANGE
    n_colors = max(lo, min(hi, int(n_colors)))

    with Image.open(image_path) as img:
        rgb = img.convert("RGB")
        rgb.thumbnail((200, 200))
        quantized = rgb.quantize(colors=n_colors, method=Image.MEDIANCUT)
        raw_palette = quantized.getpalette() or []
        used = quantized.getcolors(maxcolors=256) or []

    seen = set()
    colors = []
    for _count, idx in used:
        base = idx * 3
        if base + 2 < len(raw_palette):
            rgb_tuple = (
                int(raw_palette[base]),
                int(raw_palette[base + 1]),
                int(raw_palette[base + 2]),
            )
            if rgb_tuple not in seen:
                seen.add(rgb_tuple)
                colors.append(rgb_tuple)

    if not colors:
        colors = [(0, 0, 0)]

    colors.sort(key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
    return colors


def _find_or_compute_mandelbrot_array():
    """Return (host_path, container_rel_path) for the newest serial Mandelbrot .npy."""
    candidates = [
        (os.path.join(REPO_ROOT, "results", "web_serial.npy"), runner._posix("results", "web_serial.npy")),
        (os.path.join(REPO_ROOT, "results", "official_serial.npy"), runner._posix("results", "official_serial.npy")),
    ]
    existing = [(host, rel) for host, rel in candidates if os.path.exists(host)]
    if existing:
        # Prefer the most recently modified existing array (web_serial.npy when just run).
        return max(existing, key=lambda item: os.path.getmtime(item[0]))

    result = runner.run_one("serial", "test", None, None, None, 2, 8)
    if result.get("returncode") != 0:
        msg = (result.get("stderr") or result.get("stdout") or "unknown error").strip()
        raise RuntimeError(f"Could not generate fallback Mandelbrot array: {msg}")

    web_host = os.path.join(REPO_ROOT, "results", "web_serial.npy")
    web_rel = runner._posix("results", "web_serial.npy")
    if not os.path.exists(web_host):
        raise RuntimeError("Fallback serial run finished without producing results/web_serial.npy.")
    return web_host, web_rel


def recolor_mandelbrot_with_palette(palette):
    """Recolor the latest Mandelbrot .npy array with the given RGB palette.

    Renders the default 'before' PNG via src/common/render_png.py inside the
    cluster container, then maps log1p-normalized iteration counts through a
    LinearSegmentedColormap built from palette. Interior pixels (counts ==
    counts.max()) are forced to pure black (0, 0, 0).

    Returns (before_rel, after_rel) relative to webapp/static/.
    """
    if not palette:
        raise ValueError("Palette must contain at least one color.")

    rgb_list = []
    for item in palette:
        if isinstance(item, str):
            rgb_list.append(hex_to_rgb(item))
        else:
            r, g, b = (int(v) for v in item[:3])
            if not all(0 <= v <= 255 for v in (r, g, b)):
                raise ValueError(f"RGB components out of range 0..255: {(r, g, b)}")
            rgb_list.append((r, g, b))

    npy_host, npy_rel = _find_or_compute_mandelbrot_array()
    os.makedirs(GENERATED_DIR, exist_ok=True)
    token = secrets.token_hex(6)

    before_filename = f"colorlab_before_{token}.png"
    before_container = runner._posix("webapp", "static", "generated", before_filename)
    before_rel = runner._posix("generated", before_filename)

    inner = ["python3", "src/common/render_png.py", npy_rel, before_container]
    cmd = runner._wrap_for_node(inner)
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "render_png.py failed").strip()
        raise RuntimeError(f"Failed to render default Mandelbrot PNG: {msg}")

    counts = np.load(npy_host)
    top = counts.max()
    interior = counts == top

    shown = np.log1p(counts.astype(np.float64))
    shown[interior] = 0.0
    max_val = float(shown.max())
    norm = np.clip(shown / max_val, 0.0, 1.0) if max_val > 0.0 else np.zeros_like(shown)

    colors_arr = np.array(rgb_list, dtype=np.float64) / 255.0
    if len(colors_arr) == 1:
        colors_arr = np.vstack([colors_arr, colors_arr])
    cmap = LinearSegmentedColormap.from_list("user_palette", colors_arr)

    rgba = cmap(norm)
    rgb_img = (np.clip(rgba[:, :, :3], 0.0, 1.0) * 255.0).round().astype(np.uint8)
    rgb_img[interior] = (0, 0, 0)

    after_filename = f"colorlab_palette_{token}.png"
    after_host = os.path.join(GENERATED_DIR, after_filename)
    after_rel = runner._posix("generated", after_filename)
    Image.fromarray(rgb_img, mode="RGB").save(after_host, format="PNG")

    return before_rel, after_rel


def tint_image(image_path, colormap_name):
    """Apply a colormap tint filter to a grayscale version of the uploaded image.

    Returns the saved PNG path relative to webapp/static/.
    """
    cmap = _get_colormap(colormap_name)
    os.makedirs(GENERATED_DIR, exist_ok=True)

    with Image.open(image_path) as img:
        gray = np.asarray(img.convert("L"), dtype=np.float64) / 255.0

    rgba = cmap(np.clip(gray, 0.0, 1.0))
    rgb_img = (np.clip(rgba[:, :, :3], 0.0, 1.0) * 255.0).round().astype(np.uint8)

    token = secrets.token_hex(6)
    filename = f"colorlab_tint_{token}.png"
    out_host = os.path.join(GENERATED_DIR, filename)
    out_rel = runner._posix("generated", filename)
    Image.fromarray(rgb_img, mode="RGB").save(out_host, format="PNG")

    return out_rel
