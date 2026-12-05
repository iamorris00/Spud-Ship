"""Measure a QC limit for the model card: how big must a one-sample GR spike be to be reported?

Adds the same spike to five depths of the Prouse L 1-35 GR curve, in memory only (the file
is never written), and counts how many run_qc reports. From the repo root:

    cd assistant
    uv run python ../labs/7.2-retire-your-tool/starter/examples/spike_probe.py ../data/samples/kgs/1032645681.las

Output at commit 7b32858 (see MODEL_CARD_qc.md):
    +25 gAPI: 0/5, +50: 0/5, +100: 0/5, +200: 2/5, +400: 4/5, +800: 5/5
"""
import sys
from dataclasses import replace

from spudship_assistant import read_las, run_qc

log = read_las(sys.argv[1])
gr = log.curves["GR"]
idx = [400, 900, 1400, 1900, 2300]
print("depths m:", [round(float(log.depth_m[i]), 3) for i in idx])
print("GR there:", [float(gr.values[i]) for i in idx])
for amp in (25, 50, 100, 200, 400, 800):
    v = gr.values.copy()
    v[idx] += amp
    new = replace(log, curves={**log.curves, "GR": replace(gr, values=v)})
    spikes = [f for f in run_qc(new) if f.check == "spike" and f.curve == "GR"]
    print(f"+{amp} gAPI: {len(spikes)}/{len(idx)} reported",
          [f.evidence.get("robust_sigmas") for f in spikes])
