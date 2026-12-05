"""Git merge driver for i18n/*.json: union of top-level keys (and nested keys), ours wins on scalar conflicts.

Registered locally with:
  git config merge.jsonkeys.driver "python scripts/merge_json_keys.py %O %A %B"
and .gitattributes:  i18n/*.json merge=jsonkeys
Exit 1 (real conflict) only if the same leaf key has different values on both sides and differs from base.
"""
import json
import sys


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def merge(base, ours, theirs, path, conflicts):
    out = dict(ours)
    for k, tv in theirs.items():
        if k not in ours:
            out[k] = tv
            continue
        ov, bv = ours[k], base.get(k) if isinstance(base, dict) else None
        if isinstance(ov, dict) and isinstance(tv, dict):
            out[k] = merge(bv if isinstance(bv, dict) else {}, ov, tv, path + [k], conflicts)
        elif ov != tv:
            if ov == bv:
                out[k] = tv          # only theirs changed it
            elif tv != bv:
                conflicts.append(".".join(path + [k]))
    return out


base, ours, theirs = (load(p) for p in sys.argv[1:4])
conflicts = []
result = merge(base, ours, theirs, [], conflicts)
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
    f.write("\n")
if conflicts:
    print("i18n conflicts:", ", ".join(conflicts), file=sys.stderr)
    sys.exit(1)
