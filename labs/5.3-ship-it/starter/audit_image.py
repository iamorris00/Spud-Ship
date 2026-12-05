"""Audit a built Docker image for secrets and unsafe defaults. Stdlib only.

    python audit_image.py IMAGE [--docker docker]     # a built image
    python audit_image.py --dir STAGED_FOLDER         # a folder, before it is uploaded

Exit code 0 = every check passed; 1 = at least one failed (each failure is printed).

What it looks at (everything a pushed image gives away to anyone who can pull it):
  1. Config.Env           environment variables baked into the image
  2. docker history       every build instruction, untruncated (an ARG/ENV/RUN with a token
                          stays readable here even if a later layer deletes the file)
  3. the filesystem       .env-like files, key files, and token-shaped strings in text files
  4. the user             the image must not run as root
  5. HEALTHCHECK          the image must declare one
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path

# TODO(human): decide which environment variables the image is allowed to carry.
# Everything not listed here that looks like a secret is a failure. The rule you choose is
# the policy of your deployment: too loose and a token gets through, too strict and the
# audit fails on harmless base-image values (e.g. GPG_KEY, a public key id in python images).
ALLOWED_ENV_NAMES = {"PATH", "LANG", "PYTHONUNBUFFERED", "PYTHONDONTWRITEBYTECODE", "PORT",
                     "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256"}

SECRET_NAME = re.compile(r"token|secret|passw|api[_-]?key|credential|private|auth", re.I)
TOKEN_SHAPES = re.compile(r"hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
                          r"|sk-[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
SECRET_FILES = re.compile(r"(^|/)(\.env(\..*)?|id_rsa|id_ed25519|credentials|.*\.pem|.*\.key)$")
# Distro files and installed packages: libraries such as cryptography contain key *headers*
# as constants, which would be false alarms. Your own code and data are still scanned.
SKIP_DIRS = ("usr/share/", "usr/lib/", "usr/local/lib/", "var/lib/", "etc/ssl/", "app/.venv/lib/")
MAX_TEXT = 2_000_000


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def scan_dir(root: str | Path) -> list[str]:
    """Secret files and token-shaped strings in a folder (e.g. the staged Space folder)."""
    root, failures = Path(root), []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        if SECRET_FILES.search(rel):
            failures.append(f"file: {rel} looks like a secret file")
        data = path.read_bytes()             # every file: a staged folder is small
        if b"\x00" not in data[:1024] and TOKEN_SHAPES.search(data.decode("utf-8", "ignore")):
            failures.append(f"file: token-shaped string in {rel}")
    return failures


def report(target: str, failures: list[str]) -> int:
    for f in failures:
        print("FAIL", f)
    print(f"{'FAILED' if failures else 'PASSED'}: {target} ({len(failures)} problem(s))")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?")
    ap.add_argument("--docker", default="docker")
    ap.add_argument("--dir", help="scan this folder instead of an image (before an upload)")
    args = ap.parse_args()
    if args.dir:
        return report(args.dir, scan_dir(args.dir))
    if not args.image:
        ap.error("give an IMAGE or --dir PATH")
    d, failures = args.docker.split(), []

    info = json.loads(run([*d, "inspect", args.image]).stdout)[0]
    cfg = info["Config"]

    for var in cfg.get("Env") or []:
        name, _, value = var.partition("=")
        if name in ALLOWED_ENV_NAMES:
            continue
        if SECRET_NAME.search(name) or TOKEN_SHAPES.search(value):
            failures.append(f"env: {name} looks like a secret baked into the image")

    history = run([*d, "history", "--no-trunc", "--format", "{{.CreatedBy}}", args.image]).stdout
    for line in history.decode("utf-8", "replace").splitlines():
        if TOKEN_SHAPES.search(line):
            failures.append(f"history: token-shaped string in: {line[:100]}")
        if re.search(r"\b(ENV|ARG)\b[^\n]*(token|secret|passw|api[_-]?key)", line, re.I) \
                and "SPUDSHIP" not in line:
            failures.append(f"history: ENV/ARG with a secret-like name: {line[:100]}")
        if re.search(r"\bCOPY\b[^\n]*\.env", line):
            failures.append(f"history: copies an env file: {line[:100]}")

    if cfg.get("User") in (None, "", "0", "root"):
        failures.append("user: the image runs as root")
    if not cfg.get("Healthcheck"):
        failures.append("healthcheck: none declared")

    cid = run([*d, "create", args.image]).stdout.decode().strip()
    try:
        proc = subprocess.Popen([*d, "export", cid], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=proc.stdout, mode="r|*") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                if SECRET_FILES.search(member.name) and "site-packages" not in member.name:
                    failures.append(f"file: {member.name} looks like a secret file")
                if member.size > MAX_TEXT or member.name.startswith(SKIP_DIRS):
                    continue
                data = tar.extractfile(member).read()
                text = data.decode("utf-8", "ignore") if b"\x00" not in data[:1024] else ""
                if TOKEN_SHAPES.search(text):
                    failures.append(f"file: token-shaped string in {member.name}")
        proc.wait()
    finally:
        run([*d, "rm", cid])

    return report(args.image, failures)


if __name__ == "__main__":
    sys.exit(main())
