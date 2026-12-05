#!/usr/bin/env python3
"""Validate every lab folder against the rules in labs/README.md.

Run from the repo root:
    uv run --with pyyaml python scripts/check_labs.py

--root <path> points the check at another tree that holds labs/, data/ and site/.
Failures print as "<lab id>: <problem>" and exit 1. Warnings print as
"WARNING: <lab id>: <problem>" and do not affect the exit code.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

TAGS = ("CODE", "ENG", "STAT", "AI")
PROVENANCE = ("recorded", "authored")
STEPS = 10
HEADING_RE = re.compile(r"^## (\d+) · ")
LAB_KEYS = (
    "id",
    "slug",
    "module",
    "wave",
    "title",
    "acceptance_criterion",
    "datasets",
    "lesson_pages",
)


class Report:
    def __init__(self):
        self.failures = 0

    def fail(self, label, problem):
        self.failures += 1
        print(f"{label}: {problem}")

    def warn(self, label, problem):
        print(f"WARNING: {label}: {problem}")


def is_bilingual(value):
    return isinstance(value, dict) and all(
        isinstance(value.get(lang), str) and value[lang].strip() for lang in ("es", "en")
    )


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def load(path, rep, label):
    """Return (True, data), or (False, None) after reporting an unreadable file."""
    try:
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh) if path.suffix == ".json" else yaml.safe_load(fh)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        rep.fail(label, f"cannot read {path.name}: {' '.join(str(exc).split())}")
        return False, None
    return True, data


def collect_ids(node):
    """Yield every value of an `id:` key anywhere in a parsed YAML document."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "id" and value is not None:
                yield str(value)
            yield from collect_ids(value)
    elif isinstance(node, list):
        for value in node:
            yield from collect_ids(value)


def check_critique(lab, crit, rep):
    if not isinstance(crit, dict):
        rep.fail(lab, "critique.json is not an object")
        return

    provenance = crit.get("provenance")
    if provenance not in PROVENANCE:
        rep.fail(lab, f"provenance is {provenance!r}, must be recorded or authored")
    elif provenance == "authored":
        rep.warn(lab, "critique.json provenance is authored; replace or confirm before release")

    if "title" in crit and not is_bilingual(crit["title"]):
        rep.fail(lab, "critique title needs non-empty es and en")

    turns = crit.get("turns")
    if not isinstance(turns, list):
        rep.fail(lab, "critique.json turns must be a list")
        turns = []
    turn_by_id = {}
    for turn in turns:
        if not isinstance(turn, dict):
            rep.fail(lab, "turn is not a mapping")
            continue
        if turn.get("id") in turn_by_id:
            rep.fail(lab, f"duplicate turn id {turn.get('id')!r}")
        turn_by_id[turn.get("id")] = turn
        if "text" in turn and not is_bilingual(turn["text"]):
            rep.fail(lab, f"turn {turn.get('id')} text needs non-empty es and en")

    mistakes = crit.get("mistakes")
    if not isinstance(mistakes, list):
        rep.fail(lab, "critique.json mistakes must be a list")
        mistakes = []
    count = crit.get("mistake_count")
    if not is_int(count) or count != len(mistakes):
        rep.fail(lab, f"mistake_count is {count!r} but len(mistakes) is {len(mistakes)}")

    for m in mistakes:
        if not isinstance(m, dict):
            rep.fail(lab, "mistake is not a mapping")
            continue
        mid = m.get("id", "?")
        if m.get("tag") not in TAGS:
            rep.fail(lab, f"mistake {mid} tag {m.get('tag')!r} is not one of CODE, ENG, STAT, AI")

        turn_id = m.get("turn")
        turn = turn_by_id.get(turn_id) if isinstance(turn_id, str) else None
        if turn is None:
            rep.fail(lab, f"mistake {mid} turn {turn_id!r} is not a turn id")
        else:
            code = turn.get("code")
            content = code.get("content") if isinstance(code, dict) else None
            if not isinstance(content, str):
                # A mistake in a message turn (e.g. an AI claim with no evidence) points at the
                # whole turn: it must have bilingual text and must not claim line numbers.
                text = turn.get("text")
                if not (isinstance(text, dict) and text.get("en") and text.get("es")):
                    rep.fail(lab, f"mistake {mid} turn {turn_id} has neither code.content nor bilingual text")
                elif m.get("lines"):
                    rep.fail(lab, f"mistake {mid} points at message turn {turn_id}; omit 'lines' (it has no code)")
            else:
                n_lines = len(content.splitlines())
                lines = m.get("lines")
                if not isinstance(lines, list) or not lines:
                    rep.fail(lab, f"mistake {mid} needs a non-empty 'lines' list")
                    lines = []
                for ln in lines:
                    if not is_int(ln) or not 1 <= ln <= n_lines:
                        rep.fail(
                            lab,
                            f"mistake {mid} line {ln!r} is outside 1..{n_lines} of turn {turn_id}",
                        )

        for key in ("title", "answer", "why_it_matters", "fix"):
            if not is_bilingual(m.get(key)):
                rep.fail(lab, f"mistake {mid} {key} needs non-empty es and en")
        hints = m.get("hints")
        if not isinstance(hints, list) or not all(is_bilingual(h) for h in hints):
            rep.fail(lab, f"mistake {mid} hints must be a list of es/en items")


