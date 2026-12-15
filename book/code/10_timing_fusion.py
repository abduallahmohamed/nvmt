#!/usr/bin/env python3
"""Reproduce the timing chapter: python3 book/code/10_timing_fusion.py.

NVMT_FAST=1 uses a 30 s real clip and one runtime repeat; full uses 180 s and
three repeats. NVMT_DATA_DIR redirects outputs, never the committed source data.
Always computes before publishing; no existence-only self-comparison.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hashlib
import json
import os
import subprocess
# Stabilize measured serial numeric work before NumPy/BLAS is imported.
for _key in ['OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'OMP_NUM_THREADS']:
    os.environ.setdefault(_key, '1')
import numpy as np
from sim.cache import DATA_DIR, require_span
from timing.core import scalar_witness
from timing.experiments import run_linear, run_uliss, SEED

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'book/figures/data/06_uliss_track_real.npz'
FAST = os.environ.get('NVMT_FAST', '0') == '1'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def publish(name, arrays, kind, sources):
    name += '_fast' if FAST else ''
    require_span(name, arrays)
    for key in ['definitions_json', 'how_to_read_json']:
        assert isinstance(arrays[key], str)
        json.loads(arrays[key])
    dependencies = [Path(__file__), *sorted((ROOT/'book/code/timing').glob('*.py')),
                    ROOT/'book/code/sim/tracker.py', ROOT/'book/code/sim/attitude.py']
    git = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    meta = dict(script='book/code/10_timing_fusion.py', git_commit=git,
                working_tree_sources={str(p.relative_to(ROOT)):digest(p) for p in dependencies},
                seed=SEED, fast=FAST, span=arrays['span'],
                data_source={'kind':kind, 'sources':sources},
                cached_arrays=f'book/figures/data/{name}.npz',
                definitions=json.loads(arrays['definitions_json']),
                how_to_read=json.loads(arrays['how_to_read_json']))
    if 'error_summary_m' in arrays:
        meta['headline_numbers'] = {str(arm): dict(zip(arrays['metric_names'].tolist(), row.tolist()))
                                   for arm, row in zip(arrays['arm_names'], arrays['error_summary_m'])}
    arrays['provenance_json'] = json.dumps(meta)
    np.savez_compressed(DATA_DIR/f'{name}.npz', **arrays)
    (DATA_DIR/f'{name}.prov.json').write_text(json.dumps(meta, indent=2)+'\n')
    print(f'Published {DATA_DIR/name}.npz', flush=True)


def main():
    scalar = scalar_witness()
    scalar.update(span='Analytical current/past scalar witness, prior [[5,4],[4,4]] m^2, past observation R=1 m^2 and innovation=1 m.',
                  definitions_json=json.dumps({'ordering':'current, past', 'marginal':'Retains current mean and variance; information Schur agrees.', 'conditional':'Assumes past known exactly, hence smaller variance.'}),
                  how_to_read_json=json.dumps({'kind':'Analytical arithmetic; not measured sensor performance.'}))
    publish('10_timing_scalar', scalar, 'analytical', [])
    linear = run_linear(3. if FAST else 6.)
    publish('10_timing_linear', linear, 'synthetic', [{'model':'linear Gaussian [p,v]', 'seed':SEED}])
    real = run_uliss(SOURCE, 30. if FAST else 180., 1 if FAST else 3)
    source_meta = json.loads(SOURCE.with_suffix('.prov.json').read_text())
    publish('10_timing_uliss', real, 'mixed', [{'dataset':'ULISS', 'record':'S1/TEST_01',
             'doi':'10.57745/ZCBIIB', 'version':'Fu et al. 2023, prepared parent cache',
             'license':'Etalab Open License 2.0', 'cache':str(SOURCE.relative_to(ROOT)),
             'sha256':digest(SOURCE), 'parent_provenance':source_meta},
             {'synthetic_component':'GNSS transport delivery schedule only; original sensor values and epochs preserved'}])
    print(json.dumps({str(a): dict(zip(real['metric_names'].tolist(), row.tolist()))
                      for a,row in zip(real['arm_names'], real['error_summary_m'])}, indent=2))

if __name__ == '__main__':
    main()
