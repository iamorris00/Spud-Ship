"""Contract, physics and determinism checks for the SW-1 generator (seed 42).

The expected physics is recomputed here independently (own minimum curvature, own Archie inversion);
the tests do not re-run the generator's functions to grade the generator's output.
"""
import hashlib
import json

import lasio
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from synthwell.pipeline import generate

from conftest import SEED

STEP = 0.2
BIT = 0.2159
EXPECTED = {"SW-1_openhole.las", "SW-1_openhole.parquet", "SW-1_openhole_truth.parquet", "SW-1_survey.parquet",
            "SW-1_drilling_10s.parquet", "SW-1_production_monthly.parquet", "SW-1_dts.parquet", "logs.json",
            "planted_defects.yaml", "geology_model.yaml", "units.yaml", "DATA_CARD.md", "SHA256SUMS"}


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _interior(truth, margin_m=1.6):
    """Samples at least margin_m (MD) away from any bed boundary."""
    b = truth["bed_index"].to_numpy()
    k = int(round(margin_m / STEP))
    ok = np.ones(b.size, bool)
    for s in range(1, k + 1):
        ok[s:] &= b[s:] == b[:-s]
        ok[:-s] &= b[:-s] == b[s:]
    ok[:k] = ok[-k:] = False
    return ok


def _unshift(logs, planted):
    d1 = next(d for d in planted["defects"] if d["kind"] == "depth_shift")
    return logs[d1["curve"]].shift(-int(round(d1["shift_m"] / STEP))), d1


def test_same_seed_same_bytes_and_checksums(out, tmp_path):
    names = {p.name for p in out.iterdir()}
    assert names == EXPECTED
    sums = dict(reversed(line.split("  ")) for line in (out / "SHA256SUMS").read_text().splitlines())
    assert set(sums) == EXPECTED - {"SHA256SUMS"}
    assert all(_sha(out / n) == h for n, h in sums.items())
    generate(SEED, tmp_path / "again")
    assert all(_sha(tmp_path / "again" / n) == _sha(out / n) for n in EXPECTED)
    generate(SEED + 1, tmp_path / "other")
    assert _sha(tmp_path / "other" / "SW-1_openhole.parquet") != _sha(out / "SW-1_openhole.parquet")


def test_file_contract_units_depth_reference_and_nulls(out, logs):
    las = lasio.read(str(out / "SW-1_openhole.las"))
    assert las.version["VERS"].value == 2.0 and las.well["NULL"].value == -999.25
    assert las.params["LMF"].value == "KB" and las.curves["DEPT"].unit == "M"
    assert {c.mnemonic: c.unit for c in las.curves} == {"DEPT": "M", "GR": "GAPI", "RHOB": "K/M3", "NPHI": "V/V",
                                                        "RT": "OHMM", "RXO": "OHMM", "DT": "US/M", "CALI": "M"}
    for m in ("GR", "RHOB", "NPHI", "RT", "RXO", "DT", "CALI"):   # LAS -999.25 and Parquet nulls agree, values agree
        a, b = las[m], logs[m].to_numpy(dtype=float)
        assert np.array_equal(np.isnan(a), np.isnan(b)) and np.allclose(a[~np.isnan(a)], b[~np.isnan(b)])
        assert not np.any(np.isclose(b[~np.isnan(b)], -999.25))
    for f in ("SW-1_openhole.parquet", "SW-1_openhole_truth.parquet", "SW-1_survey.parquet", "SW-1_drilling_10s.parquet",
              "SW-1_production_monthly.parquet", "SW-1_dts.parquet"):
        sch = pq.read_schema(out / f)
        meta = {k.decode(): v.decode() for k, v in sch.metadata.items()}
        assert "KB" in meta["synthwell.depth_reference"] and "NOT A REAL WELL" in meta["synthwell.banner"]
        assert all(fld.metadata and fld.metadata[b"unit"] for fld in sch), f
    doc = json.loads((out / "logs.json").read_text())
    assert (out / "logs.json").stat().st_size < 2 * 1024 * 1024
    assert doc["depth"]["reference"] == "KB" and doc["depth"]["type"] == "MD" and doc["depth"]["unit"] == "m"
    assert len(doc["depth"]["values"]) <= 4000 and doc["null_value"] == -999.25
    assert set(doc["well"]) == {"id", "name", "source_url", "licence", "attribution"}
    for c in doc["curves"]:
        assert c["unit"] and len(c["values"]) == len(doc["depth"]["values"])
        assert None in c["values"] if c["mnemonic"] in ("DT", "NPHI") else True
        assert -999.25 not in c["values"]


