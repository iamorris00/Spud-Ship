#!/usr/bin/env python3
"""Upload the built FORGE 16A dataset to a public Hugging Face dataset repo.

Usage:
    uv run --extra hf python data/hf/publish.py <namespace/repo> --dry-run   # list files, no network
    uv run --extra hf python data/hf/publish.py <namespace/repo>             # create repo if missing, upload

Build first with data/hf/build_forge16a.py. Credentials: log in once with `hf auth login`
(or set HF_TOKEN in the environment). This script never accepts a token as an argument and
never prints one; huggingface_hub reads it from its own login cache or the environment.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:  # data/fetch.py, for data_dir()
    sys.path.insert(0, str(HERE.parent))

import fetch  # noqa: E402

FILES = ["README.md", "logs.parquet", "drilling_10s.parquet", "survey.parquet"]
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")


def build_dir() -> Path:
    return fetch.data_dir() / "hf" / "forge16a"


def planned_files(folder: Path) -> list[tuple[str, int]]:
    missing = [f for f in FILES if not (folder / f).is_file()]
    if missing:
        raise SystemExit(f"missing in {folder}: {', '.join(missing)}. "
                         "Run: uv run --extra hf python -I data/hf/build_forge16a.py")
    return [(f, (folder / f).stat().st_size) for f in FILES]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Upload the FORGE 16A dataset folder to Hugging Face (public).")
    p.add_argument("repo_id", help="dataset repo id, e.g. my-org/forge16a")
    p.add_argument("--dry-run", action="store_true", help="list what would be uploaded; no network, no login")
    a = p.parse_args(argv)
    if not REPO_RE.match(a.repo_id) or ".." in a.repo_id:
        raise SystemExit(f"error: {a.repo_id!r} is not a valid '<namespace>/<repo>' id")

    folder = build_dir()
    files = planned_files(folder)
    total = sum(s for _, s in files)
    print(f"{'DRY RUN: would upload' if a.dry_run else 'uploading'} {folder} -> "
          f"https://huggingface.co/datasets/{a.repo_id} (public)")
    for name, size in files:
        print(f"  {name:24} {size:>12,} bytes  ({fetch.human(size)})")
    print(f"  {'total':24} {total:>12,} bytes  ({fetch.human(total)})")
    if a.dry_run:
        return 0

    try:
        from huggingface_hub import HfApi
    except ImportError:
        raise SystemExit("missing the 'hf' extra. Run: uv run --extra hf python data/hf/publish.py ...")
    api = HfApi()  # token comes only from the HF login cache or HF_TOKEN; never passed or printed here
    try:
        api.whoami()
    except Exception:
        raise SystemExit("not logged in to Hugging Face. Run `hf auth login` (or set HF_TOKEN), then retry.")
    url = api.create_repo(a.repo_id, repo_type="dataset", private=False, exist_ok=True)
    print(f"repo ready: {url}")
    commit = api.upload_folder(
        folder_path=str(folder),
        repo_id=a.repo_id,
        repo_type="dataset",
        allow_patterns=FILES,
        commit_message="Upload Utah FORGE 16A(78)-32 logs, drilling_10s and survey (CC BY 4.0)",
    )
    print(f"uploaded: {getattr(commit, 'commit_url', commit)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
