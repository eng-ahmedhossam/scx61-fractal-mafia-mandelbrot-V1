"""MPI block version: each rank gets one block of neighbouring rows."""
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

    # every rank can work out its own rows, no messages needed
    start, count = config.split_rows(p["height"], size)[rank]

    comm.Barrier()
    t0 = config.now()

    busy_start = config.now()
    mine = np.empty((count, p["width"]), dtype=np.int32)
    for i in range(count):
        mine[i] = mandelbrot_row(start + i, p)
    busy = config.now() - busy_start

    blocks = comm.gather(mine, root=0)     # list of blocks, in rank order
    busy_all = comm.gather(busy, root=0)
    total = config.now() - t0

    print(f"rank {rank}: rows {start}..{start + count - 1}, busy {busy:.3f}s", flush=True)

    if rank == 0:
        image = np.vstack(blocks)
        imb = config.imbalance(busy_all)
        print(f"block: ranks={size} workers={size} time={total:.3f}s imbalance={imb:.2f}")
        if args.out:
            config.save_image(args.out, image)
        if args.json:
            config.append_json(args.json, dict(
                version="block", ranks=size, workers=size, batch=0, run=args.run,
                preset=args.preset, total_s=total, busy_s=busy_all, imbalance=imb))


if __name__ == "__main__":
    main()