def test_survey_tvd_le_md_monotonic_and_minimum_curvature(out, truth):
    s = pd.read_parquet(out / "SW-1_survey.parquet")
    md, tvd = s.md_m.to_numpy(), s.tvd_m.to_numpy()
    assert np.all(tvd <= md + 1e-9) and np.all(np.diff(md) > 0) and np.all(np.diff(tvd) > 0)
    i, a = np.radians(s.inc_deg.to_numpy()), np.radians(s.azi_deg.to_numpy())
    z = 0.0
    for k in range(1, md.size):   # independent minimum-curvature TVD
        cos_dl = np.cos(i[k] - i[k - 1]) - np.sin(i[k - 1]) * np.sin(i[k]) * (1 - np.cos(a[k] - a[k - 1]))
        dl = np.arccos(min(1.0, max(-1.0, cos_dl)))
        rf = 1.0 if dl < 1e-9 else 2 / dl * np.tan(dl / 2)
        z += (md[k] - md[k - 1]) / 2 * (np.cos(i[k - 1]) + np.cos(i[k])) * rf
        assert abs(z - tvd[k]) < 2e-3
    assert s.inc_deg.iloc[0] == 0 and 28 < s.inc_deg.iloc[-1] < 32   # vertical, then built to ~30 deg
    assert np.abs(np.interp(truth.md_m, md, tvd) - truth.tvd_m).max() < 0.1   # log TVD uses the same path


def test_archie_consistency_in_clean_beds(logs, truth):
    clean = (truth.lith_code > 0) & (truth.vsh < 0.2) & _interior(truth) & logs.RT.notna()
    a, m, n, rw = 1.0, 2.0, 2.0, 0.06
    ideal = a * rw / (truth.phi ** m * truth.sw ** n)
    assert np.allclose(truth.rt_ideal[clean], ideal[clean], rtol=2e-3)
    sw_log = np.sqrt(a * rw / (truth.phi ** m * logs.RT))   # Sw from the measured deep resistivity
    for bed, g in sw_log[clean].groupby(truth.bed_index[clean]):
        err = (g - truth.sw[g.index]).abs().median()
        assert err < 0.03, (bed, err)
    gas = clean & (truth.sw < 0.5)
    assert gas.sum() > 200 and logs.RT[gas].median() > 10 * logs.RT[clean & (truth.sw > 0.99) & (truth.phi > 0.2)].median()


def test_physical_bounds_except_planted_defects_and_nulls_where_documented(logs, planted):
    md = logs.md_m.to_numpy()
    spikes = next(d for d in planted["defects"] if d["kind"] == "spike_train")
    sidx = np.rint((np.array(spikes["spike_md_m"]) - md[0]) / STEP).astype(int)
    rhob = logs.RHOB.to_numpy().copy()
    for j, dlt in zip(sidx, spikes["spike_delta_kg_m3"]):    # each documented spike is a real outlier
        nb = np.nanmedian(np.r_[rhob[j - 5:j], rhob[j + 1:j + 6]])
        assert abs(rhob[j] - nb) > 400 and np.sign(rhob[j] - nb) == np.sign(dlt)
    rhob[sidx] = np.nan
    bounds = {"GR": (0, 300), "NPHI": (0.0, 0.5), "RT": (0.1, 2000), "RXO": (0.1, 2000), "DT": (130, 700),
              "CALI": (0.15, 0.5)}
    assert np.nanmin(rhob) >= 1000 and np.nanmax(rhob) <= 3200
    for c, (lo, hi) in bounds.items():
        v = logs[c].dropna()
        assert v.between(lo, hi).all(), c
    expected_null = {c: np.zeros(md.size, bool) for c in ("GR", "RHOB", "NPHI", "RT", "RXO", "DT", "CALI")}
    for iv in planted["events"]["null_intervals"]:
        for c in iv["curves"]:
            expected_null[c] |= (md >= iv["md_top"] - 1e-6) & (md <= iv["md_base"] + 1e-6)
    expected_null["NPHI"][:10] = True   # side effect of the documented depth shift
    for c, exp in expected_null.items():
        assert np.array_equal(logs[c].isna().to_numpy(), exp), c


def test_depth_shift_gas_crossover_and_washout(logs, truth, planted):
    # D1: the NPHI lag against its noise-free truth is exactly the documented shift
    x = truth.nphi_ideal.to_numpy()
    y = logs.NPHI.to_numpy()
    lags = range(-20, 21)
    def corr(L):
        a, b = (x[:-L] if L > 0 else x[-L:] if L < 0 else x), (y[L:] if L > 0 else y[:L] if L < 0 else y)
        ok = ~np.isnan(a) & ~np.isnan(b)
        return np.corrcoef(a[ok], b[ok])[0, 1]
    best = max(lags, key=corr)
    nphi, d1 = _unshift(logs, planted)
    assert best * STEP == d1["shift_m"]
    # gas sand: density-neutron crossover (limestone-compatible scales) much larger than in the water sand
    sep = (2710 - logs.RHOB) / 1710 - nphi
    inner = _interior(truth, 3.0)
    gas, wet = inner & (truth.sw < 0.5), inner & (truth.lith_code == 1) & (truth.sw > 0.99) & (truth.phi > 0.2)
    shale = inner & (truth.lith_code == 0)
    assert sep[gas].median() - sep[wet].median() > 0.05 and sep[shale].median() < -0.1
    # washout: caliper opens and density degrades in step with it
    wo = planted["events"]["hole"]
    w = (logs.md_m >= wo["md_top_m"]) & (logs.md_m <= wo["md_base_m"])
    same_bed = (truth.bed_index == truth.bed_index[w].iloc[0]) & ~w & inner
    assert logs.CALI[w].max() > BIT + 0.08 and logs.CALI[same_bed].max() < BIT + 0.02
    assert logs.RHOB[w].min() < logs.RHOB[same_bed].median() - 400
    assert np.corrcoef(logs.CALI[w], logs.RHOB[w])[0, 1] < -0.8


