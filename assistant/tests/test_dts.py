import numpy as np
import pytest

from spudship_assistant.dts import (AxisOrderError, BaselineError, check_waterfall, confirm_zones,
                                    detect_das_events, find_zones, fit_baseline)

rng = np.random.default_rng(61)
Z = np.arange(0.0, 3000.0, 2.0)
G = 31.0  # degC/km
BASE = 14.0 + G / 1000.0 * Z


def profile(cold=(2430, 2480, -6.0), splice=None):
    T = BASE + rng.normal(0, 0.1, Z.size)
    if cold:
        T = T + np.where((Z >= cold[0]) & (Z <= cold[1]), cold[2], 0.0)
    if splice:
        T = T + np.where((Z >= splice[0]) & (Z <= splice[1]), 1.1, 0.0)
    return T


def test_fit_recovers_gradient_on_quiet_interval():
    fit = fit_baseline(Z, profile(), (200, 2200), "TVD")
    assert fit.gradient_c_per_km == pytest.approx(G, abs=0.3)
    assert fit.depth_ref == "TVD" and fit.residual_sd_c < 0.2


def test_zone_has_interval_peak_and_falsifier():
    T = profile()
    fit = fit_baseline(Z, T, (200, 2200), "TVD")
    zones = find_zones(Z, T, fit, "TVD", (200, 2900))
    assert len(zones) == 1
    q = zones[0]
    assert 2428 <= q.top_m <= 2432 and 2478 <= q.bottom_m <= 2482
    assert q.peak_departure_c == pytest.approx(-6.0, abs=0.5)
    assert "fitted on 200-2200 m TVD" in q.baseline and q.falsifier.startswith("Wrong if")


def test_nothing_reported_outside_apply_range():
    T = profile()
    fit = fit_baseline(Z, T, (200, 2200), "TVD")
    assert find_zones(Z, T, fit, "TVD", (200, 2400)) == []


def test_unquiet_or_tiny_baseline_interval_is_refused():
    T = profile()
    with pytest.raises(BaselineError):
        fit_baseline(Z, T, (2400, 2500), "TVD")          # straddles the disturbance: not quiet
    with pytest.raises(BaselineError):
        fit_baseline(Z, T, (100, 110), "TVD")            # too few points


def test_depth_reference_mismatch_is_an_error():
    fit = fit_baseline(Z, profile(), (200, 2200), "TVD")
    with pytest.raises(AxisOrderError):
        find_zones(Z, profile(), fit, "MD", (200, 2900))


def test_pre_event_trace_kills_a_geology_zone():
    now = profile(cold=(2430, 2480, -6.0))
    fit = fit_baseline(Z, now, (200, 2200), "TVD")
    zones = find_zones(Z, now, fit, "TVD", (200, 2900))
    ((_, keep),) = confirm_zones(zones, Z, profile(cold=(2430, 2480, -6.0)), fit)   # already there before
    assert keep is False
    ((_, keep),) = confirm_zones(zones, Z, profile(cold=None), fit)
    assert keep is True


def test_splice_step_is_a_zone_too_so_it_needs_its_falsifier():
    T = profile(cold=None, splice=(1200, 1202))          # 2 samples: thinner than MIN_THICKNESS_M
    fit = fit_baseline(Z, T, (200, 1100), "TVD")
    assert find_zones(Z, T, fit, "TVD", (200, 2900)) == []
    T = profile(cold=None, splice=(1200, 1210))          # a wider fibre artifact passes the threshold
    zones = find_zones(Z, T, fit, "TVD", (200, 2900))
    assert len(zones) == 1 and zones[0].peak_departure_c == pytest.approx(1.1, abs=0.4)
    ((_, keep),) = confirm_zones(zones, Z, T, fit)
    assert keep is False   # the splice is in the pre-event trace too: fibre, not flow


def test_waterfall_axis_order_assertion():
    v = np.zeros((Z.size, 5))
    t = np.arange(5.0)
    assert check_waterfall(v, Z, t).shape == (Z.size, 5)
    with pytest.raises(AxisOrderError, match="transposed"):
        check_waterfall(v.T, Z, t)
    with pytest.raises(AxisOrderError):
        check_waterfall(v, t, Z)


def test_das_event_found_with_depth_and_time():
    d = np.arange(0.0, 100.0, 1.0)
    t = np.arange(0.0, 60.0, 1.0)
    e = rng.normal(1.0, 0.05, (d.size, t.size))
    e[40:48, 25] += 5.0
    ev = detect_das_events(e, d, t)
    assert len(ev) == 1 and ev[0]["time"] == 25.0 and ev[0]["top_m"] == 40.0 and ev[0]["bottom_m"] == 47.0
    with pytest.raises(AxisOrderError):
        detect_das_events(e.T, d, t)
