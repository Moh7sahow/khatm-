"""Convert and rename field photos for evaluation.

Input: a JSON manifest, a list of {"path": "<drive path>", "file": "<local downloaded file>"}.
The drive path follows the protocol layout:  B03/P1-L2/IMG_1234.HEIC  or  B03/cone/IMG_1240.HEIC

Output: JPEGs named B03_P1_L2_Z1.jpg, B03_cone_Z2.jpg ... in <out_dir>.
Shots (Z1, Z2, Z3...) are numbered by file name order inside each folder (iPhone names
are sequential, so this is capture order).

Usage: python import_photos.py manifest.json <out_dir>
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import PurePosixPath, Path

import pillow_heif
from PIL import Image, ImageOps

pillow_heif.register_heif_opener()

BISHT_RE = re.compile(r"^[Bb](\d+)$")


def condition_tag(folder: str) -> str:
    """'P1-L2' -> 'P1_L2', 'cone' -> 'cone'."""
    return folder.strip().replace("-", "_").replace(" ", "")


def main(manifest: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    entries = json.loads(Path(manifest).read_text(encoding="utf-8"))
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    skipped = []
    for e in entries:
        parts = PurePosixPath(e["path"]).parts
        if len(parts) < 3 or not BISHT_RE.match(parts[-3]):
            skipped.append(e["path"])
            continue
        bisht = f"B{int(BISHT_RE.match(parts[-3]).group(1)):02d}"
        groups[(bisht, condition_tag(parts[-2]))].append(e)

    n = 0
    for (bisht, cond), items in sorted(groups.items()):
        items.sort(key=lambda e: PurePosixPath(e["path"]).name)
        for i, e in enumerate(items, 1):
            img = ImageOps.exif_transpose(Image.open(e["file"])).convert("RGB")
            img.save(out / f"{bisht}_{cond}_Z{i}.jpg", quality=95)
            n += 1
        print(f"{bisht} {cond}: {len(items)} photos")
    print(f"wrote {n} images to {out}")
    if skipped:
        print(f"skipped {len(skipped)} files not in B##/<condition>/ layout:")
        for p in skipped:
            print("  ", p)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
