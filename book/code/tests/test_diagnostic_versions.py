"""Revised scoring cannot overwrite historical gate/optimizer artifacts."""
import importlib.util,json,sys
from pathlib import Path
import pytest

CODE=Path(__file__).resolve().parents[1]


def module(stem):
    path=CODE/'ch13'/f'{stem}.py'
    spec=importlib.util.spec_from_file_location('test_version_'+stem,path)
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
    return m


def test_cycle_revised_gate_verifies_manifest_and_preserves_original(monkeypatch):
    m=module('13_gate_cycle');original=m.CYCLES/'w1-001/06_gate.json'
    before=original.read_bytes();writes={}
    monkeypatch.setattr(m.VAL,'run_arm',lambda *a,**k:object())
    monkeypatch.setattr(m.VAL,'check_baseline',lambda r:{'matches':True})
    monkeypatch.setattr(m.GATE,'evaluate',lambda *a:{'verdict':'FAIL','n_gates_failed':1,'failed':[],'per_segment':{},'rollback':True})
    monkeypatch.setattr(Path,'write_text',lambda p,s,**kw:writes.__setitem__(str(p),s))
    assert m.main(['--cycle','w1-001','--diagnostic-version','full_marginal_v2'])==0
    assert original.read_bytes()==before
    assert set(writes)=={str(original.with_name(m.DV.GATE_FILE))}
    out=json.loads(next(iter(writes.values())))
    assert out['evaluation_version']=='full_marginal_v2'
    assert out['evaluation_manifest']['original_freeze_verification']['passes_current_sources'] is False
    assert all(v['verdict']=='FAIL' for v in out['verdicts'].values())
    assert m.DV.verify_manifest(out['evaluation_manifest'])


def test_tuner_revised_gate_pins_original_thresholds_and_search(monkeypatch):
    m=module('13_autotune_gate');before=m.OUT.read_bytes();writes={}
    monkeypatch.setattr(m.VAL,'run_arm',lambda *a,**k:object())
    monkeypatch.setattr(m.GATE,'evaluate',lambda *a:{'verdict':'FAIL','n_gates_failed':1})
    monkeypatch.setattr(Path,'write_text',lambda p,s,**kw:writes.__setitem__(str(p),s))
    assert m.main(['--diagnostic-version','full_marginal_v2'])==0
    assert m.OUT.read_bytes()==before
    assert set(writes)=={str(m.CKPT/m.DV.HOLDOUT_FILE)}
    out=json.loads(next(iter(writes.values())))
    manifest=out['evaluation_manifest']
    assert manifest['cycle']=='w1-001'
    assert all(f'book/code/ch13/autotune/{a}.jsonl' in manifest['artifacts'] for a in ('process_only','with_p0','process_only_wide'))
    assert 'book/code/ch13/13_autotune_gate.py' in manifest['artifacts']
    assert m.DV.verify_manifest(manifest)


def test_legacy_cycle_still_refuses_changed_freeze():
    m=module('13_gate_cycle')
    with pytest.raises(m.FREEZE.FreezeError):m.main(['--cycle','w1-001'])


def _comparison_fixture(m,tmp_path,monkeypatch):
    import hashlib
    monkeypatch.setattr(m,'CYCLES',tmp_path)
    records={};inputs={};paths={}
    for cycle in ('left','right'):
        directory=tmp_path/cycle;directory.mkdir()
        source=directory/'input.txt';source.write_text('unchanged scientific input')
        manifest={'artifacts':{str(source):m.DV.sha(source)}}
        manifest['manifest_sha256']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
        record={'evaluation_version':m.DV.VERSION,'evaluation_manifest':manifest,
                'verdicts':{'candidate':{'signature':'shared','family':'example','params':{},
                    'verdict':'FAIL','n_gates_failed':1}}}
        path=directory/m.DV.GATE_FILE;path.write_text(json.dumps(record))
        records[cycle]=record;inputs[cycle]=source;paths[cycle]=path
    return records,inputs,paths


