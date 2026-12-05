# Starter · Lab 1.2

1. Install the libraries (once). The CPU build of PyTorch is enough; no GPU needed:

   ```bash
   pip install numpy torch --index-url https://download.pytorch.org/whl/cpu
   ```

   With uv: `uv pip install numpy torch --index-url https://download.pytorch.org/whl/cpu`.

2. Download the data (582 MB in total, into `SPUDSHIP_DATA_DIR`, default `~/.spudship/data`). From the repo root:

   ```bash
   python data/fetch.py parihaka-hf-seismic
   python data/fetch.py parihaka-hf-labels
   ```

3. Look before you train:

   ```bash
   python facies.py --autocorr
   ```

   It prints how alike the facies maps of two inlines are as they get further apart. Use it for the `TODO(human)` in `split_tiles`: the buffer between the training inlines and the test area.

4. Train and score, twice (about 4 minutes per model on a laptop CPU):

   ```bash
   python facies.py --split both
   ```

   `random` splits the tiles at random (the leak). `blocked` holds out inlines 100–139 as the area the model never sees, drops 20 inlines on each side as a buffer, and trains on the rest. It writes `out/results.json` (pixel accuracy, mean IoU, IoU per facies, and the pick count for the acceptance test) and `out/viewer_sections.npz`.

5. Optional: `python ../../../site/scripts/lab12_seismic_viewer.py` turns one held-out inline into the three JSON files the course viewer shows.

## What is in the data

Parihaka 3D (Taranaki Basin, New Zealand), the facies-labelled part used in the SEAM AI / SEG 2020 challenge. Two NumPy arrays with layout `(inline, crossline, sample)` and shape `(196, 590, 1006)`, 4 ms samples: amplitude (float32) and facies (int8, 0–5).

| Class | Facies | Share of cells |
|---|---|---|
| 0 | Basement / other | 14.9% |
| 1 | Slope mudstone A | 42.2% |
| 2 | Mass transport deposit | 4.1% |
| 3 | Slope mudstone B | 28.7% |
| 4 | Slope valley | 1.0% |
| 5 | Submarine canyon system | 9.0% |

Known traps, all real:

- **Neighbouring inlines are near copies.** The facies maps of two adjacent inlines agree on 98.9% of cells; 20 inlines apart, 87.4%. A random split puts near copies on both sides.
- **The mirror's card says 782 inlines; the file holds 196.** Trust the array, and write its shape in your spec.
- **Axis order.** The arrays are `(inline, crossline, sample)`. Time is the last axis; transpose before you draw a section, or time runs sideways.
- **Rare facies.** Slope valley is 1% of cells. Pixel accuracy can look excellent while the model never paints one.

## Source

Parihaka 3D seismic (New Zealand Petroleum & Minerals) with facies labels from the SEAM AI / SEG 2020 Seismic Facies Identification Challenge. Redistributed in Mendeley Data, doi:[10.17632/gnvyh3msrj.1](https://doi.org/10.17632/gnvyh3msrj.1), licensed CC BY 4.0; fetched from the Hugging Face mirror [SRaha23/parihaka-taranaki](https://huggingface.co/datasets/SRaha23/parihaka-taranaki). Changes in this lab: sections transposed to time × crossline and averaged over 4 × 4 blocks. Manifest ids: `parihaka-hf-seismic`, `parihaka-hf-labels`.
