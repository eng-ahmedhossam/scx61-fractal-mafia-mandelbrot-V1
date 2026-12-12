"""Rule-based colouring for black and white photos.

No AI model and no training: the picture is divided into a few regions with
simple rules on brightness and local texture, then every region gets a colour
that follows the original gray value, so the details stay visible.

    sky    the smooth band that starts at the top of the picture
    cloud  the brightest spots inside the sky
    water  the big smooth area under the horizon that mirrors the sky
    grass  the lower part where the picture is busy (high texture)
    ground everything else, a warm earthy tone

A dark picture is not a problem: the sky is compared with the brightness of the
top of the same picture, so a dusk sky still counts as sky. Water is only water
if it is smooth and as bright as the sky above it, because it reflects it, so a
dark silhouette under the horizon stays ground.

The same row function is used by the serial call, by the MPI version in
src/distributed/colorize_mpi.py and by the web page, so the three always agree.
"""
import numpy as np

GROUND, SKY, CLOUD, GRASS, WATER = 0, 1, 2, 3, 4

DEFAULTS = dict(
    texture_window=9,          # odd number, side of the square used for texture
    sky_max_row_ratio=0.65,    # the sky can only be in the top part of the picture
    sky_min_brightness=120.0,
    sky_max_texture=22.0,
    sky_dark_tolerance=45.0,   # how much darker than the top the sky may still be
    sky_floor_min=10.0,        # never go under this when the picture is dark
    cloud_delta=18.0,          # how much brighter than the sky a cloud must be
    grass_min_texture=16.0,
    grass_max_brightness=170.0,
    water_max_texture=10.0,    # water is smoother than grass
    water_sky_delta=45.0,      # water is about as bright as the sky it mirrors
    water_min_height_ratio=0.08,
    water_skip_rows=0.05,      # how far under the horizon the shore may be
    sky_edge_min=6.0,          # a drop this big in brightness is the waterline
    detail_min=0.55,           # how dark a colour can get; keeps the detail
)

PALETTE = {
    "sky": (110, 165, 215),
    "cloud": (245, 246, 250),
    "water": (74, 120, 165),
    "grass": (78, 140, 78),
    "ground": (168, 138, 104),
}


def validate_params(params=None):
    p = dict(DEFAULTS)
    p.update(params or {})
    w = int(p["texture_window"])
    if w < 3 or w % 2 == 0:
        raise ValueError("texture_window must be an odd number >= 3")
    for name in ("sky_max_row_ratio", "detail_min", "water_min_height_ratio",
                 "water_skip_rows"):
        if not 0.0 < float(p[name]) <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1")
    for name in ("sky_min_brightness", "sky_max_texture", "sky_dark_tolerance",
                 "sky_floor_min", "cloud_delta", "grass_min_texture",
                 "grass_max_brightness", "water_max_texture", "water_sky_delta",
                 "sky_edge_min"):
        if float(p[name]) < 0:
            raise ValueError(f"{name} must not be negative")
    return p


def to_gray(image):
    """Accept HxW or HxWx3 uint8 and return a float32 HxW gray picture."""
    a = np.asarray(image)
    if a.ndim == 3:
        a = a[:, :, :3].astype(np.float32)
        a = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    elif a.ndim == 2:
        a = a.astype(np.float32)
    else:
        raise ValueError("image must be HxW or HxWx3")
    if a.size == 0:
        raise ValueError("image is empty")
    return a


def _box_sum(a, k):
    """Sum over a k x k square around every pixel, edges copied."""
    pad = k // 2
    p = np.pad(a, ((pad, k - 1 - pad), (pad, k - 1 - pad)), mode="edge")
    s = p.cumsum(0).cumsum(1)
    s = np.pad(s, ((1, 0), (1, 0)))
    return s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k]


def local_texture(gray, window=9):
    """Standard deviation inside a window: high where the picture is busy."""
    k = int(window)
    mean = _box_sum(gray, k) / (k * k)
    mean_sq = _box_sum(gray * gray, k) / (k * k)
    return np.sqrt(np.maximum(mean_sq - mean * mean, 0.0))


def _median_along_rows(values, k=5):
    """Median of a few neighbouring rows, so one scratch cannot fake a horizon."""
    pad = k // 2
    padded = np.pad(values, (pad, pad), mode="edge")
    windows = np.stack([padded[i:i + values.size] for i in range(k)], axis=0)
    return np.median(windows, axis=0)


def _find_water(row_bright, row_tex, horizon, height, p):
    """The smooth area under the horizon that is about as bright as the sky.

    Water mirrors the sky, so right under the horizon it is almost as bright as
    the sky above it. A dark silhouette is not bright at all, so it is skipped
    and stays ground. The shore itself is busy, so a few rows are allowed to be
    busy before the water starts.
    """
    none = (horizon, horizon)
    if horizon <= 0 or horizon >= height:
        return none
    sky_above = float(row_bright[max(0, horizon - 5):horizon].mean())
    skip = max(1, int(round(height * p["water_skip_rows"])))
    start = None
    for row in range(horizon, min(height, horizon + skip)):
        if row_tex[row] <= p["water_max_texture"]:
            start = row
            break
    if start is None:
        return none
    below = float(row_bright[start:start + 5].mean())
    if abs(below - sky_above) > p["water_sky_delta"]:
        return none
    end = start
    while end < height and row_tex[end] <= p["water_max_texture"]:
        end += 1
    if end - start < max(4, int(round(height * p["water_min_height_ratio"]))):
        return none
    return start, end


