#!/usr/bin/env python3
"""Disclose existing methods scoring populations without re-scoring or rerunning.

Original scientific-emission and runtime-reconciliation records are preserved.
This separate record identifies the current metadata sources and input cache.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np


def population_definition(n_epochs):
    return (f"Each draw has {n_epochs} input measurement epochs. EKF accuracy and NEES "
            f"score {n_epochs} states; each fixed-lag, batch, and incremental arm scores "
            f"{n_epochs+1} nodes, including the latent initial node and first measurement "
            "state sharing the start timestamp. Accuracy and NEES pooling include this "
            "extra startup weight. These are not matched measurement-epoch scoring "
            "populations. Information horizons and runtime conditions are separate differences.")


NEES_DEFINITION = (
    "Position+velocity 6-dof NEES: ensemble mean across independent draws at each "
    "scored node, then descriptive mean over the arm's correlated scored-node sequence. "
    "Each error uses its own same-state/epoch full6x6 marginal. Retired states exclude "
    "the newly arrived unsolved observation. Smoother populations retain one extra "
    "latent startup node per draw; see scoring_population. Per-run series are published.")


def reconcile(stem):
    root=Path(__file__).resolve().parents[2]
    path=root/'book/figures/data'/f'{stem}.npz';side=path.with_suffix('.prov.json')
    with np.load(path,allow_pickle=False) as z:arrays={k:z[k] for k in z.files}
    before={k:v.copy() for k,v in arrays.items() if v.dtype.kind not in 'USO'}
    meta=json.loads(side.read_text());original=meta['diagnostic_refresh'].copy()
    runtime=meta['metadata_reconciliation'].copy();runtime_note=meta['definitions']['runtime_conditions']
    n=int(arrays['n_epochs']);draws=int(arrays['n_draws'])
    counts={a:int(arrays[a+'_nees_runs'].shape[1]) for a in
            ('ekf','smoother_w5','smoother_w15','smoother_w30','batch','incremental')}
    assert counts['ekf']==n and all(v==n+1 for a,v in counts.items() if a!='ekf')
    definitions=json.loads(str(arrays['definitions']))
    definitions.update(scoring_population=population_definition(n),nees_ensemble_mean=NEES_DEFINITION)
    arrays['definitions']=json.dumps(definitions)
    arrays['span']=str(arrays['span']).replace('one-hertz epochs.','one-hertz measurement epochs.')
    meta['definitions']=definitions;meta['span']=str(arrays['span'])
    sources=[Path(__file__),Path(__file__).with_name('09_methods.py')]
    meta['population_metadata_reconciliation']={
        'kind':'metadata-only; scoring populations, reductions, runtime and numeric arrays unchanged',
        'input_cache_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'measurement_epochs_per_draw':n,'draws':draws,'scored_nodes_per_draw':counts,
        'numeric_arrays_preserved':len(before),
        'original_emission_status':'diagnostic_refresh retains the original emission source snapshot; its producer hash is historical after this metadata-only source edit',
        'working_tree_sources':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    np.savez_compressed(path,**arrays)
    with np.load(path,allow_pickle=False) as z:
        for k,v in before.items():np.testing.assert_array_equal(z[k],v)
    assert meta['diagnostic_refresh']==original and meta['metadata_reconciliation']==runtime
    assert definitions['runtime_conditions']==runtime_note
    side.write_text(json.dumps(meta,indent=2)+'\n')
    print(f'{stem}: {len(before)} numeric arrays identical; scored nodes {counts}; original/runtime provenance preserved')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache',required=True,choices=('09_methods','09_methods_fast'))
    reconcile(ap.parse_args().cache)
