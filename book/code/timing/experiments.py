"""Canonical, shared evaluators for the timing chapter's emitted quantities."""
import json
import time
import platform
import sys
import os
import subprocess
import numpy as np
from .core import Event, GaussianState, LinearMotion, ReplayFilter, HistoricalKF, chronological, scalar_witness
from .ins import TimingINS
from sim.tracker import GpsFix, ULISS_REAL_CFG, ULISS_FLU_TO_FRD, align_trajectory_2d

SEED = 20260912


def summary(values):
    a = np.asarray(values)
    return np.array([np.percentile(a, 50), a.mean(), np.percentile(a, 90), a.max()])


def injected_delays(n):
    """Hypothetical transport schedule, never a measured receiver distribution."""
    i = np.arange(1, n+1)
    delays = .15+.05*(i % 4)
    delays[i % 5 == 0] = 0.
    delays[i % 17 == 0] = .8
    delays[i % 29 == 0] = 1.5
    delays[i % 47 == 0] = 2.5
    return delays


def event_arrays(events):
    return dict(event_id=np.array([e.event_id for e in events]),
                sensor_id=np.array([e.sensor_id for e in events]),
                event_kind=np.array([e.kind for e in events]),
                t_measure_s=np.array([e.t_measure_s for e in events]),
                t_arrival_s=np.array([e.t_arrival_s for e in events]),
                delivery_latency_s=np.array([e.t_arrival_s-e.t_measure_s for e in events]),
                event_values=np.array([e.values for e in events]),
                event_covariance=np.array([e.covariance for e in events]))


def linear_fixture(duration=6.):
    """One shared synthetic stream, exact continuous-white-acceleration model.

    Position observations occur between 200 Hz input ticks; an independent velocity
    observation shares one epoch. The motion has zero known acceleration. Truth is
    sampled from the specified prior and transition Gaussian, never regenerated per
    estimator arm. This one trajectory is a mechanics witness, not a NEES ensemble.
    """
    rng = np.random.default_rng(SEED)
    model = LinearMotion(.2)
    prior = GaussianState(np.array([0., 1.5]), np.diag([4., 1.]))
    times = np.arange(.103, duration-1., .1)
    delays = .12+.04*(np.arange(len(times)) % 3)
    delays[np.arange(len(times)) % 5 == 0] = .02
    delays[np.arange(len(times)) % 13 == 0] = .8
    delays[min(8, len(delays)-1)] = 1.5
    # Three distinct epochs delivered as one burst, straddling prior corrections.
    if len(times) > 14:
        delays[11:14] = times[14]+.05-times[11:14]
    truth, last, states = rng.multivariate_normal(prior.mean, prior.covariance), 0., []
    events = []
    for i, (t, delay) in enumerate(zip(times, delays)):
        F, Q = model.matrices(t-last)
        truth = F @ truth+rng.multivariate_normal(np.zeros(2), Q)
        states.append(truth.copy())
        events.append(Event(f'p{i:03d}', 'position', t, t+delay,
                            np.array([truth[0]+rng.normal(0, .5)]), np.array([[.25]])))
        if i == 5:
            events.append(Event('velocity005', 'velocity', t, t+.01,
                                np.array([truth[1]+rng.normal(0, .2)]), np.array([[.04]]), 'velocity'))
        last = t
    output = np.arange(0., duration+.0001, .05)
    ticks = np.arange(0., duration+.0001, .005)
    grid = np.unique(np.r_[ticks, output, [e.t_measure_s for e in events], [e.t_arrival_s for e in events]])
    return model, prior, events, output, grid, np.array(states), times


