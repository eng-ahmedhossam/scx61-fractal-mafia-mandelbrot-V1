"""Turn a saved .npy image (iteration counts) into a colour PNG.

    python3 src/common/render_png.py results/official_serial.npy docs/screenshots/mandelbrot.png
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: render_png.py input.npy output.png")
    counts = np.load(sys.argv[1])
    top = counts.max()
    shown = np.log1p(counts.astype(float))
    shown[counts == top] = 0              # pixels inside the set are drawn black
    plt.imsave(sys.argv[2], shown, cmap="magma")
    print("wrote", sys.argv[2])


if __name__ == "__main__":
    main()
