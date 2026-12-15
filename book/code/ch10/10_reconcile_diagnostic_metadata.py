#!/usr/bin/env python3
"""Reconcile duplicate Ch10 diagnostic metadata after a narrow diagnostic refresh.

No experiment runs and every numerical array must remain bit-identical. This
separate metadata producer leaves the frozen scientific evaluator source unchanged.
"""
from pathlib import Path
import hashlib,json,numpy as np

HERE=Path(__file__).resolve().parent
DATA=HERE.parents[1]/'figures/data'


def reconcile(path):
    with np.load(path,allow_pickle=False) as z: arrays={k:z[k] for k in z.files}
    numerical={k:v.copy() for k,v in arrays.items() if v.dtype.kind not in 'USO'}
    original=hashlib.sha256(path.read_bytes()).hexdigest()
    text=str(arrays['how_to_read'])
    prefix=text.split('(4) THE BAND-EXCURSION LADDER')[0]
    arrays['how_to_read']=prefix+(
        '(4) The excursion ladder uses ensemble-then-time means over its stated windows. '
        'The current six-state NEES uses the full position-velocity covariance marginal. '
        'Read correlations with their stated transient window and trust arm; they are '
        'associations, not identification of a causal mechanism. Current named keys and '
        'the generated nees_excursion_cause text supersede historical diagonal results.')
    meta_path=path.with_suffix('.prov.json');meta=json.loads(meta_path.read_text())
    meta.setdefault('notes',{})['nees_excursion_cause']=str(arrays['nees_excursion_cause'])
    meta['how_to_read']=str(arrays['how_to_read'])
    meta['metadata_reconciliation']={
        'producer':str(Path(__file__).relative_to(HERE.parents[2])),
        'producer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'input_cache_sha256':original,'numerical_arrays':'bit-identical; no experiment rerun',
        'changes':['notes.nees_excursion_cause','how_to_read (embedded and sidecar)']}
    np.savez_compressed(path,**arrays)
    with np.load(path,allow_pickle=False) as z:
        for k,v in numerical.items():np.testing.assert_array_equal(z[k],v)
    meta_path.write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':
    for suffix in ('','_fast'):reconcile(DATA/f'10_init_sweep{suffix}.npz')