def run_linear(duration=6.):
    model, prior, events, output, grid, truth, truth_times = linear_fixture(duration)
    replay = ReplayFilter(model, prior, 0., grid, 2.)
    clone = HistoricalKF(model, prior, 0., [e.t_measure_s for e in events], 2.)
    wrong = ReplayFilter(model, prior, 0., grid, np.inf, 'wrong')
    drop = ReplayFilter(model, prior, 0., grid, 2., 'drop_late')
    arms = [replay, clone, wrong, drop]
    means, covs, refs, refcovs, work, clone_dim, changed_past = [], [], [], [], [], [], []
    arrived = []
    pending = sorted(events, key=lambda e: (e.t_arrival_s, e.sensor_id, e.event_id))
    cursor = 0
    # Deliver one duplicate after its legitimate first delivery.
    duplicate = events[1]
    deliveries = sorted(pending+[duplicate], key=lambda e: (e.t_arrival_s, e.sensor_id, e.event_id))
    for now in output:
        batch = []
        while cursor < len(deliveries) and deliveries[cursor].t_arrival_s <= now+1e-10:
            batch.append(deliveries[cursor]); cursor += 1
        arrived.extend(e for e in batch if e.event_id not in {x.event_id for x in arrived})
        results = [arm.advance(now, batch) for arm in arms]
        reference, _, _, _ = chronological(model, prior, 0., now,
                                            [e for e in events if e.event_id in replay.admitted], grid)
        means.append([r.mean for r in results]); covs.append([r.covariance for r in results])
        refs.append(reference.mean); refcovs.append(reference.covariance)
        work.append(replay.last_work)
        clone_dim.append(len(clone.state.mean))
        changed_past.append(clone.state.mean[2:].copy())
    means, covs = np.array(means).transpose(1, 0, 2), np.array(covs).transpose(1, 0, 2, 3)
    refs, refcovs = np.array(refs), np.array(refcovs)
    delta_mean = np.array([np.max(np.abs(m-refs)) for m in means[:2]])
    delta_cov = np.array([np.max(np.abs(p-refcovs)) for p in covs[:2]])
    assert np.all(delta_mean < 1e-9) and np.all(delta_cov < 1e-9)
    # Concrete short ledger: delayed p000 replays both position and velocity
    # candidates whose epochs follow it; publish order, never fake a diagram trace.
    insertion = next(e for e in events if e.event_id == 'p000')
    insertion_now = output[np.searchsorted(output, insertion.t_arrival_s)]
    ledger = [e for e in events if e.t_arrival_s <= insertion_now+1e-10]
    physical = sorted(ledger, key=lambda e: e.key)
    arrival = sorted(ledger, key=lambda e: (e.t_arrival_s, e.sensor_id, e.event_id))
    return dict(**event_arrays(events), output_t_s=output,
                arm_names=np.array(['replay', 'historical_window', 'wrong_current', 'drop_late']),
                mean=means, covariance=covs, available_reference_mean=refs,
                available_reference_covariance=refcovs, parity_mean_max_abs=delta_mean,
                parity_covariance_max_abs=delta_cov, parity_tolerance=1e-9,
                replay_work_per_output=np.array(work), clone_dimension_per_output=np.array(clone_dim),
                peak_clone_dimension=clone.peak_dimension,
                clone_final_mean=clone.state.mean, clone_final_covariance=clone.state.covariance,
                clone_final_node_t_s=np.array(clone.times),
                replay_peak_checkpoints=replay.peak_checkpoints,
                replay_peak_payload_bytes=replay.peak_payload_bytes,
                replay_total_propagations=replay.total_propagations,
                replay_total_candidate_updates=replay.total_updates,
                replay_unique_admitted=len(replay.admitted),
                duplicate_delivery_count=sum(a[2]=='duplicate' for a in replay.audit),
                rejected_old_count=sum(a[2]!='admitted' and a[2]!='duplicate' for a in drop.audit),
                replay_trace_arrival_ids=np.array([e.event_id for e in arrival]),
                replay_trace_physical_ids=np.array([e.event_id for e in physical]),
                replay_trace_t_measure_s=np.array([e.t_measure_s for e in physical]),
                replay_trace_t_arrival_s=np.array([e.t_arrival_s for e in physical]),
                replay_trace_inserted_id=insertion.event_id, replay_trace_output_now_s=insertion_now,
                t_processed_s=output[np.searchsorted(output, [e.t_arrival_s for e in events])],
                processing_age_s=output[np.searchsorted(output, [e.t_arrival_s for e in events])]-np.array([e.t_measure_s for e in events]),
                input_interval_start_s=np.arange(0., duration, .005),
                input_interval_end_s=np.arange(.005, duration+.0001, .005),
                input_known_acceleration_ms2=np.zeros(round(duration/.005)),
                truth_measure_t_s=truth_times, truth_measure_state=truth,
                input_tick_s=.005, position_period_s=.1, seed=SEED,
                span=f'Synthetic linear [p,v] single seed {SEED}; output [0,{duration:g}] s inclusive, 200 Hz zero-known-acceleration input grid; observations at 0.103+0.1i s before {duration-1:g} s.',
                definitions_json=json.dumps({'parity': 'Max absolute difference over all common output epochs versus fresh chronological processing of only arrived admitted events; full mean and covariance.',
                  'arm_order':'replay, historical covariance-form fixed window, deliberately wrong current update, reject every old measurement',
                  'processing':'Synthetic arrivals collected on 0.05 s output grid, so t_processed-t_measure includes up to one output interval beyond injected transport delay. Real case below delivers at exact arrival epochs.',
                  'history':'Replay and correlated-node window 2 s; clone nodes are created at original measurement epochs before arrival, then marginalized by covariance slicing.',
                  'work':'Actual propagation substeps and candidate update evaluations, including replay; not unique observations.',
                  'storage':'Numeric checkpoint/measurement payload only; excludes Python overhead, global input stream, and lifetime ID/audit metadata.',
                  'noise':'Continuous white acceleration q=0.2 m^2/s^3, initial P=diag(4 m^2,1 m^2/s^2); position R=.25 m^2, independent same-time velocity R=.04 m^2/s^2.',
                  'clone_window':'Retained historical nodes are corrected; expired states marginalized; current posterior equals filtering over same available set. No nonlinear optimization or relinearization.'}),
                how_to_read_json=json.dumps({'kind':'Synthetic mechanics witness, not empirical real-route accuracy or Monte Carlo coverage.',
                  'truth':'Sampled once from common prior and process model; all arms receive identical measurements.',
                  'trace':'Actual earliest delayed position insertion and ALL available intervening candidates in deterministic physical order.',
                  'information':'No-delay all-measurement trajectory is not the available-now reference.'}))


