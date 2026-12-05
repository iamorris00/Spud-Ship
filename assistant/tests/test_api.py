"""The HTTP API, in process (FastAPI TestClient): no network, no server."""
import hashlib
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from conftest import FIXTURES, FORGE, KGS
from spudship_assistant import api
from spudship_assistant.ingest import read_las
from spudship_assistant.qc import run_qc

SYNTH_A = FIXTURES / "synth_a_spikes_gap.las"
SYNTH_B = FIXTURES / "synth_b_units.las"


@pytest.fixture(scope="module")
def client():
    return TestClient(api.create_app(samples=FIXTURES, allow_anonymous=True, mount_mcp=False))


def _up(path, name=None, content=None):
    data = path.read_bytes() if content is None else content
    return {"file": (name or path.name, data, "application/octet-stream")}


# --- /health, /wells ---------------------------------------------------------------------------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    h = r.json()
    assert h["status"] == "ok" and h["max_upload_bytes"] == 5 * 1024 * 1024
    assert h["drift_domain"]["name"].startswith("default") and len(h["drift_domain"]["id"]) == 12
    assert h["auth_required"] is False and h["auth_mode"] == "anonymous"


def test_wells_lists_only_the_allow_list(client):
    wells = client.get("/wells").json()["wells"]
    assert {w["id"] for w in wells} == set(api.SAMPLE_WELLS)
    assert all(w["available"] for w in wells)


# --- GET /wells/{id}/logs ----------------------------------------------------------------------
def test_logs_in_metres_with_nulls_as_null(client):
    r = client.get("/wells/kgs-prouse-l1-35/logs", params={"curves": "GR", "max_points": 5000})
    assert r.status_code == 200
    body = r.json()
    # Hand check: the file starts at 3400 ft, and 3400 x 0.3048 = 1036.32 m.
    assert body["depth_source_unit"] == "FT" and body["depth_unit"] == "m"
    assert body["depth_m"][0] == pytest.approx(1036.32)
    assert body["depth_reference"] == "unknown"          # the header does not say: not guessed
    gr = body["curves"]["GR"]
    assert gr["unit"] is None                            # blank unit stays blank
    assert body["stride"] == 1 and len(gr["values"]) == len(body["depth_m"]) == 2641
    assert sum(v is None for v in gr["values"]) == 40    # the 40 nulls of the file, not zeros
    assert 0.0 not in [v for v in gr["values"] if v is not None]
    json.dumps(body, allow_nan=False)


def test_logs_window_and_decimation(client):
    r = client.get("/wells/synth-a/logs", params={"curves": "GR,RHOB", "top_m": 1010,
                                                   "base_m": 1020, "max_points": 20})
    body = r.json()
    assert r.status_code == 200 and set(body["curves"]) == {"GR", "RHOB"}
    assert body["samples"] <= 20 and body["stride"] > 1
    assert all(1010 <= d <= 1020 for d in body["depth_m"])


@pytest.mark.parametrize("well_id", ["nope", "..%2F..%2Fetc%2Fpasswd", "1032645681",
                                     "1032645681.las", "%2e%2e", "synth-a%00"])
def test_logs_unknown_well_is_404(client, well_id):
    assert client.get(f"/wells/{well_id}/logs").status_code in (404, 422)


def test_logs_unknown_curve_is_400(client):
    r = client.get("/wells/synth-a/logs", params={"curves": "GR,NOPE"})
    assert r.status_code == 400 and "NOPE" in r.json()["detail"]


def test_logs_max_points_is_validated(client):
    assert client.get("/wells/synth-a/logs", params={"max_points": 0}).status_code == 422


