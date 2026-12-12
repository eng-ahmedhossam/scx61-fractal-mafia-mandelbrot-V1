"""Advanced colouring: a pretrained model instead of our own rules.

This is the mode the page uses. Our rule-based module in src/common/colorize.py
is the fallback: it needs nothing and runs anywhere.

The network is the one from "Colorful Image Colorization" by Zhang, Isola and
Efros (ECCV 2016). We did not train it and we do not fine tune it. We only run
it: the picture is converted to Lab, the L channel (the light) is given to the
network, the network returns the two colour channels (a and b), and we put them
back with the original L, so the detail of the photo is never lost.

Three small steps around the network make the result look better, and none of
them needs training:

    white balance   the model often leaves one colour cast over the whole photo
                    (blue, pink, sepia). We take out part of the average cast,
                    capped, so a real sunset keeps its warmth.
    saturation      the model leans to grey, so a and b are pushed up a little.
    light           the L channel of the output is always the L of the input.

Tested and not kept: running the network at 384 instead of 256 looked the same
and took twice the time, and colouring in 256 tiles with a blend looked the same
and took 20 times the time. 256 in one pass it is.

    paper   https://arxiv.org/abs/1603.08511
    code    https://github.com/richzhang/colorization  (BSD-2-Clause)
    weights the same authors' download, linked from that repository

The weights are not in the repository. They are downloaded once, on the first
use, into models/eccv16.pth and checked against a sha256 before they are used.

    python3 -m src.advanced.colorize_ai --in samples/landscape_bw.png \
        --out results/landscape_ai.png
"""
import argparse
import hashlib
import os
import sys
import urllib.request

import numpy as np

MODEL_NAME = "eccv16.pth"
MODEL_URL = ("https://colorizers.s3.us-east-2.amazonaws.com/"
             "colorization_release_v2-9b330a0b.pth")
MODEL_SHA256 = "9b330a0bae53f4ded77b1e23defbf78beaa09c10ebc4c4999e8e4f4a160b93f9"
MODEL_BYTES = 128976165

DEFAULTS = dict(
    size=256,               # the size the network was trained at
    white_balance=0.6,      # how much of the average colour cast to take out
    white_balance_cap=5.0,  # never move a or b more than this, keeps real sunsets
    saturation=1.15,        # the model leans to grey, so push the colours a little
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_MODEL_DIR = os.path.join(REPO_ROOT, "models")

_CACHED = {}


# ---------------------------------------------------------------- Lab colour
# The network works in Lab: L is the light, a and b are the colour. These two
# functions do the same conversion as skimage, so we do not need skimage.
_WHITE = np.array([0.95047, 1.0, 1.08883], dtype=np.float64)


def _srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    out = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.clip(out * 255.0, 0, 255)


def rgb_to_lab(rgb):
    """HxWx3 uint8 sRGB to HxWx3 float Lab (L in 0..100)."""
    lin = _srgb_to_linear(rgb)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ m.T / _WHITE
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16.0) / 116.0)
    lab = np.empty_like(f)
    lab[..., 0] = 116.0 * f[..., 1] - 16.0
    lab[..., 1] = 500.0 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200.0 * (f[..., 1] - f[..., 2])
    return lab


def lab_to_rgb(lab):
    """HxWx3 float Lab to HxWx3 uint8 sRGB."""
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[..., 0] + 16.0) / 116.0
    fx = fy + lab[..., 1] / 500.0
    fz = fy - lab[..., 2] / 200.0
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0
    f = np.stack([fx, fy, fz], axis=-1)
    f3 = f ** 3
    xyz = np.where(f3 > eps, f3, (116.0 * f - 16.0) / kappa) * _WHITE
    m = np.array([[3.2404542, -1.5371385, -0.4985314],
                  [-0.9692660, 1.8760108, 0.0415560],
                  [0.0556434, -0.2040259, 1.0572252]])
    lin = xyz @ m.T
    return _linear_to_srgb(lin).astype(np.uint8)


