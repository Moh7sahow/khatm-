"""Prepare the image assets for the Khatm launch ad (motion/ad).

Everything is derived from real project material:
- motion/assets/collar.jpg       the real back-of-collar photo (zari)
- motion/assets/stitches.json    the SuperPoint keypoints the engine found on that photo
- brand/logo/khatm-logo-gold.svg the approved logo (word outline is copied verbatim)

Run:  python3 motion/ad/prep.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
MOTION = HERE.parent
ROOT = MOTION.parent
OUT = HERE / "assets"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(7)


def save(arr: np.ndarray, name: str, quality: int | None = None) -> None:
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    path = OUT / name
    if quality:
        img.save(path, quality=quality)
    else:
        img.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT), img.size)


collar = Image.open(MOTION / "assets" / "collar.jpg").convert("RGB")
c = np.asarray(collar).astype(np.float32)
W, H = collar.size

# 1. graded master plate: deeper blacks, warmer gold, gentle S-curve
x = c / 255.0
lum = (x @ np.array([0.299, 0.587, 0.114])) * 255
x = np.clip((x - 0.03) / 0.97, 0, 1)
x = x * x * (3 - 2 * x) * 0.55 + x * 0.45          # S-curve
x[..., 0] *= 1.04
x[..., 2] *= 0.88
save(x * 255, "plate.jpg", 95)

# 2. zari mask: gold/silver thread vs. black wool and the wooden table
hsv = np.asarray(collar.convert("HSV")).astype(np.float32)
v = hsv[..., 2] / 255
s = hsv[..., 1] / 255
mask = np.clip((v - 0.30) / 0.25, 0, 1) * np.clip((0.85 - s) / 0.3, 0.2, 1)
# kill the wooden table at the very bottom (reddish brown) — the photo has it below the collar
red_wood = (c[..., 0] > c[..., 1] * 1.35) & (v < 0.55)
mask[red_wood] *= 0.1
m = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
m.save(OUT / "zari_mask.png", optimize=True)
print("wrote zari_mask.png")

# 3. glint map: high-pass of luminance on the zari only -> where light catches the metal thread
L = Image.fromarray((lum).astype(np.uint8))
hp = np.asarray(L).astype(np.float32) - np.asarray(L.filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
gl = np.clip((hp - 10) * 5, 0, 255) * (np.asarray(m).astype(np.float32) / 255)
gl = np.clip(gl * (lum / 255) ** 2.5 * 1.6, 0, 255)
rgb = np.stack([gl * 1.0, gl * 0.86, gl * 0.6], -1)
save(rgb, "glint.jpg", 92)

# 4. the "copy": the same craft, but another piece — flipped, re-cropped, brassy, flatter, softer
cp = collar.transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(1.6))
y = np.asarray(cp).astype(np.float32) / 255
y = 0.25 + (y - 0.25) * 0.78
y[..., 0] *= 1.08
y[..., 1] *= 0.98
y[..., 2] *= 0.72
gray = y.mean(-1, keepdims=True)
y = gray + (y - gray) * 0.7
save(y * 255, "copy.jpg", 92)

# 5. black bisht wool: fine plain weave with fibre noise (tileable 1024)
N = 1024
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
period = 6.0
warp = 0.5 + 0.5 * np.sin(2 * np.pi * xx / period)
weft = 0.5 + 0.5 * np.sin(2 * np.pi * yy / period)
over = (np.floor(xx / period) + np.floor(yy / period)) % 2
weave = np.where(over > 0, warp * 0.8 + 0.2, weft * 0.8 + 0.2)
fib = rng.normal(0, 1, (N, N)).astype(np.float32)
fib = np.asarray(Image.fromarray(((fib * 30) + 128).clip(0, 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(1))).astype(np.float32) / 255
lo = rng.normal(0, 1, (N // 64, N // 64)).astype(np.float32)
lo = np.asarray(Image.fromarray(((lo * 40) + 128).clip(0, 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
val = 10 + weave * 16 + (fib - 0.5) * 14 + (lo - 0.5) * 18
wool = np.stack([val * 1.05, val * 0.97, val * 0.9], -1)
save(wool, "wool.jpg", 92)

# 6. paper for the certificate card
P = 512
paper = 236 + rng.normal(0, 1, (P, P)) * 4
paper = np.asarray(Image.fromarray(paper.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))).astype(np.float32)
fibres = np.zeros((P, P), np.float32)
for _ in range(260):
    x0, y0 = rng.integers(0, P, 2)
    ang = rng.uniform(0, np.pi)
    ln = rng.integers(6, 26)
    for t in range(ln):
        xi, yi = int(x0 + np.cos(ang) * t) % P, int(y0 + np.sin(ang) * t) % P
        fibres[yi, xi] -= 10
paper = paper + fibres
save(np.stack([paper, paper * 0.975, paper * 0.93], -1), "paper.jpg", 92)

# 7. film grain tiles (8 frames, cycled)
for i in range(8):
    g = rng.normal(128, 26, (540, 960))
    save(np.stack([g] * 3, -1), f"grain{i}.png")

# 8. data for the scene: real keypoints + edges, and the logo outlines
st = json.loads((MOTION / "assets" / "stitches.json").read_text())
svg = (ROOT / "brand" / "logo" / "khatm-logo-gold.svg").read_text()
paths = re.findall(r'<path d="([^"]+)"', svg)
word = max(paths, key=len)
data = {
    "plate": [W, H],
    "points": st["points"],
    "edges": st["edges"],
    "box": st["box"],
    "word": word,
    "viewBox": [184, -45, 494, 450],
}
(HERE / "data.js").write_text("window.KHATM = " + json.dumps(data) + ";\n")
print("wrote data.js")
