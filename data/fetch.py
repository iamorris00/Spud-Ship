#!/usr/bin/env python3
"""Fetch Spud & Ship course datasets listed in data/manifest.yaml.

Usage:
    python data/fetch.py --list                 # manifest with sizes and cache state
    python data/fetch.py <id> [--yes] [--force] # download one entry into the cache
    python data/fetch.py --path <id>            # print the cache path of an entry
    python data/fetch.py --licences > DATA_LICENSES.md

Downloads go to $SPUDSHIP_DATA_DIR (default ~/.spudship/data), one folder per id.
Every download prints its size first; anything over 500 MB needs --yes.
Files are checked against the sha256 (or md5) recorded in the manifest.

Some entries are a single member of a large remote ZIP (field `member`). Those are
read with HTTP Range requests, so only the member's bytes travel, not the archive.

Dependencies: standard library only. `requests` and `pyyaml` are used if installed.
Downloaded files are untrusted data: this script only copies and hashes them.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

try:  # optional
    import requests  # type: ignore
except ImportError:  # pragma: no cover - depends on the environment
    requests = None

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifest.yaml"
LIMIT_BYTES = 500 * 1024 * 1024
USER_AGENT = "spudship-data-fetch/0.1"
CHUNK = 1 << 20


# --------------------------------------------------------------------------- manifest

def _scalar(text: str):
    """Parse one YAML scalar of the restricted form used in manifest.yaml."""
    t = text.strip()
    if t == "" or t in ("~", "null"):
        return None
    if t.startswith('"'):
        return json.loads(t)
    if t.startswith("'"):
        return t[1:-1].replace("''", "'")
    if t in ("true", "false"):
        return t == "true"
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        return t


def _mini_yaml(text: str) -> dict:
    """Fallback parser for manifest.yaml when PyYAML is not installed.

    Supports exactly the subset the manifest uses: top-level `key: scalar`,
    one top-level list of mappings (`- key: value`), and lists of scalars
    nested one level inside a mapping. Full-line comments only.
    """
    root: dict = {}
    cur_list = None  # the top-level list being filled
    cur_item = None  # the mapping inside that list
    cur_sub = None  # a scalar list inside cur_item
    item_indent = 0
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            key, _, val = line.partition(":")
            if val.strip():
                root[key.strip()] = _scalar(val)
                cur_list = None
            else:
                cur_list = root[key.strip()] = []
            cur_item = cur_sub = None
            continue
        if cur_list is None:
            raise ValueError(f"unexpected indented line: {raw!r}")
        if line.startswith("- ") and cur_sub is not None and indent > item_indent:
            cur_sub.append(_scalar(line[2:]))
            continue
        if line.startswith("- "):
            cur_item = {}
            cur_list.append(cur_item)
            item_indent = indent
            line = line[2:]
        key, _, val = line.partition(":")
        if val.strip():
            cur_item[key.strip()] = _scalar(val)
            cur_sub = None
        else:
            cur_sub = cur_item[key.strip()] = []
    return root


def load_manifest(path: Path = MANIFEST) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
    except ImportError:
        data = _mini_yaml(text)
    return data["datasets"]


def get_entry(entries: list[dict], ds_id: str) -> dict:
    for e in entries:
        if e["id"] == ds_id:
            return e
    raise SystemExit(f"error: unknown id '{ds_id}'. Run: python data/fetch.py --list")


# --------------------------------------------------------------------------- paths

def data_dir() -> Path:
    return Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data").expanduser()


def cache_path(entry: dict) -> Path:
    # filename comes from the manifest, never from the remote server or zip
    name = Path(entry["filename"]).name
    return data_dir() / entry["id"] / name


def human(n) -> str:
    if n is None:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


# --------------------------------------------------------------------------- http

def _get(url: str, headers: dict | None = None, stream: bool = True):
    """Return (status, headers, response-like with .read(n) and .close())."""
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    if requests is not None:
        r = requests.get(url, headers=h, stream=stream, timeout=120)
        r.raise_for_status()
        r.raw.decode_content = True
        return r.status_code, r.headers, r.raw
    req = urllib.request.Request(url, headers=h)
    r = urllib.request.urlopen(req, timeout=120)
    return r.status, r.headers, r


def remote_size(url: str):
    """Content-Length from a HEAD request, or None."""
    h = {"User-Agent": USER_AGENT}
    try:
        if requests is not None:
            r = requests.head(url, headers=h, allow_redirects=True, timeout=60)
            r.raise_for_status()
            cl = r.headers.get("Content-Length")
        else:
            req = urllib.request.Request(url, headers=h, method="HEAD")
            with urllib.request.urlopen(req, timeout=60) as r:
                cl = r.headers.get("Content-Length")
        return int(cl) if cl else None
    except Exception:
        return None


class RangeReader(io.RawIOBase):
    """Seekable read-only view of a remote file using HTTP Range requests."""

    def __init__(self, url: str, size: int, block: int = CHUNK):
        self.url, self.size, self.block = url, size, block
        self.pos = 0
        self.transferred = 0
        self._buf_start, self._buf = -1, b""

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        base = {0: 0, 1: self.pos, 2: self.size}[whence]
        self.pos = base + offset
        return self.pos

    def _fill(self, n):
        length = min(max(n, self.block), self.size - self.pos)
        end = self.pos + length - 1
        status, _, r = _get(self.url, {"Range": f"bytes={self.pos}-{end}"})
        try:
            if status != 206:
                raise RuntimeError("server ignored the Range request; cannot extract a single member")
            self._buf = r.read()
        finally:
            r.close()
        self._buf_start = self.pos
        self.transferred += len(self._buf)

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        start = self.pos - self._buf_start
        if self._buf_start < 0 or start < 0 or start + n > len(self._buf):
            self._fill(n)
            start = 0
        out = self._buf[start:start + n]
        self.pos += len(out)
        return out

    def readinto(self, b):
        data = self.read(len(b))
        b[: len(data)] = data
        return len(data)


# --------------------------------------------------------------------------- checks

def file_hashes(path: Path) -> tuple[str, str]:
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            sha.update(chunk)
            md5.update(chunk)
    return sha.hexdigest(), md5.hexdigest()


def verify(entry: dict, path: Path) -> tuple[bool | None, str]:
    """True = checksum matches, False = mismatch, None = nothing recorded."""
    sha, md5 = file_hashes(path)
    if entry.get("sha256"):
        ok = sha == entry["sha256"].lower()
        return ok, f"sha256 {'ok' if ok else 'MISMATCH'} ({sha[:12]}...)"
    if entry.get("md5"):
        ok = md5 == entry["md5"].lower()
        return ok, f"md5 {'ok' if ok else 'MISMATCH'} ({md5})"
    return None, f"no checksum in manifest; computed sha256 {sha}"


def check_budget(transfer: int | None, on_disk: int | None, yes: bool, dest: Path) -> None:
    biggest = max(x or 0 for x in (transfer, on_disk))
    if transfer is None and on_disk is None:
        print("  size unknown (no Content-Length and none in manifest)")
        if not yes:
            raise SystemExit("refusing: unknown size. Re-run with --yes to download anyway.")
    if biggest > LIMIT_BYTES and not yes:
        raise SystemExit(f"refusing: {human(biggest)} is over the {human(LIMIT_BYTES)} limit. "
                         "Re-run with --yes if you have the disk space and bandwidth.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(dest.parent).free
    if on_disk and free < on_disk * 1.1 + 200 * 1024 * 1024:
        raise SystemExit(f"refusing: only {human(free)} free in {dest.parent}. "
                         "Set SPUDSHIP_DATA_DIR to a drive with more space.")


# --------------------------------------------------------------------------- download

def _download_whole(url: str, tmp: Path) -> int:
    status, _, r = _get(url)
    n = 0
    try:
        with open(tmp, "wb") as out:
            for chunk in iter(lambda: r.read(CHUNK), b""):
                out.write(chunk)
                n += len(chunk)
    finally:
        r.close()
    return n


def _download_member(url: str, archive_size: int, members: list[str], tmp: Path, yes: bool, say=print) -> int:
    rr = RangeReader(url, archive_size)
    zf = zipfile.ZipFile(rr)
    info = zf.getinfo(members[0])
    say(f"  member {members[0]}: {human(info.compress_size)} compressed, {human(info.file_size)} unpacked")
    check_budget(info.compress_size, info.file_size, yes, tmp)
    if len(members) == 1:
        with zf.open(info) as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out, CHUNK)
    else:
        # nested zip (e.g. KGS yearly archive -> per-file zip -> .las); inner zip held in memory
        inner = zf.read(info)
        for name in members[1:-1]:
            inner = zipfile.ZipFile(io.BytesIO(inner)).read(name)
        with zipfile.ZipFile(io.BytesIO(inner)) as iz, iz.open(members[-1]) as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out, CHUNK)
    return rr.transferred


def fetch(entry: dict, yes: bool = False, force: bool = False, quiet: bool = False) -> Path:
    """Make sure the entry is in the cache; return its path."""
    say = (lambda *a: None) if quiet else print
    if not entry.get("url"):
        local = entry.get("local_path")
        raise SystemExit(f"'{entry['id']}' is generated in the repo at {local}; nothing to download. "
                         f"{entry.get('notes', '')}".strip())
    dest = cache_path(entry)
    if dest.exists() and not force:
        ok, msg = verify(entry, dest)
        if ok is not False:
            say(f"cached: {dest} ({human(dest.stat().st_size)}; {msg})")
            return dest
        say(f"cached file fails its checksum ({msg}); downloading again")

    url = entry["url"]
    members = entry.get("member") or []
    say(f"{entry['id']}: {entry['title']}")
    say(f"  source: {url}")
    remote = remote_size(url)
    tmp = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        if members:
            if remote is None:
                raise SystemExit("refusing: archive size unknown, cannot read its index with Range requests")
            say(f"  archive on server: {human(remote)} (only the member below is transferred)")
            transferred = _download_member(url, remote, members, tmp, yes, say)
        else:
            size = remote if remote is not None else entry.get("size_bytes")
            say(f"  size: {human(size)}")
            check_budget(size, size, yes, dest)
            transferred = _download_whole(url, tmp)
        ok, msg = verify(entry, tmp)
        if ok is False:
            tmp.unlink()
            raise SystemExit(f"error: downloaded file failed verification: {msg}. Nothing was kept.")
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    say(f"  saved: {dest} ({human(dest.stat().st_size)}; transferred {human(transferred)}; {msg})")
    return dest


# --------------------------------------------------------------------------- reports

def print_list(entries: list[dict]) -> None:
    print(f"cache: {data_dir()}")
    print(f"{'id':32} {'tier':8} {'size':>10}  {'licence':24} cached")
    total = 0
    for e in entries:
        size = e.get("size_bytes")
        total += size or 0
        cached = "yes" if e.get("url") and cache_path(e).exists() else ("repo" if not e.get("url") else "-")
        print(f"{e['id']:32} {e['tier']:8} {human(size):>10}  {e['licence']:24} {cached}")
    print(f"{len(entries)} entries, {human(total)} if every entry were fetched "
          f"(git tier is already in the repo; hf/runtime are fetched on demand)")


def print_licences(entries: list[dict]) -> None:
    out = [
        "# Data licences",
        "",
        "<!-- Generated by `python data/fetch.py --licences > DATA_LICENSES.md` from data/manifest.yaml. Do not edit by hand. -->",
        "",
        "Course code is MIT and lesson content is CC BY 4.0. Each dataset keeps its own licence, listed below.",
        "Tiers: `git` = small sample committed in this repo; `hf` = curated copy planned on Hugging Face;",
        "`runtime` = fetched from the original source by `data/fetch.py`, never re-hosted.",
        "",
    ]
    by_lic: dict[str, list[dict]] = {}
    for e in entries:
        by_lic.setdefault(e["licence"], []).append(e)
    for lic in sorted(by_lic):
        group = by_lic[lic]
        url = group[0].get("licence_url")
        out.append(f"## {lic}" + (f" ({url})" if url else ""))
        out.append("")
        for e in group:
            out.append(f"- **{e['title']}** (`{e['id']}`, tier `{e['tier']}`, {human(e.get('size_bytes'))})")
            out.append(f"  - Source: {e.get('source_page') or e.get('url')}")
            if e.get("local_path"):
                out.append(f"  - In this repo: `{e['local_path']}`")
            out.append(f"  - Attribution: {e['attribution']}")
        out.append("")
    sys.stdout.write("\n".join(out).rstrip() + "\n")


# --------------------------------------------------------------------------- cli

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Fetch Spud & Ship datasets into $SPUDSHIP_DATA_DIR.")
    p.add_argument("id", nargs="?", help="dataset id from data/manifest.yaml")
    p.add_argument("--list", action="store_true", help="list manifest entries with sizes")
    p.add_argument("--licences", "--licenses", action="store_true", help="print DATA_LICENSES.md to stdout")
    p.add_argument("--path", action="store_true", help="print the cache path of <id> and exit")
    p.add_argument("--yes", action="store_true", help="allow downloads over 500 MB")
    p.add_argument("--force", action="store_true", help="download again even if cached")
    a = p.parse_args(argv)
    entries = load_manifest()
    if a.list:
        print_list(entries)
        return 0
    if a.licences:
        print_licences(entries)
        return 0
    if not a.id:
        p.print_help()
        return 2
    entry = get_entry(entries, a.id)
    if a.path:
        print(cache_path(entry) if entry.get("url") else entry.get("local_path"))
        return 0
    fetch(entry, yes=a.yes, force=a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