@pytest.mark.parametrize('mode',['new_record','cross_check_only'])
@pytest.mark.parametrize('tamper',['left_payload','right_record','left_source','right_source'])
def test_revised_cross_check_rejects_changed_comparison_input(tmp_path,monkeypatch,mode,tamper):
    m=module('13_gate_cycle');records,inputs,paths=_comparison_fixture(m,tmp_path,monkeypatch)
    identities=m._identities;changed=False
    def mutate(*args):
        nonlocal changed
        if not changed:
            changed=True
            if tamper=='left_payload':
                if mode=='new_record':records['left']['verdicts']['candidate']['verdict']='PASS'
                else:
                    r=json.loads(paths['left'].read_text());r['unexpected_mutation']=True
                    paths['left'].write_text(json.dumps(r))
            elif tamper=='right_record':
                r=json.loads(paths['right'].read_text());r['unexpected_mutation']=True
                paths['right'].write_text(json.dumps(r))
            else:inputs[tamper.split('_')[0]].write_text('tampered scientific input')
        return identities(*args)
    monkeypatch.setattr(m,'_identities',mutate)
    with pytest.raises(RuntimeError,match='changed'):
        if mode=='new_record':
            m._cross_check(records['left'],'left','right',m.DV.GATE_FILE)
        else:
            m.main(['--cycle','left','--cross-check','right','--cross-check-only',
                    '--diagnostic-version',m.DV.VERSION])
    assert 'cross_check' not in json.loads(paths['left'].read_text())


def test_revised_cross_check_only_checks_both_manifests_and_pins_records(tmp_path,monkeypatch):
    m=module('13_gate_cycle');records,inputs,paths=_comparison_fixture(m,tmp_path,monkeypatch)
    hashes={k:m.DV.sha(p) for k,p in paths.items()}
    assert m.main(['--cycle','left','--cross-check','right','--cross-check-only',
                    '--diagnostic-version',m.DV.VERSION])==0
    artifact=paths['left'].with_name(f'07_cross_check_{m.DV.VERSION}__right.json')
    out=json.loads(artifact.read_text());p=out['cross_check']['provenance']
    assert out['cross_check']['all_agree'] is True
    assert {k:m.DV.sha(path) for k,path in paths.items()}==hashes
    assert p['local']['record_sha256']==hashes['left']
    assert p['other']['record_sha256']==hashes['right']
    assert m.DV.verify_manifest(p['local']['evaluation_manifest'])
    assert m.DV.verify_manifest(p['other']['evaluation_manifest'])
    inputs['right'].write_text('changed before the next comparison')
    before=paths['left'].read_bytes()
    with pytest.raises(RuntimeError,match='manifest changed'):
        m.main(['--cycle','left','--cross-check','right','--cross-check-only',
                '--diagnostic-version',m.DV.VERSION])
    assert paths['left'].read_bytes()==before


def test_revised_manifest_digest_cannot_be_silently_rewritten(tmp_path,monkeypatch):
    m=module('13_gate_cycle');records,inputs,paths=_comparison_fixture(m,tmp_path,monkeypatch)
    manifest=records['right']['evaluation_manifest']
    inputs['right'].write_text('different scientific input')
    manifest['artifacts'][str(inputs['right'])]=m.DV.sha(inputs['right'])
    with pytest.raises(RuntimeError,match='manifest digest changed'):m.DV.verify_manifest(manifest)


def test_separate_cross_check_artifact_does_not_invalidate_a_dependent_record(tmp_path,monkeypatch):
    import hashlib
    m=module('13_gate_cycle');records,inputs,paths=_comparison_fixture(m,tmp_path,monkeypatch)
    # Normal right-cycle evaluation may have pinned the earlier left-cycle record.
    # Adding an annotation inside left afterward would invalidate right's manifest.
    manifest=records['right']['evaluation_manifest']
    manifest['artifacts'][str(paths['left'])]=m.DV.sha(paths['left'])
    manifest.pop('manifest_sha256')
    manifest['manifest_sha256']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    paths['right'].write_text(json.dumps(records['right']))
    before={k:p.read_bytes() for k,p in paths.items()}
    assert m.DV.verify_manifest(manifest)
    m.main(['--cycle','left','--cross-check','right','--cross-check-only',
            '--diagnostic-version',m.DV.VERSION])
    assert {k:p.read_bytes() for k,p in paths.items()}==before
    assert m.DV.verify_manifest(manifest)
    result=json.loads(paths['left'].with_name(f'07_cross_check_{m.DV.VERSION}__right.json').read_text())
    assert result['cross_check']['all_agree'] is True
