# Colouring a black and white photo

The TA asked for one more feature: send the system a black and white picture, let it
recognise what is in the picture (sky, clouds, water, plants, ground) and give it
colours that look close to the real thing.

The page colours the picture with a **pretrained network** (`src/advanced/colorize_ai.py`):
it was trained by other people on a million colour pictures, it looks close to a real
photo, and it needs `torch` plus a 130 MB model file that is downloaded once.

Our **own rules** (`src/common/colorize.py`) are the fallback. They need nothing, they
are the part we wrote and can explain line by line, and the page switches to them by
itself, with a message on the page, when `torch` or the model is not there. The rules
also run on their own from the terminal, in the tests and in the MPI version.

Both modes keep the original light of the picture, so the detail is not lost.

## The idea of the rule-based mode

Every pixel gets two simple numbers:

* how bright it is,
* how busy the area around it is (the standard deviation inside a 9 x 9 square).

From those two numbers we decide the region, and then we colour the pixel with the
colour of its region, shaded by the original gray value. Because the shade follows the
gray value, the details of the picture stay visible instead of turning into flat
blocks of colour.

| Region | Rule |
|---|---|
| sky | the smooth rows that start at the top of the picture; the scan stops at the first row that is too dark or too busy |
| cloud | pixels inside the sky that are brighter than the average sky by `cloud_delta` |
| water | the smooth area under the horizon that is about as bright as the sky above it, because water mirrors the sky |
| grass / plants | below the horizon, where the area is busy (texture >= `grass_min_texture`) and not too bright |
| ground | everything else, a warm earthy tone |

Two details make it survive real photos:

* the horizon is decided on the median of five neighbouring rows, not on a single row,
  so one scratch or one dark line cannot move it;
* a dark picture is compared with its own top rows instead of a fixed brightness, so a
  dusk sky still counts as sky. On a very bright picture the fixed value is used, and
  the result is exactly what it was before.

A dark smooth area is only water when it is about as bright as the sky above it and it
is big enough. A dark silhouette under the sky is not bright, so it stays ground.

## Files

```
src/common/colorize.py            the rules and the colouring (one function per row)
src/distributed/colorize_mpi.py   the same work split over MPI ranks, block or cyclic
src/advanced/colorize_ai.py       the optional pretrained model, same output shape
tests/test_colorize.py            23 checks for the rules, no MPI and no display needed
tests/test_advanced.py            14 checks for the model and the steps around it
webapp/colorize_route.py          the page at /colorize (Flask blueprint)
webapp/templates/colorize.html    the page itself
webapp/requirements-advanced.txt  torch, only for the advanced mode
models/                           the downloaded model lands here, git ignores it
samples/                          your own black and white pictures (not committed: use any photo)
```

## Running it

Colour one picture on a single process:

```bash
python3 src/distributed/colorize_mpi.py --in samples/landscape_bw.png --out results/landscape_color.png
```

The same thing on four ranks, and with the cyclic split:

```bash
mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
    --in samples/landscape_bw.png --out results/landscape_color_block.png --mode block
mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
    --in samples/landscape_bw.png --out results/landscape_color_cyclic.png --mode cyclic
```

The two MPI outputs are pixel-identical to the single-process one, because the rules
are deterministic and every rank works out the same horizon from the same picture.
The advanced mode is not part of the MPI comparison: it is one forward pass of a
network, and it is the same on one rank or on four.

The tests:

```bash
python3 tests/test_colorize.py      # RESULT: PASS (23 of 23 checks)
python3 tests/test_advanced.py      # the model checks, or SKIP when it is not installed
```

The web page (from the host, with the app running):

```bash
python3 webapp/app.py               # then open http://127.0.0.1:5000/colorize/
```

The page has one method: the pretrained model. If `torch` is not installed, or the
model cannot be downloaded, the page says so in a red box and colours the picture with
the rules instead, so the feature never breaks.

## Parameters (the rules, the fallback mode)

| Name | Default | What it does |
|---|---|---|
| `texture_window` | 9 | side of the square used for the texture measure |
| `sky_max_row_ratio` | 0.65 | the sky can only be in the top part of the picture |
| `sky_min_brightness` | 120 | how bright a row has to be to count as sky (a cap on a dark picture) |
| `sky_max_texture` | 22 | how smooth a row has to be to count as sky |
| `sky_dark_tolerance` | 45 | how much darker than the top of the picture the sky may be |
| `sky_floor_min` | 10 | the lowest brightness that can still count as sky |
| `sky_edge_min` | 6 | a drop this big is taken as the waterline when nothing busy stops the sky |
| `cloud_delta` | 18 | how much brighter than the sky a cloud must be |
| `grass_min_texture` | 16 | how busy a pixel has to be to count as grass |
| `grass_max_brightness` | 170 | grass is not bright |
| `water_max_texture` | 10 | water is smoother than grass |
| `water_sky_delta` | 45 | how close to the sky the brightness of the water must be |
| `water_min_height_ratio` | 0.08 | how tall the smooth area must be before it counts as water |
| `water_skip_rows` | 0.05 | how far under the horizon the shore may be |
| `detail_min` | 0.55 | how dark a colour can get; lower keeps more shadow |

The three sliders on the web page set `sky_min_brightness`, `grass_min_texture` and
`detail_min`. They only appear when the page is running on the rules, so a picture that
comes out wrong there can still be fixed without touching the code.

