"""Applicability check (lab 4.2): ok inside the training domain, warn or refuse outside it, always with reasons."""
import json
from pathlib import Path

import numpy as np
import pytest

from spudship_assistant.applicability import TrainingDomain, check_applicability, to_model_space

REPO = Path(__file__).resolve().parents[2]
DOMAIN_JSON = REPO / "site" / "public" / "data" / "missing-log" / "domain_rhob.json"
FORGE_JSON = REPO / "data" / "samples" / "web" / "forge-16a78-32" / "logs.json"
UNITS = {"GR": "gAPI", "NPHI": "m3/m3", "RDEP": "ohm.m", "DTC": "us/ft"}


def sedimentary(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    vsh = rng.uniform(0, 1, n)
    phi = rng.uniform(0.05, 0.35, n)
    return {"GR": 20 + 110 * vsh + rng.normal(0, 5, n), "NPHI": phi + 0.15 * vsh,
            "RDEP": 10 ** rng.uniform(-0.3, 1.5, n), "DTC": 55 + 130 * phi + 20 * vsh}


@pytest.fixture
def domain():
    return TrainingDomain.from_training("test", "RHOB", "synthetic sedimentary", 10, sedimentary(20000), UNITS)


def codes(app, severity=None):
    return {(r.code, r.curve) for r in app.reasons if severity is None or r.severity == severity}


def test_a_well_like_the_training_wells_is_ok(domain):
    app = check_applicability(domain, sedimentary(seed=1), UNITS)
    assert app.status == "ok", app.text()
    assert all(f < 0.05 for f in app.outside_fraction.values())


def test_granite_gamma_ray_is_refused_with_a_reason(domain):
    well = sedimentary(seed=2)
    well["GR"] = well["GR"] + 200  # granite: GR 200-350 API, above anything in the training wells
    app = check_applicability(domain, well, UNITS)
    assert app.status == "refuse"
    assert ("outside_range", "GR") in codes(app, "refuse")
    assert app.outside_fraction["GR"] > 0.9


def test_a_minority_of_odd_samples_only_warns(domain):
    well = sedimentary(seed=3)
    well["GR"][:600] = 400.0  # 20 % of the well
    app = check_applicability(domain, well, UNITS)
    assert app.status == "warn"
    assert ("outside_range", "GR") in codes(app, "warn")


def test_missing_input_curve_is_refused(domain):
    well = sedimentary(seed=4)
    del well["DTC"]
    app = check_applicability(domain, well, UNITS)
    assert app.status == "refuse"
    assert ("missing_curve", "DTC") in codes(app)


def test_percent_neutron_is_a_unit_mismatch_not_a_silent_conversion(domain):
    well = sedimentary(seed=5)
    app = check_applicability(domain, well, dict(UNITS, NPHI="%"))
    assert ("unit_mismatch", "NPHI") in codes(app, "refuse")
    assert check_applicability(domain, well, dict(UNITS, NPHI="v/v")).status == "ok"  # same family as m3/m3


def test_blank_unit_warns_and_is_not_guessed(domain):
    app = check_applicability(domain, sedimentary(seed=6), dict(UNITS, GR=None))
    assert app.status == "warn"
    assert ("unit_not_stated", "GR") in codes(app)


def test_resistivity_at_the_tool_ceiling_warns(domain):
    well = sedimentary(seed=7)
    well["RDEP"][:60] = 1950.0  # 2 %
    app = check_applicability(domain, well, UNITS)
    assert ("saturated", "RDEP") in codes(app, "warn")


def test_too_few_samples_is_refused(domain):
    well = {k: v[:50] for k, v in sedimentary(seed=8).items()}
    assert check_applicability(domain, well, UNITS).status == "refuse"


def test_nulls_do_not_count_as_outside_and_input_is_not_modified(domain):
    well = sedimentary(seed=9)
    well["GR"][:500] = np.nan
    before = {k: v.copy() for k, v in well.items()}
    app = check_applicability(domain, well, UNITS)
    assert app.status == "ok", app.text()
    for k in well:
        np.testing.assert_array_equal(well[k], before[k])


def test_domain_record_round_trips_through_json(domain):
    again = TrainingDomain.from_dict(json.loads(json.dumps(domain.to_dict())))
    assert again == domain


@pytest.mark.skipif(not DOMAIN_JSON.exists(), reason="run site/scripts/missing_log_experiment.py first")
def test_forge_granite_is_refused_by_the_force2020_density_model():
    domain = TrainingDomain.from_dict(json.loads(DOMAIN_JSON.read_text(encoding="utf-8")))
    d = json.loads(FORGE_JSON.read_text(encoding="utf-8"))
    by = {c["mnemonic"]: c for c in d["curves"]}
    cmap = {"GR": "GR_TMG", "RDEP": "TBIT90", "NPHI": "TNPH", "DTC": "DTCO_MH"}
    curves = {k: np.array([np.nan if v is None else v for v in by[m]["values"]], dtype=float) for k, m in cmap.items()}
    units = {k: by[m]["unit"] for k, m in cmap.items()}

    as_published = check_applicability(domain, curves, units)
    assert as_published.status == "refuse"
    assert ("unit_mismatch", "NPHI") in codes(as_published)  # TNPH is in %, training NPHI in m3/m3

    converted = check_applicability(domain, dict(curves, NPHI=curves["NPHI"] / 100), dict(units, NPHI="v/v"))
    assert converted.status == "refuse"  # even with the unit fixed, the granite is outside the domain
    assert ("outside_range", "DTC") in codes(converted, "refuse")  # granite sonic ~52 us/ft; GR is inside the training range
    assert ("saturated", "RDEP") in codes(converted, "warn")


def test_las_null_markers_become_nan_in_model_space():
    v = to_model_space("GR", [50.0, -999.25, -9999.0, 80.0])
    assert np.isnan(v[1]) and np.isnan(v[2])
    assert v[0] == 50.0 and v[3] == 80.0
