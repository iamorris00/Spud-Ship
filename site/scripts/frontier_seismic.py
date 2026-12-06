#!/usr/bin/env python3
"""Frontier AI page "Foundation-model features for seismic": DINOv2-small on Parihaka tiles, zero-shot.

    python site/scripts/frontier_seismic.py

Needs: numpy torch transformers scikit-learn pillow. CPU only. Data (cached by data/fetch.py in SPUDSHIP_DATA_DIR):
parihaka-hf-seismic and parihaka-hf-labels. Model: facebook/dinov2-small (Apache-2.0, checked on its model page),
pinned to the revision below; about 90 MB, downloaded once into the Hugging Face cache.

Training pool: every second inline of the training area (58 of 116) to keep the CPU run short.
Same data handling as labs/1.2-cnn-seismic/starter/facies.py: sections are mean-pooled 4 x 4 (251 x 147 cells), tiles are
64 x 64 cells with stride 32, and the blocked split holds out inlines 100..139 with a 20-inline buffer (train = the
inlines < 80 and >= 160). Amplitude is scaled with the 1st-99th percentile of the training inlines only.

What it does (no fine-tuning, the encoder is frozen):
 1. embeds every tile: grey image -> 224 x 224 -> DINOv2-small -> CLS token + mean patch token (tile feature, 768-d)
    and the 16 x 16 patch tokens (384-d each; one patch = 4 x 4 cells).
 2. similarity search: for each held-out tile, the 5 most similar training tiles (cosine, at most one per inline so
    that the answers are not the same place on neighbouring sections). Reports precision@5 per facies.
 3. few-shot facies, k = 1, 5, 20 labelled training tiles per facies, 10 random draws each:
      tile probe  : logistic regression on the tile feature; the predicted facies is painted on the whole tile.
      patch probe : logistic regression on the patch tokens of the same labelled tiles; one facies per 4 x 4 cells.
    Scored on the held-out tiles exactly as the lab scores the U-Net: one confusion matrix over all test-tile cells.
 4. two texture checks: how similar a tile is to its own polarity-reversed and to its time-flipped copy.
U-Net numbers are lab 1.2's published ones (not retrained). Writes site/public/data/frontier/seismic/tiles.json (component input) and results.json (numbers and run info).
"""
import argparse
import base64
import io
import json
import os
import platform
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
import transformers
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "public" / "data" / "frontier" / "seismic"
DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
MODEL, REVISION = "facebook/dinov2-small", "ed25f3a31f01632728cabb09d1542f84ab7b0056"
CLASSES = ["Basement/other", "Slope mudstone A", "Mass transport deposit", "Slope mudstone B", "Slope valley", "Submarine canyon"]
COLORS = ["#8c8c8c", "#4e79a7", "#e15759", "#76b7b2", "#edc948", "#b07aa1"]
NC = len(CLASSES)
POOL, TILE, STRIDE, PATCH = 4, 64, 32, 4  # PATCH: cells per DINOv2 patch side (224 px / 14 px = 16 patches over 64 cells)
SEED, TEST_LO, TEST_HI, BUFFER = 12, 100, 140, 20
SHOTS, DRAWS, TOPK = (1, 5, 20), 10, 5
QUERY_SEED = 7
# Lab 1.2 blocked split, same tiles and scoring (lesson 1.2 step 4). Only the totals and the valley IoU are published there.
UNET = {"pixel_acc": 0.778, "miou": 0.490, "iou": [None, None, None, None, 0.0, None]}


