"""Field checks: determinism, spatially coherent tops, contacts, logs consistent with tops, physical bounds per well.

The field (6 wells) is generated once per session (seed 2026, or SYNTHWELL_FIELD_SEED). Expected physics is recomputed
here from the written files (tops.csv, truth, logs); the tests do not call the generator's geometry functions.
"""
import hashlib
import itertools
import os

import numpy as np
import pandas as pd
import pytest
import yaml

from synthwell.field import generate_field

FIELD_SEED = int(os.environ.get("SYNTHWELL_FIELD_SEED", "2026"))
WELLS = [f"SW-{i}" for i in range(1, 7)]
STEP = 0.2
FIELD_GWC = 2240.0
CURVES = ["GR", "RHOB", "NPHI", "RT", "RXO", "DT", "CALI"]
WELL_FILES = {"{w}_openhole.las", "{w}_openhole.parquet", "{w}_openhole_truth.parquet", "{w}_survey.parquet",
              "{w}_drilling_10s.parquet", "{w}_production_monthly.parquet", "{w}_dts.parquet", "logs.json",
              "planted_defects.yaml", "geology_model.yaml", "units.yaml", "DATA_CARD.md", "SHA256SUMS"}


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def field(tmp_path_factory):
    d = tmp_path_factory.mktemp("field")
    generate_field(FIELD_SEED, d, 6)
    return d


@pytest.fixture(scope="module")
def tops(field):
    return pd.read_csv(field / "tops.csv")


@pytest.fixture(scope="module")
def wells(field):
    return pd.read_csv(field / "wells.csv").set_index("well_id")


def test_layout_and_determinism(field, tmp_path):
    assert {p.name for p in field.iterdir() if p.is_file()} >= {"wells.csv", "tops.csv", "DATA_CARD.md", "planted_defects.yaml",
                                                                 "field_model.yaml", "SHA256SUMS"}
    for w in WELLS:
        assert {p.name for p in (field / w).iterdir()} == {n.format(w=w) for n in WELL_FILES}
    sums = {}
    for line in (field / "SHA256SUMS").read_text().splitlines():
        h, name = line.split("  ", 1)
        sums[name] = h
    files = {p.relative_to(field).as_posix() for p in field.rglob("*") if p.is_file()} - {"SHA256SUMS"}
    assert set(sums) == files and all(_sha(field / n) == h for n, h in sums.items())
    # same seed, same bytes; a well does not depend on how many wells are requested
    generate_field(FIELD_SEED, tmp_path / "again", 2)
    for w in WELLS[:2]:
        for p in (field / w).iterdir():
            assert _sha(p) == _sha(tmp_path / "again" / w / p.name), p.name
    generate_field(FIELD_SEED + 1, tmp_path / "other", 1)
    assert _sha(tmp_path / "other" / "SW-1" / "SW-1_openhole.parquet") != _sha(field / "SW-1" / "SW-1_openhole.parquet")


def test_wells_table(wells):
    assert list(wells.index) == WELLS
    assert wells.trajectory_type.nunique() >= 3 and {"vertical", "j_curve", "s_curve"} <= set(wells.trajectory_type)
    assert wells.kb_elev_m.nunique() == 6                                  # KB differs well to well
    assert np.allclose(wells.kb_elev_m - wells.gl_elev_m, 6.0)
    assert (wells.td_md_m >= wells.td_tvd_m).all() and (wells.td_md_m % 30 == 0).all()
    assert (wells.shoe_md_m < wells.td_md_m).all()
    assert (wells.status == "dry hole").sum() == 1 and wells.loc["SW-5", "status"] == "dry hole"
    xy = wells[["x_m", "y_m"]].to_numpy()
    for a, b in itertools.combinations(range(6), 2):
        assert np.hypot(*(xy[a] - xy[b])) > 800                            # wells are kilometre-scale apart
    # the bottom hole of a deviated well is displaced from its wellhead, a vertical one is not
    off = np.hypot(wells.td_x_m - wells.x_m, wells.td_y_m - wells.y_m)
    assert off["SW-2"] < 50 and off["SW-5"] > 1000 and off["SW-3"] > 1000