# --- POST /qc ----------------------------------------------------------------------------------
def test_qc_returns_the_same_findings_as_the_library(client):
    r = client.post("/qc", files=_up(SYNTH_A))
    assert r.status_code == 200
    body = r.json()
    expected = [f.to_dict() for f in run_qc(read_las(SYNTH_A))]
    assert body["findings"] == expected
    checks = {(f["check"], f["curve"]) for f in body["findings"]}
    assert {("depth_gap", "DEPT"), ("spike", "GR"), ("spike", "RHOB"), ("spike", "RT")} <= checks
    assert body["sha256"] == hashlib.sha256(SYNTH_A.read_bytes()).hexdigest()
    assert body["filename"] == SYNTH_A.name
    json.dumps(body, allow_nan=False)


def test_qc_runs_a_drift_report_on_every_upload(client):
    same = client.post("/qc", files=_up(SYNTH_A)).json()["drift"]
    assert same["status"] == "ok" and same["curves"]
    other = client.post("/qc", files=_up(SYNTH_B)).json()["drift"]
    assert other["status"] == "alert"
    nphi = next(c for c in other["curves"] if c["curve"] == "NPHI")
    assert "unit mismatch" in nphi["reasons"][0]
    no_overlap = client.post("/qc", files=_up(FORGE)).json()["drift"]
    assert no_overlap["status"] == "unassessed"


def test_qc_without_a_domain_says_so(tmp_path):
    c = TestClient(api.create_app(samples=tmp_path, allow_anonymous=True))
    body = c.post("/qc", files=_up(SYNTH_A)).json()
    assert body["drift"]["status"] == "no_domain" and body["findings"]
    assert c.get("/health").json()["drift_domain"] is None
    assert c.post("/drift", params={"format": "markdown"}, files=_up(SYNTH_A)).status_code == 503


def test_drift_endpoint_json_and_markdown(client):
    j = client.post("/drift", files=_up(SYNTH_B)).json()
    assert j["status"] == "alert" and "findings" not in j
    md = client.post("/drift", params={"format": "markdown"}, files=_up(SYNTH_B))
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert md.text.startswith("# Drift report") and "ALERT" in md.text
    assert client.post("/drift", params={"format": "xml"}, files=_up(SYNTH_B)).status_code == 422


# --- upload rules ------------------------------------------------------------------------------
def test_only_las_files(client):
    for name, content in [("well.csv", SYNTH_A.read_bytes()), ("well.txt", b"hello"),
                          ("noext", SYNTH_A.read_bytes()), ("well.las.exe", b"MZ")]:
        r = client.post("/qc", files={"file": (name, content)})
        assert r.status_code == 415, name


def test_las_name_but_not_las_content(client):
    assert client.post("/qc", files={"file": ("x.las", b"hello world")}).status_code == 415
    binary = b"~V" + bytes(range(256))
    assert client.post("/qc", files={"file": ("x.las", binary)}).status_code == 415


def test_empty_and_unparseable_las(client):
    assert client.post("/qc", files={"file": ("x.las", b"")}).status_code == 422
    r = client.post("/qc", files={"file": ("x.las", b"~V\nthis is not a well log\n")})
    assert r.status_code == 422 and "parse" in r.json()["detail"].lower()
    assert "Traceback" not in r.text


def test_missing_file_field(client):
    assert client.post("/qc").status_code == 422


def test_size_limit_on_real_bytes():
    small = TestClient(api.create_app(samples=FIXTURES, allow_anonymous=True, max_upload_bytes=100_000))
    r = small.post("/qc", files=_up(KGS))                     # 175 KB > 100 KB
    assert r.status_code == 413
    ok = TestClient(api.create_app(samples=FIXTURES, allow_anonymous=True, max_upload_bytes=200_000))
    assert ok.post("/qc", files=_up(KGS)).status_code == 200


def test_size_limit_5mb_default(client):
    big = b"~V\n" + b"x" * (21 * 1024 * 1024)
    r = client.post("/qc", files={"file": ("big.las", big)})
    assert r.status_code == 413
    assert client.get("/health").status_code == 200           # the server is still fine


