"""Khatm web app: enrollment (verifier), certificate + verification (buyer), audit log.

Run:  uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import io
import os
import secrets
import time
import uuid
from pathlib import Path

import cv2
import qrcode
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, db, storage, vision

STATIC = Path(__file__).resolve().parent / "static"
ADMIN_PIN = os.environ.get("KHATM_ADMIN_PIN", "")

app = FastAPI(title="Khatm")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


STORAGE_STATUS = {"backend": "local", "ok": True, "restored": 0, "error": None}


@app.on_event("startup")
def _startup() -> None:
    for d in (config.IMAGES_DIR, config.FEATURES_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if storage.backend():
        STORAGE_STATUS["backend"] = storage.backend()
        try:
            STORAGE_STATUS["restored"] = storage.restore()
        except Exception as e:  # keep serving; the health endpoint shows the problem
            STORAGE_STATUS.update(ok=False, error=f"{type(e).__name__}: {e}")
    db.init()
    refresh_reference_features()
    seed_bishts()


FEATURES_VERSION = "mask-2026-11-28"   # bump when engine/matcher.py changes what the features contain


def refresh_reference_features() -> None:
    """Recompute stored reference features from the stored enrollment photos when the engine changed,
    so old enrollments are compared with the same zari mask as new photos."""
    marker = config.FEATURES_DIR / "VERSION"
    if marker.exists() and marker.read_text().strip() == FEATURES_VERSION:
        return
    changed = []
    with db.session() as con:
        rows = con.execute("SELECT image_path, features_path FROM reference_images").fetchall()
    for r in rows:
        img = cv2.imread(str(resolve(r["image_path"])))
        if img is None:
            continue
        p = vision.prepare(img)
        feat = resolve(r["features_path"])
        vision.save_features(vision.reference_features(p), feat)
        changed.append(feat)
    marker.write_text(FEATURES_VERSION)
    if STORAGE_STATUS["backend"] != "local" and STORAGE_STATUS["ok"]:
        storage.push([*changed, marker])


def backup(tasks: BackgroundTasks, *paths: Path) -> None:
    if STORAGE_STATUS["backend"] != "local" and STORAGE_STATUS["ok"]:
        tasks.add_task(storage.push, [config.DB_PATH, *paths])


@app.get("/api/health")
def health():
    with db.session() as con:
        n = con.execute("SELECT COUNT(*) FROM bishts").fetchone()[0]
    return {"ok": True, "bishts": n, "storage": STORAGE_STATUS}


def require_admin(x_admin_pin: str = Header(default="")) -> None:
    if ADMIN_PIN and x_admin_pin != ADMIN_PIN:
        raise HTTPException(401, "admin pin required")


def rel(p: Path) -> str:
    """Store data paths relative to the data folder so the folder can move between hosts."""
    return str(Path(p).relative_to(config.DATA_DIR))


def resolve(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else config.DATA_DIR / q


def bisht_by_token(con, token: str):
    row = con.execute(
        "SELECT b.*, v.name AS verifier_name, v.organization FROM bishts b JOIN verifiers v ON v.id = b.verifier_id "
        "WHERE b.qr_token = ?", (token,)).fetchone()
    if not row:
        raise HTTPException(404, "unknown code")
    return row


# ---------- pages ----------

@app.get("/")
def root():
    return FileResponse(STATIC / "home.html")


@app.get("/api/stats")
def stats():
    with db.session() as con:
        return {"bishts": con.execute("SELECT COUNT(*) FROM bishts").fetchone()[0]}


@app.get("/api/sample")
def sample():
    """The most recently enrolled bisht, so the home page can link to a real certificate."""
    with db.session() as con:
        row = con.execute("SELECT qr_token FROM bishts ORDER BY created_at DESC LIMIT 1").fetchone()
    if not row:
        raise HTTPException(404)
    return {"token": row["qr_token"]}


@app.get("/admin")
def admin_page():
    return FileResponse(STATIC / "admin.html")


@app.get("/verify/{token}")
def verify_page(token: str):
    return FileResponse(STATIC / "verify.html")


# ---------- buyer API ----------

@app.get("/api/bisht/{token}")
def certificate(token: str):
    with db.session() as con:
        b = bisht_by_token(con, token)
        n_refs = con.execute("SELECT COUNT(*) FROM reference_images WHERE bisht_id = ?", (b["bisht_id"],)).fetchone()[0]
    return {"bisht_id": b["bisht_id"], "artisan_name": b["artisan_name"], "bisht_type": b["bisht_type"],
            "zari_type": b["zari_type"], "verifier": b["verifier_name"], "organization": b["organization"],
            "enrolled_at": b["created_at"], "references": n_refs, "guide_image": f"/api/guide/{token}.jpg"}


@app.get("/api/guide/{token}.jpg")
def guide_image(token: str):
    with db.session() as con:
        b = bisht_by_token(con, token)
        ref = con.execute("SELECT image_path FROM reference_images WHERE bisht_id = ? ORDER BY id LIMIT 1",
                          (b["bisht_id"],)).fetchone()
    if not ref:
        raise HTTPException(404)
    img = cv2.imread(str(resolve(ref["image_path"])))
    s = 720 / max(img.shape[:2])
    img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return Response(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes(), media_type="image/jpeg")


@app.post("/api/verify/{token}")
async def verify(token: str, tasks: BackgroundTasks, photo: UploadFile = File(...), demo: bool = Form(False)):
    data = await photo.read()
    with db.session() as con:
        b = bisht_by_token(con, token)
        refs = con.execute("SELECT id, image_path, features_path FROM reference_images WHERE bisht_id = ? ORDER BY id",
                           (b["bisht_id"],)).fetchall()
    try:
        prepared = vision.prepare(vision.decode(data))
    except Exception:
        raise HTTPException(400, "could not read the image")

    t_verify = time.time()
    attempt_img = config.IMAGES_DIR / f"q_{uuid.uuid4().hex}.jpg"
    cv2.imwrite(str(attempt_img), prepared.img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    problem = vision.quality_problem(prepared)
    decision, cohort_max = None, None
    if problem:
        result, reason, inliers, ratio, secs = "retake", problem, 0, 0.0, 0.0
    else:
        q = vision.query_features(prepared)
        decision = vision.match(prepared, [(r["id"], vision.load_features(resolve(r["features_path"]))) for r in refs], q=q)
        if vision.needs_cohort(decision):
            cohort = vision.builtin_cohort() + other_bishts_refs(b["bisht_id"])
            if cohort:
                cohort_max = vision.cohort_best(prepared, q, cohort)
        result = vision.decide(decision, cohort_max)
        reason = "weak_match" if result == "retake" else None
        inliers, ratio, secs = decision.inliers, decision.inlier_ratio, decision.seconds
        if cohort_max is not None:
            secs = time.time() - t_verify

    with db.session() as con:
        cur = con.execute(
            "INSERT INTO verification_attempts (bisht_id, result, reason, inliers, inlier_ratio, blur, glare, "
            "zari_fraction, seconds, image_path, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (b["bisht_id"], result, reason, inliers, ratio, prepared.blur, prepared.glare,
             prepared.zari_fraction, secs, rel(attempt_img), db.now()))
        attempt_id = cur.lastrowid
        db.audit(con, "buyer", "verify", b["bisht_id"], {"attempt": attempt_id, "result": result, "inliers": inliers})

    out = {"result": result, "reason": reason, "inliers": inliers, "seconds": round(secs, 1), "attempt": attempt_id,
           "coverage": round(decision.coverage, 2) if decision else 0,
           "bisht_id": b["bisht_id"], "organization": b["organization"], "enrolled_at": b["created_at"],
           "cohort_max": cohort_max}
    if demo and decision and decision.result is not None and decision.inliers > 0:
        ref_path = next(r["image_path"] for r in refs if r["id"] == decision.best_ref)
        viz = vision.draw(cv2.imread(str(resolve(ref_path))), prepared.img, decision.result)
        viz_path = config.IMAGES_DIR / f"viz_{attempt_id}.jpg"
        viz_path.write_bytes(viz)
        out["visual"] = f"/api/attempt/{attempt_id}/visual.jpg"
        backup(tasks, attempt_img, viz_path)
    else:
        backup(tasks, attempt_img)
    return out


def all_bishts_refs() -> dict[str, list[tuple[int, dict]]]:
    with db.session() as con:
        rows = con.execute("SELECT bisht_id, id, features_path FROM reference_images ORDER BY bisht_id, id").fetchall()
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(r["bisht_id"], []).append((r["id"], vision.load_features(resolve(r["features_path"]))))
    return groups


@app.post("/api/identify")
async def identify(tasks: BackgroundTasks, photo: UploadFile = File(...), demo: bool = Form(False)):
    """One link for everyone: find which enrolled bisht this photo belongs to, if any."""
    t0 = time.time()
    try:
        prepared = vision.prepare(vision.decode(await photo.read()))
    except Exception:
        raise HTTPException(400, "could not read the image")
    attempt_img = config.IMAGES_DIR / f"q_{uuid.uuid4().hex}.jpg"
    cv2.imwrite(str(attempt_img), prepared.img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    problem = vision.quality_problem(prepared)
    best_id, decision, second, result, reason = None, None, 0, "retake", problem
    if not problem:
        groups = all_bishts_refs()
        q = vision.query_features(prepared)
        best_id, second = vision.identify(prepared, q, groups)
        if best_id:
            decision = vision.match(prepared, groups[best_id], q=q)
            others = [refs for b, refs in groups.items() if b != best_id] + vision.builtin_cohort()
            cohort_max = max(second, vision.cohort_best(prepared, q, others)) if vision.needs_cohort(decision) else second
            result = vision.decide(decision, cohort_max)
            if decision.inliers >= config.STRONG_INLIERS and decision.coverage >= config.MIN_COVERAGE \
                    and decision.inliers < config.COHORT_RATIO * max(config.COHORT_FLOOR, second):
                result = "retake"   # two bishts both match strongly: never guess between them
        else:
            result = "mismatch"
        reason = "weak_match" if result == "retake" else None
    inliers = decision.inliers if decision else 0
    with db.session() as con:
        cur = con.execute(
            "INSERT INTO verification_attempts (bisht_id, result, reason, inliers, inlier_ratio, blur, glare, "
            "zari_fraction, seconds, image_path, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (best_id or "-", result, reason, inliers, decision.inlier_ratio if decision else 0.0, prepared.blur,
             prepared.glare, prepared.zari_fraction, time.time() - t0, rel(attempt_img), db.now()))
        attempt_id = cur.lastrowid
        db.audit(con, "buyer", "identify", best_id, {"attempt": attempt_id, "result": result, "inliers": inliers})
        b = bisht_by_id(con, best_id) if (best_id and result == "match") else None
    out = {"result": result, "reason": reason, "inliers": inliers, "seconds": round(time.time() - t0, 1),
           "attempt": attempt_id, "coverage": round(decision.coverage, 2) if decision else 0, "second": second}
    if b:
        out.update(bisht_id=b["bisht_id"], token=b["qr_token"], artisan_name=b["artisan_name"],
                   bisht_type=b["bisht_type"], organization=b["organization"], enrolled_at=b["created_at"])
    paths = [attempt_img]
    if demo and decision and decision.result is not None and decision.inliers > 0:
        with db.session() as con:
            ref = con.execute("SELECT image_path FROM reference_images WHERE id = ?", (decision.best_ref,)).fetchone()
        viz = vision.draw(cv2.imread(str(resolve(ref["image_path"]))), prepared.img, decision.result)
        viz_path = config.IMAGES_DIR / f"viz_{attempt_id}.jpg"
        viz_path.write_bytes(viz)
        out["visual"] = f"/api/attempt/{attempt_id}/visual.jpg"
        paths.append(viz_path)
    backup(tasks, *paths)
    return out


def bisht_by_id(con, bisht_id: str):
    return con.execute("SELECT b.*, v.organization FROM bishts b JOIN verifiers v ON v.id = b.verifier_id "
                       "WHERE b.bisht_id = ?", (bisht_id,)).fetchone()


def other_bishts_refs(bisht_id: str) -> list[list[tuple[int, dict]]]:
    """Reference features of other enrolled bishts, for the cohort check."""
    with db.session() as con:
        rows = con.execute("SELECT bisht_id, id, features_path FROM reference_images WHERE bisht_id != ? "
                           "ORDER BY bisht_id, id", (bisht_id,)).fetchall()
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(r["bisht_id"], []).append((r["id"], vision.load_features(resolve(r["features_path"]))))
    return list(groups.values())


@app.get("/api/attempt/{attempt_id}/visual.jpg")
def attempt_visual(attempt_id: int):
    p = config.IMAGES_DIR / f"viz_{attempt_id}.jpg"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


# ---------- verifier / admin API ----------

@app.get("/api/verifiers", dependencies=[Depends(require_admin)])
def verifiers():
    with db.session() as con:
        return [dict(r) for r in con.execute("SELECT id, name, organization FROM verifiers ORDER BY id")]


@app.post("/api/enroll", dependencies=[Depends(require_admin)])
async def enroll(tasks: BackgroundTasks, artisan_name: str = Form(...), bisht_type: str = Form(""), zari_type: str = Form(""),
                 notes: str = Form(""), verifier_id: int = Form(1), capture_type: str = Form("ambient"),
                 photos: list[UploadFile] = File(...)):
    accepted, report, saved = [], [], []
    for f in photos:
        try:
            p = vision.prepare(vision.decode(await f.read()))
        except Exception:
            report.append({"file": f.filename, "ok": False, "reason": "unreadable"})
            continue
        problem = vision.quality_problem(p)
        report.append({"file": f.filename, "ok": problem is None, "reason": problem, "blur": round(p.blur),
                       "glare": round(p.glare, 4), "zari": round(p.zari_fraction, 3)})
        if problem is None:
            accepted.append(p)
    if len(accepted) < 2:
        raise HTTPException(422, {"message": "need at least 2 good photos", "photos": report})

    bisht_id, token, saved = save_enrollment(accepted, artisan_name, bisht_type, zari_type, notes, verifier_id, capture_type)
    backup(tasks, *saved)
    return {"bisht_id": bisht_id, "token": token, "verify_url": f"/verify/{token}",
            "qr": f"/api/qr/{token}.png", "photos": report}


def save_enrollment(accepted, artisan_name, bisht_type, zari_type, notes, verifier_id=1, capture_type="ambient"):
    saved = []
    with db.session() as con:
        n = con.execute("SELECT COUNT(*) FROM bishts").fetchone()[0] + 1
        bisht_id = f"KH-{n:04d}"
        token = secrets.token_urlsafe(9)
        con.execute("INSERT INTO bishts (bisht_id, qr_token, verifier_id, artisan_name, bisht_type, zari_type, notes, "
                    "created_at) VALUES (?,?,?,?,?,?,?,?)",
                    (bisht_id, token, verifier_id, artisan_name.strip(), bisht_type.strip(), zari_type.strip(),
                     notes.strip(), db.now()))
        for i, p in enumerate(accepted, 1):
            img_path = config.IMAGES_DIR / f"{bisht_id}_ref{i}.jpg"
            feat_path = config.FEATURES_DIR / f"{bisht_id}_ref{i}.pt"
            cv2.imwrite(str(img_path), p.img, [cv2.IMWRITE_JPEG_QUALITY, 92])
            vision.save_features(vision.reference_features(p), feat_path)
            saved += [img_path, feat_path]
            con.execute("INSERT INTO reference_images (bisht_id, capture_type, image_path, features_path, blur, glare, "
                        "created_at) VALUES (?,?,?,?,?,?,?)",
                        (bisht_id, capture_type, rel(img_path), rel(feat_path), p.blur, p.glare, db.now()))
        db.audit(con, f"verifier:{verifier_id}", "enroll", bisht_id,
                 {"artisan": artisan_name.strip(), "references": len(accepted), "capture_type": capture_type})
    return bisht_id, token, saved


# friends' bishts from the field test (deploy/cohort/images/R{n}_Z{k}.jpg), enrolled once so the demo has several
SEED_BISHTS = {"R2": ("بشت 2", "آلي"), "R3": ("بشت 3", "يدوي حساوي"), "R4": ("بشت 4", "يدوي حساوي"),
               "R5": ("بشت 5", "يدوي حساوي"), "R6": ("بشت 6", "يدوي حساوي")}


def seed_bishts() -> None:
    if not config.SEED_DIR.exists():
        return
    with db.session() as con:
        done = {r["notes"] for r in con.execute("SELECT notes FROM bishts WHERE notes LIKE 'seed:%'")}
    changed = []
    for key, (name, kind) in SEED_BISHTS.items():
        if f"seed:{key}" in done:
            continue
        accepted = []
        for f in sorted(config.SEED_DIR.glob(f"{key}_*.jpg")):
            p = vision.prepare(vision.decode(f.read_bytes()))
            if vision.quality_problem(p) is None:
                accepted.append(p)
        if len(accepted) >= 2:
            _, _, saved = save_enrollment(accepted, name, kind, "ذهبي", f"seed:{key}")
            changed += saved
    if changed and STORAGE_STATUS["backend"] != "local" and STORAGE_STATUS["ok"]:
        storage.push([config.DB_PATH, *changed])


def public_base(request: Request) -> str:
    """Base URL as the phone sees it (behind serverless proxies the app itself sees http)."""
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}"


@app.get("/api/qr/{token}.png")
def qr_png(token: str, request: Request):
    with db.session() as con:
        bisht_by_token(con, token)
    base = config.BASE_URL or public_base(request)
    img = qrcode.make(f"{base}/verify/{token}", box_size=12, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/api/bishts", dependencies=[Depends(require_admin)])
def list_bishts():
    with db.session() as con:
        rows = con.execute(
            "SELECT b.bisht_id, b.qr_token, b.artisan_name, b.bisht_type, b.created_at, "
            "(SELECT COUNT(*) FROM reference_images r WHERE r.bisht_id = b.bisht_id) AS refs, "
            "(SELECT COUNT(*) FROM verification_attempts a WHERE a.bisht_id = b.bisht_id) AS attempts "
            "FROM bishts b ORDER BY b.created_at DESC").fetchall()
    return [dict(r) for r in rows]


@app.get("/api/attempts", dependencies=[Depends(require_admin)])
def attempts(limit: int = 50):
    with db.session() as con:
        rows = con.execute("SELECT id, bisht_id, result, reason, inliers, seconds, blur, glare, zari_fraction, created_at "
                           "FROM verification_attempts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/audit", dependencies=[Depends(require_admin)])
def audit_log(limit: int = 100):
    with db.session() as con:
        rows = con.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        chain = db.verify_chain(con)
    return {"chain": chain, "records": [dict(r) for r in rows]}
