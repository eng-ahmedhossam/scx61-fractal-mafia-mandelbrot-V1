# Data

This project needs no dataset. The Mandelbrot image is computed from a formula, one pixel at a time,
so there is nothing to download and no licence to check.

The "input" is the set of image settings in `src/common/config.py`:

| Preset | Size | max_iter | Use |
|---|---|---|---|
| official | 2000 x 2000 | 1000 | every reported number |
| test | 300 x 203 | 300 | quick tests only (the height does not divide evenly by 2, 3, 4 or 6) |

`data/sample/test_image.png` is what the `test` preset looks like (so the demo can be shown offline).
