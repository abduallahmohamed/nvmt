"""Optional reproducible per-start score cache for diagnostic reevaluation.

Caches scored arrays/scalars, never model transcripts or optimizer decisions. The
key includes generator/estimator/scorer source, actual estimator class+configuration,
cell/initialization inputs, seed, duration and numerical runtime versions. Labels
alone cannot authorize reuse. No full trajectory covariance is retained on disk.
"""
from pathlib import Path
from functools import lru_cache
import dataclasses
import hashlib
import inspect
import json
import os
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[4]
CODE=ROOT/'book/code'


def _json(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,tuple):return list(value)
    raise TypeError(type(value).__name__)


@lru_cache(maxsize=1)
def source_versions():
    paths=[CODE/'ch10/10_init_sweep.py',CODE/'ch12/case/case_core.py',Path(__file__),
           CODE/'ch13/loop/mechanisms.py',CODE/'ch13/autotune_objective.py',
           CODE/'sim/tracker.py',CODE/'sim/attitude.py',CODE/'sim/metrics.py']
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def identity(core,cell,seed,arm,duration_s):
    estimator=core.ARMS[arm].factory(cell)
    # Configuration from the actual instance (includes subclass-specific fields).
    config=vars(estimator).copy()
    cls=type(estimator)
    payload={'version':'full-pv-score-v2','sources':source_versions(),
             'estimator_class':cls.__module__+'.'+cls.__qualname__,
             'class_source_sha256':hashlib.sha256(Path(inspect.getfile(cls)).read_bytes()).hexdigest(),
             'estimator_config':config,'cell':dataclasses.asdict(cell),'seed':int(seed),
             'duration_s':float(duration_s),'initialization':'case_core.run_cell_seed and imported Ch10 formulas',
             'data_truth_noise':'deterministic simulate_tracker_scenario at the stated seed/duration; source hashes above',
             'python':sys.version.split()[0],'numpy':np.__version__}
    raw=json.dumps(payload,sort_keys=True,default=_json,separators=(',',':'))
    return hashlib.sha256(raw.encode()).hexdigest(),payload


def run(core,cell,seed,arm,duration_s):
    directory=os.environ.get('NVMT_EVALUATION_CACHE')
    if not directory:
        return core.run_cell_seed(cell,seed,arm,duration_s)
    key,payload=identity(core,cell,seed,arm,duration_s)
    path=Path(directory)/(key+'.npz')
    if path.exists():
        with np.load(path,allow_pickle=False) as z:
            assert json.loads(z['cache_identity_json'].item())==json.loads(json.dumps(payload,default=_json))
            return {k:z[k].item() if z[k].ndim==0 else z[k].copy() for k in z.files if k!='cache_identity_json'}
    # Exact same generated data may serve multiple cells. The filter only reads it.
    if not getattr(core.M._synthetic,'_evaluation_cached',False):
        f=lru_cache(maxsize=16)(core.M._synthetic);f._evaluation_cached=True;core.M._synthetic=f
    full=core.run_cell_seed(cell,seed,arm,duration_s)
    score={k:v for k,v in full.items() if not k.startswith('_') or k in ('_t','_nees6','_inflation_times')}
    score['cache_identity_json']=json.dumps(payload,sort_keys=True,default=_json)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.stem+f'.{os.getpid()}.tmp.npz')
    np.savez_compressed(temp,**score);os.replace(temp,path)
    score.pop('cache_identity_json')
    return score
