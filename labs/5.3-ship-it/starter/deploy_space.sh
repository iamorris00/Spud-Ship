#!/usr/bin/env bash
# One command to rebuild and redeploy the Assistant as a Hugging Face Space (Docker SDK).
#
#   bash labs/5.3-ship-it/starter/deploy_space.sh USER/SPACE            # stage + scan + build + audit, NO upload
#   HF_TOKEN=... bash labs/5.3-ship-it/starter/deploy_space.sh USER/SPACE --push   # also upload
#
# What it does, in order (it stops at the first failure):
#   1. runs the tests                      (uv run --frozen pytest)
#   2. stages ONLY git-tracked files the image needs into an empty folder, then scans that
#      folder for secret files and token-shaped strings (audit_image.py --dir)
#   3. builds the image from that folder and audits the image (audit_image.py IMAGE)
#   4. with --push only: scans the folder again, creates the Space if needed, uploads it
#
# The Hugging Face token is read from the HF_TOKEN environment variable at the moment of the
# upload. It is never written to a file, never passed to docker build, never printed.
# After the first deploy, set SPUDSHIP_API_KEY as a *secret* of the Space (Settings >
# Variables and secrets): without it the Space starts with uploads closed (401).
set -euo pipefail

SPACE="${1:?usage: deploy_space.sh USER/SPACE [--push]}"
PUSH="${2:-}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASSISTANT="$(cd "$HERE/../../../assistant" && pwd)"
STAGE="${STAGE_DIR:-$(mktemp -d)}"
IMAGE="spudship-assistant:space"
DOCKER="${DOCKER:-docker}"
PY="${PYTHON:-python3}"

# A non-empty stage folder could carry anything into a public Space: refuse it.
mkdir -p "$STAGE"
if [ -n "$(ls -A "$STAGE")" ]; then
  echo "Refusing: stage folder $STAGE is not empty. Use an empty folder (or unset STAGE_DIR)." >&2
  exit 2
fi

echo "== 1/4 tests"
(cd "$ASSISTANT" && uv run --frozen pytest -q)

echo "== 2/4 stage $STAGE (git-tracked files only)"
# Only what git tracks: an untracked .env, a local notebook or a key file never gets staged.
git -C "$ASSISTANT" ls-files -z -- Dockerfile .dockerignore pyproject.toml uv.lock README.md \
    src 'tests/fixtures/*.las' |
  while IFS= read -r -d '' f; do
    mkdir -p "$STAGE/$(dirname "$f")"
    cp "$ASSISTANT/$f" "$STAGE/$f"
  done
# A Space needs a README with this front matter; the Assistant README follows it.
{
  printf -- '---\ntitle: Spud and Ship Digital Well Assistant\nsdk: docker\napp_port: 7860\n'
  printf -- 'pinned: false\nlicense: mit\n---\n\n'
  git -C "$ASSISTANT" show HEAD:assistant/README.md
} > "$STAGE/README.md"
"$PY" "$HERE/audit_image.py" --dir "$STAGE"

echo "== 3/4 build and audit"
$DOCKER build -t "$IMAGE" "$STAGE"   # DOCKER may be several words, e.g. "sudo docker"
"$PY" "$HERE/audit_image.py" "$IMAGE" --docker "$DOCKER"

if [ "$PUSH" != "--push" ]; then
  echo "== 4/4 skipped (no --push). Staged folder: $STAGE"
  exit 0
fi

: "${HF_TOKEN:?set HF_TOKEN in your shell (a write token for your own account) before --push}"
echo "== 4/4 scan again, then upload to https://huggingface.co/spaces/$SPACE"
"$PY" "$HERE/audit_image.py" --dir "$STAGE"
HF="uvx --from huggingface_hub hf"
$HF repos create "$SPACE" --type space --sdk docker --exist-ok
$HF upload "$SPACE" "$STAGE" . --repo-type space \
   --commit-message "Deploy Assistant $(git -C "$ASSISTANT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "Done. The Space builds the image itself; watch the Logs tab, then open /health."
echo "Uploads stay closed (401) until SPUDSHIP_API_KEY is set as a secret of the Space."
