"""Hash-based provenance for each run. No invented external access dates."""
import datetime as dt
import importlib.metadata as md
import json
import os
import platform
import subprocess
from pathlib import Path
from pipeline.contract import sha256
from pipeline.paths import ROOT, REPO

INPUTS=[
    "stations_inventory.csv","analytic_table_climate.csv","era5/analytic_table_era5.csv",
    "landscape/analytic_table_landscape.csv","social/stations_social.csv",
    "infrastructure_terrain/station_features.csv","pressure/station_pressure_features.csv",
    "pressure/station_soil_nightlights.csv",
]
SOURCE_META=[
    "climate_ablation_results.json","era5/era5_ablation_results.json","landscape/landscape_results.json",
    "social/source_manifest.json","social/social_summary.json","pressure/extraction_summary.json",
    "pressure/soil_nightlights_summary.json","pressure/inventario-fontes.csv","infrastructure_terrain/metadata.json",
]
SEEDS={"main_estimators":42,"baseline_bootstrap":7,"transfer_bootstrap":20261219,
       "block_permutation_bootstrap":42,"rain_bootstrap":42,"justice_placebo":3,"sensor_rf_hgb":42}

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def file_entry(path,base=ROOT):
    path=Path(path)
    return {"path":str(path.relative_to(base)) if path.is_relative_to(base) else str(path),
            "sha256":sha256(path),"bytes":path.stat().st_size}

def git(*args):
    try:
        return subprocess.check_output(["git","-C",str(REPO),*args],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        return None

def source_records():
    records=[]
    for rel in SOURCE_META:
        p=ROOT/rel
        if not p.is_file():
            records.append({"path":rel,"status":"metadata_missing","source_access_at":None});continue
        entry=file_entry(p); entry["status"]="present"; entry["local_verified_at"]=now()
        entry["source_access_at"]=None  # historical external retrieval is not today's local read
        if p.suffix==".json":
            doc=json.loads(p.read_text())
            entry["metadata"]=doc  # preserve provider URLs, timestamps and raw hashes if recorded
            if isinstance(doc,dict):
                entry["source_access_at"]=doc.get("accessed_at") or doc.get("retrieved_at") or doc.get("downloaded_at")
                entry["metadata_generated_at"]=doc.get("generated_utc")
        records.append(entry)
    return records

def inputs(require=True,include_caches=False):
    res=[]
    for rel in INPUTS:
        p=ROOT/rel
        if not p.is_file():
            if require: raise FileNotFoundError(f"Missing frozen source table: {p}. Restore original repository data, or explicitly acquire.")
            res.append({"path":rel,"status":"missing"});continue
        res.append(file_entry(p))
    # Original water data, cache used by rainfall scan, optional maps. Raw cache metadata
    # is preserved in source_records even where historical raw files aren't present.
    for p in sorted((REPO/"data"/"raw").glob("*_amb_tidy.csv")):
        res.append(file_entry(p,REPO))
    if include_caches:
        for sub,pattern in [("nasa_power_cache","power_*.json"),("professional_map/cache","*")]:
            for p in sorted((ROOT/sub).glob(pattern)):
                if p.is_file(): res.append(file_entry(p))
    return res

def code_entries():
    files=[ROOT/"run_all.py",ROOT/"requirements.txt",ROOT/"requirements-acquisition.txt",ROOT/".python-version"]
    files+=list((ROOT/"pipeline").glob("*.py"))+list((ROOT/"scripts").rglob("*.py"))+list((ROOT/"tests").glob("*.py"))+list((ROOT/"tests").glob("*.json"))
    return [file_entry(p) for p in sorted(files) if p.is_file()]

def initial(profile,stages,args):
    return {"schema_version":"1.0","started_utc":now(),"status":"running",
            "reference_commit":"4b7b2f0a329fa88d318460b21390fe8d9e90e439",
            "git_commit":git("rev-parse","HEAD"),"git_status_socioambiental":git("status","--porcelain","--","socioambiental"),
            "cwd":str(REPO),"profile":profile,"selected_stages":stages,"arguments":args,
            "python":platform.python_version(),"platform":platform.platform(),
            "packages":dict(sorted((d.metadata["Name"],d.version) for d in md.distributions() if d.metadata["Name"])),
            "seeds":SEEDS,"threads":{k:os.environ.get(k) for k in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","JALISCO_JOBS","PYTHONHASHSEED"]},
            "inputs":inputs(require=profile!="acquire",include_caches=True),
            "source_metadata":source_records(),"code":code_entries(),"stages":[]}

def save(doc,path):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc,indent=2,default=str,ensure_ascii=False)+"\n")
    tmp.replace(path)
