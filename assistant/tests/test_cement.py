"""Lab 6.2: cement bond reading, on small synthetic arrays plus a smoke test on the real FORGE extract."""
from pathlib import Path

import numpy as np
import pytest

from spudship_assistant import cement as cb

DATA = Path(__file__).resolve().parents[2] / "site" / "public" / "data" / "cement-bond"
FT = cb.FT


def test_bond_index_uses_the_stated_references():
    bi = cb.bond_index([47.0, 1.0, np.sqrt(47.0), 60.0, 0.5, np.nan, 0.0])
    assert bi[:3] == pytest.approx([0.0, 1.0, 0.5])
    assert bi[3] == 0.0 and bi[4] == 1.0      # clipped, not extrapolated
    assert np.isnan(bi[5]) and np.isnan(bi[6])  # missing or non-physical CBL is not "bonded"
    # the 100 %-bond reference is an assumption; near free pipe it barely matters
    assert cb.bond_index([40.0], bond_100_mv=1.0)[0] == pytest.approx(0.04, abs=0.01)
    assert cb.bond_index([40.0], bond_100_mv=3.0)[0] == pytest.approx(0.06, abs=0.01)


def _string(n_joints=10, joint_m=12.5, step_m=0.1524, cbl_mv=45.0):
    """A casing string: flat CBL with a dip to 5 mV and a bipolar CCL swing at every collar."""
    z = np.arange(0, n_joints * joint_m, step_m)
    ccl = np.zeros_like(z)
    cbl = np.full_like(z, cbl_mv)
    collars = np.arange(joint_m, z.max(), joint_m)
    for c in collars:
        i = int(np.argmin(np.abs(z - c)))
        ccl[i - 1], ccl[i], ccl[i + 1] = -6.0, 9.0, -4.0
        cbl[np.abs(z - c) <= 0.5] = 5.0
    return z, ccl, cbl, collars


def test_collars_are_found_once_each_and_their_cbl_dip_is_blanked():
    z, ccl, cbl, collars = _string()
    found = cb.find_collars(z, ccl)
    assert len(found) == len(collars)
    assert np.allclose(found, collars, atol=0.2)
    near = cb.collar_mask(z, found)
    assert cbl[near].min() == 5.0
    assert cbl[~near].min() == 45.0           # every low reading was a collar


def test_collar_dips_are_never_read_as_bond():
    # a 4 m window with two collars whose dips cover most of it, in free pipe (liquid all round)
    z = np.arange(0, 4.0, 0.1524)
    ccl, cbl = np.zeros_like(z), np.full_like(z, 45.0)
    for c in (1.0, 3.0):
        ccl[int(np.argmin(np.abs(z - c)))] = 9.0
        cbl[np.abs(z - c) <= 0.85] = 5.0
    near = cb.collar_mask(z, cb.find_collars(z, ccl))
    ai = np.full((z.size, 72), 1.0)
    raw = cb.classify_intervals(z, cbl, np.zeros_like(near), z, ai, window_m=5.0)
    masked = cb.classify_intervals(z, cbl, near, z, ai, window_m=5.0)
    assert raw[0].cbl_mv[0] == 5.0 and raw[0].call != "bonded"   # unmasked: low CBL, but no solid, so no bond call
    assert masked[0].call == "free pipe"
    assert masked[0].cbl_mv[0] == pytest.approx(45.0)


def test_solid_fraction_and_liquid_sector_wrap_round():
    row = np.full(72, 5.0)
    row[:6] = 1.0
    row[-6:] = 1.0                                      # one 60 deg sector across 0/360
    rows = np.vstack([row, np.full(72, np.nan), np.full(72, 1.0)])
    frac = cb.solid_fraction(rows)
    assert frac[0] == pytest.approx(60 / 72)
    assert np.isnan(frac[1]) and frac[2] == 0.0
    sect = cb.liquid_sector_deg(rows)
    assert sect[0] == 60.0 and np.isnan(sect[1]) and sect[2] == 360.0


def _zone(cbl_mv, ai_row, length_m=30.0, step_m=0.1524):
    z = np.arange(0, length_m, step_m)
    return z, np.full_like(z, cbl_mv), np.tile(ai_row, (z.size, 1))


def test_each_call_needs_both_logs_and_says_why():
    solid, liquid = np.full(72, 5.0), np.full(72, 1.2)
    channel = solid.copy()
    channel[10:40] = 1.2                                # 150 deg liquid sector, 58 % solid
    zones = [(47.0, liquid), (2.0, solid), (45.0, solid), (45.0, channel), (2.0, liquid)]
    parts = [_zone(c, a) for c, a in zones]
    z = np.concatenate([p[0] + 30.0 * k for k, p in enumerate(parts)])
    cbl = np.concatenate([p[1] for p in parts])
    ai = np.vstack([p[2] for p in parts])
    out = cb.classify_intervals(z, cbl, np.zeros(z.size, bool), z, ai, top_m=0.0, base_m=150.0, window_m=30.0)
    assert [iv.call for iv in out] == ["free pipe", "bonded", "possible microannulus", "possible channel", "unknown"]
    for iv in out:
        assert "mV" in iv.reason and "Mrayl" in iv.reason
    assert "pressure pass" in out[2].reason and "hypothesis" in out[2].reason
    assert "150 deg" in out[3].reason and "not oriented" in out[3].reason
    for word in ("high side", "north", "low side"):
        assert word not in out[3].reason
    assert "contradict" in out[4].reason


def test_missing_data_is_unknown():
    z = np.arange(0, 30, 0.1524)
    cbl = np.full(z.size, np.nan)
    out = cb.classify_intervals(z, cbl, np.zeros(z.size, bool), z, np.full((z.size, 72), 5.0), window_m=40.0)
    assert [iv.call for iv in out] == ["unknown"]


def test_top_of_cement_has_a_band():
    z = np.arange(0, 600, 0.6)
    rows = np.full((z.size, 72), 1.0)
    for i, d in enumerate(z):                          # solid grows from 200 m to full at 400 m
        n = int(np.clip((d - 200) / 200, 0, 1) * 72)
        rows[i, :n] = 5.0
    toc = cb.top_of_cement(z, rows, smooth_m=10.0)
    assert toc.shallowest_m < toc.pick_m < toc.deepest_m
    assert toc.pick_m == pytest.approx(300, abs=5)
    assert toc.shallowest_m == pytest.approx(220, abs=5)
    assert toc.deepest_m == pytest.approx(340, abs=5)
    assert cb.top_of_cement(z, np.full((z.size, 72), 1.0)) is None


@pytest.mark.skipif(not (DATA / "cbl_tracks.json").exists(), reason="lab data not present")
def test_smoke_on_forge_16b():
    r = cb.evaluate(DATA)
    sp = np.diff(r["collars_m"]) / FT
    assert len(r["collars_m"]) > 100 and 39 < np.median(sp) < 44      # one collar per ~40 ft joint
    calls = {iv.call for iv in r["intervals"]}
    assert "bonded" not in calls                                       # this CBL never shows good bond
    assert "possible microannulus" in calls
    assert all(iv.reason for iv in r["intervals"])
    toc = r["toc"]
    assert 450 * FT < toc.shallowest_m < toc.pick_m < toc.deepest_m < 1000 * FT
