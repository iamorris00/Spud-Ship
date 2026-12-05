# Spud & Ship Digital Well Assistant: HTTP API + MCP server in one image.
#
# Build (context = this folder):   docker build -t spudship-assistant .
# Run:                             docker run --rm -p 7860:7860 spudship-assistant
#
# No secret is ever written into this image: no ENV/ARG with a token, no COPY of .env
# (and .dockerignore refuses it). Secrets, if any, arrive at run time as environment
# variables, e.g. SPUDSHIP_API_KEY (on Hugging Face Spaces: Settings > Secrets).

# ---- build stage: resolve the locked dependencies into a virtual environment ----
FROM python:3.12-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY --from=ghcr.io/astral-sh/uv:0.11.26 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
# --frozen: use uv.lock exactly (fails if it is out of date). No dev tools in the image.
RUN uv sync --frozen --no-dev --group api --no-editable

# ---- runtime stage: slim, non-root, nothing but the venv and the sample wells ----
FROM python:3.12-slim
# uid 1000 is the user Hugging Face Spaces runs containers as.
RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin assistant
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# Sample wells served by GET /wells/{id}/logs and used for the default drift domain.
COPY tests/fixtures/*.las /app/samples/
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860 \
    SPUDSHIP_SAMPLES_DIR=/app/samples \
    SPUDSHIP_ALLOWED_ROOT=/app/samples \
    SPUDSHIP_MOUNT_MCP=1
USER assistant
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','7860'), timeout=4)"]
CMD ["spudship-api"]
