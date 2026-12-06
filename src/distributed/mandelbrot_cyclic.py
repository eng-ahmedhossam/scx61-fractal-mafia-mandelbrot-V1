"""MPI cyclic version: rank r takes rows r, r+p, r+2p, ... (like dealing cards)."""
import argparse
import os
import sys

import numpy as np
from mpi4py import MPI

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common import config
from common.row_function import mandelbrot_row


def main():
    parser = config.add_image_args(argparse.ArgumentParser())
    args = parser.parse_args()
    p = config.get_params(args)

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    my_rows = range(rank, p["height"], size)     # the only line that differs from block

    comm.Barrier()
    t0 = config.now()

    busy_start = config.now()
    mine = np.empty((len(my_rows), p["width"]), dtype=np.int32)
    for i, row in enumerate(my_rows):
        mine[i] = mandelbrot_row(row, p)
    busy = config.now() - busy_start

    blocks = comm.gather(mine, root=0)
    busy_all = comm.gather(busy, root=0)
    total = config.now() - t0

    print(f"rank {rank}: {len(my_rows)} rows, busy {busy:.3f}s", flush=True)

    if rank == 0:
        image = config.empty_image(p)
        for r in range(size):
            image[r::size] = blocks[r]           # put each rank's rows back in place
        imb = config.imbalance(busy_all)
        print(f"cyclic: ranks={size} workers={size} time={total:.3f}s imbalance={imb:.2f}")
        if args.out:
            config.save_image(args.out, image)
        if args.json:
            config.append_json(args.json, dict(
                version="cyclic", ranks=size, workers=size, batch=0, run=args.run,
                preset=args.preset, total_s=total, busy_s=busy_all, imbalance=imb))


if __name__ == "__main__":
    main()