## Old photos

`--restore` (or the checkbox on the page) cleans dust and thin scratches first. A
pixel is replaced by the median of the square around it when it is further than 45
gray levels from that median. A thin line or a single speck disappears, the real
detail does not move. It works in both modes.

## The advanced mode

The network is the one from **Colorful Image Colorization**, Zhang, Isola and Efros,
ECCV 2016 ([paper](https://arxiv.org/abs/1603.08511),
[code](https://github.com/richzhang/colorization), BSD-2-Clause). We did not train it
and we do not fine tune it. We only run it: the picture goes to Lab, the L channel
(the light) goes into the network, the network returns the two colour channels, and we
put them back with the original L. So the network cannot blur the detail of the photo,
it only decides the colours.

The weights are **not** in the repository. The first time the advanced mode is used,
`models/eccv16.pth` is downloaded from the authors' own download link
(`colorizers.s3.us-east-2.amazonaws.com`, the link used by their repository) and the
sha256 is checked before it is used. `models/.gitignore` keeps the file out of git, so
nobody has to commit 130 MB.

```bash
pip install -r webapp/requirements-advanced.txt      # torch, CPU version is enough
python3 -m src.advanced.colorize_ai --in samples/landscape_bw.png --out results/landscape_ai.png
```

On a CPU it takes about 0.5 s per picture after the model is loaded (1 to 2 s for the
first one), and it needs about 500 MB of memory.

### The three steps around the network

The network alone leaves a colour cast on many photos (blue on one, pink on another,
orange on a third) and leans to grey. Three small steps fix most of that, and none of
them needs training:

| Step | What it does |
|---|---|
| white balance | take out 60% of the average cast of a and b, capped at 5 units, so a real sunset keeps its warmth |
| saturation | multiply a and b by 1.15, because the model leans to grey |
| light | the L channel of the output is always the L channel of the input, so the detail cannot move |

The input is normalised first, so an 8 bit, a 16 bit or a float photo, grey, RGB or
RGBA with an alpha channel, all give the same picture instead of a wrong one.

Two other ideas were measured and not kept: running the network at 384 instead of 256
looked the same and took twice the time, and colouring in 256 x 256 tiles with a blend
looked the same and took 20 times the time (18 to 28 s for one photo).

### What the test photos showed

39 public domain photos from Wikimedia Commons were used to check the mode: old
portraits, civil war and Farm Security Administration photos, street scenes, machines,
landscapes, a cathedral interior, a cat, a dog, and pictures up to 9149 x 2122. The
white balance and the saturation step took the average colour cast of the 19 photo
first round from 10.5 to 7.5 on the same pictures, at the same speed.

It works: faces and skin, skies over buildings, water, snow, foliage, brick and stone,
car paint, cats and dogs, and very large or very small pictures. It still fails on: a
daytime landscape where the model decides the sky is a sunset, low contrast foggy
photos that stay almost colourless, sepia originals that come out warm brown, very dark
or muddy photos, and some uniforms and textiles that come out the wrong shade.

## Results on real photos

Rule-based mode, percentages of the pixels:

| Picture | Size | Sky | Clouds | Water | Grass | Ground | Horizon |
|---|---|---|---|---|---|---|---|
| `samples/landscape_bw.png` | 640 x 480 | 46% | 5% | 0% | 43% | 6% | row 246 of 480 |
| `samples/old_photo_bw.png` (with `--restore`) | 640 x 480 | 46% | 5% | 0% | 43% | 6% | row 246 of 480 |
| a dusk lake, dark sky (640 x 480) | 640 x 480 | 36% | 28% | 32% | 3% | 1% | row 308 of 480 |
| a concrete tower, bright sky (640 x 480) | 640 x 480 | 52% | 3% | 0% | 13% | 32% | row 265 of 480 |
| a jumper against the sunset (640 x 480) | 640 x 480 | 26% | 25% | 0% | 3% | 47% | row 242 of 480 |

The first two rows and the last three rows are different kinds of picture: a bright
landscape, a dark dusk sky over water, and a hard silhouette. Adding the dark sky and
the water did not change a single pixel on the two sample pictures or on the bright
tower and the silhouette, which is what the tests check.

On the three real photos the pretrained model is the one that looks real: the dusk lake
comes out as an orange sunset over dark blue water, the tower gets a blue sky and a
sandy concrete wall, the jumper gets a sunset behind him. The rules are what runs when
the model is not installed, and they are the part of the work we can defend line by
line.

One process colours a 640 x 480 picture in about 0.03 s on a laptop, so the picture is
not the slow part of the project. That number is from development, not a benchmark;
if you report a timing, measure it on your own cluster with the commands above.

## What it does not do

The rule-based mode is not a model and it does not really understand the picture. It
works well on pictures that look like a landscape with the sky at the top, which is
what the TA described. On a portrait, an indoor photo or a picture where the sky is at
the bottom, the rules can put the wrong colour on a region, and the sliders are the way
to fix it. Its colours come from a fixed palette, so a sunset comes out blue.

The advanced mode guesses the colours from what it learned, so it can guess wrong: it
may decide that a wall is wood, or that a grey field is sand, and it has no idea which
photo it is looking at. It also works at 256 x 256 internally, so very small colour
details are smoothed. The light of the picture is always the original one, so the
picture never moves, only its colours.
