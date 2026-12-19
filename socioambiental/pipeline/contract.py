"""Canonical observation table: strict semantic validation and byte identity.

CSV's physical dtypes are inferred upon reload; the schema records logical
types of all columns, and numerical model features are explicitly enforced.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

VERSION = "1.0"
KEY = ["body", "station", "date"]
THRESHOLD = 10000
BODIES = {"cajititlan", "zapotlan", "santiago", "zula_lerma", "verde"}

class ContractError(ValueError):
    """A scientific input is not the documented canonical dataset."""

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def sidecar(path):
    return Path(str(path)+".contract.json")

def required_numeric():
    from pipeline.modeling import LAYERS, PROBES
    return set().union(*LAYERS.values(), *PROBES.values(), {
        "row_id", "lat", "lon", "cf", "y", "temp", "ph", "do", "ec", "turb",
        "population_5km", "imn_5km", "vulnerability_5km",
        "marginalization_adjusted_population_weight_5km",
        "soc_locality_area_buffer5km_imn_popweighted",
        "precip_sum_1d", "precip_sum_14d", "precip_sum_90d",
        "precip_max_7d", "precip_max_30d",
    })

def validate(df):
    required = set(KEY) | required_numeric() | {"ph_out_of_domain","imn_5km_source","population_5km_source"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ContractError(f"Missing required columns: {missing}")
    if not df.columns.is_unique or df.empty:
        raise ContractError("Duplicate columns or empty table")
    if df[KEY].isna().any().any() or df.duplicated(KEY).any():
        raise ContractError("Missing or duplicate (body, station, date) key")
    if not set(df.body).issubset(BODIES) or df.station.astype(str).str.strip().eq("").any():
        raise ContractError("Unknown body or empty station")
    dates = pd.to_datetime(df.date, errors="coerce")
    if dates.isna().any() or (dates != dates.dt.normalize()).any():
        raise ContractError("Invalid or non-daily date")
    for col in sorted(required_numeric()):
        v = pd.to_numeric(df[col], errors="coerce")
        if (df[col].notna() & v.isna()).any() or np.isinf(v).any():
            raise ContractError(f"Non-numeric or infinite values in {col}")
        df[col] = v
    if not np.array_equal(df.row_id.to_numpy(), np.arange(len(df))):
        raise ContractError("row_id must be contiguous in canonical CSV order")
    if not df.lat.between(-90,90).all() or not df.lon.between(-180,180).all():
        raise ContractError("Missing/out-of-range coordinates")
    y = (df.cf > THRESHOLD).astype(float).where(df.cf.notna())
    if not np.array_equal(df.y.to_numpy(), y.to_numpy(), equal_nan=True):
        raise ContractError("Outcome inconsistent: cf missing -> y missing; otherwise y = cf > 10000")
    if (df.cf.dropna()<0).any() or not df.ph.dropna().between(0,14).all():
        raise ContractError("Invalid cf or pH")
    for name, cond in [("do",df.do.dropna()>=0),("ec",df.ec.dropna()>0),("turb",df.turb.dropna()>=0)]:
        if not cond.all():
            raise ContractError(f"Invalid sensor domain: {name}")
    if not np.allclose(df.ec_log,np.log10(df.ec),equal_nan=True) or not np.allclose(df.turb_log1p,np.log1p(df.turb),equal_nan=True):
        raise ContractError("Sensor transforms do not match corrected raw values")
    imn=df.soc_locality_area_buffer5km_imn_popweighted
    if not imn.dropna().between(0,1).all() or not np.allclose(df.imn_5km,imn,equal_nan=True) or not np.allclose(df.vulnerability_5km,1-imn,equal_nan=True):
        raise ContractError("Vulnerability must be 1 - single-source locality-area IMN")
    if not df.loc[imn.notna(),"imn_5km_source"].eq("locality_area").all():
        raise ContractError("Unexpected IMN source")
    df["date"]=dates
    return df

def _read(path):
    return pd.read_csv(path, low_memory=False, dtype={"station":str,"body":str}, parse_dates=["date"])

def logical_types(df):
    out={}
    for col in df:
        if col=="date": t="date"
        elif pd.api.types.is_bool_dtype(df[col]): t="boolean"
        elif pd.api.types.is_numeric_dtype(df[col]): t="number"
        else: t="string"
        out[col]=t
    return out

def write_official(df, path):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    validate(df)
    tmp=path.with_suffix(".tmp")
    df.to_csv(tmp,index=False,date_format="%Y-%m-%d")
    tmp.replace(path)
    stored=validate(_read(path))
    from pipeline.modeling import PROBES
    info={"schema_version":VERSION,"sha256":sha256(path),"key":KEY,"rows":len(stored),
          "columns":list(stored.columns),"logical_types":logical_types(stored),
          "outcome_threshold_strict_gt":THRESHOLD,"missing_outcome":int(stored.y.isna().sum()),
          "eligible":{p:int((stored.y.notna() & stored[c].notna().all(axis=1)).sum()) for p,c in PROBES.items()}}
    sidecar(path).write_text(json.dumps(info,indent=2,ensure_ascii=False)+"\n")
    return info

def read_official(path):
    path=Path(path)
    if not path.is_file() or not sidecar(path).is_file():
        raise ContractError(f"Official table or contract missing: {path}. Run integration first (run_all.py --only integrate).")
    info=json.loads(sidecar(path).read_text())
    if info.get("schema_version")!=VERSION or info.get("sha256")!=sha256(path):
        raise ContractError(f"Contract version/hash mismatch: {path}. Rebuild via integration; do not edit the CSV manually.")
    df=validate(_read(path))
    if info["columns"]!=list(df.columns) or info["rows"]!=len(df) or info["logical_types"]!=logical_types(df):
        raise ContractError(f"Schema/type/row count mismatch: {path}")
    return df

def write_oof(df,path,table):
    path=Path(path); df.to_csv(path,index=False,date_format="%Y-%m-%d")
    sidecar(path).write_text(json.dumps({"schema_version":VERSION,"sha256":sha256(path),"table_sha256":sha256(table)},indent=2)+"\n")
    read_oof(path,table)

def read_oof(path,table):
    path=Path(path); canonical=read_official(table)
    if not path.exists() or not sidecar(path).exists():
        raise ContractError(f"Missing OOF/contract: {path}; run ablation first")
    info=json.loads(sidecar(path).read_text())
    if info.get("schema_version")!=VERSION or info.get("sha256")!=sha256(path) or info.get("table_sha256")!=sha256(table):
        raise ContractError("OOF hash mismatch or predictions refer to a different official table")
    pred=_read(path)
    keys=["row_id","probe","scenario","config","model"]
    if pred.duplicated(keys).any() or not pred.p.between(0,1).all():
        raise ContractError("Duplicate OOF predictions or invalid probabilities")
    ref=canonical.set_index("row_id").loc[pred.row_id]
    for col in ["y","station","body","date"]:
        if not (pred[col].to_numpy()==ref[col].to_numpy()).all():
            raise ContractError(f"OOF disagrees with official table: {col}")
    for col in ["vulnerability_5km","population_5km","marginalization_adjusted_population_weight_5km"]:
        if not np.allclose(pred[col].to_numpy(),ref[col].to_numpy(),equal_nan=True):
            raise ContractError(f"OOF disagrees with official table: {col}")
    return pred
