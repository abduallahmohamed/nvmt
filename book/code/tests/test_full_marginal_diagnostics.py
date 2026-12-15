"""Full same-state covariance diagnostics, without retuning outcomes."""
import dataclasses
import importlib.util
from pathlib import Path
import numpy as np
import pytest
from sim import tight as TC, tracker as T


def test_tight_optional_full_pv_preserves_output_and_default_allocation(monkeypatch):
    t=np.arange(20)*.1; gyr=np.zeros((len(t),3)); acc=np.tile([0.,0.,-9.80665],(len(t),1))
    sats=[TC.SatObs(k,np.array(p),np.linalg.norm(p)+1.,2.) for k,p in enumerate(
        [[2e4,0.,-2e4],[-2e4,0.,-2e4],[0.,2e4,-2e4],[0.,-2e4,-2e4]])]
    ep=[TC.RawEpoch(0.,sats),TC.RawEpoch(1.,sats)]
    kw=dict(q0=np.array([1.,0.,0.,0.]),capture_epochs=[1])
    empty=np.empty; shapes=[]
    def record(shape,*args,**kwargs):shapes.append(shape);return empty(shape,*args,**kwargs)
    monkeypatch.setattr(np,'empty',record)
    a=TC.TightlyCoupledEKF().run(t,gyr,acc,ep,**kw)
    assert a.P_pv is None and (len(t),6,6) not in shapes
    b=TC.TightlyCoupledEKF().run(t,gyr,acc,ep,retain_pv_covariance=True,**kw)
    for f in dataclasses.fields(a):
        if f.name in ('P_pv','captured'):continue
        np.testing.assert_array_equal(getattr(a,f.name),getattr(b,f.name))
    np.testing.assert_array_equal(np.diagonal(b.P_pv,axis1=1,axis2=2),b.P_diag[:,:6])
    assert np.max(np.abs(b.P_pv[:,0,3]))>0
    np.testing.assert_array_equal(b.P_pv[10],b.captured[1]['P_after'][:6,:6])


def test_benchmark_diagnostic_matches_independent_full_solve_and_metrics_cache(monkeypatch):
    p=Path(__file__).resolve().parents[1]/'06_tracker_benchmark.py'
    spec=importlib.util.spec_from_file_location('benchmark_diagnostic_test',p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);monkeypatch.setattr(mod,'FAST',True)
    sim,run=T.simulate_tracker_scenario,T.LooselyCoupledEKF.run
    truths=[];results=[]
    def capture_sim(*a,**k):out=sim(*a,**k);truths.append(out[-1]);return out
    def capture_run(self,*a,**k):out=run(self,*a,**k);results.append(out);return out
    monkeypatch.setattr(T,'simulate_tracker_scenario',capture_sim)
    monkeypatch.setattr(T.LooselyCoupledEKF,'run',capture_run)
    d=mod.compute_synthetic(diagnostics_only=True)
    assert len(results)==len(truths)==5  # No cold-start or ablation experiment ran.
    direct=[]
    for r,tr in zip(results,truths):
        w=r.t>15; e=np.c_[r.pos-tr['pos'],r.vel-tr['vel']][w]
        direct.append(np.einsum('ij,ij->i',e,np.linalg.solve(r.P_pv[w],e[...,None])[...,0]))
    np.testing.assert_allclose(d['nees_runs'],direct,rtol=2e-13)
    other=np.load(p.parent.parent/'figures/data/06_metrics_fast.npz')
    np.testing.assert_array_equal(d['nees_series'],other['nees_runs'].mean(0))


