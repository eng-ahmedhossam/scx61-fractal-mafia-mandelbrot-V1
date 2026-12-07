"""The ONE function that computes Mandelbrot pixels.

Serial, block, cyclic and dynamic all import it. No version has its own formula,
so any time difference comes from how rows are shared, not from the maths.
Only integers come out (iteration counts), so outputs can be compared exactly.
"""
import numpy as np


def mandelbrot_row(row, p):
    """Return the iteration count of every pixel in image row `row` (int32 array).

    p is the parameter dict from config.get_params().
    A pixel that never escapes gets max_iter. Escape means x*x + y*y > 4.
    """
    width, height, max_iter = p["width"], p["height"], p["max_iter"]

    # row 0 is the top of the image
    ci_value = p["y_max"] - row * (p["y_max"] - p["y_min"]) / (height - 1)
    cr = np.linspace(p["x_min"], p["x_max"], width)
    ci = np.full(width, ci_value)

    counts = np.full(width, max_iter, dtype=np.int32)
    index = np.arange(width)          # which pixels are still running
    zr = np.zeros(width)
    zi = np.zeros(width)

    for i in range(1, max_iter + 1):
        zr2 = zr * zr
        zi2 = zi * zi
        zi = 2.0 * zr * zi + ci       # uses the old zr, so it comes first
        zr = zr2 - zi2 + cr

        escaped = (zr * zr + zi * zi) > 4.0
        if escaped.any():
            counts[index[escaped]] = i
            keep = ~escaped           # drop the pixels that escaped
            index = index[keep]
            zr, zi, cr, ci = zr[keep], zi[keep], cr[keep], ci[keep]
            if index.size == 0:
                break
    return counts
