"""Optional backup of the data folder to Google Cloud Storage.

Cloud Run keeps files only while an instance is alive, so with KHATM_GCS_BUCKET set the app
restores the data folder from the bucket at startup and uploads every new or changed file
after each write. KHATM_GCS_BUCKET=auto uses (and creates if needed) "<project>-khatm-data".
Without the variable nothing happens (laptop mode).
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


def restore() -> int:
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
    """Upload files (relative to DATA_DIR). Safe to call from a background task."""
    bucket = _get_bucket()
    if bucket is None:
        return
    with _lock:
        for p in paths:
            p = Path(p)
            if p.exists():
                bucket.blob(PREFIX + str(p.relative_to(config.DATA_DIR))).upload_from_filename(str(p))
