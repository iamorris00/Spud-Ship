#!/usr/bin/env python3
"""Fetch the first ~79 h of Utah FORGE 16B(78)-32 DTS without downloading the 5.17 GB archive.

    uv run --with numpy --with h5py python site/scripts/lab6_1_fetch_forge16b_dts.py

Source: GDR submission 1617, "Utah FORGE: Well 16B(78)-32 Distributed Temperature Sensing Data from
April and May 2024" (Jurick & Guzik, Neubrex), https://doi.org/10.15121/2407047, CC BY 4.0.
Times UTC; depth ft MD from KB; temperature degF (from the submission page).

The archive "Stimulation Neubrex DTS_new.zip" (5,550,788,784 bytes) holds five HDF5 files of about
1.11 GB each. We read the first one, "...evo 3 (1).h5" (2 Apr 2024 17:57 to 2 May 2024 22:30 UTC,
86,947 traces x 4,222 depths, float32, gzip chunks of 680 x 66), with two HTTP range requests:

1. HEAD_BYTES of the member's deflate stream from its start (local header at byte 3,208,575; the
   central directory's offsets are 33,011 bytes off for this member, so the local header is used).
   Inflating it gives the start of the HDF5 file: the chunk B-tree leaves written so far and the
   chunks they point to. Time blocks with all depth chunks present are kept.
2. TAIL_BYTES before the end of the member: the HDF5 metadata (depth and stamps datasets) lives at
   the end of the file. Deflate cannot be entered mid-stream, so we search bit offsets for a block
   boundary from which inflation (with a zero-filled 32 KiB window) runs cleanly to the end; the
   first such boundary gives the last ~1.6 MB of the file, enough for h5py to read depth and stamps.

Downloads ~126.5 MB in total (cap for this lab: 800 MB). Output, never committed:
$SPUDSHIP_DATA_DIR/forge16b-dts/forge16b_dts_5min.npz with temp_f (n_time, n_depth, every STEP-th
30 s trace = 5 min), depth_ft (n_depth) and time_unix_s (n_time).
"""
from __future__ import annotations

import io
import os
import re
import struct
import urllib.request
import zlib
from pathlib import Path

import h5py
import numpy as np

URL = "https://gdr.openei.org/files/1617/Stimulation%20Neubrex%20DTS_new.zip"
LOCAL_HEADER = 3_208_575            # member "(1).h5", local file header
NAME_LEN = 85                       # its file-name length; no extra field
DATA_START = LOCAL_HEADER + 30 + NAME_LEN
COMPRESSED = 1_109_509_140
H5_SIZE = 1_110_227_437
HEAD_BYTES = 125_000_000
TAIL_BYTES = 1_500_000
NT, ND, CT, CD = 86_947, 4_222, 680, 66
STEP = 10                           # keep every 10th 30 s trace: 5 min

OUT = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "forge16b-dts"


def fetch(path: Path, start: int, n: int) -> bytes:
    if not path.exists():
        req = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{start + n - 1}"})
        with urllib.request.urlopen(req) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    return path.read_bytes()


def inflate_tail(buf: bytes) -> bytes:
    zero = b"\0" * 32768
    n = int.from_bytes(buf, "little")
    for shift in range(8):
        sh = (n >> shift).to_bytes(len(buf), "little")
        for p in range(len(buf) - 1000):
            try:
                d = zlib.decompressobj(-15, zdict=zero)
                if not d.decompress(sh[p:p + 4000], 64):
                    continue
                d = zlib.decompressobj(-15, zdict=zero)
                out = d.decompress(sh[p:])
            except zlib.error:
                continue
            if d.eof and len(out) > 1_000_000:
                return out
    raise RuntimeError("no deflate block boundary found in the tail")


class Pieces(io.RawIOBase):
    """Read-only file made of known byte ranges; unknown bytes read as zero."""

    def __init__(self, pieces):
        self.pieces, self.pos = pieces, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else H5_SIZE + off
        return self.pos

    def tell(self):
        return self.pos

    def readinto(self, b):
        out = bytearray(len(b))
        for off, data in self.pieces:
            lo, hi = max(self.pos, off), min(self.pos + len(b), off + len(data))
            if lo < hi:
                out[lo - self.pos:hi - self.pos] = data[lo - off:hi - off]
        b[:] = out
        self.pos += len(b)
        return len(b)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    head = zlib.decompressobj(-15).decompress(fetch(OUT / "member1_head.deflate", DATA_START, HEAD_BYTES), HEAD_BYTES + 10_000_000)
    assert head[:8] == b"\x89HDF\r\n\x1a\n", "not an HDF5 superblock"
    tail = inflate_tail(fetch(OUT / "member1_tail.deflate", DATA_START + COMPRESSED - TAIL_BYTES, TAIL_BYTES))
    with h5py.File(Pieces([(0, head), (H5_SIZE - len(tail), tail)]), "r") as f:
        assert f["data"].shape == (NT, ND) and f["data"].chunks == (CT, CD)
        depth_ft = f["depth"][:].astype(np.float64)
        time_unix_s = f["stamps_unix"][:] / 1e6          # microseconds in the file

    chunks = {}                                          # (t0, d0) -> (address, size)
    for m in re.finditer(rb"TREE\x01\x00", head):        # v1 B-tree leaves of the chunked dataset
        a = m.start()
        p = a + 24
        for _ in range(struct.unpack("<H", head[a + 6:a + 8])[0]):
            size, mask, t0, d0, z = struct.unpack("<LL3Q", head[p:p + 32])
            addr = struct.unpack("<Q", head[p + 32:p + 40])[0]
            if z == 0 and mask == 0 and t0 % CT == 0 and d0 % CD == 0 and t0 < NT and d0 < ND and addr + size <= len(head):
                chunks[(t0, d0)] = (addr, size)
            p += 40
    nblock = 0
    while all((nblock * CT, d) in chunks for d in range(0, ND - CD, CD)):   # last depth chunk is written late
        nblock += 1
    temp = np.full((nblock * CT // STEP, ND), np.nan, np.float32)
    for (t0, d0), (addr, size) in chunks.items():
        if t0 < nblock * CT:
            a = np.frombuffer(zlib.decompress(head[addr:addr + size]), "<f4").reshape(CT, CD)
            w = min(CD, ND - d0)
            temp[t0 // STEP:(t0 + CT) // STEP, d0:d0 + w] = a[::STEP, :w]
    np.savez_compressed(OUT / "forge16b_dts_5min.npz", temp_f=temp, depth_ft=depth_ft,
                        time_unix_s=time_unix_s[:nblock * CT:STEP])
    print(f"{nblock} full time blocks = {nblock * CT} traces (30 s) -> {temp.shape[0]} kept (5 min) x {ND} depths; "
          f"depth {depth_ft[0]:.1f}-{depth_ft[-1]:.1f} ft MD; wrote {OUT / 'forge16b_dts_5min.npz'}")


if __name__ == "__main__":
    main()
