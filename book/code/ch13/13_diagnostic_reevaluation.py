#!/usr/bin/env python3
"""Precompute only existing scientific starts for full-marginal reevaluation.

--plan prints deduplicated workload. --probe N measures N missing starts.
--workers N evaluates missing starts with bounded process parallelism. No proposal,
model training, transcript edit, or optimizer search is invoked.
"""
from pathlib import Path
import argparse, importlib.util, json, os, sys, time, shutil
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
HERE=Path(__file__).resolve().parent; CODE=HERE.parent
for p in [CODE,HERE,HERE/'loop',CODE/'ch12/case']:
    sys.path.insert(0,str(p))
import case_core as CC
import evaluation_cache as EC
import mechanisms as MECH


def module(stem):
    spec=importlib.util.spec_from_file_location('reeval_'+stem,HERE/(stem+'.py'))
    m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m


def configurations():
    definitions={a:{'kind':'book','arm':a} for a in ('baseline','fix_p0_floor','fix_adaptive')}
    cycle_mod=module('13_gate_cycle')
    for cycle in ('w1-001','s1-001'):
        for c in cycle_mod.distinct_candidates(cycle):
            name='existing__'+c['family']+'__'+json.dumps(c['params'],sort_keys=True,separators=(',',':'))
            definitions[name]={'kind':'loop','family':c['family'],'params':c['params']}
            CC.ARMS[name]=MECH.build_arm(c['family'],c['params'],name=name)
    auto=module('13_autotune_gate')
    for arm in ('process_only','with_p0','process_only_wide'):
        if (auto.CKPT/(arm+'.jsonl')).exists():
            w=auto.winner(arm);name='existing_tuner__'+arm
            definitions[name]={'kind':'tuner','params':w['params'],'source_arm':arm}
            CC.ARMS[name]=auto.arm_for(name,w['params'])
    return definitions, list(auto.OBJ.HOLDOUT_SEEDS)


def plan():
    definitions,holdout=configurations(); unique={}; requested=0
    for name,desc in definitions.items():
        durations=[180.,90.] if desc['kind']=='book' else [180.]
        for duration in durations:
            seeds=(CC.SEEDS[:2] if duration==90. else holdout if desc['kind']=='tuner' else CC.SEEDS)
            for ci,cell in enumerate(CC.CELLS):
                for seed in seeds:
                    key,payload=EC.identity(CC,cell,seed,name,duration)
                    requested+=1
                    unique.setdefault(key,{'key':key,'cell_index':ci,'seed':int(seed),'arm':name,'duration_s':duration})
    return {'version':'full-pv-score-v2','requested_starts':requested,'unique_starts':len(unique),
            'configurations':definitions,'source_versions':EC.source_versions(),'jobs':list(unique.values())}


def initialize():
    configurations()


def run_job(job):
    # Check at each independent start; atomic cache publication still protects
    # completed entries if unrelated host activity consumes the reserve mid-run.
    directory=Path(os.environ['NVMT_EVALUATION_CACHE'])
    if shutil.disk_usage(directory).free < 256*1024**2:
        raise OSError('Evaluation paused: less than 256 MiB shared-disk reserve')
    begin=time.perf_counter()
    result=CC.run_scored_cell_seed(CC.CELLS[job['cell_index']],job['seed'],job['arm'],job['duration_s'])
    return {'key':job['key'],'wall_s':time.perf_counter()-begin,
            'nees_min':float(CC.np.min(result['_nees6'])),'nees_max':float(CC.np.max(result['_nees6']))}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--plan',action='store_true')
    ap.add_argument('--probe',type=int,default=0);ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--manifest',type=Path,default=Path('/tmp/full-marginal-evaluation-plan.json'))
    args=ap.parse_args();p=plan();args.manifest.write_text(json.dumps(p,indent=2)+'\n')
    directory=Path(os.environ.get('NVMT_EVALUATION_CACHE','/tmp/full-marginal-evaluation-cache'))
    os.environ['NVMT_EVALUATION_CACHE']=str(directory)
    jobs=[j for j in p['jobs'] if not (directory/(j['key']+'.npz')).exists()]
    print(json.dumps({k:v for k,v in p.items() if k!='jobs'}),flush=True)
    print('Missing starts:',len(jobs),flush=True)
    if args.plan:return
    if args.probe:jobs=jobs[:args.probe]
    directory.mkdir(parents=True,exist_ok=True)
    # Conservative observed upper bound plus a shared-host reserve. This is a
    # storage guard, not part of any scientific input or score-cache identity.
    required=256*1024**2+len(jobs)*200_000
    if shutil.disk_usage(directory).free < required:
        raise OSError(f'Evaluation needs {required} free bytes including reserve')
    begin=time.perf_counter();results=[]
    if args.probe:
        results=[run_job(j) for j in jobs]
    else:
        with ProcessPoolExecutor(args.workers,mp_context=multiprocessing.get_context('spawn'),initializer=initialize) as pool:
            for i,r in enumerate(pool.map(run_job,jobs,chunksize=4),1):
                results.append(r)
                if i%25==0:print(f'{i}/{len(jobs)} completed in {time.perf_counter()-begin:.1f}s',flush=True)
    report={'n_starts':len(results),'wall_s':time.perf_counter()-begin,'results':results}
    args.manifest.with_suffix('.results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='results'}),flush=True)

if __name__=='__main__':main()