def test_tops_are_spatially_coherent(tops):
    f = tops[tops.pick_type == "formation_top"]
    assert f.groupby("well_id").size().eq(12).all()
    picks = list(dict.fromkeys(f.pick))
    for w, g in f.groupby("well_id"):   # every well: tops in stratigraphic order, MD and TVD both increasing
        g = g.set_index("pick").loc[picks]
        assert (np.diff(g.md_m) > 0).all() and (np.diff(g.tvd_m) > 0).all(), w
    fits = {}
    for p in picks:
        g = f[f.pick == p]
        A = np.c_[np.ones(len(g)), g.x_m, g.y_m]            # TVDSS = a + b x + c y at the crossing points
        coef, *_ = np.linalg.lstsq(A, g.tvdss_m.to_numpy(), rcond=None)
        resid = g.tvdss_m.to_numpy() - A @ coef
        assert np.abs(resid).max() < 1.0, (p, resid)         # a simple dipping layer-cake: planar horizons
        fits[p] = coef
        dip = np.degrees(np.arctan(np.hypot(coef[1], coef[2])))
        assert 0.5 < dip < 4.0, (p, dip)                      # plausible regional dip
        # every pair of wells (crossing points >= 300 m apart): apparent dip between them is plausible
        for (_, a), (_, b) in itertools.combinations(g.iterrows(), 2):
            dist = np.hypot(a.x_m - b.x_m, a.y_m - b.y_m)
            if dist >= 300:
                assert np.degrees(np.arctan(abs(a.tvdss_m - b.tvdss_m) / dist)) < 5.0, (p, a.well_id, b.well_id)
    # tops genuinely move between wells (dip + KB + trajectory): not a copy of one column
    spread = f.groupby("pick").tvdss_m.agg(lambda s: s.max() - s.min())
    assert (spread > 40).all()
    # one dip direction for the whole stack: the planes' gradients agree between top and base of the column
    g0, g1 = fits[picks[0]], fits[picks[-1]]
    assert np.allclose(g0[1:], g1[1:], atol=0.03)


def test_logs_are_consistent_with_tops(field, tops):
    f = tops[tops.pick_type == "formation_top"]
    for w in WELLS:
        t = pd.read_parquet(field / w / f"{w}_openhole_truth.parquet")
        bed = t.bed_index.to_numpy()
        md = t.md_m.to_numpy()
        change = np.flatnonzero(np.diff(bed) != 0) + 1                      # first sample of each new bed
        g = f[(f.well_id == w) & f.in_logged_interval].reset_index(drop=True)
        names = [b for b in f[f.well_id == w].pick]
        for j in change:
            top_md = g.md_m[g.pick == names[bed[j]]].iloc[0]
            assert abs(md[j] - top_md) <= STEP + 0.01, (w, names[bed[j]], md[j], top_md)
        # truth TVD is the survey path TVD
        s = pd.read_parquet(field / w / f"{w}_survey.parquet")
        assert np.abs(np.interp(md, s.md_m, s.tvd_m) - t.tvd_m).max() < 0.1
        # the tops table TVD agrees with the same path
        gt = f[f.well_id == w]
        assert np.abs(np.interp(gt.md_m, s.md_m, s.tvd_m) - gt.tvd_m).max() < 0.1
        # the well reaches into the last bed and TD is inside it
        assert bed[-1] == 11 and bed[0] <= 3


def test_contacts_are_consistent(field, tops, wells):
    gw = tops[tops.pick_type == "gas_water_contact"]
    assert set(gw.well_id) == {"SW-3", "SW-4", "SW-6"}                         # wells where the contact is penetrated in B06
    kb = wells.kb_elev_m
    for _, r in gw.iterrows():
        assert abs(r.tvdss_m - wells.gwc_tvdss_m[r.well_id]) < 0.2
    assert np.allclose(gw[gw.well_id != "SW-4"].tvdss_m, FIELD_GWC, atol=0.2)    # one field contact...
    assert gw[gw.well_id == "SW-4"].tvdss_m.iloc[0] > FIELD_GWC + 15             # ...except the compartment well, deeper
    for w in WELLS:
        t = pd.read_parquet(field / w / f"{w}_openhole_truth.parquet")
        ss = t.tvd_m - kb[w]
        gwc = wells.gwc_tvdss_m[w]
        inner = t.bed_index == 5
        above, below = inner & (ss < gwc - 3), inner & (ss > gwc + 3)
        assert (t.sw[above] < 0.5).all() and (t.sw[below] > 0.99).all(), w
        assert (t.sw[(t.bed_index != 5)] > 0.99).all()
        if w == "SW-5":
            assert above.sum() == 0 and below.sum() > 100                      # dry hole: sand entirely below the contact
        if w in ("SW-1", "SW-2"):
            assert below.sum() == 0 and above.sum() > 100                      # gas to the base of the sand
        p = pd.read_parquet(field / w / f"{w}_production_monthly.parquet")
        assert (len(p) == 0) == (w == "SW-5")
    # logs see the fluid: gas RT is far above the water-leg RT of the same well
    lg = pd.read_parquet(field / "SW-3" / "SW-3_openhole.parquet")
    t3 = pd.read_parquet(field / "SW-3" / "SW-3_openhole_truth.parquet")
    ss = t3.tvd_m - kb["SW-3"]
    gas = (t3.bed_index == 5) & (ss < FIELD_GWC - 5)
    wet = (t3.bed_index == 5) & (ss > FIELD_GWC + 5)
    assert lg.RT[gas].median() > 8 * lg.RT[wet].median()


def test_geology_varies_between_wells(field):
    phi, sw = {}, {}
    for w in WELLS:
        t = pd.read_parquet(field / w / f"{w}_openhole_truth.parquet")
        m = (t.bed_index == 5) & (t.sw < 0.5)
        if m.sum() > 100:
            phi[w], sw[w] = t.phi[m].median(), t.sw[m].median()
    assert len(phi) == 5 and "SW-5" not in phi
    assert max(phi.values()) - min(phi.values()) > 0.04
    assert max(sw.values()) - min(sw.values()) > 0.05


