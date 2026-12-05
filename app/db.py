"""SQLite storage with a hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS verifiers (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, organization TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bishts (
  bisht_id TEXT PRIMARY KEY, qr_token TEXT UNIQUE NOT NULL, verifier_id INTEGER NOT NULL REFERENCES verifiers(id),
  artisan_name TEXT NOT NULL, bisht_type TEXT, zari_type TEXT, notes TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reference_images (
  id INTEGER PRIMARY KEY, bisht_id TEXT NOT NULL REFERENCES bishts(bisht_id), capture_type TEXT NOT NULL,
  image_path TEXT NOT NULL, features_path TEXT NOT NULL, blur REAL, glare REAL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS verification_attempts (
  id INTEGER PRIMARY KEY, bisht_id TEXT NOT NULL, result TEXT NOT NULL, reason TEXT, inliers INTEGER,
  inlier_ratio REAL, blur REAL, glare REAL, zari_fraction REAL, seconds REAL, image_path TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, target_id TEXT, details_json TEXT NOT NULL,
  prev_hash TEXT NOT NULL, record_hash TEXT NOT NULL, created_at TEXT NOT NULL);
"""

GENESIS = "0" * 64


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


@contextmanager
def session():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init() -> None:
    with session() as con:
        con.executescript(SCHEMA)
        if con.execute("SELECT COUNT(*) FROM verifiers").fetchone()[0] == 0:
            con.execute("INSERT INTO verifiers (name, organization, created_at) VALUES (?, ?, ?)",
                        ("نقطة توثيق القيصرية", "نقطة توثيق تجريبية — هاكاثون أحسائي ثون", now()))


def _hash(prev: str, actor: str, action: str, target: str | None, details: str, created_at: str) -> str:
    payload = json.dumps([prev, actor, action, target, details, created_at], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def audit(con: sqlite3.Connection, actor: str, action: str, target: str | None, details: dict) -> None:
    row = con.execute("SELECT record_hash FROM audit_logs ORDER BY id DESC LIMIT 1").fetchone()
    prev = row["record_hash"] if row else GENESIS
    d = json.dumps(details, ensure_ascii=False, sort_keys=True)
    ts = now()
    con.execute("INSERT INTO audit_logs (actor, action, target_id, details_json, prev_hash, record_hash, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)", (actor, action, target, d, prev, _hash(prev, actor, action, target, d, ts), ts))


def verify_chain(con: sqlite3.Connection) -> dict:
    prev = GENESIS
    rows = con.execute("SELECT * FROM audit_logs ORDER BY id").fetchall()
    for r in rows:
        expected = _hash(prev, r["actor"], r["action"], r["target_id"], r["details_json"], r["created_at"])
        if r["prev_hash"] != prev or r["record_hash"] != expected:
            return {"ok": False, "broken_at": r["id"], "records": len(rows)}
        prev = r["record_hash"]
    return {"ok": True, "records": len(rows), "head": prev}