def prepare_uliss(path, duration=180.):
    z = np.load(path, allow_pickle=False)
    t = np.asarray(z['imu_t_s'])
    gt = np.asarray(z['gnss_t_s'])
    # Bootstrap at the actual first fix epoch; it initializes p/v but is not updated
    # again. No future fix or foot reference initializes any estimator state.
    start = float(gt[0]); end = min(start+duration, float(t[-1]))
    ids = np.flatnonzero((gt > start+1e-10) & (gt <= end-2.5))
    delays = injected_delays(len(ids))
    events = []
    for i, delay in zip(ids, delays):
        values = np.r_[z['gnss_pos_ned_m'][i], z['gnss_vel_ned_ms'][i]]
        std = np.r_[z['gnss_pos_std_m'][i], np.full(3, z['gnss_vel_std_ms'][i])]
        events.append(Event(f'navpvt{i:04d}', 'gnss', float(gt[i]), float(gt[i]+delay), values,
                            np.diag(std**2), 'gnss_position_velocity'))
    output = np.arange(start, end+1e-9, .1)
    end = output[-1]
    arrivals = [e.t_arrival_s for e in events]
    delivery_grid = np.unique(np.r_[output, arrivals])
    integration_grid = np.unique(np.r_[t[(t >= start)&(t <= end)], output, arrivals,
                                        [e.t_measure_s for e in events]])
    model = TimingINS(t, z['imu_accel_ms2']*ULISS_FLU_TO_FRD,
                      z['imu_gyro_rads']*ULISS_FLU_TO_FRD, **ULISS_REAL_CFG)
    initial = GpsFix(start, z['gnss_pos_ned_m'][0], z['gnss_pos_std_m'][0],
                     z['gnss_vel_ned_ms'][0], np.full(3, z['gnss_vel_std_ms'][0]))
    prior = model.prior(initial, start)
    return z, model, prior, events, output, integration_grid, delivery_grid


def run_online(model, prior, events, output, grid, delivery_grid, history, policy):
    estimator = ReplayFilter(model, prior, float(output[0]), grid, history, policy)
    deliveries = {}
    for e in events:
        deliveries.setdefault(e.t_arrival_s, []).append(e)
    output_set = set(output)
    mean, cov, work, runtimes, ids = [], [], [], [], []
    cumulative_work = np.zeros(2, dtype=int)
    clock = time.perf_counter()
    for now in delivery_grid:
        begin = time.perf_counter()
        state = estimator.advance(now, deliveries.get(now, []))
        runtimes.append(time.perf_counter()-begin)
        cumulative_work += estimator.last_work
        if now in output_set:
            mean.append(state.mean); cov.append(state.covariance.copy())
            work.append(cumulative_work.copy()); cumulative_work[:] = 0
    runtime = time.perf_counter()-clock
    return dict(mean=np.array(mean), covariance=np.array(cov), work=np.array(work),
                runtime=runtime, call_runtime_s=np.array(runtimes), estimator=estimator)