def test_size_limit_ignores_a_lying_content_length(client):
    big = b"~V\n" + b"x" * (21 * 1024 * 1024)
    body = (b"--B\r\nContent-Disposition: form-data; name=\"file\"; filename=\"b.las\"\r\n"
            b"Content-Type: application/octet-stream\r\n\r\n" + big + b"\r\n--B--\r\n")
    r = client.post("/qc", content=body, headers={
        "content-type": "multipart/form-data; boundary=B", "content-length": "1000"})
    assert r.status_code in (400, 413, 422)                   # never 200, never a crash


def test_client_file_name_never_becomes_a_path(client, tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    r = client.post("/qc", files=_up(SYNTH_A, name="..\\..\\..\\evil/../../secret.LAS"))
    assert r.status_code == 200 and r.json()["filename"] == "secret.LAS"
    assert not list(tmp_path.rglob("*"))                      # nothing left behind, anywhere


def test_nothing_is_written_or_kept(client, tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    before = SYNTH_A.read_bytes()
    assert client.post("/qc", files=_up(SYNTH_A)).status_code == 200
    assert client.post("/qc", files={"file": ("x.las", b"~V\nbroken\n")}).status_code == 422
    assert list(tmp_path.iterdir()) == []                     # temp folders removed, even on error
    assert SYNTH_A.read_bytes() == before


def test_uploaded_values_do_not_leak_between_requests(client):
    a = client.post("/qc", files=_up(SYNTH_A)).json()
    b = client.post("/qc", files=_up(SYNTH_B)).json()
    assert a["sha256"] != b["sha256"] and a["findings"] != b["findings"]


# --- the optional bearer token -----------------------------------------------------------------
def test_api_key_protects_the_post_endpoints_only():
    secret = "test-only-key-1234"
    c = TestClient(api.create_app(samples=FIXTURES, api_key=secret))
    assert c.get("/health").json()["auth_required"] is True
    assert c.get("/wells").status_code == 200
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 401
    for bad in ({"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {secret}"},
                {"Authorization": secret}):
        assert c.post("/qc", files=_up(SYNTH_A), headers=bad).status_code == 401
    ok = c.post("/qc", files=_up(SYNTH_A), headers={"Authorization": f"Bearer {secret}"})
    assert ok.status_code == 200
    assert c.post("/drift", files=_up(SYNTH_A)).status_code == 401
    assert secret not in c.get("/health").text and secret not in ok.text


def test_api_key_is_read_from_the_environment_at_run_time(monkeypatch):
    monkeypatch.setenv("SPUDSHIP_API_KEY", "from-env")
    c = TestClient(api.create_app(samples=FIXTURES))
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 401
    assert c.post("/qc", files=_up(SYNTH_A),
                  headers={"Authorization": "Bearer from-env"}).status_code == 200


# --- the MCP server, mounted ---------------------------------------------------------------------
def test_mcp_mounted_over_http(monkeypatch):
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(FIXTURES))
    app = api.create_app(samples=FIXTURES, allow_anonymous=True, mount_mcp=True)
    with TestClient(app, base_url="http://localhost") as c:
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "0"}}}
        r = c.post("/mcp/", json=init, headers={
            "Accept": "application/json, text/event-stream"})
        assert r.status_code == 200, r.text
        assert "spudship-well-assistant" in r.text


def test_mcp_mount_follows_the_api_key(monkeypatch):
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(FIXTURES))
    app = api.create_app(samples=FIXTURES, api_key="mcp-key", mount_mcp=True)
    ping = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    accept = {"Accept": "application/json, text/event-stream"}
    with TestClient(app, base_url="http://localhost") as c:
        assert c.post("/mcp/", json=ping, headers=accept).status_code == 401
        assert c.post("/mcp/", json=ping, headers={**accept, "Authorization": "Bearer x"}
                      ).status_code == 401


