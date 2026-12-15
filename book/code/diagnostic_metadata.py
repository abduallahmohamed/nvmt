"""Metadata-only reconciliation with exact preservation of every numerical array."""
from pathlib import Path
import hashlib,json,numpy as np


def refresh(producer,stem,overrides,definition_key='definitions'):
    producer=Path(producer).resolve();root=producer.parents[2]
    path=root/'book/figures/data'/f'{stem}.npz'
    with np.load(path,allow_pickle=False) as z:arrays={k:z[k] for k in z.files}
    numeric={k:v.copy() for k,v in arrays.items() if v.dtype.kind not in 'USO'}
    definitions=json.loads(str(arrays[definition_key]));definitions.update(overrides)
    arrays[definition_key]=json.dumps(definitions)
    meta_path=path.with_suffix('.prov.json');meta=json.loads(meta_path.read_text())
    meta['definitions']=definitions
    sources=[producer,Path(__file__),root/'book/code/sim/tracker.py',root/'book/code/sim/tight.py']
    meta['metadata_reconciliation']={'kind':'metadata-only; no scientific arrays regenerated',
        'input_cache_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'changed_definition_keys':list(overrides),
        'working_tree_sources':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    np.savez_compressed(path,**arrays)
    with np.load(path,allow_pickle=False) as z:
        for k,v in numeric.items():np.testing.assert_array_equal(z[k],v)
    meta_path.write_text(json.dumps(meta,indent=2)+'\n')
    print(f'{stem}: metadata reconciled; {len(numeric)} numerical arrays identical')
