"""Khatm field evaluation on Modal (separate app; never touches the live site's data).

Runs the exact production pipeline (app/vision.py + engine/matcher.py, same thresholds):
every bisht/lighting folder becomes a reference set (like an enrollment), and every other photo
is verified against it. Genuine = same bisht, other lighting. Impostor = any other bisht.

Deploy:  modal deploy deploy/eval_app.py
Use:     POST /start  (multipart: files named {BISHT}_{L}_{Z}.jpg) -> {"call_id"}
         GET  /result?call_id=...  -> 202 while running, then the JSON report
"""
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
LIGHTGLUE = "https://github.com/cvg/LightGlue/archive/refs/heads/main.zip"

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch", "torchvision", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install_from_requirements(str(ROOT / "deploy" / "modal" / "requirements.txt"))
    .run_commands(f'pip install --no-deps "lightglue @ {LIGHTGLUE}"')
    .env({"TORCH_HOME": "/root/.torch", "KHATM_DATA": "/tmp/khatm", "PYTHONUNBUFFERED": "1"})
    .run_commands("python -c \"from lightglue import SuperPoint, LightGlue; "
                  "SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint')\"")
    .add_local_file(ROOT / "engine" / "matcher.py", "/srv/engine/matcher.py")
    .add_local_dir(ROOT / "app", "/srv/app",
                   ignore=["__pycache__", "**/__pycache__", "README.md", "static"])
)
app = modal.App("khatm-eval")


@app.function(image=image, cpu=4.0, memory=8192, timeout=3600)
def evaluate(files: dict[str, bytes]) -> dict:
    import sys
    import time
    sys.path.insert(0, "/srv")
    from app import config, vision
    import engine.matcher as M  # noqa: F401  (vision imports it too)

    t0 = time.time()
    photos = {}
    for name, data in sorted(files.items()):
        stem = Path(name).stem
        b, light, z = stem.split("_")
        p = vision.prepare(vision.decode(data))
        photos[stem] = {"bisht": b, "light": light, "z": z, "p": p,
                        "quality": vision.quality_problem(p), "zari": round(p.zari_fraction, 3), "blur": round(p.blur)}
    # reference features (all rotations), only for photos that pass the quality gate, like enrollment
    ref_feats = {k: vision.reference_features(v["p"]) for k, v in photos.items() if v["quality"] is None}
    sets = {}
    for k, v in photos.items():
        if k in ref_feats:
            sets.setdefault(f'{v["bisht"]}_{v["light"]}', []).append(k)

    # one reference set per bisht for the cohort (first lighting), like enrolled bishts in a shop
    cohort_sets = {}
    for set_name in sorted(sets):
        cohort_sets.setdefault(set_name.split("_")[0], set_name)
    qfeat = {k: vision.query_features(v["p"]) for k, v in photos.items() if v["quality"] is None}

    rows = []
    for set_name, members in sorted(sets.items()):
        if len(members) < 2:          # enrollment needs at least 2 good photos
            continue
        sb, sl = set_name.split("_")
        refs = [(i, ref_feats[m]) for i, m in enumerate(members)]
        for qk, q in sorted(photos.items()):
            if qk in members:
                continue
            if q["bisht"] == sb and q["light"] == sl:
                continue
            kind = "genuine" if q["bisht"] == sb else "impostor"
            if q["quality"]:
                rows.append({"set": set_name, "query": qk, "kind": kind, "result": "retake", "result_worst": "retake",
                             "reason": q["quality"], "inliers": 0, "coverage": 0.0, "seconds": 0.0})
                continue
            d = vision.match(q["p"], refs, q=qfeat[qk])
            row = {"set": set_name, "query": qk, "kind": kind, "reason": None, "inliers": d.inliers,
                   "coverage": round(d.coverage, 3), "seconds": round(d.seconds, 2),
                   "plain": vision.decide(d), "cohort": None, "cohort_worst": None}
            if vision.needs_cohort(d):
                scores = {}
                for cb, cs in cohort_sets.items():
                    if cb == sb or qk in sets[cs]:
                        continue
                    crefs = [(i, ref_feats[m]) for i, m in enumerate(sets[cs])]
                    scores[cb] = vision.match(q["p"], crefs, top_k=2, q=qfeat[qk]).inliers
                real = max(scores.values(), default=0)
                worst = max((v for cb, v in scores.items() if cb != q["bisht"]), default=0)   # copy not enrolled
                row.update(cohort=real, cohort_worst=worst, scores=scores)
                row["result"] = vision.decide(d, real)
                row["result_worst"] = vision.decide(d, worst)
            else:
                row["result"] = row["result_worst"] = row["plain"]
            rows.append(row)
    return {
        "thresholds": {"match": config.MATCH_MIN_INLIERS, "retake": config.RETAKE_MIN_INLIERS,
                       "coverage": config.MIN_COVERAGE, "strong": config.STRONG_INLIERS, "ratio": config.COHORT_RATIO},
        "photos": {k: {kk: v[kk] for kk in ("bisht", "light", "z", "quality", "zari", "blur")} for k, v in photos.items()},
        "sets": sets, "rows": rows, "seconds": round(time.time() - t0, 1),
    }


@app.function(image=modal.Image.debian_slim(python_version="3.11").pip_install("fastapi[standard]", "python-multipart"))
@modal.asgi_app()
def web():
    from fastapi import FastAPI, File, UploadFile
    from fastapi.responses import JSONResponse

    api = FastAPI()

    @api.post("/start")
    async def start(files: list[UploadFile] = File(...)):
        payload = {f.filename: await f.read() for f in files}
        call = evaluate.spawn(payload)
        return {"call_id": call.object_id, "files": len(payload)}

    @api.get("/result")
    def result(call_id: str):
        call = modal.FunctionCall.from_id(call_id)
        try:
            return call.get(timeout=0)
        except TimeoutError:
            return JSONResponse({"status": "running"}, status_code=202)

    return api
