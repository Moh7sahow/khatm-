"""Publish the Khatm app to a Hugging Face Docker Space.

Usage:  HF_TOKEN=<token> python deploy/push_space.py [space_name]

Uploads only text files (Python, HTML/CSS/JS, SVG), so no LFS storage is needed.
Sets the admin PIN as a Space secret (generated if KHATM_ADMIN_PIN is not set) and the
public base URL used inside QR codes as a Space variable.
"""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi

ROOT = Path(__file__).resolve().parent.parent
SPACE_DIR = ROOT / "deploy" / "space"

FILES = {
    "Dockerfile": SPACE_DIR / "Dockerfile",
    "README.md": SPACE_DIR / "README.md",
    "requirements.txt": SPACE_DIR / "requirements.txt",
    "engine/matcher.py": ROOT / "engine" / "matcher.py",
    **{f"app/{p.name}": p for p in (ROOT / "app").glob("*.py")},
    **{f"app/static/{n}": ROOT / "app" / "static" / n for n in (
        "style.css", "fonts.css", "verify.html", "verify.js", "admin.html", "admin.js",
        "logo-gold.svg", "logo-ink.svg", "icon.svg")},
}


def main(space_name: str = "khatm") -> None:
    api = HfApi(token=os.environ["HF_TOKEN"])
    user = api.whoami()["name"]
    repo_id = f"{user}/{space_name}"
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True, private=False)
    base_url = f"https://{user.lower().replace('_', '-')}-{space_name.lower()}.hf.space"

    pin = os.environ.get("KHATM_ADMIN_PIN") or f"{secrets.randbelow(10**6):06d}"
    api.add_space_secret(repo_id, "KHATM_ADMIN_PIN", pin)
    api.add_space_variable(repo_id, "KHATM_BASE_URL", base_url)

    ops = [CommitOperationAdd(path_in_repo=dst, path_or_fileobj=str(src)) for dst, src in FILES.items()]
    api.create_commit(repo_id, repo_type="space", operations=ops, commit_message="Deploy Khatm app")
    print(f"space:  https://huggingface.co/spaces/{repo_id}")
    print(f"site:   {base_url}")
    print(f"admin:  {base_url}/admin")
    print(f"pin:    {pin}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
