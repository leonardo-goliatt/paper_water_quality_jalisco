"""Frozen numerical regression checks; never auto-update reference values."""
import sys, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from pipeline.paths import TABLE, RUN, output
from pipeline.contract import read_official, sha256
from pipeline.modeling import PROBES

def main():
    expected=json.loads((Path(__file__).parent/'golden_reference.json').read_text())
    df=read_official(TABLE)
    per=pd.read_csv(RUN/'final/ablation_macro.csv')
    justice=json.loads((RUN/'out07/justice_checks.json').read_text())
    checks=[]
    def compare(name,got,want,tol=0):
        checks.append(dict(metric=name,actual=float(got),expected=float(want),atol=tol,passed=bool(np.isclose(got,want,atol=tol,rtol=0))))
    compare('rows',len(df),expected['rows'])
    compare('missing_outcome',df.y.isna().sum(),expected['missing_outcome'])
    for name,cols in PROBES.items():
        compare(name,(df.y.notna()&df[cols].notna().all(axis=1)).sum(),expected['eligible'][name])
    rain=df[df.y.notna()&df.ph.between(0,14)&df.precip_api30.notna()]
    compare('rain_n',len(rain),expected['rain_n'])
    raw_auc=np.mean([roc_auc_score(g.y,g.precip_api30) for _,g in rain.groupby('body')])
    compare('raw API30 macro AUC',raw_auc,expected['rain_auc'],expected['rain_atol'])
    for row in expected['macro']:
        keys=['probe','scenario','model','config']
        mask=np.logical_and.reduce([per[k].eq(row[k]) for k in keys])
        if mask.sum()!=1: raise RuntimeError(f'Golden cell missing/duplicate: {row}')
        compare('|'.join(row[k] for k in keys+[ 'metric']),per.loc[mask,row['metric']].iloc[0],row['value'],row['atol'])
    for key,item in expected['placebo'].items():
        compare('justice '+key,justice[key],item['value'],item['atol'])
    check=all(x['passed'] for x in checks)
    doc={'status':'PASS' if check else 'FAIL','canonical_sha256':sha256(TABLE),
         'reference_table_byte_match':sha256(TABLE)==expected['canonical_reference_sha256'],'checks':checks}
    p=output('validation')/'golden_results.json';p.write_text(json.dumps(doc,indent=2)+'\n')
    print(pd.DataFrame(checks).to_string(index=False))
    if not check: raise SystemExit('Golden regression mismatch; inspect before approving a new reference.')
if __name__=='__main__': main()
