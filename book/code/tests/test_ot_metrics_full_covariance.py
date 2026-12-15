"""The emitted six-state metric must use the real filter's full covariance."""
import importlib.util
from pathlib import Path
import numpy as np
from sim import tracker as T


def test_metrics_producer_uses_full_pv_and_exact_same_epoch_errors(monkeypatch):
    path = Path(__file__).resolve().parents[1]/'06_ot_figures.py'
    spec = importlib.util.spec_from_file_location('metrics_producer_under_test',path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    monkeypatch.setattr(producer,'FAST',True)
    original_simulate, original_run = T.simulate_tracker_scenario,T.LooselyCoupledEKF.run
    truths, retained = [],[]
    def capture_simulate(*args,**kwargs):
        out = original_simulate(*args,**kwargs)
        truths.append(out[4])
        return out
    def capture_run(self,*args,**kwargs):
        out = original_run(self,*args,**kwargs)
        if kwargs.get('retain_pv_covariance',False):
            retained.append(out)
        return out
    monkeypatch.setattr(T,'simulate_tracker_scenario',capture_simulate)
    monkeypatch.setattr(T.LooselyCoupledEKF,'run',capture_run)
    data = producer.compute_metrics()  # No cache write or simulated result stand-in.
    assert len(retained)==len(truths)==data['nees_n_runs']
    direct=[]
    for result,truth in zip(retained,truths):
        warm=result.t > producer.SYNTH_WARM_S
        e=np.c_[result.pos-truth['pos'],result.vel-truth['vel']][warm]
        P=result.P_pv[warm]
        direct.append(np.einsum('ij,ij->i',e,np.linalg.solve(P,e[...,None])[...,0]))
    direct=np.array(direct)
    np.testing.assert_allclose(data['nees_runs'],direct,rtol=2e-13)
    ens=direct.mean(0)
    np.testing.assert_allclose(data['nees_ens_mean'],ens.mean(),rtol=2e-13)
    np.testing.assert_allclose(data['nees_ens_p95'],np.percentile(ens,95),rtol=2e-13)
    outside=(ens<data['nees_lo'])|(ens>data['nees_hi'])
    assert data['nees_ens_outside_band_fraction']==outside.mean()
