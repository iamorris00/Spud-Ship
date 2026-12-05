"""Safety tests for data/fetch.py (no network: everything is monkeypatched).

Run: uv run pytest -q data/tests
"""
import hashlib
import sys
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DATA))

import fetch  # noqa: E402


class FakeResponse:
    """Stands in for a streaming HTTP body; counts how many bytes were handed out."""

    def __init__(self, total: int):
        self.total, self.served, self.closed = total, 0, False

    def read(self, n=-1):
        n = self.total - self.served if n is None or n < 0 else min(n, self.total - self.served)
        self.served += n
        return b"x" * n

    def close(self):
        self.closed = True


def _no_network(*a, **k):
    raise AssertionError("network must not be touched")


def _entry(**over):
    e = {"id": "demo", "title": "Demo", "url": "https://example.invalid/f.bin", "filename": "f.bin",
         "licence": "CC-BY-4.0", "attribution": "x", "tier": "runtime", "size_bytes": 100,
         "sha256": hashlib.sha256(b"x" * 100).hexdigest()}
    e.update(over)
    return e


def test_stream_longer_than_declared_is_aborted_and_no_file_left(tmp_path, monkeypatch):
    monkeypatch.setenv("SPUDSHIP_DATA_DIR", str(tmp_path / "data"))
    fake = FakeResponse(total=50 * 1024 * 1024)  # server claims 100 B, sends 50 MB
    monkeypatch.setattr(fetch, "remote_size", lambda url: 100)
    monkeypatch.setattr(fetch, "_get", lambda url, headers=None, stream=True: (200, {}, fake))
    with pytest.raises(SystemExit) as exc:
        fetch.fetch(_entry())
    assert exc.value.code not in (0, None)
    assert fake.closed
    assert fake.served <= 2 * fetch.CHUNK, "must stop reading soon after the cap, not drain the stream"
    folder = tmp_path / "data" / "demo"
    assert not (folder / "f.bin").exists()
    assert not (folder / "f.bin.part").exists()


def test_unsafe_manifest_names_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("SPUDSHIP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(fetch, "remote_size", _no_network)
    monkeypatch.setattr(fetch, "_get", _no_network)
    for bad in ({"id": "../evil"}, {"id": "a/b"}, {"id": "/abs"}, {"id": "C:\\evil"},
                {"filename": "../../x"}, {"filename": "/etc/passwd"}, {"filename": "..\\x"}):
        with pytest.raises(SystemExit):
            fetch.fetch(_entry(**bad))
        with pytest.raises(SystemExit):
            fetch.cache_path(_entry(**bad))
    for bad_local in ("/abs/x.json", "../outside.json", "data/../../outside.json", "C:\\x.json"):
        with pytest.raises(SystemExit):
            fetch.repo_path({"id": "demo", "local_path": bad_local})
    assert not (tmp_path / "evil").exists()
    assert not (tmp_path / "data").exists() or not any((tmp_path / "data").iterdir())
    assert fetch.cache_path(_entry()) == (tmp_path / "data" / "demo" / "f.bin").resolve()


def test_entry_without_checksum_needs_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SPUDSHIP_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(fetch, "remote_size", _no_network)
    monkeypatch.setattr(fetch, "_get", _no_network)
    entry = _entry()
    del entry["sha256"]
    monkeypatch.setattr(fetch, "load_manifest", lambda *a, **k: [entry])
    with pytest.raises(SystemExit) as exc:
        fetch.main(["demo"])
    assert exc.value.code not in (0, None)
    assert "WARNING: no checksum, integrity not verified" in capsys.readouterr().err
    assert not (tmp_path / "data" / "demo" / "f.bin").exists()