# --- closed by default ---------------------------------------------------------------------------
def test_uploads_are_closed_without_key_or_opt_in(monkeypatch):
    monkeypatch.delenv("SPUDSHIP_API_KEY", raising=False)
    monkeypatch.delenv("SPUDSHIP_ALLOW_ANONYMOUS", raising=False)
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(FIXTURES))
    app = api.create_app(samples=FIXTURES, mount_mcp=True)
    with TestClient(app, base_url="http://localhost") as c:
        h = c.get("/health").json()
        assert h["auth_mode"] == "locked" and h["auth_required"] is True
        r = c.post("/qc", files=_up(SYNTH_A))
        assert r.status_code == 401 and "SPUDSHIP_API_KEY" in r.json()["detail"]
        assert c.post("/drift", files=_up(SYNTH_A)).status_code == 401
        assert c.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}, headers={
            "Accept": "application/json, text/event-stream"}).status_code == 401
        assert c.get("/wells/synth-a/logs").status_code == 200      # sample reads stay open


def test_anonymous_opt_in_from_the_environment(monkeypatch):
    monkeypatch.delenv("SPUDSHIP_API_KEY", raising=False)
    monkeypatch.setenv("SPUDSHIP_ALLOW_ANONYMOUS", "1")
    c = TestClient(api.create_app(samples=FIXTURES))
    assert c.get("/health").json()["auth_mode"] == "anonymous"
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 200


def test_a_key_wins_over_the_anonymous_opt_in(monkeypatch):
    monkeypatch.setenv("SPUDSHIP_ALLOW_ANONYMOUS", "1")
    c = TestClient(api.create_app(samples=FIXTURES, api_key="k-123"))
    assert c.get("/health").json()["auth_mode"] == "key"
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 401


# --- work caps and concurrency -------------------------------------------------------------------
HDR = "~V\nVERS. 2.0:\nWRAP. NO:\n~W\nSTRT.M 0:\nSTOP.M 1:\nSTEP.M 0.1:\nNULL. -999.25:\n~C\nDEPT.M :\n"


def _crafted(ncurves: int, nrows: int) -> bytes:
    """The reviewer's crafted LAS: many curves and/or many rows of '1.5'."""
    curves = "".join(f"C{i}.API :\n" for i in range(ncurves))
    row = " ".join(["1.5"] * (ncurves + 1)) + "\n"
    return (HDR + curves + "~A\n" + row * nrows).encode()


@pytest.mark.parametrize("ncurves, nrows, what", [
    (200_000, 1, "curves"),       # 3.4 MB; this shape ran > 300 s before the cap
    (1, 250_000, "rows"),         # 2.0 MB of two-column rows
    (100, 11_000, "values"),      # 101 curves x 11,000 rows = 1.1 M values, 4.4 MB
])
def test_crafted_files_are_refused_before_the_parse(client, ncurves, nrows, what):
    import time
    body = _crafted(ncurves, nrows)
    assert len(body) < api.MAX_UPLOAD_BYTES                     # passes the byte limit
    t = time.perf_counter()
    r = client.post("/qc", files={"file": ("crafted.las", body)})
    elapsed = time.perf_counter() - t
    assert r.status_code == 413 and what in r.json()["detail"].lower(), r.text
    assert elapsed < 2.0, f"took {elapsed:.1f}s"


def test_upload_over_5mb_is_refused(client):
    assert client.post("/qc", files={"file": ("x.las", b"~V\n" + b"1" * (5_300_000))}
                       ).status_code == 413


def test_busy_returns_503_instead_of_queueing():
    app = api.create_app(samples=FIXTURES, allow_anonymous=True, max_concurrent=1)
    c = TestClient(app)
    assert app.state.slots.acquire(blocking=False)               # someone else is working
    try:
        r = c.post("/qc", files=_up(SYNTH_A))
        assert r.status_code == 503 and r.headers["retry-after"] == "5"
        assert c.post("/drift", files=_up(SYNTH_A)).status_code == 503
        assert c.get("/health").status_code == 200                # health is never blocked
    finally:
        app.state.slots.release()
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 200  # slot free again
    assert c.post("/qc", files={"file": ("x.las", b"~V\nbroken\n")}).status_code == 422
    assert c.post("/qc", files=_up(SYNTH_A)).status_code == 200  # an error frees the slot too