def load_sections():
    """Same as facies.py: pooled seismic (n_inline, time, xline) float32 and labels int64."""
    s = np.load(DATA / "parihaka-hf-seismic" / "parihaka_seismic.npy", mmap_mode="r")
    l = np.load(DATA / "parihaka-hf-labels" / "parihaka_labels.npy", mmap_mode="r")
    n, nx, nt = s.shape
    nt, nx = nt // POOL * POOL, nx // POOL * POOL
    seis = np.empty((n, nt // POOL, nx // POOL), np.float32)
    lab = np.empty((n, nt // POOL, nx // POOL), np.int64)
    for i in range(n):
        seis[i] = np.asarray(s[i, :nx, :nt]).T.reshape(nt // POOL, POOL, nx // POOL, POOL).mean((1, 3))
        lab[i] = np.asarray(l[i, :nx, :nt]).T[POOL // 2 :: POOL, POOL // 2 :: POOL]
    return seis, lab


def make_tiles(n, h, w):
    r = sorted({*range(0, h - TILE + 1, STRIDE), h - TILE})
    c = sorted({*range(0, w - TILE + 1, STRIDE), w - TILE})
    return np.array([(i, a, b) for i in range(n) for a in r for b in c])


def scores(cm):
    tp = np.diag(cm).astype(float)
    union = cm.sum(0) + cm.sum(1) - tp
    iou = np.where(union > 0, tp / np.maximum(union, 1), np.nan)
    return float(tp.sum() / cm.sum()), float(np.nanmean(iou)), iou


def to_grey(x):
    """Scaled amplitude (-1..1 = 1st..99th percentile of training inlines) -> 0..1 grey, like a seismic display."""
    return (np.clip(x, -1, 1) + 1) / 2


@torch.inference_mode()
def embed(model, grey, bs=64):
    """grey: (N, 64, 64) in 0..1 -> tile features (N, 768) float32, patch tokens (N, 256, 384) float16."""
    mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
    tf, pt = [], []
    for k in range(0, len(grey), bs):
        x = torch.from_numpy(np.ascontiguousarray(grey[k : k + bs]))[:, None]
        x = F.interpolate(x, size=224, mode="bicubic", align_corners=False).clamp(0, 1).expand(-1, 3, -1, -1)
        h = model(pixel_values=(x - mean) / std).last_hidden_state
        tf.append(torch.cat([h[:, 0], h[:, 1:].mean(1)], 1).numpy())
        pt.append(h[:, 1:].half().numpy())
    return np.concatenate(tf), np.concatenate(pt)


def png_uri(grey64):
    buf = io.BytesIO()
    Image.fromarray((grey64 * 255).round().astype(np.uint8), "L").save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def pick_labelled(rng, share, pool, k):
    """k tiles per facies from the training pool: random among tiles where the facies fills >= half the tile, else the
    k tiles with the most of it (a rare facies may not fill half of any tile)."""
    chosen = []
    for c in range(NC):
        ok = pool[share[pool, c] >= 0.5]
        if len(ok) >= k:
            chosen += rng.choice(ok, k, replace=False).tolist()
        else:
            chosen += pool[np.argsort(-share[pool, c], kind="stable")[:k]].tolist()
    return np.array(chosen)


def main():
    t_all = time.time()
    torch.set_num_threads(min(6, os.cpu_count() or 1))
    torch.manual_seed(SEED)

    seis, lab = load_sections()
    n, h, w = seis.shape
    tiles = make_tiles(n, h, w)
    inl = tiles[:, 0]
    test = np.flatnonzero((inl >= TEST_LO) & (inl < TEST_HI))
    train = np.flatnonzero((inl < TEST_LO - BUFFER) | (inl >= TEST_HI + BUFFER))
    lo, hi = np.percentile(seis[np.unique(inl[train])], [1, 99])
    train = train[inl[train] % 2 == 0]  # every second training inline: half the embedding work, still 58 sections
    seis_n = np.clip((seis - lo) / (hi - lo) * 2 - 1, -1.5, 1.5).astype(np.float32)
    X = np.stack([seis_n[i, r : r + TILE, c : c + TILE] for i, r, c in tiles])
    Y = np.stack([lab[i, r : r + TILE, c : c + TILE] for i, r, c in tiles])
    share = np.stack([(Y == c).mean((1, 2)) for c in range(NC)], 1)  # (N, NC) fraction of the tile in each facies
    dom = share.argmax(1)
    g = TILE // PATCH
    blocks = Y.reshape(len(Y), g, PATCH, g, PATCH)
    plab = np.stack([(blocks == c).sum((2, 4)) for c in range(NC)], -1).argmax(-1).reshape(len(Y), g * g)  # (N, 256)
    print(f"tiles {len(tiles)} train {len(train)} ({len(np.unique(inl[train]))} inlines) test {len(test)} "
          f"({len(np.unique(inl[test]))} inlines)", flush=True)

    t0 = time.time()
    model = transformers.AutoModel.from_pretrained(MODEL, revision=REVISION).eval()
    use = np.concatenate([train, test])
    f_use, p_use = embed(model, to_grey(X[use]))
    feat = np.zeros((len(tiles), f_use.shape[1]), np.float32)
    feat[use] = f_use
    patches = np.zeros((len(tiles), g * g, p_use.shape[2]), np.float16)
    patches[use] = p_use
    t_embed = time.time() - t0
    print(f"embedded {len(use)} tiles in {t_embed:.0f}s", flush=True)

    # 2. similarity search: test tile -> training tiles, at most one per inline
    fn = feat / np.maximum(np.linalg.norm(feat, axis=1, keepdims=True), 1e-9)
    sim = fn[test] @ fn[train].T
    train_inl = inl[train]
    top = np.zeros((len(test), TOPK), int)
    top_sim = np.zeros((len(test), TOPK))
    for q in range(len(test)):
        seen, k = set(), 0
        for j in np.argsort(-sim[q], kind="stable"):
            if train_inl[j] in seen:
                continue
            seen.add(train_inl[j])
            top[q, k], top_sim[q, k] = train[j], sim[q, j]
            k += 1
            if k == TOPK:
                break
    hit = (dom[top] == dom[test][:, None]).mean(1)  # share of the 5 answers with the query's dominant facies
    pure = share[test].max(1) >= 0.5
    retrieval = {}
    for c in range(NC):
        m = (dom[test] == c) & pure
        base = float((dom[train] == c).mean())
        retrieval[CLASSES[c]] = {"queries": int(m.sum()), "precision_at_5": round(float(hit[m].mean()), 3) if m.any() else None,
                                 "chance": round(base, 3)}
    print("precision@5", json.dumps(retrieval), flush=True)

    # 3. few-shot facies
    scaler = StandardScaler().fit(feat[train])
    ftr = scaler.transform(feat)
    sub_p = patches[train[::8]].reshape(-1, patches.shape[2]).astype(np.float32)
    p_mu, p_sd = sub_p.mean(0), sub_p.std(0) + 1e-6  # unlabelled training-area statistics; float32 keeps memory small
    del sub_p

    class scale_p:
        transform = staticmethod(lambda a: (a.astype(np.float32) - p_mu) / p_sd)

    test_p = scale_p.transform(patches[test].reshape(-1, patches.shape[2]))

    def eval_tile(clf):
        pred = clf.predict(ftr[test])
        cm = np.zeros((NC, NC), np.int64)
        for c in range(NC):
            cm[:, c] += np.bincount(Y[test][pred == c].ravel(), minlength=NC)
        return scores(cm)

    def eval_patch(clf):
        pp = clf.predict(test_p).reshape(len(test), g, g)
        full = np.repeat(np.repeat(pp, PATCH, 1), PATCH, 2)
        cm = np.bincount((Y[test] * NC + full).ravel(), minlength=NC * NC).reshape(NC, NC)
        return scores(cm)

    def fit(feats, labels):
        return LogisticRegression(max_iter=2000).fit(feats, labels)

    rows, t1 = {}, time.time()
    for k in SHOTS:
        acc = {"tile": [], "patch": []}
        for d in range(DRAWS):
            rng = np.random.default_rng([SEED, k, d])
            sel = pick_labelled(rng, share, train, k)
            acc["tile"].append(eval_tile(fit(ftr[sel], dom[sel])))
            ps = scale_p.transform(patches[sel].reshape(-1, patches.shape[2]).astype(np.float32))
            acc["patch"].append(eval_patch(fit(ps, plab[sel].ravel())))
        for head, rs in acc.items():
            rows[f"{head}_k{k}"] = {
                "acc": [round(float(np.mean([r[0] for r in rs])), 4), round(float(np.std([r[0] for r in rs])), 4)],
                "miou": [round(float(np.mean([r[1] for r in rs])), 4), round(float(np.std([r[1] for r in rs])), 4)],
                "iou": [None if np.all(np.isnan([r[2][c] for r in rs])) else round(float(np.nanmean([r[2][c] for r in rs])), 4)
                        for c in range(NC)]}
        print(f"k={k}: tile {rows[f'tile_k{k}']['acc'][0]:.3f}/{rows[f'tile_k{k}']['miou'][0]:.3f}  "
              f"patch {rows[f'patch_k{k}']['acc'][0]:.3f}/{rows[f'patch_k{k}']['miou'][0]:.3f} ({time.time() - t1:.0f}s)", flush=True)
    # reference: all training tiles labelled for the tile probe; 200 random labelled tiles for the patch probe
    r = eval_tile(fit(ftr[train], dom[train]))
    rows["tile_all"] = {"acc": [round(r[0], 4), 0.0], "miou": [round(r[1], 4), 0.0], "iou": [round(float(v), 4) for v in r[2]]}
    sel = np.random.default_rng([SEED, 200]).choice(train, 200, replace=False)
    r = eval_patch(fit(scale_p.transform(patches[sel].reshape(-1, patches.shape[2]).astype(np.float32)), plab[sel].ravel()))
    rows["patch_200"] = {"acc": [round(r[0], 4), 0.0], "miou": [round(r[1], 4), 0.0], "iou": [round(float(v), 4) for v in r[2]]}
    print("tile_all", rows["tile_all"]["acc"][0], rows["tile_all"]["miou"][0], "patch_200", rows["patch_200"]["acc"][0],
          rows["patch_200"]["miou"][0], flush=True)

    # constant baseline: paint the most common training facies everywhere
    maj = int(np.bincount(dom[train], minlength=NC).argmax())
    cm = np.zeros((NC, NC), np.int64)
    cm[:, maj] = np.bincount(Y[test].ravel(), minlength=NC)
    b = scores(cm)
    baseline = {"facies": CLASSES[maj], "acc": round(b[0], 4), "miou": round(b[1], 4)}

    # 4. texture checks on 200 held-out tiles
    sub = np.random.default_rng(QUERY_SEED).choice(test, 200, replace=False)
    fi, _ = embed(model, to_grey(-X[sub]))
    ff, _ = embed(model, to_grey(X[sub][:, ::-1, :]))
    nz = lambda v: v / np.linalg.norm(v, axis=1, keepdims=True)
    cos = lambda p, q: (nz(p) * nz(q)).sum(1)
    sub_pos = np.searchsorted(test, sub)
    checks = {"tiles": 200, "cos_polarity_reversed": round(float(np.median(cos(feat[sub], fi))), 3),
              "cos_time_flipped": round(float(np.median(cos(feat[sub], ff))), 3),
              "cos_best_other_training_tile": round(float(np.median(top_sim[sub_pos, 0])), 3)}
    print("texture checks", checks, flush=True)

    # gallery: one query per facies = the held-out tile where that facies fills the most of the tile (ties by seed)
    queries = []
    rng = np.random.default_rng(QUERY_SEED)
    for c in range(NC):
        cand = test[share[test, c] >= share[test, c].max() - 0.1]
        q = int(rng.choice(cand))
        qi = int(np.flatnonzero(test == q)[0])
        item = lambda t, s=None: {"img": png_uri(to_grey(X[t])), "label": int(dom[t]), "mix": [round(float(v), 3) for v in share[t]],
                                  "inline": int(tiles[t, 0]), **({"sim": round(float(s), 3)} if s is not None else {})}
        queries.append({"id": f"q{c}", "facies": c, "precision_at_5": retrieval[CLASSES[c]]["precision_at_5"],
                        "chance": retrieval[CLASSES[c]]["chance"], "query": item(q),
                        "neighbours": [item(top[qi, j], top_sim[qi, j]) for j in range(TOPK)]})

    chart = {"metric": "iou", "categories": [*range(NC), "all"],
             "series": [{"id": f"k{k}", "values": [*rows[f"patch_k{k}"]["iou"], rows[f"patch_k{k}"]["miou"][0]]} for k in SHOTS]
             + [{"id": "unet", "ref": True, "values": [*UNET["iou"], UNET["miou"]]}]}
    queries = [queries[c] for c in (3, 5, 1, 0, 2, 4)]  # open on a clear success; the failures follow
    tiles_doc = {"id": "frontier-seismic", "classes": [{"id": i, "color": COLORS[i]} for i in range(NC)], "queries": queries,
                 "chart": chart,
                 "provenance": {"synthetic": False, "licence": "CC BY 4.0 data; model Apache-2.0",
                                "note": "Parihaka 3D (New Zealand Petroleum & Minerals), facies labels from the SEAM AI / SEG 2020 challenge "
                                        "(Mendeley Data doi:10.17632/gnvyh3msrj.1, CC BY 4.0). Tiles are 64 x 64 cells of 4 x 4 pooled samples."}}
    total = time.time() - t_all
    results = {"model": MODEL, "revision": REVISION, "licence": "Apache-2.0", "seed": SEED, "draws": DRAWS, "shots": list(SHOTS),
               "split": {"test_inlines": [TEST_LO, TEST_HI - 1], "buffer": BUFFER, "train_tiles": int(len(train)),
                         "test_tiles": int(len(test))},
               "class_share_test_cells": [round(float((Y[test] == c).mean()), 4) for c in range(NC)],
               "tiles_where_facies_fills_half_train": [int((share[train, c] >= 0.5).sum()) for c in range(NC)],
               "baseline_constant": baseline, "unet_blocked": {"acc": UNET["pixel_acc"], "miou": UNET["miou"], "iou": UNET["iou"]},
               "few_shot": rows, "retrieval": retrieval, "texture_checks": checks,
               "seconds": {"embed": round(t_embed), "probes": round(time.time() - t1), "total": round(total)},
               "env": {"python": platform.python_version(), "torch": torch.__version__, "transformers": transformers.__version__,
                       "cpu_threads": torch.get_num_threads()}}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, doc in (("tiles.json", tiles_doc), ("results.json", results)):
        p = OUT / name
        p.write_text(json.dumps(doc, separators=(",", ":")) if name == "tiles.json" else json.dumps(doc, indent=1), encoding="utf-8")
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")
    print(f"total {total:.0f}s")


if __name__ == "__main__":
    main()
