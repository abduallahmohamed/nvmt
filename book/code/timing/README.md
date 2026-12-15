# Measurements have epochs

Run `python3 book/code/10_timing_fusion.py` from any directory. The script writes
three `10_timing_*` caches under `book/figures/data`. `NVMT_FAST=1` selects a
shorter independent smoke artifact; `NVMT_DATA_DIR=/tmp/timing` redirects writes.
The real parent cache always comes from the repository, not the output directory.
`pip install -e book/code` installs `timing` beside `sim`.

`core.Event` carries an identity, source, physical epoch, arrival time, values and
covariance. Values are shared across estimator arms. Equal-epoch corrections use
`(epoch, sensor_id, event_id)` order. `ReplayFilter` accepts only delivered events,
restores a checkpoint strictly before a late event, and reprocesses every later
candidate, including previously rejected candidates. It retains a bounded
checkpoint/candidate window and logs outside-history drops. The lifetime identity
and audit sets are intentionally separate from the bounded numeric state payload.
Production systems also need a bounded or persistent deduplication policy.

`HistoricalKF` stores a current state plus scheduled correlated historical states
in one Gaussian. Past observations correct all blocks; expiration retains the
Gaussian marginal. This is an actual linear Gaussian window estimator. It does
not implement a nonlinear optimization solver, relinearization, an IMU
preintegrator, or an arbitrary-past state reconstruction algorithm. Clone epochs
must be scheduled before their measurements arrive.

The synthetic fixture uses `[p,v]`, a continuous white acceleration model, a
200 Hz propagation grid, 10 Hz position observations between ticks, an independent
same-time velocity observation, jitter, a burst, a long delay and a duplicate.
Replay and the historical window must agree in their full current mean and
covariance with a fresh chronological solve over only arrived admitted events.
The tests also reject an intentionally incomplete replay that loses an intervening
velocity correction. A scalar test distinguishes the marginal variance 1.8 from
the conditional variance 1.0.

The real experiment uses ULISS S1/TEST_01 (Fu et al. 2023, DOI 10.57745/ZCBIIB,
Etalab Open License 2.0), through the committed prepared 50 Hz cache. Its loader
already interpolated gyro/magnetometer onto accelerometer time; original host
arrival times are absent. Only GNSS delivery times are injected. Every arm uses
the same first-fix bootstrap, sensor samples, tuning, gate and `TimingINS` adapter.
The adapter reuses the loose tracker model and measurement function but adds
checkpointable state, exact event boundaries, Joseph corrections and a first-order
attitude error reset. It is not numerically the original Chapter 6 benchmark.
The first GNSS fix is a bootstrap only; its information is not applied twice.

The full run covers 180 s beginning at the first recorded fix and scores a common
10 Hz output grid after a 10 s warmup. It stops scheduling fixes 2.5 s before the
end so injected arrivals drain. A single rigid, scale-free foot-reference alignment
is shared by all arms for scoring; it never initializes or corrects the filter.
This independent reference is not exact truth, and no NEES coverage is claimed.

A chronological reference reuses only a prefix before the oldest unavailable fix
and freshly solves the available suffix. It is audited against fresh-origin
solves. The no-delay full trajectory is explicitly counterfactual availability,
and is not ranked as a fair online competitor. A correctly timed estimate need
not have smaller error on one nonlinear, imperfectly modeled recording.

Cache definitions distinguish admitted candidates from innovation-gate acceptance,
unique fixes from repeated update work, injected latency from computation, numeric
payload from resident memory, and current state epoch from live publication age.
Runtime repeats exclude file I/O and scoring. This offline experiment measures no
live wall-clock publication age or worst-case execution deadline.

Verify with `PYTHONPATH=book/code python3 -m pytest book/code/tests/test_timing.py`.
The test emitter writes into a temporary directory and checks committed timing
caches remain byte-identical.