def test_smoother_retirement_and_flush_match_independent_gaussian_reference():
    from sim.smoother import FixedLagSmoother, _apply_to_node
    from sim.tracker import GpsFix
    class Linear(FixedLagSmoother):
        def _propagate(self,nd,t,gyr,acc,i0,i1):
            pred=nd.copy(); F=np.eye(17); Q=np.eye(17)*.3
            # Fixed, known linear Gaussian transition; all state coordinates except
            # position/velocity have zero nominal and no measurement coupling.
            F[:3,3:6]=np.eye(3)*.4
            _apply_to_node(self.cfg,pred,np.r_[.4*nd.v,np.zeros(14)])
            return pred,F,Q
    P0=np.eye(17)*2; P0[0,3]=P0[3,0]=.4
    zs=[np.array([2.,-.5,.3]),np.array([-1.,1.,.2]),np.array([.5,-.2,1.])]
    epochs=[1.,2.,5.]
    fixes=[GpsFix(t=t,pos_ned=z,pos_std=np.ones(3)) for t,z in zip(epochs,zs)]
    def reference(count):
        d=6; m=count+1; F=np.eye(d);F[:3,3:]=np.eye(3)*.4
        Q=np.eye(d)*.3; Qi=np.linalg.inv(Q)
        L=np.zeros((m*d,m*d));b=np.zeros(m*d);L[:d,:d]=np.linalg.inv(P0[:d,:d])
        for j in range(count):
            a=slice(j*d,(j+1)*d);c=slice((j+1)*d,(j+2)*d)
            L[a,a]+=F.T@Qi@F;L[a,c]-=F.T@Qi;L[c,a]-=Qi@F;L[c,c]+=Qi
            L[(j+1)*d:(j+1)*d+3,(j+1)*d:(j+1)*d+3]+=np.eye(3)
            b[(j+1)*d:(j+1)*d+3]+=zs[j]
        C=np.linalg.inv(L);return np.linalg.solve(L,b),C
    kw=dict(t=np.arange(7,dtype=float),gyr=np.zeros((7,3)),acc=np.zeros((7,3)),epochs=[],
            fixes=fixes,q0=np.array([1.,0.,0.,0.]),P0=P0,retain_pv_covariance=True)
    # No retirement: all finalized means/marginals use all observations.
    batch=Linear(window_s=None,max_iters=3,ridge=0.).run(**kw)
    mean,C=reference(3)
    np.testing.assert_allclose(np.c_[batch.sm_pos,batch.sm_vel],mean.reshape(-1,6),atol=2e-13)
    for j in range(4):np.testing.assert_allclose(batch.sm_P_pv[j],C[j*6:(j+1)*6,j*6:(j+1)*6],atol=2e-13)
    window=Linear(window_s=1.1,max_iters=3,ridge=0.).run(**kw)
    # At arrival2, node0 leaves with evidence through1 only; the newly arrived
    # measurement2 has not been solved. Its future measurement1 WAS assimilated.
    m1,C1=reference(1)
    np.testing.assert_allclose(np.r_[window.sm_pos[0],window.sm_vel[0]],m1[:6],atol=2e-13)
    np.testing.assert_allclose(window.sm_P_pv[0],C1[:6,:6],atol=2e-13)
    assert window.sm_P_pv[0,0,0] < P0[0,0]
    assert not np.allclose(window.sm_P_pv[0],reference(2)[1][:6,:6])
    # A time gap retires nodes1 and2 together: retain stable block mapping.
    m2,C2=reference(2)
    for j in (1,2):
        np.testing.assert_allclose(window.sm_P_pv[j],C2[j*6:(j+1)*6,j*6:(j+1)*6],atol=2e-13)
    np.testing.assert_allclose(window.sm_P_pv[-1],C[-6:,-6:],atol=2e-13)
    for j in (1,2):
        np.testing.assert_allclose(np.r_[window.sm_pos[j],window.sm_vel[j]],m2[j*6:(j+1)*6],atol=2e-13)
    np.testing.assert_allclose(np.r_[window.sm_pos[-1],window.sm_vel[-1]],mean[-6:],atol=2e-13)
    np.testing.assert_allclose(np.diagonal(window.sm_P_pv,axis1=1,axis2=2),window.sm_P_diag[:,:6],atol=2e-13)


