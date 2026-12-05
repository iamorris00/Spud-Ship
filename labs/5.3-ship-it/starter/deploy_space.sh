#!/usr/bin/env bash
# One command to rebuild and redeploy the Assistant as a Hugging Face Space (Docker SDK).
#
#   bash labs/5.3-ship-it/starter/deploy_space.sh USER/SPACE            # stage + build + audit, NO upload
#   HF_TOKEN=... bash labs/5.3-ship-it/starter/deploy_space.sh USER/SPACE --push   # also upload
#
# What it does, in order (it stops at the first failure):
#   1. runs the tests                      (uv run --frozen pytest)
#   2. stages exactly the files the image needs into a clean folder
#   3. builds the image from that folder and audits it for secrets (audit_image.py)
#   4. with --push only: creates the Space if needed and uploads the staged folder
#
# The Hugging Face token is read from the HF_TOKEN environment variable at the moment of the
# upload. It is never written to a file, never passed to docker build, never printed.
set -euo pipefail

SPACE="${1:?usage: deploy_space.sh USER/SPACE [--push]}"
PUSH="${2:-}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ASSISTANT="$(cd "$HERE/../../../assistant" && pwd)"
STAGE="${STAGE_DIR:-$(mktemp -d)}"
IMAGE="spudship-assistant:space"
DOCKER="${DOCKER:-docker}"

echo "== 1/4 tests"
(cd "$ASSISTANT" && uv run --frozen pytest -q)

echo "== 2/4 stage $STAGE"
mkdir -p "$STAGE/tests/fixtures"
cp "$ASSISTANT/Dockerfile" "$ASSISTANT/.dockerignore" "$ASSISTANT/pyproject.toml" \
   "$ASSISTANT/uv.lock" "$STAGE/"
cp -r "$ASSISTANT/src" "$STAGE/src"
cp "$ASSISTANT"/tests/fixtures/*.las "$STAGE/tests/fixtures/"
find "$STAGE" -name '__pycache__' -type d -prune -exec rm -rf {} +
# A Space needs a README with this front matter; the Assistant README follows it.
{
  printf -- '---\ntitle: Spud and Ship Digital Well Assistant\nsdk: docker\napp_port: 7860\n'
  printf -- 'pinned: false\nlicense: mit\n---\n\n'
  cat "$ASSISTANT/README.md"
} > "$STAGE/README.md"

echo "== 3/4 build and audit"
$DOCKER build -t "$IMAGE" "$STAGE"   # DOCKER may be several words, e.g. "sudo docker"
"${PYTHON:-python3}" "$HERE/audit_image.py" "$IMAGE" --docker "$DOCKER"

if [ "$PUSH" != "--push" ]; then
  echo "== 4/4 skipped (no --push). Staged folder: $STAGE"
  exit 0
fi

: "${HF_TOKEN:?set HF_TOKEN in your shell (a write token for your own account) before --push}"
echo "== 4/4 upload to https://huggingface.co/spaces/$SPACE"
HF="uvx --from huggingface_hub hf"
$HF repos create "$SPACE" --type space --sdk docker --exist-ok
$HF upload "$SPACE" "$STAGE" . --repo-type space \
   --commit-message "Deploy Assistant $(git -C "$ASSISTANT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "Done. The Space builds the image itself; watch the Logs tab, then open /health."