def gray_to_l(gray):
    """The L channel of a black and white picture, without going through RGB."""
    g = np.asarray(gray, dtype=np.float64)
    return rgb_to_lab(np.dstack([g, g, g]))[..., 0]


def normalise(image):
    """Any picture we accept to a float32 gray picture with values 0..255.

    Handles 8 bit, 16 bit, float 0..1, gray, RGB and RGBA (the alpha is dropped),
    because a photo from a phone or a scanner is not always a simple 8 bit gray.
    """
    a = np.asarray(image)
    if a.ndim == 3:
        a = a[:, :, :3]
        if a.dtype == np.uint16:
            a = a.astype(np.float32) / 257.0
        else:
            a = a.astype(np.float32)
            if a.size and a.max() <= 1.0:
                a = a * 255.0
        gray = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    elif a.ndim == 2:
        if a.dtype == np.uint16:
            gray = a.astype(np.float32) / 257.0
        else:
            gray = a.astype(np.float32)
            if gray.size and gray.max() <= 1.0:
                gray = gray * 255.0
    else:
        raise ValueError("image must be HxW or HxWx3")
    if gray.size == 0:
        raise ValueError("image is empty")
    return np.clip(gray, 0.0, 255.0)


# ------------------------------------------------------------ colour helpers
def white_balance(ab, strength=0.6, cap=5.0):
    """Take out part of the average colour cast, but never more than `cap`."""
    if strength <= 0:
        return ab
    shift = strength * np.asarray(ab, dtype=np.float32).reshape(-1, 2).mean(axis=0)
    return ab - np.clip(shift, -cap, cap)


def boost_saturation(ab, factor=1.15):
    """The model leans to grey, so push a and b away from zero a little."""
    if factor == 1.0:
        return ab
    return np.asarray(ab, dtype=np.float32) * float(factor)


# ------------------------------------------------------------------- weights
def model_path(folder=None):
    return os.path.join(folder or DEFAULT_MODEL_DIR, MODEL_NAME)


