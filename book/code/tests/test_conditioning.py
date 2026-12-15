"""Tests for the Ch4 signal-conditioning module (`sim.conditioning`): the Hampel
impulse detector/repair, the notch + LMS + spectral-subtraction vibration tools, the
rail detector + short-gap reconstruction, stress-step detection, and the per-sample
health-flag interface. All on injected-truth cases, fixed seeds, offline + deterministic.
"""
import numpy as np
import pytest

from sim import conditioning as C

FS = 200.0
N = 4000
T = np.arange(N) / FS


def _clean(seed=0):
    rng = np.random.default_rng(seed)
    sig = np.sin(2 * np.pi * 1.5 * T) + 0.3 * np.sin(2 * np.pi * 0.5 * T)
    return sig, sig + rng.normal(0, 0.02, N), rng


def test_hampel_low_false_positive_on_clean():
    _, x, _ = _clean()
    _, mask = C.hampel(x, k=7, n_sigma=3.0)
    assert mask.sum() / N < 0.01                    # ~0 false positives, not the 14% pre-fix


def test_hampel_detects_and_repairs_spikes():
    clean, x, rng = _clean()
    idx = rng.choice(N, 20, replace=False)
    xs = x.copy(); xs[idx] += rng.choice([-1, 1], 20) * rng.uniform(3, 8, 20)
    rep, mask = C.hampel(xs, k=7, n_sigma=3.0)
    detected = np.intersect1d(np.where(mask)[0], idx)
    assert len(detected) == 20                       # every injected spike caught
    assert mask.sum() - len(detected) <= 3           # ~no collateral edits
    # repair restores the signal at the spikes
    assert np.max(np.abs(rep - clean)[idx]) < 0.2


def test_hampel_preserves_real_peaks():
    clean, x, rng = _clean()
    peaks = 1.5 * np.exp(-((T[:, None] - np.array([2., 4., 6., 8.]))**2 / (2 * 0.05**2))).sum(1)
    xp = clean + peaks + rng.normal(0, 0.02, N)
    _, mask = C.hampel(xp, k=7, n_sigma=4.0)
    assert mask.sum() < 10                            # genuine motion peaks survive


def test_notch_removes_line():
    clean, _, rng = _clean()
    f0 = 50.0
    xv = clean + 0.5 * np.sin(2 * np.pi * f0 * T) + rng.normal(0, 0.02, N)
    xn = C.notch_filter(xv, f0, FS, r=0.98)
    f, pv = C.welch_psd(xv, FS); _, pn = C.welch_psd(xn, FS)
    bi = np.argmin(np.abs(f - f0))
    assert 10 * np.log10(pv[bi] / pn[bi]) > 20        # deep null at the line


def test_lms_cancels_correlated_interference():
    clean, _, rng = _clean()
    interf = 0.5 * np.sin(2 * np.pi * 30 * T + 0.7)
    xl = clean + interf + rng.normal(0, 0.02, N)
    out, _ = C.lms_canceler(xl, C.oscillator_reference(30.0, FS, N), mu=0.05, n_taps=4)
    before = np.sqrt(np.mean((xl - clean) ** 2))
    after = np.sqrt(np.mean((out[500:] - clean[500:]) ** 2))
    assert after < 0.3 * before


def test_rail_detect_and_reconstruct_short_gap():
    a_fs = 20.0
    bump = 25 * np.exp(-((T - 5.0) ** 2) / (2 * 0.02 ** 2))
    sig = 2 * np.sin(2 * np.pi * 2 * T) + bump
    clipped = np.clip(sig, -a_fs, a_fs)
    rail = C.detect_rail(clipped, a_fs, min_run=3)
    assert rail.sum() >= 3                            # the clip is detected
    recon, rec, unr = C.reconstruct_gaps(clipped, rail, max_gap=30)
    assert rec.sum() > 0 and unr.sum() == 0
    assert recon.max() > clipped.max()               # the spline lifts the clipped peak
    assert abs(recon.max() - sig.max()) < 0.2 * sig.max()


