#!/usr/bin/env python3
"""Upload the built SW-field dataset (synthetic, CC BY 4.0) to a public Hugging Face dataset repo.

Usage (from synthwell/):
    uv run python hf/publish.py <namespace/repo> --dry-run                         # list files, no network, no login
    uv run --with huggingface-hub python hf/publish.py <namespace/repo>            # create repo if missing, upload

Build first with hf/build_hf.py. Credentials: log in once with `hf auth login` (or set HF_TOKEN in the environment).
This script never accepts a token as an argument and never prints one; huggingface_hub reads it from its own
login cache or the environment.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

CONFIGS = ["logs", "survey", "drilling_10s", "production_monthly", "dts", "tops", "wells"]
FILES = ["README.md"] + [f"{c}.parquet" for c in CONFIGS]
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
MAX_TOTAL_BYTES = 150 * 1024 * 1024


def data_dir() -> Path:
    return Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data").expanduser()


def build_dir() -> Path:
    return data_dir() / "hf" / "synthwell-field"


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def planned_files(folder: Path) -> list[tuple[str, int]]:
    missing = [f for f in FILES if not (folder / f).is_file()]
    if missing:
        raise SystemExit(f"missing in {folder}: {', '.join(missing)}. Run: uv run python hf/build_hf.py")
    return [(f, (folder / f).stat().st_size) for f in FILES]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Upload the SW-field dataset folder to Hugging Face (public).")
    p.add_argument("repo_id", help="dataset repo id, e.g. my-org/synthwell-field")
    p.add_argument("--dry-run", action="store_true", help="list what would be uploaded; no network, no login")
    a = p.parse_args(argv)
    if not REPO_RE.match(a.repo_id) or ".." in a.repo_id:
        raise SystemExit(f"error: {a.repo_id!r} is not a valid '<namespace>/<repo>' id")

    folder = build_dir()
    files = planned_files(folder)
    total = sum(s for _, s in files)
    if total > MAX_TOTAL_BYTES:
        raise SystemExit(f"total {human(total)} exceeds the 150 MB budget")
    print(f"{'DRY RUN: would upload' if a.dry_run else 'uploading'} {folder} -> "
          f"https://huggingface.co/datasets/{a.repo_id} (public)")
    for name, size in files:
        print(f"  {name:28} {size:>12,} bytes  ({human(size)})")
    print(f"  {'total':28} {total:>12,} bytes  ({human(total)})")
    if a.dry_run:
        return 0

    try:
        from huggingface_hub import HfApi
    except ImportError:
        raise SystemExit("missing huggingface_hub. Run: uv run --with huggingface-hub python hf/publish.py ...")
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
        commit_message="Upload SW-field: synthetic six-well gas field (CC BY 4.0, not real data)",
    )
    print(f"uploaded: {getattr(commit, 'commit_url', commit)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
