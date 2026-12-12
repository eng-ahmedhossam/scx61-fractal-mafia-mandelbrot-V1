"""MPI version of the rule-based colouring of black and white photos.

Rank 0 reads the picture, then every rank colours its own rows and rank 0 puts
the rows back together and saves the PNG. The rows are shared the same two ways
as in the Mandelbrot part, so the comparison is the same comparison:

    block   rank r takes a block of neighbouring rows
    cyclic  rank r takes rows r, r+p, r+2p, ...

    mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
        --in samples/landscape_bw.png --out results/landscape_color.png --mode block
"""
import argparse
import os
import sys

import numpy as np
from mpi4py import MPI
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common import colorize as cz
from common import config


def load_gray(path):
    with Image.open(path) as img:
        return np.array(img.convert("L"))


def save_rgb(path, image):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    Image.fromarray(image).save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="src", required=True, help="black and white picture")
    parser.add_argument("--out", dest="dst", required=True, help="where to save the colour PNG")
    parser.add_argument("--mode", default="block", choices=["block", "cyclic"])
    parser.add_argument("--restore", action="store_true", help="clean dust and scratches first")
    args = parser.parse_args()

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    # rank 0 is the only one that touches the disk for reading
    gray = cz.to_gray(load_gray(args.src)) if rank == 0 else None
    if rank == 0 and args.restore:
        gray = cz.restore_specks(gray)
    gray = comm.bcast(gray, root=0)

    # the analysis is deterministic, so every rank works it out itself
    # instead of rank 0 sending the texture map around
    ctx = cz.analyze(gray)
    height, width = gray.shape

    comm.Barrier()
    t0 = config.now()

    busy_start = config.now()
    if args.mode == "block":
        start, count = config.split_rows(height, size)[rank]
        mine = np.empty((count, width, 3), dtype=np.uint8)
        for i in range(count):
            mine[i] = cz.colorize_row(start + i, gray, ctx)
        my_rows = list(range(start, start + count))
    else:
        my_rows = list(range(rank, height, size))
        mine = np.empty((len(my_rows), width, 3), dtype=np.uint8)
        for i, row in enumerate(my_rows):
            mine[i] = cz.colorize_row(row, gray, ctx)
    busy = config.now() - busy_start

    parts = comm.gather((my_rows, mine), root=0)
    busy_all = comm.gather(busy, root=0)
    total = config.now() - t0

    print(f"rank {rank}: {len(my_rows)} rows, busy {busy:.3f}s", flush=True)

    if rank == 0:
        out = np.zeros((height, width, 3), dtype=np.uint8)
        for rows, block in parts:
            if rows:
                out[rows] = block
        save_rgb(args.dst, out)
        imb = config.imbalance(busy_all)
        print(f"colorize: mode={args.mode} ranks={size} time={total:.3f}s "
              f"imbalance={imb:.2f} pixels={height * width} horizon={ctx['horizon']}")
        print(f"saved {args.dst}")


if __name__ == "__main__":
    main()
