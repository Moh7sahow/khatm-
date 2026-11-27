"""Bake the cohort features into the Modal image (run at image build time).

deploy/cohort/images/R{n}_Z{k}.jpg: back-collar photos of reference bishts (friends' bishts, field test
27 Nov). They are never shown to buyers; a borderline match is compared against them (app/vision.py).
"""
import sys
from pathlib import Path

import torch

sys.path.insert(0, "/srv")
from app import vision  # noqa: E402

src, out = Path("/srv/cohort/images"), Path("/srv/cohort/features")
out.mkdir(parents=True, exist_ok=True)
groups: dict[str, list[Path]] = {}
for f in sorted(src.glob("*.jpg")):
    groups.setdefault(f.stem.split("_")[0], []).append(f)
for name, files in groups.items():
    feats = []
    for f in files:
        p = vision.prepare(vision.decode(f.read_bytes()))
        if vision.quality_problem(p) is None:
            feats.append({r: {k: v.cpu() for k, v in d.items()} for r, d in vision.reference_features(p).items()})
    torch.save(feats, out / f"{name}.pt")
    print(name, len(feats), "photos")
