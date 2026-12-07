"""Serial Mandelbrot: one process, one loop over the rows. This is the oracle."""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common import config
from common.row_function import mandelbrot_row


def main():
    parser = config.add_image_args(argparse.ArgumentParser())
    args = parser.parse_args()
    p = config.get_params(args)

    image = config.empty_image(p)
    t0 = config.now()
    for row in range(p["height"]):
        image[row] = mandelbrot_row(row, p)
    total = config.now() - t0

    print(f"serial: {p['width']}x{p['height']} max_iter={p['max_iter']} "
          f"time={total:.3f}s")
    if args.out:
        config.save_image(args.out, image)
    if args.json:
        config.append_json(args.json, dict(
            version="serial", ranks=1, workers=1, batch=0, run=args.run,
            preset=args.preset, total_s=total, busy_s=[total], imbalance=1.0))


if __name__ == "__main__":
    main()
