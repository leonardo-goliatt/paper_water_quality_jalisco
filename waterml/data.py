"""Read supplied Jalisco data. No imputation, silent winsorising or fabricated units."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

FILES = {
    "santiago": "santi_amb_tidy.csv", "zula_lerma": "lerma_amb_tidy.csv",
    "verde": "verde_amb_tidy.csv", "zapotlan": "zapo_amb_tidy.csv",
    "cajititlan": "caji_amb_tidy.csv",
}
COLS = {"Temperatura": "temperature", "pH": "ph", "Oxígeno disuelto": "do",
        "Conductividad": "ec", "Turbiedad": "turbidity", "Coliformes fecales": "cf",
        "fecha": "date", "est": "site_code"}
CORE4 = ["temperature", "ph", "do", "ec"]
CORE = CORE4 + ["turbidity"]
NAMES = {"santiago":"Santiago", "zula_lerma":"Zula–Lerma", "verde":"Verde",
         "zapotlan":"Zapotlán", "cajititlan":"Cajititlán"}
 
def read_data(path, output):
    """Return complete five-sensor cases; preserve audit of rejected observations."""
    frames, manifest, invalid = [], [], []
    audit = []
    path, output = Path(path), Path(output)
    output.mkdir(parents=True, exist_ok=True)
    required = set(list(COLS.keys())[:4] + ["Coliformes fecales", "fecha", "est"])
    for body, fn in FILES.items():
        file = path / fn
        if not file.exists():
            if body != "cajititlan":
                raise FileNotFoundError(f"Required input absent: {file}")
            continue
        raw = pd.read_csv(file, encoding="utf-8-sig")
        if not required <= set(raw.columns):
            raise ValueError(f"{fn}: missing columns {required-set(raw.columns)}")
        manifest.append(dict(body=body, file=fn, sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                             bytes=file.stat().st_size, rows=len(raw)))
        d = raw.rename(columns=COLS)[[v for k,v in COLS.items() if k in raw.columns]].copy()
        if "turbidity" not in d:
            d["turbidity"] = np.nan
        d["body"] = body
        d["source_row"] = raw.index + 2
        d["date"] = pd.to_datetime(d.date, errors="coerce").dt.normalize()
        d["site_code"] = d.site_code.astype("string").str.strip()
        d["station"] = body + ":" + d.site_code
        for col in CORE + ["cf"]:
            original = d[col].copy()
            d[col] = pd.to_numeric(d[col], errors="coerce")
            bad = original.notna() & (d[col].isna() | ~np.isfinite(d[col]))
            for i in d.index[bad]:
                invalid.append(dict(body=body,source_row=d.source_row[i],variable=col,
                                    value=original[i],reason="non_numeric_or_nonfinite"))
            d.loc[~np.isfinite(d[col]), col] = np.nan
        # Conservative, prespecified physical/data-validity checks. Unusual but possible
        # values are retained and must be assessed against original records.
        checks = {"ph": ~d.ph.between(0,14), "ec": d.ec<=0, "do": d.do<0,
                  "turbidity": d.turbidity<0, "cf": d.cf<=0}
        for col,bad in checks.items():
            bad &= d[col].notna()
            for i in d.index[bad]:
                invalid.append(dict(body=body,source_row=d.source_row[i],variable=col,
                                    value=d[col][i],reason="outside_prespecified_domain"))
            d.loc[bad,col]=np.nan
        dup = d.duplicated(["station","date"],keep=False) & d.date.notna() & d.station.notna()
        if dup.any():
            d.loc[dup].to_csv(output/f"duplicates_{body}.csv",index=False)
            raise ValueError(f"{fn}: duplicate station-date keys; adjudicate using original records")
        d["used_core"] = d[CORE+["cf","date","station"]].notna().all(axis=1)
        d["used_core4"] = d[CORE4+["cf","date","station"]].notna().all(axis=1)
        d["used_turbidity"] = d.used_core
        for col in CORE+["cf"]:
            v = d[col]
            audit.append(dict(body=body,variable=col,n_original=len(d),n_valid=v.count(),
                              n_missing=v.isna().sum(),minimum=v.min() if v.count() else np.nan,
                              median=v.median() if v.count() else np.nan,maximum=v.max() if v.count() else np.nan,n_distinct=v.nunique(),
                              mode_fraction=v.value_counts(normalize=True).iloc[0] if v.count() else np.nan))
        frames.append(d)
    full=pd.concat(frames,ignore_index=True)
    full["campaign"] = full.date.dt.to_period("M").astype(str)
    full["case_id"]=full.station+"|"+full.date.dt.strftime("%Y-%m-%d")
    cleaned=full.loc[full.used_core].sort_values(["date","station"]).reset_index(drop=True)
    counts=[]
    for body,g in full.groupby("body"):
        a=g[g.used_core]
        counts.append(dict(body=body,n_raw=len(g),n_core=len(a),n_core4=int(g.used_core4.sum()),n_turbidity=int(g.used_turbidity.sum()),
                           stations_raw=g.station.nunique(),stations_core=a.station.nunique(),
                           date_first=g.date.min(),date_last=g.date.max(),
                           cf_median=a.cf.median(),fraction_gt_1000=(a.cf>1000).astype(float).where(a.cf.notna()).mean(),
                           fraction_gt_10000=(a.cf>10000).astype(float).where(a.cf.notna()).mean()))
    pd.DataFrame(manifest).to_csv(output/"input_manifest.csv",index=False)
    pd.DataFrame(audit).to_csv(output/"variable_audit.csv",index=False)
    pd.DataFrame(invalid,columns=["body","source_row","variable","value","reason"]).to_csv(output/"flagged_values.csv",index=False)
    pd.DataFrame(counts).to_csv(output/"sample_flow.csv",index=False)
    full[["body","station","date","source_row","used_core4","used_core","used_turbidity"]].to_csv(output/"eligibility.csv",index=False)
    if cleaned.empty:
        raise ValueError("No eligible samples")
    return cleaned

def feature_matrix(d, features):
    x=d[features].to_numpy(float).copy()
    # Transform only predeclared positive/right-skewed sensor measurements.
    for i,f in enumerate(features):
        if f=="ec": x[:,i]=np.log10(x[:,i])
        if f=="turbidity": x[:,i]=np.log1p(x[:,i])
    return x

def exceedance(cf, threshold=10000):
    """1 above threshold, 0 at or below, NaN when fecal coliforms are missing."""
    cf = pd.to_numeric(pd.Series(cf), errors="coerce")
    return (cf > threshold).astype(float).where(cf.notna())

def vulnerability_from_imn(imn):
    """CONAPO IMN near 0 = greater marginalization; vulnerability V = 1 - IMN."""
    return 1 - pd.to_numeric(pd.Series(imn), errors="coerce")

def population_fallback(sources):
    """First covered population source; stored zero without coverage is missing.

    sources: iterable of (values, covered_or_None, label). Returns values, labels.
    """
    values = None; labels = None
    for vals, covered, label in sources:
        v = pd.to_numeric(pd.Series(vals), errors="coerce")
        if values is None:
            values = pd.Series(np.nan, index=v.index, dtype=float)
            labels = pd.Series(pd.NA, index=v.index, dtype="string")
        valid = v.notna() & (pd.Series(covered, index=v.index).fillna(False).astype(bool) if covered is not None else v > 0)
        take = values.isna() & valid
        values.loc[take] = v.loc[take]; labels.loc[take] = label
    return values, labels

def valid_ph(ph):
    """Physical pH domain mask: True only for observed pH in [0, 14].

    A stored value such as 848 is outside the domain and must never enter a
    probe model; eligibility requires this mask in addition to completeness.
    """
    return pd.to_numeric(pd.Series(ph), errors="coerce").between(0, 14)

def vulnerability_single_source(imn_by_source, source="locality_area"):
    """V = 1 - IMN from one CONAPO source only, never a cross-source fallback.

    AGEB and locality IMN are different indices (different indicators,
    universes and grade cutoffs), so mixing them by fallback puts every
    no-AGEB station at the top of V by scale construction. The default
    single source is locality-area IMN, available for all 50 inventory
    coordinates in the 5 km buffer. Stations missing the chosen source stay
    missing (NaN) instead of borrowing another scale.

    imn_by_source: mapping source label -> IMN values.
    Returns (vulnerability, source_labels) as Series aligned to the input.
    """
    if source not in imn_by_source:
        raise KeyError(f"single-source IMN {source!r} not provided")
    imn = pd.to_numeric(pd.Series(imn_by_source[source]), errors="coerce")
    labels = pd.Series(pd.NA, index=imn.index, dtype="string")
    labels.loc[imn.notna()] = source
    return 1 - imn, labels
