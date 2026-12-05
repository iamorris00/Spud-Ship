"""HTTP API for the Digital Well Assistant (FastAPI). Read-only: nothing is stored.

Endpoints
  GET  /health               liveness + what this build knows (version, sample wells, drift domain)
  GET  /wells                the sample wells that can be read through the API
  GET  /wells/{id}/logs      curve values of a *sample* well (ids come from a fixed allow-list)
  POST /qc                   upload one LAS file -> QC findings + drift report (JSON)
  POST /drift                upload one LAS file -> drift report only (JSON, or markdown with
                             ?format=markdown)

Rules the code enforces (and tests/test_api.py checks):
  - /qc and /drift take .las uploads only, at most MAX_UPLOAD_BYTES (20 MB). The limit is
    enforced on the bytes actually received, not on the Content-Length header alone.
  - The upload goes to a private temporary folder that is removed before the response is sent.
    The client's file name is never used as a path; it is only echoed back, trimmed.
  - /wells/{id}/logs only serves wells in SAMPLE_WELLS. No path is ever built from user input.
  - Every new well gets a drift report (see drift.py) next to its QC findings. No domain
    configured means status "no_domain", never a silent "ok".
  - Secrets come from the environment at run time only: SPUDSHIP_API_KEY (optional bearer
    token for the two POST endpoints). Nothing secret is read at import time or baked in
    the image. The key is compared in constant time and never logged or echoed.

Environment (all optional)
  SPUDSHIP_SAMPLES_DIR   folder with the sample LAS files (default: tests/fixtures next to the source)
  SPUDSHIP_DOMAIN_FILE   drift domain JSON built with `spudship-drift build-domain`
                         (default: built at start-up from the DOMAIN_WELLS sample wells)
  SPUDSHIP_API_KEY       if set, POST /qc and /drift need `Authorization: Bearer <key>`
  SPUDSHIP_MOUNT_MCP     "1" mounts the read-only MCP server at /mcp (streamable HTTP); its tools
                         read .las files under SPUDSHIP_ALLOWED_ROOT (see mcp_server.py)
  SPUDSHIP_MCP_ALLOWED_HOSTS  extra Host header values the mounted MCP endpoint accepts
  PORT                   port for `spudship-api` (default 7860, the Hugging Face Spaces port)

Run: uv run spudship-api      (or: uvicorn spudship_assistant.api:app)
"""
from __future__ import annotations

import hmac
import json
import logging
import math
import os
import tempfile
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from fastapi.security.utils import get_authorization_scheme_param
from starlette.requests import Request

from . import __version__
from .drift import build_domain, check_drift, load_domain, to_markdown
from .ingest import WellLog, read_las
from .qc import run_qc

logging.getLogger("lasio").setLevel(logging.WARNING)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024   # 20 MB, the whole request body
MULTIPART_OVERHEAD = 64 * 1024        # boundary lines and headers around the file
MAX_POINTS_CAP = 20_000               # hard ceiling per curve, whatever the client asks for
CHUNK = 1 << 20

# Sample wells served by GET /wells/{id}/logs: id -> file name in the samples folder.
SAMPLE_WELLS = {
    "kgs-prouse-l1-35": "1032645681.las",
    "forge-16a78-32-r08": "A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las",
    "synth-a": "synth_a_spikes_gap.las",
    "synth-b": "synth_b_units.las",
    "synth-c": "synth_c_order_flat.las",
}
# The default drift domain: these wells stand in for "the wells the models were built on".
# Replace it with your own training wells (SPUDSHIP_DOMAIN_FILE) before trusting a verdict.
DOMAIN_WELLS = ("synth-a",)