def test_partial_position_nees_uses_correlations_in_both_directions():
    from types import SimpleNamespace
    p=Path(__file__).resolve().parents[1]/'09_partial_visibility.py'
    spec=importlib.util.spec_from_file_location('partial_diagnostic_test',p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    P=np.eye(6);P[0,1]=P[1,0]=.9
    r=SimpleNamespace(pos=np.array([[1.,-1.,0.],[1.,1.,0.]]),P_pv=np.tile(P,(2,1,1)))
    got=mod.consistency_by_segment(r,np.zeros((2,3)),np.array([0.,1.]),[0.,1.],[1.,2.])
    np.testing.assert_allclose(got,[20.,2/1.9],rtol=1e-13)
    assert got[0]>2 and got[1]<2  # Diagonal statistic is neither a lower nor upper bound.


def test_smoother_complete_retirement_nonlinear_startup_and_one_node_control():
    from sim.smoother import FixedLagSmoother
    t=np.arange(201)*.01;gyr=np.zeros((len(t),3));acc=np.tile([0.,0.,-9.80665],(len(t),1))
    ps=np.array([[20000.,10000.,-20000.],[-20000.,10000.,-18000.],
        [10000.,-22000.,-21000.],[-16000.,-17000.,-19000.],
        [22000.,2000.,-17000.],[3000.,24000.,-21000.]])
    for first,ridge in ((0.,1e-9),(.01,1e-9),(.01,0.)):
        ep=[TC.RawEpoch(tt,[TC.SatObs(i,p,np.linalg.norm(p)+7.+.07*np.sin(i+tt),2.)
            for i,p in enumerate(ps)]) for tt in [first,.5,1.,1.5,2.]]
        cfg=TC.TightlyCoupledEKF(sequential=False,gate_chi2_1dof=None)
        kw=dict(q0=np.array([1.,0.,0.,0.]),p0=np.array([10.,-5.,2.]))
        r=cfg.run(t,gyr,acc,ep,retain_pv_covariance=True,**kw)
        class Inspect(FixedLagSmoother):
            def _marginal_prior(self,*a,**k):
                # ALL old nodes leave on each slide of this fixture. Rebuilding
                # old unary factors here would add an unbudgeted nonlinear update.
                assert k.get('complete_posterior') is not None
                return super()._marginal_prior(*a,**k)
            def _solve(self,Lam,eta):
                n=self.cfg.n_state
                accepted.append(np.linalg.inv(Lam+np.eye(len(Lam))*self.ridge)[-n:,-n:][:6,:6])
                return super()._solve(Lam,eta)
            def _startup_posterior(self,*args):
                dx,cov=super()._startup_posterior(*args);n=self.cfg.n_state
                accepted.append(cov[-n:,-n:][:6,:6])
                return dx,cov
        accepted=[]
        o=Inspect(cfg=cfg,window_s=0.,max_iters=1,ridge=ridge).run(
            t,gyr,acc,ep,P0=cfg.P0(),retain_pv_covariance=True,**kw)
        idx=np.searchsorted(r.t,o.epoch_t,side='right')-1
        worst=max(np.linalg.norm(o.pos-r.pos[idx],axis=1).max(),np.abs(o.clk-r.clk[idx]).max())
        assert worst<1e-6,(first,ridge,worst)
        np.testing.assert_array_equal(o.P_pv,accepted)
        np.testing.assert_array_equal(o.n_iters,np.ones(len(ep)))
        np.testing.assert_array_equal(o.n_nodes,np.r_[2. if first==0. else 1.,np.ones(len(ep)-1)])
        np.testing.assert_array_equal(o.sm_P_pv[-1],o.P_pv[-1])
        rel=np.linalg.norm(o.P_pv-r.P_pv[idx],axis=(1,2))/np.linalg.norm(r.P_pv[idx],axis=(1,2))
        assert rel.max()<1e-5


def test_startup_conditioning_matches_independent_full_gaussian_system_with_both_ridges():
    from sim.smoother import FixedLagSmoother
    P=np.array([[2.,.3,-.1],[.3,1.2,.2],[-.1,.2,.8]])
    F=np.array([[1.,.4,0.],[0.,1.,-.2],[.1,0.,1.]])
    Q=np.array([[.4,.03,0.],[.03,.3,-.02],[0.,-.02,.2]])
    ridge=.17
    rows=[(1,np.array([1.,.2,0.]),.7,2.),(1,np.array([0.,.4,1.]),-.3,.8)]
    H=np.zeros((2,6));H[:,3:]=[r[1] for r in rows]
    W=np.diag([r[3] for r in rows]);eta=H.T@W@np.array([r[2] for r in rows])
    def system(process_ridge,outer_ridge):
        L=np.zeros((6,6));L[:3,:3]=np.linalg.inv(P)
        D=np.c_[-F,np.eye(3)]
        L+=D.T@np.linalg.inv(Q+process_ridge*np.eye(3))@D
        return L+H.T@W@H+outer_ridge*np.eye(6)
    L=system(ridge,ridge)
    dx,cov=FixedLagSmoother(ridge=ridge)._startup_posterior(P,F,Q,rows)
    np.testing.assert_allclose(dx,np.linalg.solve(L,eta),rtol=2e-13,atol=2e-13)
    np.testing.assert_allclose(cov,np.linalg.inv(L),rtol=2e-13,atol=2e-13)
    assert np.linalg.norm(cov[:3,3:])>.1  # Full cross-block is part of the posterior.
    for wrong in (system(0.,ridge),system(ridge,0.)):
        assert np.linalg.norm(cov-np.linalg.inv(wrong))>1e-2
    # With no observations/deterministic link, lambda=0 must support a singular
    # joint prior without attempting Q^-1 or inventing measurement information.
    dx,empty=FixedLagSmoother(ridge=0.)._startup_posterior(P,F,np.zeros((3,3)),[])
    np.testing.assert_array_equal(dx,np.zeros(6))
    np.testing.assert_allclose(empty,np.block([[P,P@F.T],[F@P,F@P@F.T]]),atol=2e-13)


@pytest.mark.parametrize('mode',['empty','raw_doppler','loose_position','loose_position_velocity'])
@pytest.mark.parametrize('max_iters',[1,2])
def test_centered_startup_keeps_sample_zero_prediction_and_measurement_modalities(mode,max_iters):
    from sim.smoother import FixedLagSmoother
    from sim.attitude import rotmat
    t=np.arange(4)*.01;gyr=np.tile([.03,-.02,.01],(4,1))
    acc=np.tile([1.2,-.4,-9.6],(4,1));cfg=TC.TightlyCoupledEKF(sequential=False,gate_chi2_1dof=None)
    p0=np.array([1.,-.2,.5]);v0=np.array([.3,-.1,.2]);q0=np.array([1.,0.,0.,0.])
    a_nav=acc[0]+np.array([0.,0.,9.80665])
    predicted_p=p0+v0*.01+.5*a_nav*.01**2
    expected_F,expected_Q=cfg._FQ(.01,np.eye(3),acc[0],gyr[0])
    kwargs={};expected_rows=0
    epochs=[TC.RawEpoch(0.,[])]
    if mode=='raw_doppler':
        ps=[np.array([2e4,1e4,-2e4]),np.array([-2e4,1e4,-1.8e4])]
        epochs=[TC.RawEpoch(0.,[TC.SatObs(i,p,np.linalg.norm(p-predicted_p)+.2,2.,
            vel_ned=np.array([1.,2.,3.]),range_rate_ms=.1,rr_std_ms=.3) for i,p in enumerate(ps)])]
        expected_rows=4
    elif mode.startswith('loose'):
        fix_kw={}
        if mode=='loose_position_velocity':
            fix_kw=dict(vel_ned=v0+a_nav*.01+.02,vel_std=np.ones(3)*.3)
        kwargs['fixes']=[T.GpsFix(t=0.,pos_ned=predicted_p+.1,pos_std=np.ones(3),**fix_kw)]
        epochs=[];expected_rows=6 if fix_kw else 3
    seen=[];systems=[]
    class Inspect(FixedLagSmoother):
        def _build(self,*args,**kw):
            L,b=super()._build(*args,**kw)
            systems.append((L.copy(),b.copy()))
            return L,b
        def _startup_posterior(self,P,F,Q,rows):
            np.testing.assert_array_equal(F,expected_F)
            np.testing.assert_array_equal(Q,expected_Q)
            assert len(rows)==expected_rows
            dx,cov=super()._startup_posterior(P,F,Q,rows)
            L,b=systems[-1];A=L+self.ridge*np.eye(len(L))
            scaled_mean=np.linalg.norm(A@dx-b,np.inf)/(np.linalg.norm(A,np.inf)*np.linalg.norm(dx,np.inf)+np.linalg.norm(b,np.inf)+1.)
            scaled_cov=np.linalg.norm(A@cov-np.eye(len(A)),np.inf)/(np.linalg.norm(A,np.inf)*np.linalg.norm(cov,np.inf)+1.)
            if rows:
                assert scaled_mean<1e-12
            else:
                # q^-1*q may leave roundoff in _build's theoretically zero
                # process residual. With a zero RHS a relative-RHS check is
                # undefined; use the dimension-scale floating point bound.
                np.testing.assert_array_equal(dx,np.zeros(len(A)))
                assert np.linalg.norm(b,np.inf)<2*len(A)*np.finfo(float).eps*np.linalg.norm(A,np.inf)
            assert scaled_cov<1e-12
            seen.append((dx,cov))
            return dx,cov
    out=Inspect(cfg=cfg,window_s=0.,max_iters=max_iters).run(t,gyr,acc,epochs,
        q0=q0,p0=p0,v0=v0,P0=cfg.P0(),retain_pv_covariance=True,**kwargs)
    assert len(seen)==(1 if max_iters==1 else 0)
    assert len(out.sm_t)==2  # Initial latent and first measurement state both survive.
    assert out.n_nodes.tolist()==[2.]
    if mode=='empty':
        np.testing.assert_allclose(out.pos[0],predicted_p,atol=1e-13)
        np.testing.assert_allclose(out.vel[0],v0+a_nav*.01,atol=1e-13)
        assert np.linalg.norm(rotmat(out.quat[0])-np.eye(3))>0.


def test_case_score_cache_keys_scientific_configuration_and_reuses_exact_result(monkeypatch,tmp_path):
    import sys
    case=Path(__file__).resolve().parents[1]/'ch12/case'
    sys.path.insert(0,str(case))
    import case_core as C
    import evaluation_cache as E
    monkeypatch.setenv('NVMT_EVALUATION_CACHE',str(tmp_path))
    cell=C.CELLS[0]; seed=C.SEEDS[0]
    a=C.run_scored_cell_seed(cell,seed,duration_s=3.)
    old=C.run_cell_seed
    monkeypatch.setattr(C,'run_cell_seed',lambda *a,**k:(_ for _ in ()).throw(AssertionError('cache miss')))
    b=C.run_scored_cell_seed(cell,seed,duration_s=3.)
    for k in a:np.testing.assert_array_equal(a[k],b[k])
    k0,_=E.identity(C,cell,seed,'baseline',3.)
    k1,_=E.identity(C,cell,seed+1,'baseline',3.)
    k2,_=E.identity(C,cell,seed,'baseline',4.)
    C.ARMS['_test_config']=C.Arm('_test_config','test','test',lambda c:T.LooselyCoupledEKF(P0_pos=987.))
    k3,_=E.identity(C,cell,seed,'_test_config',3.)
    assert len({k0,k1,k2,k3})==4
    C.ARMS.pop('_test_config')
    monkeypatch.setattr(C,'run_cell_seed',old)
    raw=C.run_cell_seed(cell,seed,duration_s=3.)
    e=np.c_[raw['_res'].pos-raw['_truth']['pos'],raw['_res'].vel-raw['_truth']['vel']]
    direct=np.einsum('ij,ij->i',e,np.linalg.solve(raw['_res'].P_pv,e[...,None])[...,0])
    np.testing.assert_allclose(a['_nees6'],direct,rtol=2e-13)


def test_revised_evaluation_manifest_detects_changed_input(tmp_path):
    import sys,hashlib
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ch13/loop'))
    import diagnostic_version as D
    p=tmp_path/'record.json';p.write_text('{"fixed":1}')
    m={'artifacts':{str(p):hashlib.sha256(p.read_bytes()).hexdigest()}}
    assert D.verify_manifest(m)
    p.write_text('{"fixed":2}')
    import pytest
    with pytest.raises(RuntimeError,match='manifest changed'):D.verify_manifest(m)