def ensure_model(folder=None, log=print):
    """Download the weights once and check them. Returns the file path."""
    path = model_path(folder)
    if os.path.exists(path) and os.path.getsize(path) == MODEL_BYTES:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    log(f"downloading {MODEL_NAME} ({MODEL_BYTES // (1024 * 1024)} MB), one time only")
    with urllib.request.urlopen(MODEL_URL, timeout=120) as response, open(tmp, "wb") as f:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
    digest = hashlib.sha256()
    with open(tmp, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != MODEL_SHA256:
        os.remove(tmp)
        raise RuntimeError("the downloaded model does not match its sha256, not using it")
    os.replace(tmp, path)
    return path


# ------------------------------------------------------------------ network
def build_network():
    """The ECCV16 generator, written out layer by layer so the weights fit."""
    import torch.nn as nn

    def conv(cin, cout, k=3, stride=1, pad=1, dil=1):
        return nn.Conv2d(cin, cout, kernel_size=k, stride=stride, padding=pad,
                         dilation=dil, bias=True)

    def block(*layers):
        return nn.Sequential(*layers)

    net = nn.Module()
    net.model1 = block(conv(1, 64), nn.ReLU(True), conv(64, 64, stride=2),
                       nn.ReLU(True), nn.BatchNorm2d(64))
    net.model2 = block(conv(64, 128), nn.ReLU(True), conv(128, 128, stride=2),
                       nn.ReLU(True), nn.BatchNorm2d(128))
    net.model3 = block(conv(128, 256), nn.ReLU(True), conv(256, 256),
                       nn.ReLU(True), conv(256, 256, stride=2), nn.ReLU(True),
                       nn.BatchNorm2d(256))
    net.model4 = block(conv(256, 512), nn.ReLU(True), conv(512, 512),
                       nn.ReLU(True), conv(512, 512), nn.ReLU(True),
                       nn.BatchNorm2d(512))
    net.model5 = block(conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       nn.BatchNorm2d(512))
    net.model6 = block(conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       conv(512, 512, dil=2, pad=2), nn.ReLU(True),
                       nn.BatchNorm2d(512))
    net.model7 = block(conv(512, 512), nn.ReLU(True), conv(512, 512),
                       nn.ReLU(True), conv(512, 512), nn.ReLU(True),
                       nn.BatchNorm2d(512))
    net.model8 = block(nn.ConvTranspose2d(512, 256, kernel_size=4, stride=2,
                                          padding=1, bias=True),
                       nn.ReLU(True), conv(256, 256), nn.ReLU(True),
                       conv(256, 256), nn.ReLU(True), conv(256, 313, k=1, pad=0))
    net.softmax = nn.Softmax(dim=1)
    net.model_out = nn.Conv2d(313, 2, kernel_size=1, padding=0, stride=1, bias=False)
    return net


def load_network(folder=None, log=print):
    """Load the weights once per process and keep the network in memory."""
    if "net" in _CACHED:
        return _CACHED["net"]
    import torch

    path = ensure_model(folder, log=log)
    net = build_network()
    state = torch.load(path, map_location="cpu", weights_only=True)
    net.load_state_dict(state)
    net.eval()
    _CACHED["net"] = net
    return net


def _forward_ab(net, l_small):
    """One forward pass: L in 0..100 at `size` x `size` in, a and b out."""
    import torch

    with torch.no_grad():
        x = torch.from_numpy(((l_small - 50.0) / 100.0)[None, None]).float()
        out = net.model1(x)
        for name in ("model2", "model3", "model4", "model5", "model6", "model7", "model8"):
            out = getattr(net, name)(out)
        ab = net.model_out(net.softmax(out))
    return ab[0].numpy().transpose(1, 2, 0) * 110.0     # back to real a,b units


def colorize_ai(image, params=None, folder=None, log=print):
    """Colour a black and white picture with the pretrained model.

    `image` can be HxW or HxWx3, 8 bit, 16 bit or float. Returns HxWx3 uint8 RGB.
    The detail of the picture is kept: the original light is put back over the
    colours the network guessed.
    """
    from PIL import Image

    p = dict(DEFAULTS)
    p.update(params or {})
    gray = normalise(image)
    height, width = gray.shape
    size = int(p["size"])

    small = Image.fromarray(gray.astype(np.uint8)).resize((size, size), Image.BILINEAR)
    l_small = gray_to_l(np.asarray(small))

    net = load_network(folder, log=log)
    ab = _forward_ab(net, l_small)
    # the network answers at a quarter of its input size, so stretch its colours
    # over the real size, then put the original light back
    ab_full = np.stack([np.asarray(Image.fromarray(ab[..., i].astype(np.float32))
                                   .resize((width, height), Image.BILINEAR))
                        for i in range(2)], axis=-1)
    ab_full = white_balance(ab_full, p["white_balance"], p["white_balance_cap"])
    ab_full = boost_saturation(ab_full, p["saturation"])

    lab = np.stack([gray_to_l(gray), ab_full[..., 0], ab_full[..., 1]], axis=-1)
    return lab_to_rgb(lab)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="src", required=True)
    parser.add_argument("--out", dest="dst", required=True)
    parser.add_argument("--saturation", type=float, default=DEFAULTS["saturation"])
    parser.add_argument("--white-balance", type=float, default=DEFAULTS["white_balance"])
    args = parser.parse_args()
    from PIL import Image

    with Image.open(args.src) as img:
        gray = np.array(img.convert("L"))
    out = colorize_ai(gray, dict(saturation=args.saturation,
                                 white_balance=args.white_balance))
    os.makedirs(os.path.dirname(args.dst) or ".", exist_ok=True)
    Image.fromarray(out).save(args.dst)
    print(f"saved {args.dst}")


if __name__ == "__main__":
    main()
