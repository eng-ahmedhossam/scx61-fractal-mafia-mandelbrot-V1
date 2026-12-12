"""Tests for the rule-based colouring. No MPI and no display needed.

    python3 tests/test_colorize.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from common import colorize as cz

FAILED = []
CHECKS = 0


def check(name, condition, detail=""):
    global CHECKS
    CHECKS += 1
    if condition:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}   {detail}")
        FAILED.append(name)


def landscape(width=160, height=120, seed=7):
    """A small fake photo: smooth sky on top, a cloud, busy grass below."""
    rng = np.random.default_rng(seed)
    sky_rows = int(height * 0.5)
    img = np.zeros((height, width), dtype=np.float32)
    for row in range(sky_rows):
        img[row] = 190 - 20 * row / max(sky_rows - 1, 1)
    # one cloud: a bright soft blob in the sky
    yy, xx = np.mgrid[0:sky_rows, 0:width]
    blob = ((yy - sky_rows * 0.35) ** 2 / 90.0 + (xx - width * 0.7) ** 2 / 400.0)
    img[:sky_rows] = np.where(blob < 1.0, 248.0, img[:sky_rows])
    # grass: mid dark and full of texture
    img[sky_rows:] = 105 + rng.normal(0, 26, size=(height - sky_rows, width))
    return np.clip(img, 0, 255).astype(np.uint8)


def dusk_lake(width=160, height=120, seed=11):
    """A dark picture: almost black sky at the top, a bright cloud, smooth water.

    Nothing is busy anywhere, so the sky and the water look alike and the
    horizon has to come from the brightness profile.
    """
    rng = np.random.default_rng(seed)
    horizon = int(height * 0.55)
    img = np.zeros((height, width), dtype=np.float32)
    for row in range(horizon):
        img[row] = 25 + 100 * (row / max(horizon - 1, 1)) ** 2
    yy, xx = np.mgrid[0:horizon, 0:width]
    cloud = np.exp(-(((yy - horizon * 0.45) ** 2) / 60.0 +
                     ((xx - width * 0.5) ** 2) / 900.0))
    img[:horizon] += 70.0 * cloud
    img[:horizon] += rng.normal(0, 1.5, size=(horizon, width))
    # water: smooth, about as bright as the sky just above it, darker downwards
    for row in range(horizon, height):
        img[row] = 100 - 80 * (row - horizon) / max(height - horizon - 1, 1)
    img[horizon:] += rng.normal(0, 1.0, size=(height - horizon, width))
    return np.clip(img, 0, 255).astype(np.uint8)


def dark_foreground(width=160, height=120, seed=13):
    """Bright sky, then a dark smooth silhouette: that is ground, not water."""
    rng = np.random.default_rng(seed)
    horizon = int(height * 0.5)
    img = np.zeros((height, width), dtype=np.float32)
    img[:horizon] = 185 + rng.normal(0, 1.2, size=(horizon, width))
    img[horizon:] = 45 + rng.normal(0, 1.2, size=(height - horizon, width))
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    img = landscape()

    # 1. the horizon lands where the sky really ends
    gray = cz.to_gray(img)
    ctx = cz.analyze(gray)
    check("horizon found", abs(ctx["horizon"] - 60) <= 4, f"horizon={ctx['horizon']}")

    # 2. sky turns blue, grass turns green
    out = cz.colorize(img)
    sky = out[:55].reshape(-1, 3).mean(axis=0)
    grass = out[70:].reshape(-1, 3).mean(axis=0)
    check("sky is blue", sky[2] > sky[0] + 20, f"sky mean RGB={sky.round(1)}")
    check("grass is green", grass[1] > grass[0] + 10 and grass[1] > grass[2] + 10,
          f"grass mean RGB={grass.round(1)}")

    # 3. the cloud comes out brighter than the sky around it
    summary = cz.regions_summary(img)
    check("cloud found", summary["cloud"] > 200, f"cloud pixels={summary['cloud']}")
    bright_sky = out[5:25, 95:125].reshape(-1, 3).mean()
    plain_sky = out[5:25, 5:35].reshape(-1, 3).mean()
    check("cloud brighter than sky", bright_sky > plain_sky + 5,
          f"cloud={bright_sky:.1f} sky={plain_sky:.1f}")

    # 4. detail is kept: a darker pixel stays darker inside the same region
    flat = np.full((40, 40), 100, dtype=np.uint8)
    darker = cz.colorize(flat)
    flat2 = np.full((40, 40), 200, dtype=np.uint8)
    lighter = cz.colorize(flat2)
    check("detail kept", darker.mean() < lighter.mean(),
          f"{darker.mean():.1f} vs {lighter.mean():.1f}")

    # 5. shape and type are preserved, colour input works too
    check("shape kept", out.shape == (img.shape[0], img.shape[1], 3), str(out.shape))
    check("dtype kept", out.dtype == np.uint8, str(out.dtype))
    rgb_in = np.dstack([img, img, img])
    check("colour input accepted", cz.colorize(rgb_in).shape == out.shape)
    check("colour input matches gray input",
          np.array_equal(cz.colorize(rgb_in), out))

    # 6. specks are cleaned up before colouring
    noisy = np.full((60, 60), 150, dtype=np.uint8)
    noisy[10, 10] = 0
    noisy[20, 30] = 255
    cleaned = cz.restore_specks(cz.to_gray(noisy))
    check("specks removed", cleaned[10, 10] > 100 and cleaned[20, 30] < 200,
          f"{cleaned[10, 10]:.0f} {cleaned[20, 30]:.0f}")

    # 7. a flat picture does not crash and gives one region
    flat_out = cz.colorize(np.full((30, 30), 240, dtype=np.uint8))
    check("flat picture ok", flat_out.shape == (30, 30, 3) and flat_out.max() <= 255)

    # 8. bad parameters are refused
    try:
        cz.validate_params(dict(texture_window=4))
        check("bad window refused", False, "no error")
    except ValueError:
        check("bad window refused", True)
    try:
        cz.validate_params(dict(detail_min=2.0))
        check("bad detail_min refused", False, "no error")
    except ValueError:
        check("bad detail_min refused", True)

    # 9. a dark sky is still sky, and the water under it is water
    lake = dusk_lake()
    lake_gray = cz.to_gray(lake)
    lake_ctx = cz.analyze(lake_gray)
    lake_horizon = lake_ctx["horizon"]
    check("dark sky horizon found", abs(lake_horizon - 66) <= 5,
          f"horizon={lake_horizon}")
    lake_summary = cz.regions_summary(lake)
    check("dark sky counted as sky", lake_summary["sky"] > 2000,
          f"sky pixels={lake_summary['sky']}")
    check("water found under the dark sky", lake_summary["water"] > 2000,
          f"water pixels={lake_summary['water']}")
    lake_out = cz.colorize(lake)
    top = lake_out[:30].reshape(-1, 3).mean(axis=0)
    check("dark sky is blue", top[2] > top[0] + 15, f"top mean RGB={top.round(1)}")
    water = lake_out[lake_ctx["water_start"] + 2:lake_ctx["water_end"] - 2]
    water_mean = water.reshape(-1, 3).mean(axis=0)
    check("water is blue", water_mean[2] > water_mean[0] + 15,
          f"water mean RGB={water_mean.round(1)}")
    check("water starts under the horizon",
          lake_ctx["water_start"] >= lake_horizon,
          f"water_start={lake_ctx['water_start']} horizon={lake_horizon}")

    # 10. a dark silhouette is not water, and the bright picture keeps no water
    dark = dark_foreground()
    dark_summary = cz.regions_summary(dark)
    check("dark foreground is not water", dark_summary["water"] == 0,
          f"water pixels={dark_summary['water']}")
    check("bright picture has no water", summary["water"] == 0,
          f"water pixels={summary['water']}")

    # 11. the serial answer is exactly the row-by-row answer the MPI version makes
    rows = np.stack([cz.colorize_row(r, cz.to_gray(lake), lake_ctx)
                     for r in range(lake.shape[0])])
    check("serial equals row by row", np.array_equal(rows, lake_out))

    print()
    if FAILED:
        print(f"RESULT: FAIL ({len(FAILED)} of {CHECKS} checks)")
        sys.exit(1)
    print(f"RESULT: PASS ({CHECKS} of {CHECKS} checks)")


if __name__ == "__main__":
    main()