def _expected_nulls(md, planted):
    exp = {c: np.zeros(md.size, bool) for c in CURVES}
    for iv in planted["events"]["null_intervals"]:
        for c in iv["curves"]:
            exp[c] |= (md >= iv["md_top"] - 1e-6) & (md <= iv["md_base"] + 1e-6)
    for d in planted["defects"]:
        if d["kind"] == "depth_shift":
            exp[d["curve"]][:int(round(d["shift_m"] / STEP))] = True
    return exp


@pytest.mark.parametrize("well", WELLS)
def test_physical_bounds_except_planted_defects(field, well):
    planted = yaml.safe_load((field / well / "planted_defects.yaml").read_text(encoding="utf-8"))
    logs = pd.read_parquet(field / well / f"{well}_openhole.parquet")
    md = logs.md_m.to_numpy()
    assert planted["well"] == well
    sp = next((d for d in planted["defects"] if d["kind"] == "spike_train"), None)
    vals = {c: logs[c].to_numpy().copy() for c in CURVES}
    if sp:
        sidx = np.rint((np.array(sp["spike_md_m"]) - md[0]) / STEP).astype(int)
        v = vals[sp["curve"]]
        for j in sidx:                                                      # each documented spike is a real outlier
            nb = np.nanmedian(np.r_[v[j - 5:j], v[j + 1:j + 6]])
            assert abs(v[j] - nb) > {"RHOB": 400, "GR": 120}[sp["curve"]]
        v[sidx] = np.nan
    bounds = {"GR": (0, 300), "RHOB": (1000, 3200), "NPHI": (0.0, 0.5), "RT": (0.1, 2000), "RXO": (0.1, 2000),
              "DT": (130, 700), "CALI": (0.15, 0.5)}
    for c, (lo, hi) in bounds.items():
        v = vals[c][~np.isnan(vals[c])]
        assert v.size and lo <= v.min() and v.max() <= hi, (well, c, v.min(), v.max())
    exp = _expected_nulls(md, planted)
    for c in CURVES:
        assert np.array_equal(logs[c].isna().to_numpy(), exp[c]), (well, c)
    # an undamaged curve has no outliers: without the documented spikes, no sample jumps like a spike
    for c in ("RHOB", "GR"):
        v = vals[c]
        j = np.abs(v[1:-1] - 0.5 * (v[:-2] + v[2:]))
        assert np.nanmax(j) < {"RHOB": 400, "GR": 80}[c], (well, c)


def test_planted_defects_differ_per_well_and_are_documented(field):
    keys = {}
    for w in WELLS:
        pl = yaml.safe_load((field / w / "planted_defects.yaml").read_text(encoding="utf-8"))
        keys[w] = (tuple(d["id"] + d["curve"] for d in pl["defects"]), pl["events"]["hole"] is not None,
                   pl["events"]["drilling"]["kick"] is not None, pl["events"]["dts"]["leak"] is not None)
    assert len(set(keys.values())) >= 5
    assert keys["SW-6"][0] == ()                                                  # the clean control well has no log defects
    fld = yaml.safe_load((field / "planted_defects.yaml").read_text(encoding="utf-8"))
    assert set(fld["wells"]) == set(WELLS)
    card = (field / "DATA_CARD.md").read_text(encoding="utf-8")
    assert "NOT A REAL WELL" in card
    for w in WELLS:
        assert f"### {w}:" in card
        assert {e["id"] for e in fld["wells"][w]["events"]} >= {"N1"} or w == "SW-6"
    assert "deeper_contact" in card and "dry_hole" in card


def test_drilling_kicks_only_where_documented(field):
    for w in WELLS:
        pl = yaml.safe_load((field / w / "planted_defects.yaml").read_text(encoding="utf-8"))
        d = pd.read_parquet(field / w / f"{w}_drilling_10s.parquet")
        t = d.time_utc
        assert (t.diff().dropna() == pd.Timedelta(seconds=10)).all()
        assert d.hole_depth_m.iloc[-1] >= float(pd.read_csv(field / "wells.csv").set_index("well_id").td_md_m[w]) - 30.0
        imb = d.flow_out_m3_min - d.flow_in_m3_min
        pumps_on = d.flow_in_m3_min > 1.0
        persistent = (pumps_on & (imb > 0.15)).astype(int).rolling(6).sum() >= 6
        k = pl["events"]["drilling"]["kick"]
        if k is None:
            assert not persistent.any(), w
        else:
            on = (t >= pd.Timestamp(k["onset_utc"])) & (t < pd.Timestamp(k["flow_check_start_utc"]))
            assert (on & pumps_on & (imb > 0.15)).sum() >= 12, w
            rest = ~((t >= pd.Timestamp(k["onset_utc"])) & (t < pd.Timestamp(k["back_to_drilling_utc"])))
            assert not (persistent & rest).any(), w
            assert d.hole_depth_m[on].min() >= k["gas_sand_top_md_m"] - 0.01
        assert pl["events"]["drilling"]["connections"]["count"] >= 25
