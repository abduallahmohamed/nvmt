"""Joint-reference regressions for fixed-frame packet clones (Kalman ruling)."""
import copy
import numpy as np
import pytest
from sim import tracker as T
from sim import tight as TC
from sim.attitude import qnorm, rotmat


def joint_fixture(n):
    rng = np.random.default_rng(912)
    A = rng.normal(size=(2*n, 2*n)) / np.sqrt(2*n)
    J = A @ A.T + np.eye(2*n)*.1
    return J


def reference(J, H, R, residual):
    n = len(J)//2
    Hj = np.c_[H, np.zeros_like(H)]
    K = np.linalg.solve(Hj@J@Hj.T+R, Hj@J).T
    delta = K@residual
    A = np.eye(2*n)-K@Hj
    bar = A@J@A.T+K@R@K.T
    G = np.eye(2*n)
    for offset in (0,n):
        x,y,z = delta[offset+6:offset+9]
        skew = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
        G[offset+6:offset+9,offset+6:offset+9] -= .5*skew
    return delta, G@bar@G.T


def clone_from(J, n):
    return [np.zeros(3), J[n:,n:].copy(), J[:n,n:].copy(), None,
            rotmat(qnorm(np.array([1.,.1,.2,-.1])))]


@pytest.mark.parametrize('n', [15,17])
def test_exact_singular_birth_conditions_both_means(n):
    P=np.eye(n); clone=[np.zeros(3),P.copy(),P.copy(),None,np.eye(3)]
    if n == 15:
        H=np.eye(15)[:3]
        out=T.LooselyCoupledEKF._apply(H,2*np.eye(3),np.array([1.,0,0]),
            np.zeros(3),np.zeros(3),np.array([1.,0,0,0]),np.zeros(3),np.zeros(3),P,clone)
        current,post=out[0],out[-1]
    else:
        dx,post=TC.TightlyCoupledEKF._kalman_scalar(P[0],2.,1.,P,clone)
        current=dx[:3]
    np.testing.assert_allclose(current,[.5,0,0])
    np.testing.assert_allclose(clone[0],current)
    for block in (post,clone[1],clone[2]):
        assert block[0,0] == pytest.approx(.5)


def test_loose_correlated_attitude_joint_reference_and_packet_immutability():
    n=15; J=joint_fixture(n); clone=clone_from(J,n); C0=clone[4].copy()
    inc=T.WindowIncrement(0.,1.,np.array([1.,2,3]),np.eye(3),C0.copy())
    packet=copy.deepcopy(inc); clone[3]=inc
    H=np.eye(n)[:3]; R=np.diag([.5,.8,1.2]); r=np.array([.5,-.3,.7])
    delta,expected=reference(J,H,R,r)
    out=T.LooselyCoupledEKF._apply(H,H@J[:n,:n]@H.T+R,r,
        np.zeros(3),np.zeros(3),np.array([1.,0,0,0]),np.zeros(3),np.zeros(3),J[:n,:n],clone)
    assert np.linalg.norm(delta[n+6:n+9]) > .01
    np.testing.assert_allclose(out[0],delta[:3],atol=1e-14)
    np.testing.assert_allclose(clone[0],delta[n:n+3],atol=1e-14)
    np.testing.assert_allclose(clone[4],C0@rotmat(qnorm(np.r_[1.,.5*delta[n+6:n+9]])))
    np.testing.assert_allclose(np.block([[out[-1],clone[2]],[clone[2].T,clone[1]]]),expected,atol=1e-14)
    for key in ('C_w_n','z_m','R_m'):
        np.testing.assert_array_equal(getattr(inc,key),getattr(packet,key))


def test_fixed_nonidentity_frame_jacobian_matches_actual_residual():
    C=rotmat(qnorm(np.array([1.,.2,-.1,.4])))
    pj=np.array([3.,2.,1.]); pc=np.array([.2,-.4,.8])
    Hj,Hc=T.fixed_frame_increment_H(C)
    eps=1e-6
    for k in range(15):
        dp=np.zeros(3)
        if k<3: dp[k]=eps
        numerical=(C.T@(pj-(pc+dp))-C.T@(pj-(pc-dp)))/(2*eps)
        np.testing.assert_allclose(numerical,Hc[:,k],atol=1e-9)
    np.testing.assert_array_equal(Hc[:,6:9],0.)
    J=joint_fixture(15); args=(pj,pc,J[:15,:15],J[:15,15:],J[15:,15:],C,np.ones(3),np.eye(3))
    a=T.cloned_increment_update(*args,np.eye(3))
    b=T.cloned_increment_update(*args,C)
    for aa,bb in zip(a,b): np.testing.assert_array_equal(aa,bb)