def analyze(gray, params=None):
    """Work out the horizon and the texture map once, before the rows are coloured."""
    p = validate_params(params)
    h, w = gray.shape
    tex = local_texture(gray, p["texture_window"])
    tex = _box_sum(tex, 3) / 9.0     # smooth the map, so one noisy pixel cannot flip a region
    # a thin scratch makes one row much darker than its neighbours, so the
    # horizon is decided on the median of five rows, not on a single row
    row_bright = _median_along_rows(gray.mean(axis=1))
    row_tex = _median_along_rows(tex.mean(axis=1))

    # a fixed brightness test fails on a dusk or night picture, so the sky is
    # also compared with the top of the same picture: if the top is dark, the
    # whole sky of that picture is dark, and it still has to count as sky
    top = row_bright[:max(3, int(round(h * 0.05)))].mean()
    floor = min(p["sky_min_brightness"],
                max(top - p["sky_dark_tolerance"], p["sky_floor_min"]))

    limit = max(1, int(round(h * p["sky_max_row_ratio"])))
    horizon = 0
    while horizon < limit:
        if row_bright[horizon] < floor:
            break
        if row_tex[horizon] > p["sky_max_texture"]:
            break
        horizon += 1

    # a lake without a shore is smooth from the sky into the water, so nothing
    # busy stopped the sky above. The sky is brightest just above the water,
    # so the waterline is the biggest drop in brightness.
    if horizon >= limit and horizon > 2:
        drops = row_bright[1:horizon] - row_bright[2:horizon + 1]
        if drops.size and drops.max() >= p["sky_edge_min"]:
            horizon = int(np.argmax(drops)) + 2

    sky_mean = float(gray[:horizon].mean()) if horizon else 0.0
    water_start, water_end = _find_water(row_bright, row_tex, horizon, h, p)
    return dict(horizon=horizon, water_start=water_start, water_end=water_end,
                sky_mean=sky_mean, texture=tex, params=p)


def classify_row(row, gray, ctx):
    """Region label for every pixel of one row."""
    p = ctx["params"]
    bright = gray[row]
    labels = np.full(bright.shape, GROUND, dtype=np.int8)
    if row < ctx["horizon"]:
        labels[:] = SKY
        labels[bright >= ctx["sky_mean"] + p["cloud_delta"]] = CLOUD
    elif ctx["water_start"] <= row < ctx["water_end"]:
        labels[:] = WATER
    else:
        grass = (ctx["texture"][row] >= p["grass_min_texture"]) & \
                (bright <= p["grass_max_brightness"])
        labels[grass] = GRASS
    return labels


def colorize_row(row, gray, ctx, palette=None):
    """Colour one row: the colour of its region, shaded by the original gray value."""
    pal = palette or PALETTE
    p = ctx["params"]
    labels = classify_row(row, gray, ctx)
    shade = p["detail_min"] + (1.0 - p["detail_min"]) * (gray[row] / 255.0)
    out = np.empty((gray.shape[1], 3), dtype=np.float32)
    for label, colour in ((GROUND, pal["ground"]), (SKY, pal["sky"]),
                          (CLOUD, pal["cloud"]), (GRASS, pal["grass"]),
                          (WATER, pal["water"])):
        mask = labels == label
        if mask.any():
            out[mask] = np.asarray(colour, dtype=np.float32) * shade[mask][:, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def _median_filter(a, k=3):
    """Median of the k x k square around every pixel, edges copied."""
    pad = k // 2
    p = np.pad(a, ((pad, pad), (pad, pad)), mode="edge")
    h, w = a.shape
    stack = np.stack([p[dy:dy + h, dx:dx + w]
                      for dy in range(k) for dx in range(k)], axis=0)
    return np.median(stack, axis=0)


def restore_specks(gray, threshold=45.0, window=3):
    """Take out dust and thin scratches before colouring an old photo.

    The median of the square around a pixel ignores a thin line or a single
    bright speck, so any pixel that is further than `threshold` from that median
    is replaced by it. Everything else stays exactly as it was, so the real
    detail of the picture is not touched.
    """
    med = _median_filter(gray, int(window))
    out = gray.copy()
    diff = np.abs(gray - med)
    out[diff > threshold] = med[diff > threshold]
    return out


def colorize(image, params=None, palette=None, restore=False):
    """Colour a whole black and white picture. Returns a HxWx3 uint8 array."""
    gray = to_gray(image)
    if restore:
        gray = restore_specks(gray)
    ctx = analyze(gray, params)
    out = np.empty((gray.shape[0], gray.shape[1], 3), dtype=np.uint8)
    for row in range(gray.shape[0]):
        out[row] = colorize_row(row, gray, ctx, palette)
    return out


def regions_summary(image, params=None):
    """How many pixels went to each region, for the web page and the docs."""
    gray = to_gray(image)
    ctx = analyze(gray, params)
    counts = {name: 0 for name in ("sky", "cloud", "water", "grass", "ground")}
    names = {SKY: "sky", CLOUD: "cloud", GRASS: "grass", GROUND: "ground",
             WATER: "water"}
    for row in range(gray.shape[0]):
        labels = classify_row(row, gray, ctx)
        for label, count in zip(*np.unique(labels, return_counts=True)):
            counts[names[int(label)]] += int(count)
    return dict(counts, horizon=ctx["horizon"], water_start=ctx["water_start"],
                water_end=ctx["water_end"], height=int(gray.shape[0]))
