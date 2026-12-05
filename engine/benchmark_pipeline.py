"""Benchmark the app's verification pipeline for one feature extractor.

Enrolls B01's phone photos (B01_P1_*) as references exactly like /api/enroll, then verifies
every other photo exactly like /api/verify (pre-screen, LightGlue on top candidates, RANSAC,
coverage rule, decision). Run once per extractor (the model is chosen at import time):

  KHATM_FEATURES=superpoint python engine/benchmark_pipeline.py <photos_dir> <out.json>
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config, vision  # noqa: E402


def main(photos: str, out: str) -> None:
    files = sorted(Path(photos).glob("*.jpg"))
    refs, rows = [], []
    t0 = time.time()
    for i, f in enumerate([f for f in files if f.stem.startswith("B01_P1_")], 1):
        p = vision.prepare(vision.decode(f.read_bytes()))
        refs.append((i, vision.reference_features(p)))
    enroll_s = time.time() - t0
    for f in files:
        if f.stem.startswith("B01_P1_"):
            continue
        p = vision.prepare(vision.decode(f.read_bytes()))
        problem = vision.quality_problem(p)
        d = vision.match(p, refs)
        rows.append({"photo": f.stem, "genuine": f.stem.startswith("B01_"), "quality": problem,
                     "inliers": d.inliers, "coverage": round(d.coverage, 3), "seconds": round(d.seconds, 2),
                     "decision": "retake" if problem else vision.decide(d)})
    result = {"features": vision.M.FEATURES, "keypoints": vision.M.MAX_KEYPOINTS, "enroll_seconds": round(enroll_s, 1),
              "thresholds": {"match_inliers": config.MATCH_MIN_INLIERS, "retake_inliers": config.RETAKE_MIN_INLIERS,
                             "coverage": config.MIN_COVERAGE}, "rows": rows}
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