def check_quiz(lab, quiz, rep):
    if not isinstance(quiz, list):
        rep.fail(lab, "quiz.yaml must be a list of questions")
        return
    for q in quiz:
        if not isinstance(q, dict):
            rep.fail(lab, "quiz question is not a mapping")
            continue
        qid = q.get("id", "?")
        for key in ("q", "why"):
            if not is_bilingual(q.get(key)):
                rep.fail(lab, f"quiz {qid} {key} needs non-empty es and en")
        options = q.get("options")
        if not isinstance(options, list) or not options:
            rep.fail(lab, f"quiz {qid} options must be a non-empty list")
            options = []
        for i, option in enumerate(options):
            if not is_bilingual(option):
                rep.fail(lab, f"quiz {qid} option {i} needs non-empty es and en")
        answer = q.get("answer")
        if not is_int(answer) or not 0 <= answer < len(options):
            rep.fail(lab, f"quiz {qid} answer {answer!r} is not a 0-based index into options")


def check_lab(lab_dir, root, manifest_ids, rep):
    ok, meta = load(lab_dir / "lab.yaml", rep, lab_dir.name)
    if not ok:
        return
    if not isinstance(meta, dict):
        rep.fail(lab_dir.name, "lab.yaml is not a mapping")
        return
    lab = str(meta.get("id") or lab_dir.name)

    for key in LAB_KEYS:
        if meta.get(key) in (None, ""):
            rep.fail(lab, f"lab.yaml is missing '{key}'")
    for key in ("title", "acceptance_criterion"):
        if key in meta and not is_bilingual(meta[key]):
            rep.fail(lab, f"{key} needs non-empty es and en")

    datasets = meta.get("datasets")
    if "datasets" in meta and not isinstance(datasets, list):
        rep.fail(lab, "datasets must be a list")
        datasets = []
    datasets = datasets or []

    pages = meta.get("lesson_pages")
    if "lesson_pages" in meta and not (
        isinstance(pages, dict) and all(isinstance(pages.get(l), str) for l in ("es", "en"))
    ):
        rep.fail(lab, "lesson_pages needs es and en paths")
    pages = pages if isinstance(pages, dict) else {}

    files = meta.get("files") or {}
    if not isinstance(files, dict):
        rep.fail(lab, "files must be a mapping")
        files = {}
    for name, rel in files.items():
        if not isinstance(rel, str) or not (lab_dir / rel).exists():
            rep.fail(lab, f"files.{name}: {rel} does not exist")

    if datasets:
        if manifest_ids is None:
            rep.warn(lab, "data/manifest.yaml missing or unreadable; dataset ids not checked")
        else:
            for ds in datasets:
                if str(ds) not in manifest_ids:
                    rep.fail(lab, f"dataset '{ds}' has no id in data/manifest.yaml")

    for name, is_dir in (("spec.md", False), ("starter", True), ("agent-log", True)):
        path = lab_dir / name
        if not (path.is_dir() if is_dir else path.is_file()):
            rep.fail(lab, f"missing {name}{'/' if is_dir else ''}")

    ok, checklist = load(lab_dir / "checklist.yaml", rep, lab)
    if ok:
        if not isinstance(checklist, dict) or set(checklist) != set(TAGS):
            rep.fail(lab, "checklist.yaml must have exactly the keys CODE, ENG, STAT, AI")
        else:
            for tag in TAGS:
                items = checklist[tag]
                if not isinstance(items, list):
                    rep.fail(lab, f"checklist {tag} must be a list")
                    continue
                for i, item in enumerate(items, 1):
                    if not is_bilingual(item):
                        rep.fail(lab, f"checklist {tag} item {i} needs non-empty es and en")

    ok, crit = load(lab_dir / "critique.json", rep, lab)
    if ok:
        check_critique(lab, crit, rep)

    ok, quiz = load(lab_dir / "quiz.yaml", rep, lab)
    if ok:
        check_quiz(lab, quiz, rep)

    for lang in ("es", "en"):
        rel = pages.get(lang)
        if not isinstance(rel, str):
            continue
        path = root / rel
        if not path.is_file():
            rep.fail(lab, f"lesson page {lang} does not exist: {rel}")
            continue
        text = path.read_text(encoding="utf-8-sig")
        found = [
            int(m.group(1))
            for m in (HEADING_RE.match(line) for line in text.splitlines())
            if m
        ]
        if found != list(range(1, STEPS + 1)):
            rep.fail(
                lab,
                f"lesson page {lang} ({rel}) step headings are {found}, "
                f"expected 1..{STEPS} in order",
            )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check lab folders against labs/README.md.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="repo root holding labs/, data/ and site/ (default: this repo)",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    rep = Report()

    manifest_ids = None
    manifest = root / "data" / "manifest.yaml"
    if manifest.is_file():
        ok, data = load(manifest, rep, "data/manifest.yaml")
        if ok:
            manifest_ids = set(collect_ids(data))

    labs_dir = root / "labs"
    if not labs_dir.is_dir():
        rep.fail("labs", "directory not found")
        return 1
    lab_yamls = sorted(labs_dir.glob("*/lab.yaml"))
    for lab_dir in sorted(p for p in labs_dir.iterdir() if p.is_dir()):
        if not (lab_dir / "lab.yaml").is_file():
            rep.fail(lab_dir.name, "labs/ directory has no lab.yaml")
    for lab_yaml in lab_yamls:
        check_lab(lab_yaml.parent, root, manifest_ids, rep)

    if rep.failures:
        return 1
    print(f"OK: {len(lab_yamls)} labs")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