def test_reconstruction_clamp_never_returns_inside_the_rail():
    """A railed sample is a ONE-SIDED measurement: |truth| >= |railed value|, same sign.
    The default clamp must hold every infilled sample at or beyond the rail it replaced,
    on both polarities, and must not blunt the peak the spline did recover."""
    a_fs = 20.0
    for sign in (+1.0, -1.0):
        bump = sign * 25 * np.exp(-((T - 5.0) ** 2) / (2 * 0.02 ** 2))
        sig = sign * 2 * np.sin(2 * np.pi * 2 * T) + bump
        clipped = np.clip(sig, -a_fs, a_fs)
        rail = C.detect_rail(clipped, a_fs, min_run=3)
        on, rec_on, _ = C.reconstruct_gaps(clipped, rail, max_gap=30)              # default: clamp ON
        off, rec_off, _ = C.reconstruct_gaps(clipped, rail, max_gap=30, clamp=False)
        assert np.array_equal(rec_on, rec_off)        # the clamp changes values, never the flags
        assert rec_on.sum() > 0
        # every flagged sample is at least the railed magnitude, with the rail's sign
        assert np.all(np.abs(on[rec_on]) >= np.abs(clipped[rec_on]) - 1e-12)
        assert np.all(np.sign(on[rec_on]) == np.sign(clipped[rec_on]))
        assert np.all(on[~rec_on] == off[~rec_on])    # clean samples untouched
        # clamping only ever moves a sample TOWARDS truth (truth is past the rail)
        assert np.max(np.abs(on[rec_on] - sig[rec_on])) <= np.max(np.abs(off[rec_on] - sig[rec_on])) + 1e-12
        assert np.max(np.abs(on)) >= np.max(np.abs(off)) - 1e-12   # recovered peak not blunted


def test_reconstruction_clamp_repairs_an_inside_rail_infill():
    """The artefact the clamp exists for, reproduced deliberately: a short rail run whose
    spline anchors pull the infill back INSIDE the rail. clamp=False must still show it
    (fig:sc-clipping prints it); clamp=True must remove it and lower the error."""
    a_fs = 10.0
    sig = a_fs + 1.5 * np.exp(-((T - 5.0) ** 2) / (2 * 0.05 ** 2)) - 1.0 + np.cos(2 * np.pi * 0.5 * T)
    sig = np.clip(sig, -50, 50)
    truth = np.maximum(sig, 0.0)
    clipped = np.clip(truth, -a_fs, a_fs)
    rail = C.detect_rail(clipped, a_fs, min_run=3)
    assert rail.sum() >= 3
    off, rec, _ = C.reconstruct_gaps(clipped, rail, max_gap=200, clamp=False)
    on, _, _ = C.reconstruct_gaps(clipped, rail, max_gap=200)
    inside = rec & (np.abs(off) < np.abs(clipped) - 1e-9)
    assert inside.sum() > 0                                   # the unguarded artefact is present
    assert not (rec & (np.abs(on) < np.abs(clipped) - 1e-9)).any()   # and the clamp removes it
    err = lambda a: np.sqrt(np.mean((a[rec] - truth[rec]) ** 2))
    assert err(on) < err(off)                                 # strictly better where it acted


def test_inside_rail_split_counts_runs_and_samples():
    """Hand-built case: two reconstructed runs split by one clean sample. Run 0 has two
    samples inside the rail, run 1 has one; the clamp empties both."""
    recorded = np.array([0.0, -10, -10, -10, 0.0, -10, -10, 0.0])
    recon = np.array([0.0, -9.0, -9.5, -10.2, 0.0, -11.0, -9.9, 0.0])
    mask = np.array([0, 1, 1, 1, 0, 1, 1, 0], bool)
    truth = np.array([0.0, -10.5, -11.0, -10.1, 0.0, -11.5, -10.0, 0.0])
    s = C.inside_rail_split(recorded, recon, mask, truth, np.arange(8) * 0.1)
    assert (s["n_reconstructed"], s["n_inside_rail"], s["n_runs"]) == (5, 3, 2)
    assert [(r["n_inside_rail"], r["n_reconstructed"]) for r in s["runs"]] == [(2, 3), (1, 2)]
    assert s["runs"][0]["n_worse_than_railed"] == 2 and s["runs"][1]["n_worse_than_railed"] == 1
    assert s["runs"][1]["t_first_s"] == pytest.approx(0.5)
    clamped = np.where(mask, -np.maximum(-recon, 10.0), recon)
    assert C.inside_rail_split(recorded, clamped, mask)["n_inside_rail"] == 0