def samples_dir() -> Path:
    env = os.environ.get("SPUDSHIP_SAMPLES_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def _num(x, ndigits: int = 4) -> float | None:
    """JSON-safe number: NaN (a null in the file) becomes None."""
    return None if x is None or math.isnan(x) else round(float(x), ndigits)


class BodyLimitMiddleware:
    """Refuse request bodies over `max_bytes` with 413, counting the bytes as they arrive.

    A Content-Length above the limit is refused at once; a client that lies about it (or sends
    a chunked body) is cut off when the count passes the limit. The app below never sees more
    than `max_bytes`.
    """

    def __init__(self, app, max_bytes: int):
        self.app, self.max_bytes = app, max_bytes

    async def _reject(self, send) -> None:
        body = json.dumps({"detail": f"Request body larger than {self.max_bytes} bytes"}).encode()
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await self._reject(send)

        seen, over = 0, False

        async def limited_receive():
            nonlocal seen, over
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.max_bytes:
                    over = True
                    return {"type": "http.disconnect"}   # the parser stops reading here
            return msg

        started = False

        async def guarded_send(msg):
            nonlocal started
            if over and not started:                      # replace whatever the app answered
                started = True
                return await self._reject(send)
            if over:
                return
            if msg["type"] == "http.response.start":
                started = True
            await send(msg)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except Exception:
            if not over or started:
                raise
            await self._reject(send)   # the app died on the cut-off body: still answer 413


class BearerGate:
    """ASGI wrapper: when a key is set, requests without the right bearer token get 401.

    Used for the mounted MCP app, which is not a FastAPI route and so cannot use `Depends`.
    """

    def __init__(self, app, key: str | None):
        self.app, self.key = app, key

    async def __call__(self, scope, receive, send):
        if self.key is None or scope["type"] != "http":
            return await self.app(scope, receive, send)
        raw = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        scheme, token = get_authorization_scheme_param(raw)
        if scheme.lower() == "bearer" and hmac.compare_digest(token.encode(), self.key.encode()):
            return await self.app(scope, receive, send)
        body = b'{"detail":"Missing or wrong bearer token"}'
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json"),
                                (b"www-authenticate", b"Bearer"),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def _read_upload(file: UploadFile, max_bytes: int, dest: Path) -> int:
    """Copy the upload to `dest` in chunks, stopping at max_bytes. Returns the size."""
    size = 0
    with open(dest, "wb") as out:
        while chunk := file.file.read(CHUNK):
            size += len(chunk)
            if size > max_bytes:
                raise HTTPException(413, f"File larger than {max_bytes} bytes")
            out.write(chunk)
    return size


def _looks_like_las(path: Path) -> bool:
    """A LAS file has a ~V (version) section near the top; text only, no NUL bytes."""
    head = path.read_bytes()[:8192]
    return b"\x00" not in head and b"~V" in head.upper()


def build_app_domain(root: Path | None = None) -> dict | None:
    """The drift domain this process compares new wells with, or None if there is none."""
    path = os.environ.get("SPUDSHIP_DOMAIN_FILE")
    if path:
        return load_domain(path)             # a bad file must stop start-up, not be ignored
    root = root or samples_dir()
    files = [root / SAMPLE_WELLS[w] for w in DOMAIN_WELLS]
    if not all(f.is_file() for f in files):
        return None
    return build_domain([read_las(f) for f in files],
                        name="default: " + ", ".join(DOMAIN_WELLS))


def create_app(*, max_upload_bytes: int = MAX_UPLOAD_BYTES, api_key: str | None = None,
               mount_mcp: bool | None = None, domain: dict | None = None,
               samples: Path | None = None) -> FastAPI:
    """Build the app. Arguments override the environment (tests use them)."""
    key = (api_key if api_key is not None else os.environ.get("SPUDSHIP_API_KEY")) or None
    sdir = Path(samples) if samples else samples_dir()
    dom = domain if domain is not None else build_app_domain(sdir)
    mount = mount_mcp if mount_mcp is not None else os.environ.get("SPUDSHIP_MOUNT_MCP") == "1"

    lifespan = None
    mcp_app = None
    if mount:
        from mcp.server.transport_security import TransportSecuritySettings

        from .mcp_server import mcp
        # DNS-rebinding guard: only these Host headers reach the MCP endpoint. Add the public
        # host name of the deployment (e.g. my-space.hf.space) in SPUDSHIP_MCP_ALLOWED_HOSTS.
        extra = [h.strip() for h in os.environ.get("SPUDSHIP_MCP_ALLOWED_HOSTS", "").split(",")
                 if h.strip()]
        mcp_app = mcp.streamable_http_app(
            streamable_http_path="/",
            transport_security=TransportSecuritySettings(
                allowed_hosts=["localhost", "localhost:*", "127.0.0.1", "127.0.0.1:*", *extra]))

        @asynccontextmanager
        async def lifespan(_app):               # noqa: F811 (the MCP session manager must run)
            async with mcp.session_manager.run():
                yield

    app = FastAPI(
        title="Spud & Ship Digital Well Assistant", version=__version__, lifespan=lifespan,
        description="Read-only LAS QC and drift checks. Depths in metres; nulls are null.")
    app.add_middleware(BodyLimitMiddleware, max_bytes=max_upload_bytes + MULTIPART_OVERHEAD)

    def require_key(request: Request) -> None:
        if key is None:
            return
        scheme, token = get_authorization_scheme_param(request.headers.get("authorization"))
        if scheme.lower() != "bearer" or not hmac.compare_digest(token.encode(), key.encode()):
            raise HTTPException(401, "Missing or wrong bearer token",
                                headers={"WWW-Authenticate": "Bearer"})

    @lru_cache(maxsize=8)
    def sample(well_id: str) -> WellLog:
        return read_las(sdir / SAMPLE_WELLS[well_id])

    def analyse(file: UploadFile) -> tuple[WellLog, str]:
        name = Path((file.filename or "").replace("\\", "/")).name[:100]
        if not name.lower().endswith(".las"):
            raise HTTPException(415, "Only .las files are accepted")
        with tempfile.TemporaryDirectory(prefix="spudship-") as tmp:
            dest = Path(tmp) / "upload.las"          # our name, never the client's
            if _read_upload(file, max_upload_bytes, dest) == 0:
                raise HTTPException(422, "Empty file")
            if not _looks_like_las(dest):
                raise HTTPException(415, "Not a LAS file (no ~V section found)")
            try:
                return read_las(dest), name
            except Exception as exc:                 # lasio raises many kinds; report one
                logging.getLogger(__name__).info("LAS parse failed: %r", exc)
                raise HTTPException(422, "Could not parse the LAS file") from exc

    def drift_of(log: WellLog) -> dict:
        if dom is None:
            return {"status": "no_domain",
                    "detail": "No drift domain is configured, so this well was not compared"}
        return check_drift(log, dom)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "sample_wells": sorted(SAMPLE_WELLS), "auth_required": key is not None,
                "max_upload_bytes": max_upload_bytes,
                "drift_domain": None if dom is None else {"id": dom["id"], "name": dom["name"]}}

    @app.get("/wells")
    def wells() -> dict:
        return {"wells": [{"id": w, "available": (sdir / f).is_file()}
                          for w, f in SAMPLE_WELLS.items()]}

    @app.get("/wells/{well_id}/logs")
    def well_logs(well_id: str,
                  curves: str | None = Query(None, description="comma-separated mnemonics; "
                                             "default: all"),
                  top_m: float | None = None, base_m: float | None = None,
                  max_points: int = Query(2000, ge=1)) -> dict:
        if well_id not in SAMPLE_WELLS:
            raise HTTPException(404, f"Unknown sample well {well_id!r}; see GET /wells")
        if not (sdir / SAMPLE_WELLS[well_id]).is_file():
            raise HTTPException(404, f"Sample well {well_id!r} is not installed on this server")
        log = sample(well_id)
        wanted = [c.strip() for c in curves.split(",") if c.strip()] if curves else list(log.curves)
        missing = [c for c in wanted if c not in log.curves]
        if missing:
            raise HTTPException(400, f"Unknown curves {missing}; available: {list(log.curves)}")
        d = log.depth_m
        keep = np.ones(d.size, dtype=bool)
        with np.errstate(invalid="ignore"):
            if top_m is not None:
                keep &= d >= top_m
            if base_m is not None:
                keep &= d <= base_m
        idx = np.flatnonzero(keep)
        stride = max(1, math.ceil(idx.size / min(max_points, MAX_POINTS_CAP)))
        idx = idx[::stride]
        return {
            "well": well_id, "sha256": log.sha256, "depth_unit": "m",
            "depth_source_unit": log.depth_unit_source,
            "depth_reference": log.depth_reference, "depth_type": log.depth_type,
            "stride": stride, "samples": int(idx.size),
            "depth_m": [_num(v) for v in d[idx]],
            "curves": {c: {"unit": log.curves[c].unit,
                           "values": [_num(v, 6) for v in log.curves[c].values[idx]]}
                       for c in wanted},
        }

    @app.post("/qc", dependencies=[Depends(require_key)])
    def qc(file: UploadFile = File(..., description="one .las file, up to 20 MB")) -> dict:
        log, name = analyse(file)
        return {"filename": name, "sha256": log.sha256,
                "depth": {"unit_source": log.depth_unit_source, "reference": log.depth_reference,
                          "type": log.depth_type, "samples": int(log.depth_m.size)},
                "findings": [f.to_dict() for f in run_qc(log)],
                "drift": drift_of(log)}

    @app.post("/drift", dependencies=[Depends(require_key)], response_model=None)
    def drift(file: UploadFile = File(..., description="one .las file, up to 20 MB"),
              format: str = Query("json", pattern="^(json|markdown)$")):
        log, _ = analyse(file)
        report = drift_of(log)
        if format == "markdown":
            if report["status"] == "no_domain":
                raise HTTPException(503, report["detail"])
            return PlainTextResponse(to_markdown(report), media_type="text/markdown")
        return report

    if mcp_app is not None:
        app.mount("/mcp", BearerGate(mcp_app, key))
    return app


app = create_app()


def main() -> None:
    import uvicorn
    uvicorn.run("spudship_assistant.api:app", host="0.0.0.0",  # noqa: S104 (container)
                port=int(os.environ.get("PORT", "7860")))


if __name__ == "__main__":
    main()
