"""Optional persistence of the data folder for serverless hosts.

Serverless containers keep local files only while they are alive. The app always works on a
local data folder (SQLite stays on a normal disk) and, when a backend is configured, restores
that folder at startup and copies every new or changed file out after each write:

- KHATM_MODAL_VOLUME=<name>: a Modal Volume mounted at KHATM_VOLUME_PATH (default /data);
  files are copied there and the volume is committed.
- KHATM_GCS_BUCKET=<name|auto>: a Google Cloud Storage bucket ("auto" -> "<project>-khatm-data").

Without either variable nothing happens (laptop mode).
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from . import config

log = logging.getLogger("khatm.storage")
PREFIX = "data/"
_bucket = None
_lock = threading.Lock()


def _get_bucket():
    global _bucket
    name = os.environ.get("KHATM_GCS_BUCKET", "").strip()
    if not name:
        return None
    if _bucket is None:
        import google.auth
        from google.cloud import storage

        if os.environ.get("STORAGE_EMULATOR_HOST"):  # local tests against fake-gcs-server
            from google.auth.credentials import AnonymousCredentials

            project = os.environ.get("GOOGLE_CLOUD_PROJECT", "khatm-test")
            client = storage.Client(project=project, credentials=AnonymousCredentials())
        else:
            _, project = google.auth.default()
            client = storage.Client(project=project)
        if name == "auto":
            name = f"{project}-khatm-data"
        bucket = client.bucket(name)
        if not bucket.exists():
            bucket = client.create_bucket(name, location=os.environ.get("KHATM_GCS_LOCATION", "us-central1"))
            log.info("created bucket %s", name)
        _bucket = bucket
    return _bucket


def backend() -> str | None:
    if os.environ.get("KHATM_MODAL_VOLUME"):
        return "modal"
    if os.environ.get("KHATM_GCS_BUCKET"):
        return "gcs"
    return None


VOLUME_PATH = Path(os.environ.get("KHATM_VOLUME_PATH", "/data"))


def _modal_volume():
    import modal

    return modal.Volume.from_name(os.environ["KHATM_MODAL_VOLUME"])


def restore() -> int:
    if backend() == "modal":
        import shutil

        n = 0
        for src in VOLUME_PATH.rglob("*"):
            if src.is_file():
                dest = config.DATA_DIR / src.relative_to(VOLUME_PATH)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                n += 1
        log.info("restored %d files from volume", n)
        return n
    bucket = _get_bucket()
    if bucket is None:
        return 0
    n = 0
    for blob in bucket.list_blobs(prefix=PREFIX):
        dest = config.DATA_DIR / blob.name[len(PREFIX):]
        dest.parent.mkdir(parents=True, exist_ok=True)
        blob.download_to_filename(str(dest))
        n += 1
    log.info("restored %d files from gs://%s", n, bucket.name)
    return n


def push(paths: list[Path]) -> None:
    """Copy files (under DATA_DIR) to the backend. Safe to call from a background task."""
    if backend() == "modal":
        import shutil

        with _lock:
            for p in map(Path, paths):
                if p.exists():
                    dest = VOLUME_PATH / p.relative_to(config.DATA_DIR)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, dest)
            _modal_volume().commit()
        return
    bucket = _get_bucket()
    if bucket is None:
        return
    with _lock:
        for p in paths:
            p = Path(p)
            if p.exists():
                bucket.blob(PREFIX + str(p.relative_to(config.DATA_DIR))).upload_from_filename(str(p))
