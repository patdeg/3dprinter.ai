#!/usr/bin/env python3
"""Read a photo of the backlit calibration swatch into a colour table for litho.py --lut.
  litho-calibrate.py SWATCH_PHOTO swatch.json OUT_lut.json [--corners x,y,x,y,x,y,x,y] [--chart CHART_PHOTO] [--debug out.png]
  litho-calibrate.py --selftest
SWATCH_PHOTO: smooth side to the camera, on the LED board, room dimmed, exposure and white balance locked.
--corners: outer corners of the four bright corner markers (top-left, top-right, bottom-right, bottom-left), photo pixels.
           Without it they are found as the extreme bright points (works when the lit swatch is the brightest thing in view).
--chart: photo of color-reference.pdf with the same camera settings: its grey ramp linearises the camera.
Each colour tile is divided by the plain-white tile (0,0,0): the camera's white balance cancels out."""
import json, os, sys, tempfile
import numpy as np
from PIL import Image, ImageOps

LIN = lambda x: np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def grid_size(meta):
    """Marker-to-marker outer size (mm): (cols+2) x (rows+2) cells, markers in the corner cells."""
    p, t = meta["pitch_mm"], meta["tile_mm"]
    return (meta["cols"] + 1) * p + t, (meta["rows"] + 1) * p + t, meta["rows"]


def auto_corners(img):
    """Corners of the bright region: extreme points along the diagonals."""
    a = np.asarray(img.convert("L"), np.float32)
    ys, xs = np.nonzero(a > np.percentile(a, 99) * 0.5)
    pick = lambda v: (xs[v], ys[v])
    return [pick((xs + ys).argmin()), pick((xs - ys).argmax()), pick((xs + ys).argmax()), pick((ys - xs).argmax())]


def rectify(img, corners, w_mm, h_mm, ppm=10):
    """Perspective-correct so 1 mm = ppm pixels; corners TL, TR, BR, BL."""
    W, H = round(w_mm * ppm), round(h_mm * ppm)
    dst = [(0, 0), (W, 0), (W, H), (0, H)]
    A, b = [], []
    for (x, y), (u, v) in zip(corners, dst):     # solve the homography mapping output (u,v) -> photo (x,y)
        A += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]; b += [x, y]
    coef = np.linalg.solve(np.array(A, float), np.array(b, float))
    return img.transform((W, H), Image.PERSPECTIVE, tuple(coef), Image.BICUBIC)


def tone_curve(chart_img):
    """Measured -> true linear value per channel, from the chart's grey ramp (0..100% in 10% steps)."""
    page = rectify(chart_img, auto_dark_corners(chart_img), 215.9 - 24, 279.4 - 24)   # marker outer corners, 12 mm in
    a = np.asarray(page, np.float32) / 255
    meas = []
    for i in range(11):                           # ramp patch centres, page mm minus the 12 mm marker offset
        x, y = (30 + i * 15.5 + 7) - 12, (167 + 9) - 12
        meas.append(np.median(a[round(y * 10) - 30:round(y * 10) + 30, round(x * 10) - 30:round(x * 10) + 30].reshape(-1, 3), 0))
    meas = LIN(np.maximum.accumulate(np.array(meas), axis=0))               # (11,3), forced monotone
    true = LIN(np.linspace(0, 1, 11))
    return lambda v: np.stack([np.interp(v[..., c], meas[:, c], true) for c in range(3)], -1)


def auto_dark_corners(img):
    a = np.asarray(img.convert("L"), np.float32)
    ys, xs = np.nonzero(a < np.percentile(a, 2) + 10)
    pick = lambda v: (xs[v], ys[v])
    return [pick((xs + ys).argmin()), pick((xs - ys).argmax()), pick((xs + ys).argmax()), pick((ys - xs).argmax())]


