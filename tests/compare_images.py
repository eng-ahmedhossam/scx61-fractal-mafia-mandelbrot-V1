"""Compare two saved images pixel by pixel.   python3 tests/compare_images.py a.npy b.npy"""
import sys

import numpy as np


def compare(expected, other):
    """Return None if equal, else a text about the first different pixel."""
    if expected.shape != other.shape:
        return f"shape differs: {expected.shape} vs {other.shape}"
    diff = np.argwhere(expected != other)
    if len(diff) == 0:
        return None
    r, c = diff[0]
    return (f"first different pixel row={r} col={c}: "
            f"{expected[r, c]} vs {other[r, c]} ({len(diff)} pixels differ)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: compare_images.py serial.npy other.npy")
    problem = compare(np.load(sys.argv[1]), np.load(sys.argv[2]))
    if problem:
        print("FAIL", problem)
        sys.exit(1)
    print("PASS", sys.argv[2], "matches", sys.argv[1])