def available_reference(model, prior, events, output, grid):
    """Independent chronological reference with reusable, already-available prefix.

    A no-delay full trajectory supplies PREFIX checkpoints only before the earliest
    unavailable observation. Therefore every observation absorbed by a reused prior
    is available. The suffix is freshly solved from candidates arrived by output
    time. This yields the same reference as an origin rerun without quadratic work.
    """
    _, snapshots, _, _ = chronological(model, prior, output[0], output[-1], events, grid)
    snapshots.insert(0, (float(output[0]), prior.copy()))
    cp_t = np.array([s[0] for s in snapshots])
    means, covs, oracle, audits = [], [], [], []
    for now in output:
        missing = [e for e in events if e.t_measure_s <= now+1e-10 and e.t_arrival_s > now+1e-10]
        index_now = np.searchsorted(cp_t, now+1e-10, side='right')-1
        oracle.append(snapshots[index_now][1].mean)
        if missing:
            oldest = min(e.t_measure_s for e in missing)
            i = np.searchsorted(cp_t, oldest-1e-10, side='left')-1
            start, state = snapshots[i] if i >= 0 else (output[0], prior)
            suffix = [e for e in events if e.t_measure_s > start+1e-10 and e.t_arrival_s <= now+1e-10]
            ref, _, _, _ = chronological(model, state, start, now, suffix, grid)
        else:
            ref = snapshots[index_now][1]
        means.append(ref.mean.copy()); covs.append(ref.covariance.copy())
    # Validate optimization against genuine fresh-origin solves at disclosed epochs.
    audit_indices = np.unique(np.linspace(0, len(output)-1, 7, dtype=int))
    for i in audit_indices:
        full, _, _, _ = chronological(model, prior, output[0], output[i],
                                      [e for e in events if e.t_arrival_s <= output[i]+1e-10], grid)
        audits.append([np.max(np.abs(full.mean-means[i])), np.max(np.abs(full.covariance-covs[i]))])
    return np.array(means), np.array(covs), np.array(oracle), audit_indices, np.array(audits)


