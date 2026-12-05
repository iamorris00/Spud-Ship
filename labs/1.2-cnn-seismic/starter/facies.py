"""Lab 1.2 reference: a tiny U-Net that paints facies on 2D seismic tiles, trained twice.

Install once:  pip install numpy torch          (the CPU wheel is enough: https://pytorch.org/get-started/locally/)
Data (582 MB): python data/fetch.py parihaka-hf-seismic; python data/fetch.py parihaka-hf-labels  (repo root)
Run:           python facies.py --autocorr         # how alike are neighbouring inlines?
               python facies.py --split random     # (a) tiles split at random
               python facies.py --split blocked    # (b) whole inlines held out, with a buffer
               python facies.py --split both       # both; writes out/results.json

Cube layout (dataset card): (inline, crossline, sample) = (196, 590, 1006), float32 amplitude and int8 facies 0..5.
A "section" is one inline: a crossline x time picture. Sections are mean-pooled by POOL (4 x 4), so a section
is 251 x 147 cells and a tile is 64 x 64 cells.
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
OUT = Path(os.environ.get("FACIES_OUT", Path(__file__).parent / "out"))
CLASSES = ["Basement/other", "Slope mudstone A", "Mass transport deposit", "Slope mudstone B", "Slope valley", "Submarine canyon"]
NC = len(CLASSES)
POOL, TILE, STRIDE = 4, 64, 32
SEED = 12


def load_sections():
    """Seismic (n_inline, time, xline) float32 and labels (n_inline, time, xline) int64 on the pooled grid."""
    s = np.load(DATA / "parihaka-hf-seismic" / "parihaka_seismic.npy", mmap_mode="r")
    l = np.load(DATA / "parihaka-hf-labels" / "parihaka_labels.npy", mmap_mode="r")
    n, nx, nt = s.shape
    nt, nx = nt // POOL * POOL, nx // POOL * POOL
    seis = np.empty((n, nt // POOL, nx // POOL), np.float32)
    lab = np.empty((n, nt // POOL, nx // POOL), np.int64)
    for i in range(n):
        a = np.asarray(s[i, :nx, :nt]).T  # (time, xline)
        seis[i] = a.reshape(nt // POOL, POOL, nx // POOL, POOL).mean((1, 3))
        lab[i] = np.asarray(l[i, :nx, :nt]).T[POOL // 2 :: POOL, POOL // 2 :: POOL]  # one sample per block
    return seis, lab


def make_tiles(n, h, w):
    """(inline, row, col) of every tile: stride STRIDE, last tile aligned to the edge."""
    r = sorted({*range(0, h - TILE + 1, STRIDE), h - TILE})
    c = sorted({*range(0, w - TILE + 1, STRIDE), w - TILE})
    return np.array([(i, a, b) for i in range(n) for a in r for b in c])


def split_tiles(tiles, mode, buffer=20, test_lo=100, test_hi=140):
    """Return (train_idx, test_idx) into `tiles`.

    random : each tile goes to test with p = 0.3. Tiles overlap by 50% and neighbouring inlines look almost
             the same, so test tiles sit right next to train tiles: spatial leakage.
    blocked: test = every tile of inlines test_lo..test_hi-1 (one block of whole inlines). Inlines within
             `buffer` of the block are dropped. Train = the rest.
    """
    inl = tiles[:, 0]
    if mode == "random":
        test = np.random.default_rng(SEED).random(len(tiles)) < 0.3
        return np.flatnonzero(~test), np.flatnonzero(test)
    # TODO(human): the buffer is your decision. How many inlines apart must two sections be before they stop
    # looking alike? Run `python facies.py --autocorr`, pick a buffer from those numbers, and say why in REFLECTION.md.
    test = (inl >= test_lo) & (inl < test_hi)
    train = (inl < test_lo - buffer) | (inl >= test_hi + buffer)
    return np.flatnonzero(train), np.flatnonzero(test)


class UNet(nn.Module):
    """Three levels, 8-16-32 channels, about 30k parameters."""

    def __init__(self, c=8, nc=NC):
        super().__init__()
        blk = lambda i, o: nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                                         nn.Conv2d(o, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True))
        self.e1, self.e2, self.e3 = blk(1, c), blk(c, 2 * c), blk(2 * c, 4 * c)
        self.d2, self.d1 = blk(6 * c, 2 * c), blk(3 * c, c)
        self.out = nn.Conv2d(c, nc, 1)

    def forward(self, x):
        a = self.e1(x)
        b = self.e2(F.max_pool2d(a, 2))
        m = self.e3(F.max_pool2d(b, 2))
        b = self.d2(torch.cat([b, F.interpolate(m, scale_factor=2)], 1))
        a = self.d1(torch.cat([a, F.interpolate(b, scale_factor=2)], 1))
        return self.out(a)


def get_batch(seis, lab, tiles, idx):
    x = np.stack([seis[i, r : r + TILE, c : c + TILE] for i, r, c in tiles[idx]])
    y = np.stack([lab[i, r : r + TILE, c : c + TILE] for i, r, c in tiles[idx]])
    return torch.from_numpy(x)[:, None], torch.from_numpy(y)


def confusion(pred, true):
    return np.bincount(true.ravel() * NC + pred.ravel(), minlength=NC * NC).reshape(NC, NC)


def scores(cm):
    """Pixel accuracy and mean IoU over the classes present in truth or prediction."""
    tp = np.diag(cm).astype(float)
    union = cm.sum(0) + cm.sum(1) - tp
    iou = np.where(union > 0, tp / np.maximum(union, 1), np.nan)
    return {"pixel_acc": round(float(tp.sum() / cm.sum()), 4), "miou": round(float(np.nanmean(iou)), 4),
            "iou": [None if np.isnan(v) else round(float(v), 4) for v in iou]}


def predict_sections(model, seis_n, inlines):
    """Whole-section prediction (fully convolutional; pad to a multiple of 4)."""
    model.eval()
    out = []
    with torch.no_grad():
        for i in inlines:
            a = torch.from_numpy(seis_n[i])[None, None]
            h, w = a.shape[-2:]
            a = F.pad(a, (0, -w % 4, 0, -h % 4), mode="reflect")
            out.append(model(a)[0, :, :h, :w].argmax(0).numpy())
    return np.stack(out)


def train_eval(mode, seis, lab, epochs):
    n, h, w = seis.shape
    tiles = make_tiles(n, h, w)
    tr, te = split_tiles(tiles, mode)
    # Amplitude scaling uses only the inlines the model trains on.
    tr_inl = np.unique(tiles[tr, 0])
    lo, hi = np.percentile(seis[tr_inl], [1, 99])
    seis_n = np.clip((seis - lo) / (hi - lo) * 2 - 1, -1.5, 1.5).astype(np.float32)
    torch.manual_seed(SEED)
    torch.set_num_threads(min(8, os.cpu_count() or 1))
    model = UNet()
    opt = torch.optim.Adam(model.parameters(), 3e-3)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 6e-3, total_steps=epochs * (len(tr) // 32 + 1))
    rng = np.random.default_rng(SEED)
    t0 = time.time()
    for ep in range(epochs):
        model.train()
        perm = rng.permutation(tr)
        tot = 0.0
        for k in range(0, len(perm), 32):
            x, y = get_batch(seis_n, lab, tiles, perm[k : k + 32])
            loss = F.cross_entropy(model(x), y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            tot += loss.item() * len(x)
        print(f"[{mode}] epoch {ep + 1}/{epochs} loss {tot / len(perm):.4f} ({time.time() - t0:.0f}s)", flush=True)
    model.eval()
    cm = np.zeros((NC, NC), np.int64)
    with torch.no_grad():
        for k in range(0, len(te), 64):
            x, y = get_batch(seis_n, lab, tiles, te[k : k + 64])
            cm += confusion(model(x).argmax(1).numpy(), y.numpy())
    res = {"split": mode, "train_tiles": int(len(tr)), "test_tiles": int(len(te)), "train_inlines": int(len(tr_inl)),
           "test_inlines": int(len(np.unique(tiles[te, 0]))), "train_seconds": round(time.time() - t0), **scores(cm)}
    return model, seis_n, tiles, te, res


def picks(sec):
    """Facies boundaries down every trace: (trace, row, class_above, class_below)."""
    return {(int(c), int(r), int(sec[r, c]), int(sec[r + 1, c])) for r, c in np.argwhere(sec[1:] != sec[:-1])}


def _near(ref, c, r, a, b, tol):
    return any(abs(r - q) <= tol for q in ref.get((c, a, b), []))


def pick_cost(pred, true, tol=3):
    """What an interpreter does to a predicted section, against picking it from scratch.

    A pick is a facies change down one trace. A predicted pick is right when a true pick with the same class
    pair sits in the same trace within `tol` cells (12 samples = 48 ms). Corrections = predicted picks to
    delete + true picks to add. From scratch = all true picks."""
    tp_, pp_ = picks(true), picks(pred)
    index = lambda ps: {k: [r for c, r, a, b in ps if (c, a, b) == k] for k in {(c, a, b) for c, r, a, b in ps}}
    ti, pi = index(tp_), index(pp_)
    false = sum(not _near(ti, c, r, a, b, tol) for c, r, a, b in pp_)
    missed = sum(not _near(pi, c, r, a, b, tol) for c, r, a, b in tp_)
    return {"true_picks": len(tp_), "pred_picks": len(pp_), "false_picks": false, "missed_picks": missed}


def autocorr(lab):
    """Facies pixel agreement between inline i and inline i+d, averaged over i."""
    print("distance_in_inlines  facies_pixel_agreement")
    for d in (1, 2, 5, 10, 20, 40, 80):
        print(f"{d:>19d}  {np.mean([(lab[i] == lab[i + d]).mean() for i in range(len(lab) - d)]):.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["random", "blocked", "both"], default="both")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--autocorr", action="store_true")
    a = ap.parse_args()
    seis, lab = load_sections()
    print("sections", seis.shape, "class share", np.round(np.bincount(lab.ravel(), minlength=NC) / lab.size, 3))
    if a.autocorr:
        autocorr(lab)
        raise SystemExit
    OUT.mkdir(exist_ok=True)
    results = {}
    for mode in ["random", "blocked"] if a.split == "both" else [a.split]:
        model, seis_n, tiles, te, res = train_eval(mode, seis, lab, a.epochs)
        results[mode] = res
        print(json.dumps(res))
        torch.save(model.state_dict(), OUT / f"unet_{mode}.pt")
        if mode == "blocked":
            ti = sorted(set(tiles[te, 0].tolist()))
            pred = predict_sections(model, seis_n, ti)
            cm = np.zeros((NC, NC), np.int64)
            cost = dict.fromkeys(["true_picks", "pred_picks", "false_picks", "missed_picks"], 0)
            for p, i in zip(pred, ti):
                cm += confusion(p, lab[i])
                for k, v in pick_cost(p, lab[i]).items():
                    cost[k] += v
            cost["corrections"] = cost["false_picks"] + cost["missed_picks"]
            cost["corrections_over_scratch"] = round(cost["corrections"] / cost["true_picks"], 3)
            res["full_sections"] = {**scores(cm), "pick_cost": cost}
            np.savez_compressed(OUT / "viewer_sections.npz", inlines=np.array(ti), seis=seis_n[ti], true=lab[ti], pred=pred)
    (OUT / "results.json").write_text(json.dumps(results, indent=1))