def test_kick_documented_and_connection_flowback_is_not_a_kick(out, planted):
    d = pd.read_parquet(out / "SW-1_drilling_10s.parquet")
    t = d.time_utc
    assert (t.diff().dropna() == pd.Timedelta(seconds=10)).all()
    assert (d.hole_depth_m.diff().dropna() >= 0).all() and (d.bit_depth_m <= d.hole_depth_m + 1e-9).all()
    assert (d.rop_m_h[d.bit_depth_m < d.hole_depth_m - 0.5] == 0).all()
    k = planted["events"]["drilling"]["kick"]
    ts = lambda key: pd.Timestamp(k[key])  # noqa: E731
    imb = d.flow_out_m3_min - d.flow_in_m3_min
    pumps_on = d.flow_in_m3_min > 1.0
    in_kick = (t >= ts("onset_utc")) & (t < ts("flow_check_start_utc"))
    assert (in_kick & pumps_on & (imb > 0.15)).sum() >= 12            # >= 2 min of flow out > flow in, pumps ON
    pit = d.pit_volume_m3
    gain = pit[(t >= ts("shut_in_start_utc")) & (t < ts("circulation_start_utc"))].median() - pit[t < ts("onset_utc")].iloc[-30:].median()
    assert gain > 2.5 and abs(gain - k["pit_gain_m3_at_shut_in"]) < 0.3
    assert d.hole_depth_m[in_kick].min() >= k["gas_sand_top_md_m"]
    # outside the documented kick, pumps-on imbalance never persists: connections and mud additions are not kicks
    rest = ~((t >= ts("onset_utc")) & (t < ts("back_to_drilling_utc")))
    persistent = (pumps_on & (imb > 0.15)).astype(int).rolling(6).sum() >= 6
    assert not (persistent & rest).any()
    conns = planted["events"]["drilling"]["connections"]
    assert conns["count"] >= 30
    for s in conns["starts_utc"]:   # flowback: pumps off, flow out > flow in for a while; small pit gain
        w = d[(t >= pd.Timestamp(s)) & (t < pd.Timestamp(s) + pd.Timedelta(minutes=3))]
        off = w[w.flow_in_m3_min < 0.05]
        assert (off.flow_out_m3_min > 0.05).sum() >= 3
        assert w.pit_volume_m3.max() - w.pit_volume_m3.iloc[0] < 0.6


def test_production_events_and_dts_signatures(out, planted):
    p = pd.read_parquet(out / "SW-1_production_monthly.parquet")
    ev = planted["events"]["production"]
    assert len(p) == 60 and (p.days_on <= p.days_in_month).all() and (p.gas_volume_m3 >= 0).all()
    zero = p[p.days_on == 0]
    assert len(zero) == 1 and zero.gas_volume_m3.iloc[0] == 0 and pd.isna(zero.thp_kpa.iloc[0])
    status = dict(zip(p.month_start.astype(str).str[:10], p.status))
    assert all(status[s["month_start"]] == "shut-in" for s in ev["shut_ins"])
    wo = ev["workover"]
    assert status[wo["month_start"]] == "workover"
    rate = p.gas_volume_m3 / p.days_on.where(p.days_on > 0)
    i = wo["month_index"] - 1
    assert rate.iloc[i + 1] > 1.2 * rate.iloc[i - 1]                    # rate steps up after the workover
    prod = p.status == "producing"
    assert rate[prod].iloc[:6].mean() > 1.5 * rate[prod & (p.index < i)].iloc[-6:].mean()   # it declines

    x = pd.read_parquet(out / "SW-1_dts.parquet")
    m = x.pivot(index="elapsed_h", columns="md_m", values="temperature_c")
    tvd = x[x.elapsed_h == 0].set_index("md_m").tvd_m
    dts = planted["events"]["dts"]
    geo = dts["baseline"]["surface_c"] + dts["baseline"]["gradient_c_per_m_tvd"] * tvd
    base = m.loc[m.index < 24].median()
    deep = base.index > 100
    resid = (base - geo)[deep].drop(index=[1200.0, 1202.0])
    assert resid.abs().max() < 0.3                                   # baseline follows the TVD geotherm
    lk = dts["leak"]["md_m"]
    def anomaly(h):
        row = m.loc[h]
        ring = row[(row.index > lk - 30) & (row.index < lk - 15) | (row.index > lk + 15) & (row.index < lk + 30)].mean()
        return row.loc[lk] - ring
    assert anomaly(59.5) < -0.6 and abs(anomaly(12.0)) < 0.3          # leak: none in baseline, clear at end of injection
    sp = m[1200.0] - m[1198.0]
    assert (sp > 0.6).all()                                          # splice artifact is static
