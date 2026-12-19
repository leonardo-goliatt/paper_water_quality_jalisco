#!/usr/bin/env python3
"""Run one immutable socioenvironmental analysis, or explicitly acquire sources."""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
from pipeline.stages import STAGES, ACQUISITION, PROFILES, plan

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile',choices=PROFILES,default='core')
    ap.add_argument('--only',choices=STAGES,help='run a stage and all upstream dependencies in a NEW run')
    ap.add_argument('--list',action='store_true')
    ap.add_argument('--dry-run',action='store_true')
    ap.add_argument('--run-id',default=None,help='unique directory under socioambiental/runs/')
    ap.add_argument('--jobs',type=int,default=2)
    ap.add_argument('--allow-network',action='store_true',help='permit acquisition/basemap HTTP')
    ap.add_argument('--refresh-sources',action='store_true',help='acquire profile only; force remote refresh')
    ap.add_argument('--snapshot-backed-up',action='store_true',help='required with --refresh-sources: confirm the current source snapshot is copied elsewhere')
    ap.add_argument('--quick',action='store_true',help='reduce bootstrap repetitions for smoke testing; NOT manuscript results')
    a=ap.parse_args()
    if a.jobs<1:ap.error('--jobs must be positive')
    if a.only and a.profile=='acquire':ap.error('--only and acquire cannot be combined')
    if a.refresh_sources and a.profile!='acquire':ap.error('--refresh-sources is acquisition-only')
    if a.refresh_sources and not a.snapshot_backed_up:ap.error('--refresh-sources overwrites the frozen source snapshot in place. Copy the snapshot first, then pass --snapshot-backed-up to confirm.')
    if a.list:
        for n,s in STAGES.items(): print(f'{n:22} <- {", ".join(s.deps) or "-"}  : {s.script}')
        for n,p in ACQUISITION.items():print(f'acquire:{n:16} {p}')
        return
    stages=list(ACQUISITION) if a.profile=='acquire' else plan([a.only] if a.only else PROFILES[a.profile])
    if a.dry_run:
        for n in stages:print(n,ACQUISITION[n] if a.profile=='acquire' else STAGES[n].script)
        return
    if a.profile=='acquire' and not a.allow_network: ap.error('Acquisition may access external services: explicitly pass --allow-network')
    if a.run_id and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}',a.run_id):ap.error('Invalid run id')
    run=ROOT/'runs'/(a.run_id or dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    if run.exists():ap.error(f'Run already exists; choose a new run id: {run}')
    run.mkdir(parents=True)
    env=os.environ.copy()
    env.update(JALISCO_RUN_DIR=str(run),JALISCO_JOBS=str(a.jobs),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
        MKL_NUM_THREADS='1',PYTHONHASHSEED='0',MPLBACKEND='Agg',JALISCO_ALLOW_NETWORK='1' if a.allow_network else '0')
    os.environ.update({k:env[k] for k in ['JALISCO_JOBS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','PYTHONHASHSEED']})
    from pipeline import provenance as prov
    mpath=run/'manifest.json'
    manifest=prov.initial(a.profile,stages,vars(a));manifest['run_id']=run.name
    manifest['publication_eligible']=False
    manifest['source_snapshot_status']='historical cached feature tables; verify provider dates, QC and completeness before publication'
    manifest['run_mode']='smoke' if a.quick else 'standard'
    prov.save(manifest,mpath)
    registry=[]
    def registry_save():
        with (run/'artifact_registry.csv').open('w',newline='',encoding='utf-8') as f:
            cols=['artifact','stage','category','script','command','input_paths','sha256','bytes','run_id']
            w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(registry)
    try:
        for n in stages:
            acquiring=a.profile=='acquire'
            stage=None if acquiring else STAGES[n]
            rel=ACQUISITION[n] if acquiring else stage.script
            script=ROOT/rel
            if not script.is_file():raise FileNotFoundError(f'Missing stage script: {script}')
            cmd=[sys.executable,str(script)]
            if acquiring and a.refresh_sources:cmd+=['--force']
            if a.quick and not acquiring:
                if n in ('baselines','transfer','rain','rain_seasonality','turbidity_same_rows'): cmd+=['--B','5']
                if n=='block_importance':cmd+=['--B','5','--repeats','2']
            before={str(p.relative_to(run)):prov.sha256(p) for p in run.rglob('*') if p.is_file() and p.suffix not in ('.log',) and p.name not in ('manifest.json','artifact_registry.csv')}
            parents=[] if acquiring else [o for d in stage.deps for o in STAGES[d].outputs]
            actual_inputs=list(parents)
            if not acquiring:
                if n=='integrate':actual_inputs+=prov.INPUTS
                elif n not in ('professional_map','heatmap'):actual_inputs+=['final/analytic_table_all_layers.csv','final/analytic_table_all_layers.csv.contract.json']
                if n in ('justice','frontier'):actual_inputs+=['final/oof_predictions_selected_configs.csv','final/oof_predictions_selected_configs.csv.contract.json']
                if n=='vulnerability':actual_inputs+=['social/stations_social.csv']
                if n=='aliases':actual_inputs+=['stations_inventory.csv']
                if n=='station_map':actual_inputs+=['social/stations_social.csv']
                if n=='golden':actual_inputs+=['final/ablation_macro.csv','tests/golden_reference.json']
                actual_inputs+=list(stage.extra_inputs)
            actual_inputs=list(dict.fromkeys(actual_inputs))
            log=run/f'{n}.log'
            entry={'name':n,'script':rel,'script_sha256':prov.sha256(script),'command':cmd,
                   'started_utc':prov.now(),'status':'running','inputs':actual_inputs,'log':log.name}
            manifest['stages'].append(entry);prov.save(manifest,mpath)
            print(f'[{n}] {rel}  (log: {log})',flush=True)
            with log.open('w',encoding='utf-8') as f:
                process=subprocess.run(cmd,cwd=ROOT.parent,env=env,stdout=f,stderr=subprocess.STDOUT)
            if process.returncode:
                entry.update(status='failed',returncode=process.returncode)
                raise RuntimeError(f'{n} failed (exit {process.returncode}). See {log}')
            if stage:
                absent=[o for o in stage.outputs if not (run/o).is_file()]
                if absent:raise RuntimeError(f'{n}: expected outputs missing: {absent}')
                generated=[prov.file_entry(p,run) for p in sorted(run.rglob('*')) if p.is_file() and p.suffix!='.log'
                           and p.name not in ('manifest.json','artifact_registry.csv') and before.get(str(p.relative_to(run)))!=prov.sha256(p)]
                declared=set(stage.outputs)
                undeclared=[o['path'] for o in generated if o['path'] not in declared]
                if undeclared:raise RuntimeError(f'{n}: undeclared outputs written: {undeclared}. Declare them in pipeline/stages.py and MANUSCRIPT_REGISTRY.csv, or remove the write.')
                prior={row['artifact'] for row in registry}
                overwritten=[o['path'] for o in generated if o['path'] in prior]
                if overwritten:raise RuntimeError(f'{n}: outputs overwrite artifacts from an earlier stage: {overwritten}')
                for o in generated:
                    registry.append(dict(artifact=o['path'],stage=n,category=stage.category,script=rel,
                      command=f'JALISCO_RUN_DIR=socioambiental/runs/{run.name} python socioambiental/{rel} '+
                      ' '.join(cmd[2:]),input_paths=json.dumps(actual_inputs),sha256=o['sha256'],bytes=o['bytes'],run_id=run.name))
                entry['outputs']=generated;registry_save()
            else:
                entry['source_tables_after_stage']=prov.inputs(require=False,include_caches=False)
                status_files={'pressure':ROOT/'pressure/extraction_summary.json',
                              'soil_nightlights':ROOT/'pressure/soil_nightlights_summary.json'}
                sf=status_files.get(n)
                if sf is not None and sf.is_file():
                    layers=json.loads(sf.read_text()).get('layers',{})
                    failed=[k for k,v in layers.items() if isinstance(v,dict) and not v.get('ok')]
                    entry['layer_status']={k:bool(v.get('ok')) for k,v in layers.items() if isinstance(v,dict)}
                    if failed:raise RuntimeError(f'{n}: mandatory layers failed: {failed}. See {sf}')
            entry.update(status='complete',ended_utc=prov.now(),returncode=0);prov.save(manifest,mpath)
        manifest['inputs_after']=prov.inputs(require=a.profile!='acquire',include_caches=True)
        if a.profile!='acquire':
            source_before={x['path']:x.get('sha256') for x in manifest['inputs'] if '/cache/' not in x['path']}
            source_after={x['path']:x.get('sha256') for x in manifest['inputs_after'] if '/cache/' not in x['path']}
            if source_before!=source_after:raise RuntimeError('Input snapshot changed during an analysis run')
        else:manifest['source_metadata_after']=prov.source_records()
        manifest['status']='complete'
        # No automatic declaration of manuscript-readiness: scientific sign-off is separate.
        if (run/'validation/golden_results.json').exists():
            manifest['golden_status']=json.loads((run/'validation/golden_results.json').read_text())['status']
    except BaseException as exc:
        manifest['status']='failed';manifest['error']=str(exc)
        if manifest['stages'] and manifest['stages'][-1]['status']=='running':
            manifest['stages'][-1]['status']='failed'
        raise
    finally:
        manifest['ended_utc']=prov.now();prov.save(manifest,mpath);registry_save()
    print(f'Done: {run}',flush=True)
if __name__=='__main__':main()
