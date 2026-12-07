#!/usr/bin/env python3
"""In-house colour lithophane generator (CMY + white, backlit). Writes one STL per filament, aligned.
  litho.py IMAGE OUTDIR [--landscape] [--grid 0.5] [--lut lut.json] [--dither [0-1]] [--smooth] [--size WxH] [--preview] [--bed-view]
  litho.py --swatch OUTDIR                      calibration swatch with every C/M/Y layer mix
Viewed from the relief side (LEDs behind the smooth bed face): the white relief in front blurs dither and grid into smooth
tones, and print 1 looked clearly better that way. --bed-view mirrors the image to be read from the smooth face instead
(sharper, more saturated, grainier). The swatch is always read from the smooth face.
Stack, from the bed (smooth face) up:
  0 .. FRONT          white skin (diffuses, hides layer seams)
  FRONT .. FRONT+N*LH  colour band: each column holds c+m+y <= N layers (cyan, then magenta, then yellow), white fills the rest
  .. up to MAX        white heightmap facing the LEDs: thicker = darker (brightness detail on a 0.25 mm grid)
Colour per --grid cell is chosen from a lookup table of transmittances (one entry per c,m,y mix); without --lut a
physical guess is used. Print with: layer 0.1 mm, first layer 0.2, 100% infill, toolheads cyan/magenta/yellow/white."""
import json, os, struct, sys
import numpy as np
from PIL import Image

LH, FRONT, N, MAX = 0.1, 0.2, 5, 2.6          # layer, white front skin, colour layers, total thickness (mm)
VX = 0.25                                      # XY voxel (mm): brightness grid
BORDER, IMG_MM = 1.5, (105.0, 141.0)           # white border around the image; panel = image + 2*border (108 x 144)
MIN_WHITE_BACK = 0.6                           # least white behind the colour band: diffuser (mm)
HIGHLIGHT = 0.80                               # brightest target (linear): bare white has no colour layers
MATS = ("cyan", "magenta", "yellow", "white")
# per 0.1 mm layer, RGB transmittance, fitted from a photo of a Snapmaker CMYW print (rough; replace with --lut)
GUESS = {"cyan": (0.31, 0.67, 0.96), "magenta": (0.95, 0.51, 0.69), "yellow": (0.97, 0.97, 0.26)}
WHITE_K = 1.7                                  # white attenuation per mm (grey), guess


def srgb_to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x):
    x = np.clip(x, 0, 1); return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def lab(lin):
    """linear sRGB (...,3) -> CIELAB (D65)"""
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def combos():
    return [(c, m, y) for c in range(N + 1) for m in range(N + 1 - c) for y in range(N + 1 - c - m)]


def load_lut(path):
    """{"white_k": k, "mixes": {"c,m,y": [r,g,b] transmittance at minimum white}}"""
    if not path:
        t = {k: np.array(v) for k, v in GUESS.items()}
        return WHITE_K, {cmy: t["cyan"] ** cmy[0] * t["magenta"] ** cmy[1] * t["yellow"] ** cmy[2] for cmy in combos()}
    d = json.load(open(path))
    return d["white_k"], {tuple(int(v) for v in k.split(",")): np.array(v) for k, v in d["mixes"].items()}


def smooth_lut(lut):
    """Per-layer transmittance per filament from the layer-to-layer ratios of the single-filament tiles, mixes as
    products. Phone photos exaggerate the first layer and clip at 0/1, so the raw LUT has no light tints (blotchy skin)."""
    t = {}
    for i, name in enumerate(MATS[:3]):
        v = np.array([lut[tuple(n if k == i else 0 for k in range(3))] for n in range(N + 1)])   # (N+1,3), row 0 = bare
        t[name] = np.array(GUESS[name], float)
        for ch in range(3):
            ok = (v[1:, ch] > 0.02) & (v[1:, ch] < 0.98) & (v[:-1, ch] > 0.02) & (v[:-1, ch] < 0.98)  # both ends unclipped
            if ok.any(): t[name][ch] = np.exp(np.median(np.log(v[1:, ch][ok] / v[:-1, ch][ok])))
    return {cmy: t["cyan"] ** cmy[0] * t["magenta"] ** cmy[1] * t["yellow"] ** cmy[2] for cmy in combos()}, t


