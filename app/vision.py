"""Bridge between the web app and engine/matcher.py."""
from __future__ import annotations

import io
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pi_heif
import torch
from PIL import Image, ImageOps

from . import config

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import matcher as M  # noqa: E402

pi_heif.register_heif_opener()


@dataclass
class Prepared:
    img: np.ndarray          # BGR, resized
    gray: np.ndarray         # preprocessed grayscale
    mask: np.ndarray         # zari mask
    blur: float
    glare: float
    zari_fraction: float


def decode(data: bytes) -> np.ndarray:
    """Any phone photo (JPEG/PNG/HEIC) -> upright, resized BGR array."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    return M.resize_long(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR))


def prepare(img: np.ndarray) -> Prepared:
    q = M.quality(img)
    mask = M.zari_mask(img)
    return Prepared(img, M.preprocess(img), mask, q.blur, q.glare_ratio, float(mask.mean()))


def quality_problem(p: Prepared) -> str | None:
    if p.zari_fraction < config.MIN_ZARI_FRACTION:
        return "no_zari"
    if p.blur < config.MIN_BLUR:
        return "blurry"
    if p.glare > config.MAX_GLARE:
        return "glare"
    return None


def reference_features(p: Prepared) -> dict[int, dict]:
    """Reference features for all four rotations, computed once at enrollment so a buyer's
    photo needs a single extraction whatever way the phone was held."""
    return M.extract_all_rotations(p.gray, p.mask)


def save_features(feats: dict[int, dict], path: Path) -> None:
    torch.save({r: {k: v.cpu() for k, v in f.items()} for r, f in feats.items()}, path)


def load_features(path: Path) -> dict[int, dict]:
    return torch.load(path, weights_only=True)


@dataclass
class Decision:
    inliers: int
    inlier_ratio: float
    seconds: float
    best_ref: int | None
    result: M.MatchResult | None
    coverage: float = 0.0     # area of the matched stitches / area of zari in the query photo


def coverage(res: M.MatchResult, mask: np.ndarray) -> float:
    """How much of the visible zari the matched stitches cover. Repetitive edges (the comb teeth)
    can produce many shifted matches in a narrow strip; genuine matches spread across the band."""
    pts = res.kpts1[res.inlier_mask]
    if len(pts) < 4:
        return 0.0
    return float(cv2.contourArea(cv2.convexHull(pts.astype(np.float32))) / max(int(mask.sum()), 1))


def query_features(query: Prepared) -> dict:
    return M.extract(query.gray, query.mask)


def match(query: Prepared, refs: list[tuple[int, dict[int, dict]]], top_k: int = 3, q: dict | None = None) -> Decision:
    """One extraction of the query; a fast descriptor pre-screen ranks every (reference, rotation)
    pair, then LightGlue + RANSAC runs only on the top_k candidates."""
    t0 = time.time()
    if q is None:
        q = query_features(query)
    ranked = sorted(((M.quick_score(f, q), ref_id, r) for ref_id, rots in refs for r, f in rots.items()),
                    key=lambda t: t[0], reverse=True)
    feats = {ref_id: rots for ref_id, rots in refs}
    best, best_id = None, None
    # First pass on the top candidates; a borderline result gets a second look at the next ones.
    for batch in (ranked[:top_k], ranked[top_k:top_k * 2]):
        if best is not None and best.inliers >= config.MATCH_MIN_INLIERS:
            break
        for _, ref_id, r in batch:
            res = M.match_features(feats[ref_id][r], q)
            res.rotation = r
            if best is None or res.inliers > best.inliers:
                best, best_id = res, ref_id
            if best.inliers >= config.EARLY_STOP_INLIERS:
                break
    if best is None:
        return Decision(0, 0.0, time.time() - t0, None, None)
    return Decision(best.inliers, best.inlier_ratio, time.time() - t0, best_id, best, coverage(best, query.mask))


def needs_cohort(d: Decision) -> bool:
    """A match that is not overwhelming, or whose stitches sit in a narrow strip: check it against
    other bishts before saying yes."""
    if d.inliers < config.MATCH_MIN_INLIERS or d.coverage < config.MIN_COVERAGE_COHORT:
        return False
    return d.inliers < config.STRONG_INLIERS or d.coverage < config.MIN_COVERAGE


def cohort_best(query: Prepared, q: dict, cohort: list[list[tuple[int, dict[int, dict]]]], top_k: int = 4) -> int:
    """Best inlier count of the photo against other bishts. One fast descriptor pre-screen ranks every
    (bisht, photo, rotation); LightGlue + RANSAC runs only on the top few, so it adds a few seconds."""
    ranked = sorted(((M.quick_score(f, q), f) for refs in cohort[:config.COHORT_MAX_BISHTS]
                     for _, rots in refs for f in rots.values()), key=lambda t: t[0], reverse=True)
    return max((M.match_features(f, q).inliers for _, f in ranked[:top_k]), default=0)


def identify(query: Prepared, q: dict, groups: dict[str, list[tuple[int, dict[int, dict]]]], top_k: int = 8):
    """Which bisht does the photo belong to? A fast descriptor pre-screen ranks every (bisht, photo,
    rotation); LightGlue + RANSAC runs on the top few. Returns (best bisht id or None, second-best inliers)."""
    ranked = sorted(((M.quick_score(f, q), b, f) for b, refs in groups.items() for _, rots in refs for f in rots.values()),
                    key=lambda t: t[0], reverse=True)
    best: dict[str, int] = {}
    for _, b, f in ranked[:top_k]:
        best[b] = max(best.get(b, 0), M.match_features(f, q).inliers)
    if not best:
        return None, 0
    order = sorted(best.items(), key=lambda kv: kv[1], reverse=True)
    return order[0][0], (order[1][1] if len(order) > 1 else 0)


def decide(d: Decision, cohort_max: int | None = None) -> str:
    enough = d.inliers >= config.MATCH_MIN_INLIERS
    if enough and d.coverage >= config.MIN_COVERAGE and (d.inliers >= config.STRONG_INLIERS or cohort_max is None):
        return "match"
    if enough and d.coverage >= config.MIN_COVERAGE_COHORT and cohort_max is not None:
        if d.inliers >= config.COHORT_RATIO * max(config.COHORT_FLOOR, cohort_max):
            return "match"
        # the photo fits another bisht about as well: a different piece, or a poor photo
        return "mismatch" if cohort_max * config.COHORT_RATIO >= d.inliers * 1.5 else "retake"
    if d.inliers >= config.RETAKE_MIN_INLIERS:
        return "retake"
    return "mismatch"


def draw(ref_img: np.ndarray, query_img: np.ndarray, res: M.MatchResult) -> bytes:
    """Side-by-side picture with the matched stitches (demo mode)."""
    ref = ref_img
    if res.rotation:  # keypoints of the reference are in its rotated frame
        code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[res.rotation]
        ref = cv2.rotate(ref_img, code)
    q = query_img
    h = max(ref.shape[0], q.shape[0])
    pad = lambda im: cv2.copyMakeBorder(im, 0, h - im.shape[0], 0, 0, cv2.BORDER_CONSTANT)
    canvas = np.hstack([pad(ref), pad(q)])
    off = ref.shape[1]
    for (x0, y0), (x1, y1), ok in zip(res.kpts0, res.kpts1, res.inlier_mask):
        if ok:
            cv2.line(canvas, (int(x0), int(y0)), (int(x1) + off, int(y1)), (80, 205, 90), 2, cv2.LINE_AA)
    s = 1400 / canvas.shape[1]
    canvas = cv2.resize(canvas, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes()


_COHORT: list[list[tuple[int, dict[int, dict]]]] | None = None


def builtin_cohort() -> list[list[tuple[int, dict[int, dict]]]]:
    """Reference bishts shipped with the app (deploy/cohort): never shown to buyers, only compared."""
    global _COHORT
    if _COHORT is None:
        _COHORT = []
        if config.SEED_DIR.exists():   # the reference bishts are enrolled now (main.seed_bishts)
            return _COHORT
        for f in sorted(config.COHORT_DIR.glob("*.pt")) if config.COHORT_DIR.exists() else []:
            photos = torch.load(f, weights_only=True)
            _COHORT.append(list(enumerate(photos)))
    return _COHORT
