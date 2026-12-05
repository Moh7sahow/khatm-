"""Khatm matching engine: quality gate, preprocessing, SuperPoint + LightGlue, RANSAC homography."""
from __future__ import annotations

import os
from dataclasses import dataclass

import cv2
import numpy as np
import torch
from lightglue import ALIKED, DISK, LightGlue, SuperPoint
from lightglue.utils import rbd

LONG_SIDE = 1600          # resize so the longest image side is this many pixels
MAX_KEYPOINTS = int(os.environ.get("KHATM_KP", 2048))
RANSAC_THRESH = 6.0       # reprojection threshold in pixels (at LONG_SIDE scale)
ROTATIONS = (0, 90, 180, 270)

torch.set_grad_enabled(False)
_device = torch.device("cpu")
# Feature extractor. Licences: superpoint = Magic Leap, non-commercial only;
# aliked = BSD-3-Clause; disk = Apache-2.0. LightGlue itself is Apache-2.0.
FEATURES = os.environ.get("KHATM_FEATURES", "superpoint")
_EXTRACTORS = {"superpoint": SuperPoint, "aliked": ALIKED, "disk": DISK}
_extractor = _EXTRACTORS[FEATURES](max_num_keypoints=MAX_KEYPOINTS).eval().to(_device)
_matcher = LightGlue(features=FEATURES).eval().to(_device)


@dataclass
class Quality:
    blur: float           # Laplacian variance; higher = sharper
    glare_ratio: float    # fraction of near-saturated pixels


@dataclass
class MatchResult:
    inliers: int
    matches: int
    inlier_ratio: float
    rotation: int
    kpts0: np.ndarray | None = None
    kpts1: np.ndarray | None = None
    inlier_mask: np.ndarray | None = None


def load(path: str) -> np.ndarray:
    """Load BGR image (EXIF orientation applied) and resize to LONG_SIDE."""
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(path)
    return resize_long(img)


def resize_long(img: np.ndarray) -> np.ndarray:
    """Downscale so the longest side is at most LONG_SIDE pixels."""
    h, w = img.shape[:2]
    s = LONG_SIDE / max(h, w)
    if s < 1:
        img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    return img


def quality(img: np.ndarray) -> Quality:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    v = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2]
    glare = float((v >= 250).mean())
    return Quality(blur=blur, glare_ratio=glare)


def preprocess(img: np.ndarray) -> np.ndarray:
    """CLAHE on the L channel to even out metallic glare and lighting; returns grayscale."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab[..., 0] = clahe.apply(lab[..., 0])
    return cv2.cvtColor(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), cv2.COLOR_BGR2GRAY)


def _rotate(gray: np.ndarray, deg: int) -> np.ndarray:
    if deg == 0:
        return gray
    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[deg]
    return cv2.rotate(gray, code)


def zari_mask(img: np.ndarray) -> np.ndarray:
    """Mask of gold zari (yellow, saturated, bright). Dilated a little to keep silver motifs inside the band.
    Excludes black wool, white tape and background."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    gold = ((h >= 12) & (h <= 40) & (s >= 70) & (v >= 70)).astype(np.uint8) * 255
    # Light clean-up first so the band stays whole but stays apart from table glints and cloth patches,
    # which also pass the colour test and gave false matches between bishts (field test, 27 Nov).
    gold = cv2.morphologyEx(gold, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    gold = cv2.morphologyEx(gold, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(gold, connectivity=8)
    if n > 2:
        areas = stats[1:, cv2.CC_STAT_AREA]
        gold = np.isin(labels, 1 + np.flatnonzero(areas >= 0.10 * areas.max())).astype(np.uint8) * 255
    gold = cv2.morphologyEx(gold, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    gold = cv2.morphologyEx(gold, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    # fill holes inside the band: silver motifs and dark stitches are part of the zari
    contours, _ = cv2.findContours(gold, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(gold, contours, -1, 255, thickness=cv2.FILLED)
    return gold > 0


def extract(gray: np.ndarray, mask: np.ndarray | None = None) -> dict:
    t = torch.from_numpy(gray).float()[None, None] / 255.0
    feats = _extractor.extract(t.to(_device))
    if mask is not None:
        kp = feats["keypoints"][0].round().long()
        x = kp[:, 0].clamp(0, mask.shape[1] - 1)
        y = kp[:, 1].clamp(0, mask.shape[0] - 1)
        keep = torch.from_numpy(mask)[y, x]
        feats = {
            k: (v[:, keep] if k in ("keypoints", "keypoint_scores", "descriptors") else v)
            for k, v in feats.items()
        }
    return feats


def extract_all_rotations(gray: np.ndarray, mask: np.ndarray | None = None) -> dict[int, dict]:
    return {r: extract(_rotate(gray, r), None if mask is None else _rotate(mask.astype(np.uint8), r) > 0)
            for r in ROTATIONS}


def match_features(f0: dict, f1: dict) -> MatchResult:
    out = rbd(_matcher({"image0": f0, "image1": f1}))
    k0, k1 = rbd(f0)["keypoints"], rbd(f1)["keypoints"]
    m = out["matches"]
    p0 = k0[m[:, 0]].cpu().numpy()
    p1 = k1[m[:, 1]].cpu().numpy()
    n = len(m)
    if n < 8:
        return MatchResult(0, n, 0.0, 0, p0, p1, np.zeros(n, bool))
    _, mask = cv2.findHomography(p0, p1, cv2.USAC_MAGSAC, RANSAC_THRESH, confidence=0.999, maxIters=10000)
    if mask is None:
        return MatchResult(0, n, 0.0, 0, p0, p1, np.zeros(n, bool))
    mask = mask.ravel().astype(bool)
    inl = int(mask.sum())
    return MatchResult(inl, n, inl / n, 0, p0, p1, mask)


def quick_score(f0: dict, f1: dict) -> int:
    """Fast pre-screen: mutual-nearest-neighbour descriptor matches + RANSAC inlier count.
    Much cheaper than LightGlue; used only to rank candidate (reference, rotation) pairs."""
    d0 = rbd(f0)["descriptors"]
    d1 = rbd(f1)["descriptors"]
    if len(d0) < 8 or len(d1) < 8:
        return 0
    sim = d0 @ d1.T
    nn01 = sim.argmax(1)
    nn10 = sim.argmax(0)
    idx0 = torch.arange(len(d0))
    mutual = nn10[nn01] == idx0
    good = mutual & (sim[idx0, nn01] > 0.75)
    i0 = idx0[good]
    i1 = nn01[good]
    if len(i0) < 8:
        return 0
    p0 = rbd(f0)["keypoints"][i0].cpu().numpy()
    p1 = rbd(f1)["keypoints"][i1].cpu().numpy()
    _, mask = cv2.findHomography(p0, p1, cv2.USAC_MAGSAC, RANSAC_THRESH, confidence=0.99, maxIters=2000)
    return 0 if mask is None else int(mask.sum())


def match_best_rotation(ref: dict, query_rots: dict[int, dict]) -> MatchResult:
    """Match a reference (rotation 0) against every rotation of the query; keep the best."""
    best = None
    for r, fq in query_rots.items():
        res = match_features(ref, fq)
        res.rotation = r
        if best is None or res.inliers > best.inliers:
            best = res
    return best