def test_clipping_sidecar_quotes_the_one_evaluator():
    """fig:sc-clipping's committed sidecar publishes the inside-rail per-run split; it
    must equal `inside_rail_split` on the committed cache (9 of 20: 7/7 then 2/13)."""
    import json
    from pathlib import Path
    data = Path(__file__).resolve().parents[2] / "figures" / "data"
    z = np.load(data / "04_clipping.npz", allow_pickle=True)
    want = C.inside_rail_split(z["clipped"], z["reconstructed"], z["reconstructed_mask"],
                               z["true"], z["t_s"])
    got = json.loads((data / "04_clipping.prov.json").read_text())["headline_numbers"]["inside_rail_split"]
    assert got == json.loads(json.dumps(want))
    assert (got["n_inside_rail"], got["n_reconstructed"]) == (9, 20)
    assert [(r["n_inside_rail"], r["n_reconstructed"]) for r in got["runs"]] == [(7, 7), (2, 13)]


def test_conditioner_clamp_flag_reaches_the_pipeline():
    """The clamp is config-driven end to end, default ON, and the legacy path stays
    reachable through `ConditioningConfig(clamp_reconstruction=False)`."""
    a_fs = 20.0
    accel = np.zeros((N, 3))
    accel[:, 0] = np.clip(2 * np.sin(2 * np.pi * 2 * T)
                          + 25 * np.exp(-((T - 5.0) ** 2) / (2 * 0.02 ** 2)), -a_fs, a_fs)
    gyro = np.zeros((N, 3))
    base = dict(do_impulse=False, do_clipping=True, accel_fs_range=a_fs, max_reconstruct_gap=30)
    assert C.ConditioningConfig().clamp_reconstruction is True
    on = C.IMUConditioner(C.ConditioningConfig(**base)).run(accel, gyro, fs=FS)
    off = C.IMUConditioner(C.ConditioningConfig(**base, clamp_reconstruction=False)).run(accel, gyro, fs=FS)
    rec = (on.health & C.HEALTH_RECONSTRUCTED).astype(bool)
    assert rec.sum() > 0
    assert np.array_equal(rec, (off.health & C.HEALTH_RECONSTRUCTED).astype(bool))
    assert np.all(np.abs(on.accel[rec, 0]) >= np.abs(accel[rec, 0]) - 1e-12)
    assert np.max(np.abs(on.accel[:, 0])) >= np.max(np.abs(off.accel[:, 0])) - 1e-12


def test_rail_long_gap_flagged_unrecoverable():
    a_fs = 20.0
    sig = 2 * np.sin(2 * np.pi * 2 * T)
    lc = sig.copy(); lc[1000:1100] = a_fs            # a 100-sample rail
    rail = C.detect_rail(lc, a_fs, min_run=3)
    _, rec, unr = C.reconstruct_gaps(lc, rail, max_gap=30)
    assert unr.sum() == 100 and rec.sum() == 0        # too long -> flagged, not filled


def test_bias_step_detection():
    rng = np.random.default_rng(1)
    bias = np.full((300, 3), [0.01, -0.005, 0.008]) + rng.normal(0, 3e-4, (300, 3))
    bias[150:] += np.array([0.02, 0.0, 0.0])          # a step at t=150
    step = C.detect_bias_step(bias, win=40, k_sigma=5.0)
    assert step[150:170].any()                        # the step is flagged near t=150
    assert not step[40:140].any()                     # no false flags before it


def test_health_flag_trust_interface():
    flags = np.array([C.HEALTH_OK, C.HEALTH_IMPULSE, C.HEALTH_RECONSTRUCTED,
                      C.HEALTH_UNRECOVERABLE], np.uint8)
    trust = C.health_trust(flags)
    assert list(trust) == [1.0, 1.0, 1.0, 0.0]        # only unrecoverable -> coast
    assert C.describe_flags(C.HEALTH_IMPULSE | C.HEALTH_RAIL) == ["impulse", "rail"]


def test_conditioner_pipeline_produces_health():
    rng = np.random.default_rng(2)
    accel = np.column_stack([np.sin(2 * np.pi * 1.0 * T), np.cos(2 * np.pi * 1.0 * T),
                             9.8 + 0.1 * np.sin(2 * np.pi * 0.5 * T)]) + rng.normal(0, 0.02, (N, 3))
    gyro = rng.normal(0, 0.01, (N, 3))
    accel[1000] += [15, 0, 0]                         # an impulse
    cfg = C.ConditioningConfig(do_impulse=True)
    res = C.IMUConditioner(cfg).run(accel, gyro, fs=FS)
    assert (res.health[995:1005] & C.HEALTH_IMPULSE).any()
    assert res.trust.min() >= 0.0 and res.trust.max() <= 1.0
    assert res.accel.shape == accel.shape
