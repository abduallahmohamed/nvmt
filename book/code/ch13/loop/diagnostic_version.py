"""Explicit revised-scoring manifest; never rewrites an original frozen cycle.

A diagnostic reevaluation is a new evaluation of existing candidate configurations,
not a replay of the original agent decision. Original freeze verification remains
strict and its result is recorded. A separate manifest pins the revised scorer and
candidate records, and must verify both before and after evaluation.
"""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import scipy
HERE=Path(__file__).resolve().parent;CODE=HERE.parents[1];ROOT=CODE.parent.parent
sys.path.insert(0,str(CODE/'ch12/case'))
import evaluation_cache
import freeze
VERSION='full_marginal_v2'
GATE_FILE='06_gate_full_marginal_v2.json'
HOLDOUT_FILE='holdout_gate_full_marginal_v2.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_manifest(manifest):
    if 'manifest_sha256' in manifest:
        payload={k:v for k,v in manifest.items() if k!='manifest_sha256'}
        actual=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        if actual!=manifest['manifest_sha256']:
            raise RuntimeError('revised evaluation manifest digest changed')
    for path,digest in manifest['artifacts'].items():
        p=Path(path) if Path(path).is_absolute() else ROOT/path
        if not p.exists() or sha(p)!=digest:
            raise RuntimeError(f'revised evaluation manifest changed: {path}')
    return True


def begin(kind,inputs,cycle=None):
    files=[ROOT/p for p in evaluation_cache.source_versions()]
    files += [Path(__file__),HERE/'gate.py',HERE/'validate.py',HERE.parent/'graders/gate_spec_v1.yaml']
    files += list(map(Path,inputs))
    old_status=None
    if cycle:
        original=freeze.freeze_path(cycle)
        files.append(original)
        old=json.loads(original.read_text())
        spec=old['artifacts']['gate_spec']
        if sha(ROOT/spec['path'])!=spec['sha256']:
            raise RuntimeError('original gate thresholds changed; diagnostic reevaluation requires unchanged thresholds')
        try:freeze.verify(cycle);old_status={'passes_current_sources':True}
        except freeze.FreezeError as exc:
            old_status={'passes_current_sources':False,'reason':str(exc),
                        'interpretation':'Original freeze remains historical and is not claimed valid for this revised scorer.'}
    artifacts={str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}
    manifest={'evaluation_version':VERSION,'kind':kind,'cycle':cycle,
              'meaning':'Reevaluation of existing candidate configurations under revised full-marginal scorer; not replayed original agent decisions.',
              'original_freeze_verification':old_status,'artifacts':artifacts,
              'python':sys.version.split()[0],'numpy':np.__version__,'scipy':scipy.__version__}
    manifest['manifest_sha256']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    verify_manifest(manifest)
    return manifest