def run_uliss(path, duration=180., repeats=3):
    z, model, prior, events, output, grid, delivery_grid = prepare_uliss(path, duration)
    configs = [('wrong_current', np.inf, 'wrong'), ('drop_late', 3., 'drop_late'),
               ('replay_0p25', .25, 'replay'), ('replay_0p5', .5, 'replay'),
               ('replay_1', 1., 'replay'), ('replay_2', 2., 'replay'), ('replay_3', 3., 'replay')]
    # One short replay warms imported code/BLAS paths before measured repeats.
    warm_end = min(20, len(output))
    warm_t = output[:warm_end]
    run_online(model, prior, [e for e in events if e.t_arrival_s <= warm_t[-1]], warm_t,
               grid[grid <= warm_t[-1]], delivery_grid[delivery_grid <= warm_t[-1]], 3., 'replay')
    results, runtime_repeats = [], []
    for name, history, policy in configs:
        arm_times, first = [], None
        for repeat in range(repeats):
            r = run_online(model, prior, events, output, grid, delivery_grid, history, policy)
            arm_times.append(r['runtime'])
            if first is None:
                first = r
            else:
                np.testing.assert_array_equal(first['mean'], r['mean'])
                np.testing.assert_array_equal(first['covariance'], r['covariance'])
        results.append(first); runtime_repeats.append(arm_times)
    ref, refcov, oracle, audit_i, audit_delta = available_reference(model, prior, events, output, grid)
    parity_mean = np.max(np.abs(results[-1]['mean']-ref))
    parity_cov = np.max(np.abs(results[-1]['covariance']-refcov))
    assert parity_mean < 1e-8 and parity_cov < 1e-8
    assert np.max(audit_delta) < 1e-8
    # One common alignment, estimated from no-delay model trajectory and the foot
    # reference over this clip. Applied to ALL arms. No per-arm alignment and no
    # reference feedback into filter. This is retrospective scoring calibration.
    foot_t = z['foot_t_s']
    foot_xy = np.column_stack([z['foot_x_m'], z['foot_y_m']])
    foot_on = np.column_stack([np.interp(output, foot_t, foot_xy[:, i]) for i in range(2)])
    foot_aligned = align_trajectory_2d(foot_on, oracle[:, :2])
    warm = (output >= output[0]+10.) & (output >= foot_t[0]) & (output <= foot_t[-1])
    errors = np.array([np.linalg.norm(r['mean'][:, :2]-foot_aligned, axis=1) for r in results])
    statistics = np.array([summary(e[warm]) for e in errors])
    estimates = [r['estimator'] for r in results]
    admitted = np.array([[e.event_id in est.admitted for e in events] for est in estimates])
    reason_by_arm = [{eid: reason for eid, _, reason in est.audit} for est in estimates]
    reasons = np.array([[d[e.event_id] for e in events] for d in reason_by_arm])
    nis = np.array([[est.diagnostics.get(e.event_id, {}).get('nis', np.nan) for e in events] for est in estimates])
    gated = np.array([[est.diagnostics.get(e.event_id, {}).get('rejected', False) for e in events] for est in estimates])
    finite_nis = [a[np.isfinite(a)] for a in nis]
    nis_summary = np.array([summary(a) if len(a) else np.full(4, np.nan) for a in finite_nis])
    return dict(**event_arrays(events), arm_names=np.array([c[0] for c in configs]),
                output_t_s=output, score_mask=warm, mean=np.array([r['mean'] for r in results]),
                covariance=np.array([r['covariance'] for r in results]),
                available_reference_mean=ref, available_reference_covariance=refcov,
                counterfactual_no_delay_mean=oracle, foot_reference_aligned_xy_m=foot_aligned,
                error_horizontal_m=errors, error_summary_m=statistics,
                metric_names=np.array(['p50', 'mean', 'p90', 'max']),
                score_n=int(warm.sum()), score_start_s=output[warm][0], score_end_s=output[warm][-1],
                parity_mean_max_abs=parity_mean, parity_covariance_max_abs=parity_cov,
                parity_tolerance=1e-8, fresh_origin_audit_output_indices=audit_i,
                fresh_origin_audit_max_abs=audit_delta,
                unique_fix_count=len(events), bootstrap_fix_count=1,
                arrival_count=len(events), admitted_mask=admitted,
                admitted_count=admitted.sum(1), rejected_by_age_count=(~admitted).sum(1),
                rejected_by_age_fraction=(~admitted).mean(1), admission_reason=reasons,
                accepted_id_json=json.dumps({name: sorted(est.admitted) for name, est in zip([c[0] for c in configs], estimates)}),
                duplicate_count=np.array([sum(a[2]=='duplicate' for a in est.audit) for est in estimates]),
                gated_mask=gated, gated_count=gated.sum(1), nis=nis, nis_summary=nis_summary,
                history_s=np.array([c[1] for c in configs]),
                replay_work_per_output=np.array([r['work'] for r in results]),
                total_propagations=np.array([e.total_propagations for e in estimates]),
                total_candidate_updates=np.array([e.total_updates for e in estimates]),
                peak_checkpoints=np.array([e.peak_checkpoints for e in estimates]),
                peak_buffered_candidates=np.array([e.peak_events for e in estimates]),
                peak_numeric_payload_bytes=np.array([e.peak_payload_bytes for e in estimates]),
                lifetime_id_count=np.array([len(e.seen) for e in estimates]),
                lifetime_audit_count=np.array([len(e.audit) for e in estimates]),
                runtime_repeats_s=np.array(runtime_repeats),
                runtime_median_s=np.median(runtime_repeats, axis=1),
                call_runtime_s=np.array([r['call_runtime_s'] for r in results]),
                call_runtime_summary_s=np.array([summary(r['call_runtime_s']) for r in results]),
                processing_call_t_s=delivery_grid,
                injected_latency_summary_s=summary([e.t_arrival_s-e.t_measure_s for e in events]),
                nominal_input_hz=float(z['imu_fs_hz']), output_period_s=.1,
                requested_state_epoch_offset_s=0., source_start_s=output[0], source_end_s=output[-1],
                output_interface_json=json.dumps({'state_epoch':'Requested output physical epoch; provisional current estimate.',
                    'wall_clock_age':'Not measured in this offline replay. Timing arrays report observed computation only; no live deadline guarantee.'}),
                initial_mean=prior.mean, initial_covariance=prior.covariance,
                model_config_json=json.dumps(ULISS_REAL_CFG),
                machine_json=json.dumps({'platform':platform.platform(), 'machine':platform.machine(),
                    'processor':platform.processor(),
                    'cpu_model': subprocess.check_output(['sysctl', '-n', 'machdep.cpu.brand_string'], text=True).strip() if sys.platform=='darwin' else platform.processor(),
                    'thread_environment':{k:os.environ.get(k, 'unspecified') for k in ['OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS']},
                    'python':sys.version.split()[0], 'numpy':np.__version__,
                    'timer':'time.perf_counter', 'repeats':repeats}),
                span=f'ULISS S1/TEST_01 prepared 50 Hz recording, original IMU-relative [{output[0]:.9f},{output[-1]:.9f}] s; common 10 Hz outputs; scoring excludes first 10 s; GNSS measurement epochs end 2.5 s before clip end so all injected arrivals drain.',
                definitions_json=json.dumps({'errors':'Horizontal Euclidean position error against independent foot-mounted reference on the SAME output grid, SAME retrospective rigid 2D alignment for all arms; P50/mean/P90/max over score_mask. Reference is not exact truth.',
                    'reference_alignment':'Foot reference rigidly aligned without scale to the shared adapter no-delay trajectory on the full clip. This retrospective frame fit uses the recording but never initializes or updates any estimator. No per-arm fit.',
                    'timing':'Injected transport delay = t_arrival-t_measure. Delivery is exact at injected arrival; output state epoch equals requested current epoch. requested_state_epoch_offset_s is zero by interface, not a measured wall-clock publication age; offline computational runtime measured separately.',
                    'runtime':'One warm-up short replay precedes all repeats. perf_counter excludes file load, reference construction, score calculation, cache I/O; includes each arm scheduler, checkpoint copies and online result collection. Serial Python/NumPy on named machine; no deadline/WCET guarantee; concurrent desktop activity can affect values.',
                    'storage':'Peak numeric checkpoint plus measurement payload, including base. Excludes Python object overhead, preloaded input recording, master time grid, output arrays and lifetime audit/dedup metadata (separate counts). Not resident process memory.',
                    'candidate_counts':'Admitted means inside temporal policy, not necessarily accepted by innovation gate. Each GNSS candidate has position followed by velocity if position gate passes; candidate update work counts one combined GNSS operation, not two sensor packets. Gated diagnostics are the latest chronological replay values, not a time-sample coverage statistic.',
                    'model':'Shared TimingINS adapter reuses sim.tracker loose model/config and measurement function with Joseph covariance and first-order attitude-error reset; left-held prepared input values, split at ALL common integration boundaries, no fictitious first propagation. Not numerically the historical Ch6 implementation.',
                    'initialization':'First actual GNSS fix supplies common p/v at its physical epoch; gravity supplies tilt, zero heading convention; common broad P; zero biases. Bootstrap fix excluded from updates; no truth initialization.',
                    'parity':'Replay_3 versus chronological reference with ONLY arrived admitted fixes at each current output; full 16-component nominal state and 15x15 covariance. Available prefix checkpoints contain no unavailable measurement; optimized reference audited by fresh-origin solve at named output indices.',
                    'noise_discretization':'The real adapter inherits first-order INS F and Q approximation, so numerical splitting is NOT an exact semigroup claim. All arms/reference visit the identical integration grid. Exact F/Q composition tested in the separate linear witness.'}),
                how_to_read_json=json.dumps({'kind':'Real prepared sensor recording plus synthetic delivery schedule. Original host arrival timestamps are absent. Loader already resampled gyro/mag; parent cache decimated IMU to 50 Hz. No measured device transport distribution.',
                    'counterfactual':'counterfactual_no_delay_mean sees fixes sooner than delayed online arms; supplied for scoped context and shared scoring-frame alignment, not ranked as fair available-now performance.',
                    'latency_schedule':'i starts at 1 after bootstrap: 0.15+0.05*(i mod 4) s; every 5th=0; every 17th=.8; every 29th=1.5; every 47th=2.5, later rules override earlier.',
                    'accuracy':'All losing outcomes retained. Replay corrects timing; it does not promise better accuracy on one nonlinear mis-specified route. No NEES/coverage claim from the foot reference.',
                    'gates':'All candidates retained within window and state-dependent position gates recomputed after rewind; immutable admission policy is distinct from dynamic gate acceptance.'}))
