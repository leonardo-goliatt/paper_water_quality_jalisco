#!/usr/bin/env python3
"""Entry point: python run_experiments.py --data-dir data/raw --out-dir results."""
from pathlib import Path
import argparse
import json
import platform
import sys
import time
import os
# Limit BLAS oversubscription; users can override before starting process.
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ.setdefault(name,"1")
import hashlib
import numpy as np
import pandas as pd
import scipy
import sklearn
import matplotlib
from waterml import __version__
from waterml.data import read_data
from waterml.experiments import run_validation,regimes
from waterml.adaptation import run_adaptation
from waterml.budget import run_budget,run_adapted_budget

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir",type=Path,default=Path("data/raw"))
    parser.add_argument("--out-dir",type=Path,default=Path("results"))
    parser.add_argument("--config",type=Path,default=Path("configs/article.json"))
    parser.add_argument("--report-only",action="store_true",help="Rebuild report/figures from saved outputs")
    a=parser.parse_args()
    out=a.out_dir
    if a.report_only:
        from waterml.reporting import build_report
        cfg=json.loads((out/"config_used.json").read_text(encoding="utf-8"))
        build_report(out,cfg)
        return
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is nonempty. Use a fresh directory or --report-only.")
    if a.data_dir.resolve()==out.resolve():
        raise ValueError("Use a separate output directory")
    out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(a.config.read_text(encoding="utf-8"))
    (out/"config_used.json").write_text(json.dumps(cfg,indent=2,ensure_ascii=False),encoding="utf-8")
    versions={"python":sys.version,"platform":platform.platform(),"waterml":__version__,
              "numpy":np.__version__,"pandas":pd.__version__,"scipy":scipy.__version__,
              "sklearn":sklearn.__version__,"matplotlib":matplotlib.__version__}
    root=Path(__file__).resolve().parent
    versions["source_sha256"]={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [root/"run_experiments.py",*sorted((root/"waterml").glob("*.py"))]}
    start=time.time()
    data=read_data(a.data_dir,out)
    print(f"Eligible cases: {len(data)}, bodies: {data.body.nunique()}, stations: {data.station.nunique()}",flush=True)
    pred=run_validation(data,cfg,out)
    regimes(data,cfg,out)
    run_adaptation(data,cfg,out)
    run_budget(pred,cfg,out)
    if (out/"adaptation_predictions.csv.gz").exists():
        run_adapted_budget(pd.read_csv(out/"adaptation_predictions.csv.gz"),cfg,out)
    from waterml.reporting import build_report
    build_report(out,cfg)
    versions["elapsed_seconds"]=round(time.time()-start,2)
    (out/"run_metadata.json").write_text(json.dumps(versions,indent=2,ensure_ascii=False),encoding="utf-8")
    print(f"Done: {out.resolve()}",flush=True)
if __name__=="__main__": main()
