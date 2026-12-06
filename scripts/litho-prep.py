#!/usr/bin/env python3
"""Prepare a photo for a colour lithophane and preview what the print can show. Local only, no API.
  litho-prep.py photo.png [--landscape] [--crop L,T,R,B] [--grid 0.8] [--levels 6] [--sat 1.15]
--crop is in fractions of the image (e.g. 0.1,0,0.9,0.8). Default: centre crop to the frame aspect.
Writes <photo>-litho.png (upload this, 10 px/mm) and <photo>-preview.png (left: prepared, right: simulated print).
The simulation: colour on a --grid mm grid with --levels steps per C/M/Y channel (Snapmaker Lab: 0.8 mm, ~6),
brightness detail on a 0.25 mm grid. It shows coarseness and lost detail, not exact printed colours."""
import sys
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

W_MM, H_MM, PX_MM = 104, 140, 10   # frame image area (portrait) and output resolution


def arg(a, name, default):
    return type(default)(a[a.index(name) + 1]) if name in a else default


def crop_to(img, aspect, box):
    w, h = img.size
    if box:
        l, t, r, b = (float(v) for v in box.split(","))
        img = img.crop((int(l * w), int(t * h), int(r * w), int(b * h))); w, h = img.size
    if w / h > aspect:                       # too wide: trim sides
        nw = int(h * aspect); return img.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    nh = int(w / aspect); return img.crop((0, (h - nh) // 2, w, (h + nh) // 2))


def tone(img, sat):
    img = img.filter(ImageFilter.MedianFilter(3))                                   # speckle and JPEG noise
    x = np.asarray(img, dtype=np.float32) / 255
    x = 0.06 + 0.88 * x ** 0.9                    # no pure black (opaque mud) or pure white (empty colour), lift shadows
    img = Image.fromarray((x * 255).round().astype(np.uint8))
    img = img.filter(ImageFilter.UnsharpMask(radius=25, percent=35, threshold=0))  # local contrast on faces
    img = img.filter(ImageFilter.UnsharpMask(radius=4, percent=70, threshold=2))   # edges at the colour-grid scale
    return ImageEnhance.Color(img).enhance(sat)


def simulate(img, grid_mm, levels):
    w, h = img.size
    cw, ch = max(1, round(w / PX_MM / grid_mm)), max(1, round(h / PX_MM / grid_mm))
    col = np.asarray(img.resize((cw, ch), Image.LANCZOS), dtype=np.float32) / 255
    col = 1 - np.round((1 - col) * (levels - 1)) / (levels - 1)                     # quantise C/M/Y thickness steps
    col = np.asarray(Image.fromarray((col * 255).astype(np.uint8)).resize((w, h), Image.NEAREST), dtype=np.float32) / 255
    lum = lambda im: np.asarray(im.convert("L"), dtype=np.float32) / 255 + 1e-3
    fine = lum(img.resize((round(w / PX_MM / 0.25), round(h / PX_MM / 0.25)), Image.LANCZOS).resize((w, h), Image.BILINEAR))
    coarse = lum(Image.fromarray((col * 255).astype(np.uint8)))
    out = np.clip(col * (fine / coarse)[..., None], 0, 1)                          # fine brightness on coarse colour
    return Image.fromarray((out * 255).astype(np.uint8))


def main(a):
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    src = a[0]
    landscape = "--landscape" in a
    w_mm, h_mm = (H_MM, W_MM) if landscape else (W_MM, H_MM)
    img = Image.open(src).convert("RGB")
    img = crop_to(img, w_mm / h_mm, arg(a, "--crop", "")).resize((w_mm * PX_MM, h_mm * PX_MM), Image.LANCZOS)
    img = tone(img, arg(a, "--sat", 1.15))
    sim = simulate(img, arg(a, "--grid", 0.8), arg(a, "--levels", 6))
    assert img.size == sim.size == (w_mm * PX_MM, h_mm * PX_MM)
    stem = src.rsplit(".", 1)[0]
    img.save(f"{stem}-litho.png")
    both = Image.new("RGB", (img.width * 2 + 20, img.height), "white")
    both.paste(img, (0, 0)); both.paste(sim, (img.width + 20, 0))
    both.save(f"{stem}-preview.png")
    print(f"-> {stem}-litho.png ({img.width}x{img.height}, upload this)\n-> {stem}-preview.png (left prepared, right simulated print)")


if __name__ == "__main__":
    main(sys.argv[1:])