def read(photo, meta, corners=None, curve=None, debug=None):
    img = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")    # phones store rotation in EXIF
    w, h, rows = grid_size(meta)
    g = rectify(img, corners or auto_corners(img), w, h)
    a = np.asarray(g, np.float32) / 255
    lin = curve(a) if curve else LIN(a)
    p, t, c = meta["pitch_mm"] * 10, meta["tile_mm"] * 10, meta["cols"]
    def tile(k):
        r, q = divmod(k, c); r += 1; q += 1; y0, x0 = round(r * p + t * 0.25), round(q * p + t * 0.25)
        return np.median(lin[y0:y0 + round(t / 2), x0:x0 + round(t / 2)].reshape(-1, 3), 0)
    mix = np.array([tile(k) for k in range(len(meta["mixes"]))])
    off = -(-len(meta["mixes"]) // c) * c                                    # first ramp tile index
    ramp = np.array([tile(off + k) for k in range(len(meta["white_ramp_mm"]))])
    if debug:
        d = g.copy(); px = d.load()
        for k in list(range(len(mix))) + [off + k for k in range(len(ramp))]:
            r, q = divmod(k, c); r += 1; q += 1; y0, x0 = round(r * p + t * 0.25), round(q * p + t * 0.25)
            for i in range(round(t / 2)):
                for (x, y) in ((x0 + i, y0), (x0 + i, y0 + round(t / 2)), (x0, y0 + i), (x0 + round(t / 2), y0 + i)):
                    if x < d.width and y < d.height: px[x, y] = (255, 0, 0)
        d.save(debug)
    return mix, ramp


def build_lut(meta, mix, ramp):
    base = mix[[tuple(m) for m in meta["mixes"]].index((0, 0, 0))]
    T = np.clip(mix / np.maximum(base, 1e-6), 0, 1)                         # >1 is phone processing, not physics
    L = ramp @ np.array([0.2126, 0.7152, 0.0722]); hmm = np.array(meta["white_ramp_mm"])
    ok = L > max(L[0] * 0.01, 1e-4)                                          # skip tiles lost in camera noise
    k = -np.polyfit(hmm[ok] - hmm[0], np.log(L[ok] / L[0]), 1)[0]
    return {"white_k": round(float(k), 4), "source": "litho-calibrate.py",
            "mixes": {",".join(map(str, m)): [round(float(v), 4) for v in T[i]] for i, m in enumerate(meta["mixes"])}}


def selftest():
    """Render a fake photo from known values, warp it, read it back."""
    sys.path.insert(0, __import__("os").path.dirname(__file__)); import litho
    _, _, meta = litho.swatch(None)
    k_true, lut_true = litho.load_lut(None)
    w, h, rows = grid_size(meta); ppm = 10; pad = 40
    im = np.zeros((round(h * ppm) + 2 * pad, round(w * ppm) + 2 * pad, 3))
    p, t, c = meta["pitch_mm"] * ppm, meta["tile_mm"] * ppm, meta["cols"]
    board = np.array([0.9, 0.85, 0.8])                                       # warm LED + camera white balance
    def put(k, v, rc=None):
        r, q = rc if rc else (k // c + 1, k % c + 1); y0, x0 = pad + round(r * p), pad + round(q * p)
        im[y0:y0 + round(t), x0:x0 + round(t)] = v
    for rc in ((0, 0), (0, c + 1), (rows + 1, 0), (rows + 1, c + 1)): put(0, board * 0.6, rc)
    for k, m in enumerate(meta["mixes"]): put(k, board * 0.6 * lut_true[tuple(m)])
    off = -(-len(meta["mixes"]) // c) * c
    for k, hm in enumerate(meta["white_ramp_mm"]): put(off + k, board * 0.6 * np.exp(-k_true * (hm - meta["white_ramp_mm"][0])))
    srgb = np.where(im <= 0.0031308, im * 12.92, 1.055 * np.clip(im, 0, 1) ** (1 / 2.4) - 0.055)
    path = os.path.join(tempfile.mkdtemp(), "litho-selftest.png"); Image.fromarray((srgb * 255).round().astype(np.uint8)).save(path)
    img = Image.fromarray((srgb * 255).round().astype(np.uint8))
    Wp, Hp = img.size; sq = [(pad, pad), (pad + w * ppm, pad), (pad + w * ppm, pad + h * ppm), (pad, pad + h * ppm)]
    tilt = [(sq[0][0] + 30, sq[0][1] + 10), (sq[1][0] - 5, sq[1][1] + 35), (sq[2][0] + 20, sq[2][1] - 15), (sq[3][0] - 10, sq[3][1] - 25)]
    A, b = [], []                                     # fake camera tilt: map tilted photo corners back to the square
    for (x, y), (u, v) in zip(sq, tilt):
        A += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]; b += [x, y]
    img.transform((Wp, Hp), Image.PERSPECTIVE, tuple(np.linalg.solve(np.array(A, float), np.array(b, float))), Image.BICUBIC).save(path)
    lut = build_lut(meta, *read(path, meta))          # corners found automatically
    err = max(abs(np.array(lut["mixes"][",".join(map(str, m))]) - lut_true[tuple(m)]).max() for m in meta["mixes"])
    assert err < 0.03 and abs(lut["white_k"] - k_true) < 0.1, (err, lut["white_k"], k_true)
    print(f"selftest OK: max transmittance error {err:.3f}, white_k {lut['white_k']} (true {k_true})")


def main(a):
    if "--selftest" in a: return selftest()
    if len(a) < 3: sys.exit(__doc__)
    photo, meta, out = a[0], json.load(open(a[1])), a[2]
    corners = None
    if "--corners" in a:
        v = [float(x) for x in a[a.index("--corners") + 1].split(",")]; corners = list(zip(v[0::2], v[1::2]))
    curve = tone_curve(ImageOps.exif_transpose(Image.open(a[a.index("--chart") + 1])).convert("RGB")) if "--chart" in a else None
    mix, ramp = read(photo, meta, corners, curve, a[a.index("--debug") + 1] if "--debug" in a else None)
    lut = build_lut(meta, mix, ramp)
    json.dump(lut, open(out, "w"), indent=1)
    print(f"-> {out}: {len(lut['mixes'])} mixes, white_k {lut['white_k']}/mm. Check the --debug image: red boxes must sit inside the tiles.")


if __name__ == "__main__":
    main(sys.argv[1:])
