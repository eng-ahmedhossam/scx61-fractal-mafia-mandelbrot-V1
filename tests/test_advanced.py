"""Tests for the advanced colouring (the pretrained model).

    python3 tests/test_advanced.py

The Lab conversion is always tested. The model part is skipped when torch is
not installed or when the weights have not been downloaded yet, so this test
never fails on a machine that only uses the rule-based mode.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from advanced import colorize_ai as ai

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


def main():
    # 1. Lab round trip: a colour must survive the conversion both ways
    rng = np.random.default_rng(3)
    rgb = rng.integers(0, 256, size=(20, 20, 3)).astype(np.uint8)
    back = ai.lab_to_rgb(ai.rgb_to_lab(rgb))
    worst = int(np.abs(back.astype(int) - rgb.astype(int)).max())
    check("lab round trip", worst <= 2, f"worst channel difference={worst}")

    # 2. black and white sit where they should on the L scale
    check("black is L=0", abs(float(ai.gray_to_l(np.zeros((4, 4))).mean())) < 1e-6)
    check("white is L=100",
          abs(float(ai.gray_to_l(np.full((4, 4), 255.0)).mean()) - 100.0) < 1e-3)

    # 3. a grey picture has no colour in it
    lab = ai.rgb_to_lab(np.full((4, 4, 3), 128, dtype=np.uint8))
    check("grey has no a or b", abs(float(lab[..., 1].mean())) < 1e-3 and
          abs(float(lab[..., 2].mean())) < 1e-3)

    # 4. the small helpers around the network
    ab = np.zeros((4, 4, 2), dtype=np.float32)
    ab[..., 0] = 3.0           # a small red cast everywhere
    ab[..., 1] = -2.0
    fixed = ai.white_balance(ab, strength=1.0, cap=5.0)
    check("white balance removes a small cast",
          abs(float(fixed[..., 0].mean())) < 1e-6 and abs(float(fixed[..., 1].mean())) < 1e-6,
          f"mean a,b after = {fixed[..., 0].mean():.3f},{fixed[..., 1].mean():.3f}")
    strong = np.zeros((4, 4, 2), dtype=np.float32)
    strong[..., 0] = 10.0      # a very strong cast, the cap has to hold
    capped = ai.white_balance(strong, strength=1.0, cap=5.0)
    check("white balance is capped", abs(float(capped[..., 0].mean()) - 5.0) < 1e-6,
          f"mean a after = {float(capped[..., 0].mean()):.3f}")
    check("saturation pushes a and b", abs(float(ai.boost_saturation(ab, 1.5)[..., 1].mean() + 3.0)) < 1e-6)

    # 5. 16 bit and RGBA inputs are accepted and give the same picture
    small = np.zeros((24, 32), dtype=np.uint8)
    small[:12] = 210
    small[12:] = 90
    sixteen = (small.astype(np.uint16) * 257)
    check("16 bit normalised", np.allclose(ai.normalise(sixteen), small, atol=1.0))
    rgba = np.dstack([small, small, small, np.full_like(small, 128)])
    check("rgba normalised", np.allclose(ai.normalise(rgba), small, atol=1.0))

    # 6. the model itself, when it is available
    try:
        import torch  # noqa: F401
    except ImportError:
        print("SKIP  model test: torch is not installed")
        report()
        return
    if not os.path.exists(ai.model_path()):
        print(f"SKIP  model test: {ai.MODEL_NAME} is not downloaded yet")
        report()
        return

    height, width = 60, 80
    gray = np.zeros((height, width), dtype=np.uint8)
    gray[:30] = 200           # bright sky
    gray[30:] = 90            # darker ground
    out = ai.colorize_ai(gray)
    check("model output shape", out.shape == (height, width, 3), str(out.shape))
    check("model output type", out.dtype == np.uint8, str(out.dtype))
    lab = ai.rgb_to_lab(out)
    check("model gives some colour", float(np.abs(lab[..., 1:]).mean()) > 1.0,
          f"mean |a|,|b| = {float(np.abs(lab[..., 1:]).mean()):.2f}")
    light = ai.gray_to_l(gray)
    check("model keeps the original light",
          float(np.abs(lab[..., 0] - light).mean()) < 1.0,
          f"mean light difference = {float(np.abs(lab[..., 0] - light).mean()):.2f}")

    out16 = ai.colorize_ai((gray.astype(np.uint16) * 257))
    check("16 bit picture gives the same result",
          int(np.abs(out16.astype(int) - out.astype(int)).max()) <= 1,
          f"worst difference = {int(np.abs(out16.astype(int) - out.astype(int)).max())}")

    report()


def report():
    print()
    if FAILED:
        print(f"RESULT: FAIL ({len(FAILED)} of {CHECKS} checks)")
        sys.exit(1)
    print(f"RESULT: PASS ({CHECKS} of {CHECKS} checks)")


if __name__ == "__main__":
    main()
