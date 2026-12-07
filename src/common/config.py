"""Image settings shared by all versions, and the small helpers they all use."""
import json
import time

import numpy as np

# The official image from the TA: at least 2000 x 2000 and max_iter >= 1000.
# The region is a zoom where the set covers a large part of the picture.
PRESETS = {
    "official": dict(width=2000, height=2000, max_iter=1000,
                     x_min=-1.0, x_max=0.3, y_min=-0.15, y_max=0.95),
    # small images for fast tests only (NOT used for any reported number).
    # 300 x 203: the height is not divisible by 2, 3, 4 or 6 on purpose.
    "test": dict(width=300, height=203, max_iter=300,
                 x_min=-1.0, x_max=0.3, y_min=-0.15, y_max=0.95),
}


def add_image_args(parser):
    parser.add_argument("--preset", default="official", choices=sorted(PRESETS))
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--max-iter", type=int, dest="max_iter")
    parser.add_argument("--out", help="save the image as .npy (needed for the PASS test)")
    parser.add_argument("--json", help="append one result line (JSON) to this file")
    parser.add_argument("--run", type=int, default=1, help="run number, only used in the json line")
    return parser


def get_params(args):
    p = dict(PRESETS[args.preset])
    for name in ("width", "height", "max_iter"):
        value = getattr(args, name)
        if value is not None:
            p[name] = value
    if p["width"] <= 0 or p["height"] < 2 or p["max_iter"] <= 0:
        raise ValueError("width and max_iter must be > 0, and height must be >= 2")
    return p


def split_rows(height, n_parts):
    """Contiguous blocks. The first (height % n_parts) blocks get one extra row."""
    base, extra = divmod(height, n_parts)
    blocks = []
    start = 0
    for r in range(n_parts):
        count = base + (1 if r < extra else 0)
        blocks.append((start, count))
        start += count
    return blocks


def imbalance(busy_times):
    """max load / mean load. 1.0 is a perfect split, bigger is worse."""
    mean = sum(busy_times) / len(busy_times)
    return max(busy_times) / mean if mean > 0 else 1.0


def now():
    return time.perf_counter()


def empty_image(p):
    return np.zeros((p["height"], p["width"]), dtype=np.int32)


def save_image(path, image):
    np.save(path, image)


def append_json(path, record):
    """Add one result line to a .jsonl file (the benchmark script reads these)."""
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