def solve(img, grid, lut_path, dither, smooth=False):
    """img: float sRGB (H,W,3) at VX per pixel. Returns per-voxel-column c,m,y layer counts and white top (layers).
    dither: Floyd-Steinberg error weight (0 off, 1 full); below 1 keeps neighbours from jumping between extremes."""
    wk, lut = load_lut(lut_path)
    if smooth and lut_path: lut = smooth_lut(lut)[0]
    keys = list(lut); T = np.array([lut[k] for k in keys])                 # (K,3)
    lin = srgb_to_lin(img) * HIGHLIGHT                                    # never ask for bare white
    smin = np.exp(-wk * (MAX - FRONT - N * LH - MIN_WHITE_BACK))           # darkest the white back can make it
    b = max(1, round(grid / VX)); H, W = lin.shape[:2]; hb, wb = -(-H // b), -(-W // b)
    pad = np.pad(lin, ((0, hb * b - H), (0, wb * b - W), (0, 0)), mode="edge")
    cell = pad.reshape(hb, b, wb, b, 3).mean((1, 3))                        # colour per grid cell
    err_carry = np.zeros_like(cell)
    choice = np.zeros((hb, wb), int)
    for i in range(hb):                                                     # nearest mix by chromaticity (+ Floyd-Steinberg)
        for j in range(wb):
            want = np.clip(cell[i, j] + err_carry[i, j], 0, 1)
            s = np.clip((T @ want) / np.maximum((T * T).sum(1), 1e-9), smin, 1)  # white sets brightness, but only down to smin
            e = ((lab(s[:, None] * T) - lab(want)) ** 2).sum(1)                 # perceptual error (CIELAB)
            k = int(e.argmin()); choice[i, j] = k
            if dither:
                d = (want - s[k] * T[k]) * dither
                if j + 1 < wb: err_carry[i, j + 1] += d * 7 / 16
                if i + 1 < hb:
                    if j: err_carry[i + 1, j - 1] += d * 3 / 16
                    err_carry[i + 1, j] += d * 5 / 16
                    if j + 1 < wb: err_carry[i + 1, j + 1] += d * 1 / 16
    cmy = np.array(keys)[choice]                                            # (hb,wb,3)
    cmy = cmy.repeat(b, 0).repeat(b, 1)[:H, :W]
    Tpix = T[choice].repeat(b, 0).repeat(b, 1)[:H, :W]
    lum = lambda x: x @ np.array([0.2126, 0.7152, 0.0722])
    s = np.clip(lum(lin) / np.maximum(lum(Tpix), 1e-4), 1e-3, 1)            # brightness left for the white to set
    back = MIN_WHITE_BACK + np.clip(-np.log(s) / wk, 0, MAX - FRONT - N * LH - MIN_WHITE_BACK)
    top = np.round((FRONT + N * LH + back) / LH).astype(int)                # total height in layers (preview, swatch)
    return cmy, top, Tpix, s, wk, FRONT + N * LH + back


def labels(cmy, top, border_px, bed_view=False):
    """Voxel grid (X,Y,Z) of material ids 0 empty, 1 C, 2 M, 3 Y, 4 W; image row 0 = top of picture (max Y)."""
    H, W = top.shape; f, n = round(FRONT / LH), N
    zmax = round(MAX / LH)
    L = np.zeros((W + 2 * border_px, H + 2 * border_px, zmax), np.uint8)
    L[:, :, :zmax] = 4                                                       # border and everything start white, full height
    z = np.arange(zmax)
    core = np.zeros((W, H, zmax), np.uint8)
    c, m, y = (cmy[..., i].T[..., None] for i in range(3)); t = top.T[..., None]
    core[:] = 4
    core[(z >= f) & (z < f + c)] = 1
    core[(z >= f + c) & (z < f + c + m)] = 2
    core[(z >= f + c + m) & (z < f + c + m + y)] = 3
    core[z >= t] = 0
    core = core[::-1, ::-1] if bed_view else core[:, ::-1]                   # picture top at +Y; X mirrored only to read from the bed
    L[border_px:border_px + W, border_px:border_px + H] = core
    return L


def write_stl(path, L, mat, sx, sz, extra=None):
    """Closed surface of all voxels == mat (faces between mat and anything else)."""
    tris = []
    P = np.pad(L == mat, 1)
    for ax in range(3):
        for sgn in (1, -1):
            a = P; b = np.roll(P, -sgn, axis=ax)
            face = a & ~b
            idx = np.argwhere(face) - 1                                     # voxel coords (unpadded)
            if not len(idx): continue
            u, v = [k for k in range(3) if k != ax]
            idx = idx[np.lexsort((idx[:, u], idx[:, v], idx[:, ax]))]      # merge runs along u into one quad
            new = np.ones(len(idx), bool)
            new[1:] = (idx[1:, ax] != idx[:-1, ax]) | (idx[1:, v] != idx[:-1, v]) | (idx[1:, u] != idx[:-1, u] + 1)
            starts = np.flatnonzero(new); runs = np.diff(np.append(starts, len(idx)))
            o = idx[starts].astype(np.float64)
            if sgn > 0: o[:, ax] += 1
            q = np.zeros((len(o), 4, 3)); q[:] = o[:, None, :]
            q[:, 1, u] += runs; q[:, 2, u] += runs; q[:, 2, v] += 1; q[:, 3, v] += 1
            if (sgn > 0) != ((v - u) % 3 == 1): q = q[:, ::-1]               # outward winding
            tris.append(q[:, [0, 1, 2]]); tris.append(q[:, [0, 2, 3]])
    if not tris: return 0                                                # filament unused by this image: no file
    t = np.concatenate(tris) * np.array([sx, sx, sz])
    if extra is not None: t = np.concatenate([t, extra])
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    rec = np.zeros(len(t), dtype=[("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")])
    rec["n"] = nrm; rec["v"] = t.reshape(-1, 9)
    with open(path, "wb") as fh:
        fh.write(b"litho.py".ljust(80, b" ")); fh.write(struct.pack("<I", len(t))); fh.write(rec.tobytes())
    return len(t)


def heightfield(hmm, border_px, bed_view=False):
    """Closed solid from the top of the colour band (z0) to a smooth surface hmm (mm, per pixel); border at MAX.
    Smooth heights slice into clean contours (voxel steps would give jagged outlines on every layer)."""
    z0 = FRONT + N * LH
    h = np.pad(hmm.T[::-1, ::-1] if bed_view else hmm.T[:, ::-1], border_px, constant_values=MAX)   # oriented like labels()
    hp = np.pad(h, 1, mode="edge")
    node = (hp[:-1, :-1] + hp[1:, :-1] + hp[:-1, 1:] + hp[1:, 1:]) / 4     # heights at pixel corners
    X, Y = node.shape
    node[0, :] = node[-1, :] = node[:, 0] = node[:, -1] = MAX               # outer rim at full height
    gx, gy = np.meshgrid(np.arange(X) * VX, np.arange(Y) * VX, indexing="ij")
    top = np.stack([gx, gy, node], -1); bot = np.stack([gx, gy, np.full_like(node, z0)], -1)
    def grid(P, up):
        a, b, c, d = P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]
        t1, t2 = (np.stack([a, b, c], -2), np.stack([a, c, d], -2)) if up else (np.stack([a, c, b], -2), np.stack([a, d, c], -2))
        return np.concatenate([t1.reshape(-1, 3, 3), t2.reshape(-1, 3, 3)])
    walls = []
    for edge in (top[:, 0], top[-1, :], top[::-1, -1], top[0, ::-1]):     # rim, counter-clockwise seen from above
        e0 = edge.copy(); e1 = edge.copy(); e1[:, 2] = z0
        a, b, c, d = e1[:-1], e1[1:], e0[1:], e0[:-1]
        walls += [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    return np.concatenate([grid(top, True), grid(bot, False)] + walls)


def preview(Tpix, s, wk, top):
    """What the backlit print should look like under the model (not calibrated until a --lut exists)."""
    back = top * LH - FRONT - N * LH
    out = Tpix * np.exp(-wk * (back - MIN_WHITE_BACK))[..., None]
    return Image.fromarray((lin_to_srgb(out) * 255).astype(np.uint8))


def swatch(outdir):
    """Every c,m,y mix as a 6 mm tile at minimum white, plus a white-thickness ramp, inside a ring of four bright
    corner markers (thin white) so a photo can be located automatically. Layout in swatch.json, read from the bed side."""
    mixes = combos(); cols = 8; tile, gap = 6.0, 1.0
    rows = -(-len(mixes) // cols) + 2                                       # + two rows: white ramp
    pt, tt = round((tile + gap) / VX), round(tile / VX)
    H, W = (rows + 2) * pt, (cols + 2) * pt                                 # one empty cell ring for the markers
    cmy = np.zeros((H, W, 3), int); top = np.full((H, W), round(MAX / LH))
    thin = round((FRONT + N * LH + MIN_WHITE_BACK) / LH)
    def cell(r, c, h, m=(0, 0, 0)):
        cmy[r * pt:r * pt + tt, c * pt:c * pt + tt] = m; top[r * pt:r * pt + tt, c * pt:c * pt + tt] = h
    for r, c in ((0, 0), (0, cols + 1), (rows + 1, 0), (rows + 1, cols + 1)): cell(r, c, thin)
    for k, m in enumerate(mixes): cell(1 + k // cols, 1 + k % cols, thin, m)
    steps = np.linspace(FRONT + N * LH + MIN_WHITE_BACK, MAX, 2 * cols)
    first_ramp_row = 1 + -(-len(mixes) // cols)
    for k, h in enumerate(steps): cell(first_ramp_row + k // cols, 1 + k % cols, round(h / LH))
    return cmy, top, {"cols": cols, "rows": rows, "tile_mm": tile, "pitch_mm": tile + gap, "mixes": [list(m) for m in mixes],
                      "white_ramp_mm": [round(float(h), 2) for h in steps], "markers": "bright tiles in the 4 corner cells of a (rows+2) x (cols+2) grid",
                      "view": "smooth (bed) side"}


def main(a):
    if len(a) < 2 and "--swatch" not in a:
        sys.exit(__doc__)
    if "--swatch" in a:
        outdir = a[a.index("--swatch") + 1]; os.makedirs(outdir, exist_ok=True)
        cmy, top, meta = swatch(outdir); json.dump(meta, open(f"{outdir}/swatch.json", "w"), indent=1)
    else:
        src, outdir = a[0], a[1]; os.makedirs(outdir, exist_ok=True)
        w_mm, h_mm = (IMG_MM[1], IMG_MM[0]) if "--landscape" in a else IMG_MM
        if "--size" in a: w_mm, h_mm = map(float, a[a.index("--size") + 1].split("x"))    # test crops at true scale
        grid = float(a[a.index("--grid") + 1]) if "--grid" in a else 0.5
        lut = a[a.index("--lut") + 1] if "--lut" in a else None
        img = Image.open(src).convert("RGB").resize((round(w_mm / VX), round(h_mm / VX)), Image.LANCZOS)
        dither = float(a[a.index("--dither") + 1]) if "--dither" in a and a.index("--dither") + 1 < len(a) and not a[a.index("--dither") + 1].startswith("-") else float("--dither" in a)
        cmy, top, Tpix, s, wk, hmm = solve(np.asarray(img, np.float64) / 255, grid, lut, dither, "--smooth" in a)
        preview(Tpix, s, wk, top).save(f"{outdir}/preview.png")
    bed = "--swatch" in a or "--bed-view" in a
    L = labels(cmy, top, round(BORDER / VX), bed)
    assert L.shape[2] == round(MAX / LH) and set(np.unique(L)) <= {0, 1, 2, 3, 4}
    extra = None
    if "--swatch" not in a:                                                  # smooth white back above the colour band
        L = L[:, :, :round((FRONT + N * LH) / LH)]
        extra = heightfield(hmm, round(BORDER / VX), bed)
    for i, name in enumerate(MATS, 1):
        n = write_stl(f"{outdir}/{name}.stl", L, i, VX, LH, extra if name == "white" else None)
        print(f"{name:8s} {n:8d} triangles -> {outdir}/{name}.stl")
    print(f"panel {L.shape[0] * VX:.2f} x {L.shape[1] * VX:.2f} mm, up to {MAX} mm thick")


if __name__ == "__main__":
    main(sys.argv[1:])
