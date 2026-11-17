"""Evaluate matching on a folder of images named {BISHT}_{CONDITION}_{SHOT}.jpg,
where CONDITION may span several parts (e.g. B03_P2_L1_Z2.jpg -> condition 'P2_L1').

Usage: python evaluate.py <images_dir> <output_dir>

Reports:
  1. All-pairs inlier counts, split into same-zone (genuine) vs different-zone (impostor).
  2. Verification scenario: each query photo vs the reference photos of every bisht taken
     under a DIFFERENT condition; score = max inliers over that bisht's references.
"""
from __future__ import annotations

import csv
import itertools
import sys
import time
from pathlib import Path

import cv2
import numpy as np

import matcher as M

USE_MASK = True


def parse(name: str) -> tuple[str, str, str]:
    """Split BISHT_<condition parts>_SHOT into (bisht, condition, shot).
    The condition is everything between the first and last parts, e.g. 'P1_L2' or 'L1'."""
    parts = Path(name).stem.split("_")
    return parts[0], "_".join(parts[1:-1]), parts[-1]


def draw_matches(img0, img1, res: M.MatchResult, path: Path, title: str) -> None:
    g1 = img1
    if res.rotation:
        code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[res.rotation]
        g1 = cv2.rotate(img1, code)
    h = max(img0.shape[0], g1.shape[0])
    pad = lambda im: cv2.copyMakeBorder(im, 0, h - im.shape[0], 0, 0, cv2.BORDER_CONSTANT)
    canvas = np.hstack([pad(img0), pad(g1)])
    off = img0.shape[1]
    if res.kpts0 is not None:
        for (x0, y0), (x1, y1), ok in zip(res.kpts0, res.kpts1, res.inlier_mask):
            if ok:
                cv2.line(canvas, (int(x0), int(y0)), (int(x1) + off, int(y1)), (60, 220, 60), 1, cv2.LINE_AA)
    cv2.putText(canvas, title, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 6, cv2.LINE_AA)
    cv2.putText(canvas, title, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 2, cv2.LINE_AA)
    scale = 2400 / canvas.shape[1]
    canvas = cv2.resize(canvas, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), canvas, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main(img_dir: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(Path(img_dir).glob("*.jpg"))
    names = [f.stem for f in files]
    t0 = time.time()
    imgs, f0, frots, qual = {}, {}, {}, {}
    for f in files:
        img = M.load(str(f))
        imgs[f.stem] = img
        qual[f.stem] = M.quality(img)
        g = M.preprocess(img)
        mask = M.zari_mask(img) if USE_MASK else None
        if mask is not None:
            cv2.imwrite(str(out / f"mask_{f.stem}.png"), cv2.resize(mask.astype(np.uint8) * 255, None, fx=0.25, fy=0.25))
        frots[f.stem] = M.extract_all_rotations(g, mask)
        f0[f.stem] = frots[f.stem][0]
    print(f"extracted {len(files)} images in {time.time() - t0:.1f}s")

    # Quality
    with open(out / "quality.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["image", "blur", "glare_ratio"])
        for n in names:
            w.writerow([n, f"{qual[n].blur:.1f}", f"{qual[n].glare_ratio:.4f}"])

    # 1. All pairs
    rows, results = [], {}
    for a, b in itertools.combinations(names, 2):
        res = M.match_best_rotation(f0[a], frots[b])
        results[(a, b)] = res
        ba, la, _ = parse(a)
        bb, lb, _ = parse(b)
        rows.append([a, b, "genuine" if ba == bb else "impostor", "same" if la == lb else "cross",
                     res.inliers, res.matches, f"{res.inlier_ratio:.3f}", res.rotation])
    with open(out / "pairs.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["a", "b", "label", "lighting", "inliers", "matches", "inlier_ratio", "rotation"])
        w.writerows(rows)
    print(f"matched {len(rows)} pairs in {time.time() - t0:.1f}s")

    gen = [r[4] for r in rows if r[2] == "genuine"]
    imp = [r[4] for r in rows if r[2] == "impostor"]
    gen_x = [r[4] for r in rows if r[2] == "genuine" and r[3] == "cross"]
    print("\n== All pairs (inliers) ==")
    print(f"genuine  n={len(gen):3d}  min={min(gen)}  median={int(np.median(gen))}  max={max(gen)}")
    print(f"  cross-light genuine n={len(gen_x):3d}  min={min(gen_x)}  median={int(np.median(gen_x))}")
    print(f"impostor n={len(imp):3d}  min={min(imp)}  median={int(np.median(imp))}  max={max(imp)}")

    # 2. Verification: query vs zone references under the other lighting (max over references)
    bishts = sorted({parse(n)[0] for n in names})
    lights = sorted({parse(n)[1] for n in names})
    ver = []
    for q in names:
        bq, lq, _ = parse(q)
        for z in bishts:
            refs = [n for n in names if parse(n)[0] == z and parse(n)[1] != lq]
            best = 0
            for r in refs:
                key = (r, q) if (r, q) in results else (q, r)
                best = max(best, results[key].inliers)
            ver.append([q, z, "genuine" if z == bq else "impostor", best])
    with open(out / "verification.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["query", "claimed_zone", "label", "max_inliers"])
        w.writerows(ver)
    vg = [v[3] for v in ver if v[2] == "genuine"]
    vi = [v[3] for v in ver if v[2] == "impostor"]
    print("\n== Verification (query vs other-lighting references, max inliers) ==")
    print(f"genuine  n={len(vg):2d}  values={sorted(vg)}")
    print(f"impostor n={len(vi):2d}  values={sorted(vi)}")
    if vg and vi:
        gap_ok = min(vg) > max(vi)
        print(f"separable: {gap_ok}  (min genuine {min(vg)} vs max impostor {max(vi)})")
        best_t, best_err = None, None
        for t in range(0, max(vg + vi) + 2):
            frr = sum(v < t for v in vg) / len(vg)
            far = sum(v >= t for v in vi) / len(vi)
            err = frr + far
            if best_err is None or err < best_err:
                best_t, best_err, best_frr, best_far = t, err, frr, far
        print(f"best threshold T={best_t}: FRR={best_frr:.1%}  FAR={best_far:.1%}")

    # Visuals: strongest cross-light genuine pair and strongest impostor pair
    def pick(label, lighting=None):
        cand = [r for r in rows if r[2] == label and (lighting is None or r[3] == lighting)]
        return max(cand, key=lambda r: r[4]) if cand else None
    for tag, r in (("genuine_cross_light", pick("genuine", "cross")), ("impostor_best", pick("impostor"))):
        if r:
            a, b = r[0], r[1]
            draw_matches(imgs[a], imgs[b], results[(a, b)], out / f"{tag}.jpg", f"{a} vs {b}: {r[4]} inliers")
    print(f"\ndone in {time.time() - t0:.1f}s -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
