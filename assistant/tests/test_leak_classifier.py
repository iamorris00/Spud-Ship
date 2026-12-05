"""Lab 6.2: the leak classifier helpers, on synthetic signals (no dataset needed)."""
import numpy as np
import pytest

pytest.importorskip("scipy")
pytest.importorskip("sklearn")

from spudship_assistant import leak_classifier as lc


def test_parse_name():
    r = lc.parse_name("Hydrophone/Branched/Circumferential Crack/BR_CC_0.18 LPS_N_H1.raw")
    assert (r.layout, r.leak_type, r.flow, r.noise, r.hydrophone, r.leak) == ("BR", "CC", "0.18 LPS", "N", "H1", 1)
    assert lc.parse_name("LO_NL_ND_NN_H2.raw").leak == 0
    assert lc.parse_name("LO_NL_ND_NN_H2.raw").experiment == lc.parse_name("LO_NL_ND_NN_H1.raw").experiment
    assert lc.parse_name("Background Noise/Background Noise_H1.raw") is None


def test_read_raw_is_pcm32_little_endian_and_truncated():
    samples = np.array([0, 2**30, -2**30, 2**30], dtype="<i4")
    x = lc.read_raw(samples.tobytes() * 3, max_samples=8)
    assert len(x) == 8
    assert abs(x.mean()) < 1e-12            # DC removed
    assert x.max() - x.min() == pytest.approx(1.0)  # +-0.5 full scale


def _tone(f_hz, gain, seconds=4, fs=lc.FS_HZ, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * fs)) / fs
    return gain * (np.sin(2 * np.pi * f_hz * t) + 0.1 * rng.standard_normal(len(t)))


def test_frequency_axis_depends_on_the_sample_rate_you_declare():
    x = _tone(50.0, 1.0)
    f, p = lc.window_psd(x, lc.FS_HZ)
    assert abs(f[p.mean(0).argmax()] - 50.0) <= 4
    f_wrong, p_wrong = lc.window_psd(x, 44100, window_s=0.36)
    shown = f_wrong[p_wrong.mean(0).argmax()]
    assert shown > 200   # the same bin is labelled ~5.5x too high
    assert lc.true_frequency(shown, lc.FS_HZ, 44100) == pytest.approx(shown * 8000 / 44100)
    assert abs(lc.true_frequency(shown, lc.FS_HZ, 44100) - 50.0) < 25


def test_relative_features_remove_gain_absolute_do_not():
    f, p1 = lc.window_psd(_tone(50.0, 1.0), lc.FS_HZ)
    _, p2 = lc.window_psd(_tone(50.0, 10.0), lc.FS_HZ)
    assert np.allclose(lc.band_features(f, p1, relative=True), lc.band_features(f, p2, relative=True), atol=0.05)
    assert np.abs(lc.band_features(f, p1, relative=False) - lc.band_features(f, p2, relative=False)).max() > 1.5


def test_group_splits_never_share_a_group():
    groups = np.array(["a"] * 10 + ["b"] * 10 + ["c"] * 10)
    for tr, te, label in lc.held_out_folds("by layout", groups, 30):
        assert not set(groups[tr]) & set(groups[te])
    experiments = np.repeat(np.arange(10), 3)
    for tr, te, _ in lc.held_out_folds("by experiment", experiments, 30):
        assert not set(experiments[tr]) & set(experiments[te])
    folds = list(lc.held_out_folds("random windows", None, 30))
    assert len(folds) == 5 and all(set(tr) & set(te) == set() for tr, te, _ in folds)


def _synthetic_corpus():
    """Leaks add a 60 Hz tone; the two 'hydrophones' differ a lot in gain. A level-only model would cheat."""
    rows, meta = [], []
    for i in range(24):
        layout = "BR" if i % 2 else "LO"
        hydro = "H1" if (i // 2) % 2 else "H2"
        leak = i % 3 != 0
        gain = 1.0 if hydro == "H1" else 8.0
        x = gain * (1.5 * np.random.default_rng(i).standard_normal(8 * lc.FS_HZ))
        if leak:
            x = x + gain * 0.1 * np.sin(2 * np.pi * 60 * np.arange(len(x)) / lc.FS_HZ)
        f, p = lc.window_psd(x)
        rows.append(p)
        rec = lc.Recording(f"r{i}", layout, "OL" if leak else "NL", "ND", "NN", hydro, f"e{i // 2}")
        meta += [rec] * len(p)
    power = np.vstack(rows)
    return lc.Corpus(lc.band_features(f, power, relative=False), lc.band_features(f, power, relative=True),
                     np.array([r.leak for r in meta]), meta, f, power)


def test_importance_points_at_the_band_that_carries_the_leak():
    c = _synthetic_corpus()
    imp = lc.band_importance(c.X_rel, c.y, c, n_repeats=5)
    top = sorted(imp, key=lambda b: -b["auc_drop"])[:1]
    tone = [b for b in top if b["band_hz"][0] <= 60 < b["band_hz"][1]]
    assert tone and tone[0]["weight_sign"] == 1
    scores = lc.held_out_scores(c.X_rel, c.y, c)
    assert scores["by hydrophone"]["held out H1"] > 0.75
    assert scores["by layout"]["pooled"] > 0.75
