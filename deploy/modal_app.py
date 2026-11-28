"""Khatm on Modal (Starter plan: free monthly credits, CPU only, scales to zero).

Deploy:   modal deploy deploy/modal_app.py
Requires: a Modal secret named "khatm-admin" holding KHATM_ADMIN_PIN.

Cost controls: CPU only, at most one container, none when idle (shuts down 5 minutes after
the last request). Data lives in the "khatm-data" Volume, so it survives restarts.
"""
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent
LIGHTGLUE = "https://github.com/cvg/LightGlue/archive/refs/heads/main.zip"

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch", "torchvision", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install_from_requirements(str(ROOT / "deploy" / "modal" / "requirements.txt"))
    # --no-deps: LightGlue's own requirements pull desktop OpenCV (needs X11 libraries).
    .run_commands(f'pip install --no-deps "lightglue @ {LIGHTGLUE}"')
    .env({"TORCH_HOME": "/root/.torch", "KHATM_DATA": "/tmp/khatm", "KHATM_MODAL_VOLUME": "khatm-data",
          "KHATM_VOLUME_PATH": "/data", "PYTHONUNBUFFERED": "1"})
    # Bake the SuperPoint and LightGlue weights into the image (no download at cold start).
    .run_commands("python -c \"from lightglue import SuperPoint, LightGlue; "
                  "SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint')\"")
    .env({"KHATM_COHORT": "/srv/cohort/features", "KHATM_SEED": "/srv/cohort/images"})
    .add_local_file(ROOT / "engine" / "matcher.py", "/srv/engine/matcher.py", copy=True)
    .add_local_dir(ROOT / "app", "/srv/app", copy=True,
                   ignore=["__pycache__", "**/__pycache__", "README.md", "static/fonts", "static/icon.png"])
    .add_local_dir(ROOT / "deploy" / "cohort" / "images", "/srv/cohort/images", copy=True)
    .add_local_file(ROOT / "deploy" / "build_cohort.py", "/srv/build_cohort.py", copy=True)
    .run_commands("python /srv/build_cohort.py")
)

volume = modal.Volume.from_name("khatm-data", create_if_missing=True)
app = modal.App("khatm")


@app.function(
    image=image,
    cpu=2.0,
    memory=4096,
    volumes={"/data": volume},
    secrets=[modal.Secret.from_name("khatm-admin")],
    min_containers=0,       # scale to zero when idle
    max_containers=1,       # one container: bounded cost and a single SQLite writer
    scaledown_window=300,   # stop 5 minutes after the last request
    timeout=120,
)
@modal.concurrent(max_inputs=4)
@modal.asgi_app()
def web():
    import sys

    sys.path.insert(0, "/srv")
    from app.main import app as fastapi_app

    return fastapi_app