@pytest.mark.parametrize('doppler',[False,True])
def test_tight_frozen_sequence_matches_batch_joint_reference(doppler):
    n=17; J=joint_fixture(n); rng=np.random.default_rng(33)
    H=rng.normal(size=(6,n))*.2
    # Explicit linear rows isolate conditioning from nonlinear range relinearization.
    class Linear(TC.TightlyCoupledEKF):
        def pseudorange_row(self,sat,*args): return H[2*sat.sat_id],0.
        def _row_at(self,sat,*args): return H[2*sat.sat_id],0.
        def range_rate_row(self,sat,*args,**kwargs): return H[2*sat.sat_id+1],0.
        def _rr_row_at(self,sat,*args): return H[2*sat.sat_id+1],0.
    sats=[TC.SatObs(k,np.ones(3),.2*(k+1),.7,range_rate_ms=-.1*(k+1),rr_std_ms=.4) for k in range(3)]
    ep=TC.RawEpoch(1.,sats)
    outputs=[]
    for sequential in (True,False):
        ekf=Linear(sequential=sequential,relinearize_each=False,use_doppler=doppler,gate_chi2_1dof=None)
        clone=clone_from(J,n)
        out=ekf._update_epoch(ep,np.zeros(3),np.zeros(3),np.array([1.,0,0,0]),
            np.zeros(3),np.zeros(3),0.,0.,np.zeros(3),1.,J[:n,:n].copy(),clone)
        outputs.append((out,clone))
    a,ca=outputs[0]; b,cb=outputs[1]
    for aa,bb in zip(a[:-1],b[:-1]): np.testing.assert_allclose(aa,bb,atol=2e-14)
    for k in (0,1,2,4): np.testing.assert_allclose(ca[k],cb[k],atol=2e-14)
    inds=np.arange(6) if doppler else np.array([0,2,4])
    residual=np.array([.2,-.1,.4,-.2,.6,-.3])[inds]
    noise=np.diag(np.tile([.7**2,.4**2],3)[inds])
    delta,expected=reference(J,H[inds],noise,residual)
    np.testing.assert_allclose(cb[0],delta[n:n+3],atol=2e-14)
    np.testing.assert_allclose(np.block([[b[-2],cb[2]],[cb[2].T,cb[1]]]),expected,atol=2e-14)


@pytest.mark.parametrize('tight',[False,True])
def test_closing_increment_resets_current_covariance(monkeypatch,tight):
    n=17 if tight else 15
    dx=np.zeros(n); dx[6:9]=[.2,-.1,.3]
    P=np.diag(np.arange(1,n+1,dtype=float))
    if tight:
        monkeypatch.setattr(TC.TightlyCoupledEKF,'_increment_update',lambda *a:(dx,P.copy(),0.))
        ekf=TC.TightlyCoupledEKF()
        inc=TC.WindowIncrementScaled(0.,1.,np.zeros(3),np.eye(3),np.eye(3))
    else:
        monkeypatch.setattr(T,'cloned_increment_update',lambda *a:(dx,P.copy(),np.zeros(3),np.eye(3),0.))
        ekf=T.LooselyCoupledEKF()
        inc=T.WindowIncrement(0.,1.,np.zeros(3),np.eye(3),np.eye(3))
    out=ekf.run(np.array([0.,1.]),np.zeros((2,3)),np.tile([0,0,-9.80665],(2,1)),[],
                q0=np.array([1.,0,0,0]),increments=[inc])
    x,y,z=dx[6:9]; G=np.eye(n); G[6:9,6:9]-=.5*np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    np.testing.assert_allclose(out.P_diag[-1],np.diag(G@P@G.T))
    assert out.inc_applied == 1


@pytest.mark.parametrize('at_end',[False,True])
def test_loose_gnss_conditions_live_clone_before_closure(monkeypatch,at_end):
    calls=[]
    original=T.LooselyCoupledEKF._update
    def capture(self,fix,p,v,q,bg,ba,P,clone=None):
        before=None if clone is None else clone[0].copy()
        out=original(self,fix,p,v,q,bg,ba,P,clone)
        if clone is not None:
            calls.append((before,clone[0].copy(),out[0].copy()))
        return out
    monkeypatch.setattr(T.LooselyCoupledEKF,'_update',capture)
    inc=T.WindowIncrement(0.,1.,np.zeros(3),np.eye(3),np.eye(3))
    fix=T.GpsFix(t=1. if at_end else .5,pos_ned=np.array([1.,0,0]),pos_std=np.ones(3))
    result=T.LooselyCoupledEKF(gate_chi2=None).run(np.array([0.,.5,1.]),
        np.zeros((3,3)),np.tile([0,0,-9.80665],(3,1)),[fix],
        q0=np.array([1.,0,0,0]),increments=[inc])
    assert len(calls)==1 and calls[0][1][0] > calls[0][0][0]
    assert result.inc_applied==1


def test_no_clone_update_arithmetic_retains_legacy_formulas():
    P=joint_fixture(15)[:15,:15]; H=np.eye(15)[:3]; r=np.array([.3,-.2,.1])
    S=H@P@H.T+np.eye(3)
    K=P@H.T@np.linalg.inv(S); dx=K@r
    legacy=(np.eye(15)-K@H)@P; legacy=.5*(legacy+legacy.T)
    out=T.LooselyCoupledEKF._apply(H,S,r,np.zeros(3),np.zeros(3),np.array([1.,0,0,0]),np.zeros(3),np.zeros(3),P)
    np.testing.assert_array_equal(out[-1],legacy)
    np.testing.assert_array_equal(out[0],dx[:3])
    h=H[0]; ss=float(h@P@h)+.5; gain=P@h/ss
    A=np.eye(15)-np.outer(gain,h)
    legacy=A@P@A.T+np.outer(gain,gain)*(ss-float(h@P@h)); legacy=.5*(legacy+legacy.T)
    dx,post=TC.TightlyCoupledEKF._kalman_scalar(h,ss,.3,P)
    np.testing.assert_array_equal(post,legacy)
    np.testing.assert_array_equal(dx,gain*.3)
