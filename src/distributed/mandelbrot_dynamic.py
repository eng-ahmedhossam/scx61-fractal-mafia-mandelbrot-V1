"""MPI dynamic version: rank 0 is the master and hands out batches of rows.

A worker asks for work, computes its batch, sends the rows back and asks again.
When no rows are left the master sends a STOP message to each worker.
Rank 0 does not compute, so with -n N there are N-1 computing workers.
"""
import argparse
import os
import sys

import numpy as np
from mpi4py import MPI

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common import config
from common.row_function import mandelbrot_row

TAG_REQUEST = 1   # worker -> master: "I am free"
TAG_WORK = 2      # master -> worker: (first_row, how_many_rows)
TAG_STOP = 3      # master -> worker: "no more work"
TAG_RESULT = 4    # worker -> master: (first_row, rows) and also "I am free"


def master(comm, p, batch):
    size = comm.Get_size()
    image = config.empty_image(p)
    status = MPI.Status()
    next_row = 0
    running = size - 1                 # workers that have not been stopped yet

    while running > 0:
        message = comm.recv(source=MPI.ANY_SOURCE, tag=MPI.ANY_TAG, status=status)
        worker = status.Get_source()
        if status.Get_tag() == TAG_RESULT:
            first_row, rows = message          # the row number travels with the data
            image[first_row:first_row + len(rows)] = rows

        # this worker is free now: give it more work or stop it
        if next_row < p["height"]:
            count = min(batch, p["height"] - next_row)
            comm.send((next_row, count), dest=worker, tag=TAG_WORK)
            next_row += count
        else:
            comm.send(None, dest=worker, tag=TAG_STOP)
            running -= 1
    return image


def worker(comm, p):
    status = MPI.Status()
    busy = 0.0
    comm.send(None, dest=0, tag=TAG_REQUEST)
    while True:
        message = comm.recv(source=0, tag=MPI.ANY_TAG, status=status)
        if status.Get_tag() == TAG_STOP:
            break
        first_row, count = message
        t = config.now()
        rows = np.empty((count, p["width"]), dtype=np.int32)
        for i in range(count):
            rows[i] = mandelbrot_row(first_row + i, p)
        busy += config.now() - t
        comm.send((first_row, rows), dest=0, tag=TAG_RESULT)
    return busy


def main():
    parser = config.add_image_args(argparse.ArgumentParser())
    parser.add_argument("--batch", type=int, default=8, help="rows per message")
    args = parser.parse_args()
    if args.batch <= 0:
        parser.error("--batch must be a positive integer")
    p = config.get_params(args)

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    if size < 2:
        if rank == 0:
            print("dynamic needs at least 2 ranks (1 master + 1 worker)")
        return

    comm.Barrier()
    t0 = config.now()
    if rank == 0:
        image = master(comm, p, args.batch)
        busy = 0.0                      # the master does no Mandelbrot work
    else:
        image = None
        busy = worker(comm, p)

    busy_all = comm.gather(busy, root=0)    # every rank calls this, so no hang
    total = config.now() - t0

    if rank != 0:
        print(f"rank {rank}: busy {busy:.3f}s", flush=True)
    else:
        workers_busy = busy_all[1:]         # imbalance only over the computing workers
        imb = config.imbalance(workers_busy)
        print(f"dynamic: ranks={size} workers={size - 1} batch={args.batch} "
              f"time={total:.3f}s imbalance={imb:.2f}")
        if args.out:
            config.save_image(args.out, image)
        if args.json:
            config.append_json(args.json, dict(
                version="dynamic", ranks=size, workers=size - 1, batch=args.batch,
                run=args.run, preset=args.preset, total_s=total,
                busy_s=workers_busy, imbalance=imb))


if __name__ == "__main__":
    main()
