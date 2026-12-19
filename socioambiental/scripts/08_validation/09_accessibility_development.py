#!/usr/bin/env python3
"""Accessibility and territorial-development correlations at sampled locations.

Unit of analysis: the 48 distinct sampled coordinates in the analytic table,
one row per coordinate, so repeated campaigns do not inflate n. Spearman
correlations of candidate accessibility/development variables against social
vulnerability V = 1 - IMN (CONAPO locality-area, population-weighted, 5 km)
and exposed population in 5 km. Distances are Euclidean nearest-feature
distances from the sampling point in the OSM extract; a missing distance
means no feature was found for that coordinate in the extract, so distance
correlations are conditional on the feature being found. These are
descriptive territorial associations, with no causal reading. Inputs: official table from integration. Universe: 48 distinct sampled coordinates. Outputs: correlation and redundancy tables plus meta JSON inside the run directory.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import spearmanr


VARIABLES = [
    ("Distance to hospitals", "inf_hospital_nearest_m", "accessibility"),
    ("Distance to health facilities", "inf_health_nearest_m", "accessibility"),
    ("Distance to schools", "inf_school_nearest_m", "accessibility"),
    ("Distance to public transport", "inf_public_transport_nearest_m", "accessibility"),
    ("Distance to railway stations", "inf_railway_station_nearest_m", "accessibility"),
    ("Distance to mining (OSM)", "inf_mining_nearest_m", "anthropic pressure"),
    ("Distance to mining concessions (SEMARNAT)", "prs_mining_concession_nearest_km", "anthropic pressure"),
    ("Night lights VIIRS 2023, mean 5 km", "prs_viirs_2023_mean_5km", "territorial development"),
    ("Road density, 3 km", "inf_road_density_km_km2_3000m", "territorial development"),
    ("Urban land-use fraction, 3 km", "inf_urban_landuse_area_fraction_3000m", "territorial development"),
]

REDUNDANCY = [
    ("population_5km", "Population 5 km"),
    ("prs_viirs_2023_mean_5km", "VIIRS 2023 mean 5 km"),
    ("inf_public_transport_nearest_m", "Distance to public transport"),
    ("inf_road_density_km_km2_3000m", "Road density 3 km"),
    ("inf_urban_landuse_area_fraction_3000m", "Urban fraction 3 km"),
    ("vulnerability_5km", "Vulnerability V"),
]


def spearman(x, y):
    m = x.notna() & y.notna()
    if m.sum() < 8:
        return np.nan, int(m.sum())
    return float(spearmanr(x[m], y[m]).statistic), int(m.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=str(TABLE))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = Path(args.out) if args.out else output("accessibility_development"); out.mkdir(parents=True, exist_ok=True)

    d = read_official(args.table)
    u = d.drop_duplicates(["lat", "lon"]).copy()
    u["vulnerability_5km"] = 1 - u["soc_locality_area_buffer5km_imn_popweighted"]
    assert len(u) == 48, f"expected 48 sampled coordinates, got {len(u)}"

    rows = []
    for label, col, dimension in VARIABLES:
        x = pd.to_numeric(u[col], errors="coerce")
        r_v, n_v = spearman(x, u["vulnerability_5km"])
        r_p, n_p = spearman(x, u["population_5km"])
        rows.append(dict(variable=label, column=col, dimension=dimension,
                         n_locations=int(x.notna().sum()),
                         spearman_vulnerability=r_v, n_vulnerability=n_v,
                         spearman_population=r_p, n_population=n_p))
    corr = pd.DataFrame(rows)
    corr.to_csv(out / "accessibility_development_correlations.csv", index=False)
    print(corr.to_string(index=False))

    red = []
    for i, (c1, l1) in enumerate(REDUNDANCY):
        for c2, l2 in REDUNDANCY[i + 1:]:
            r, n = spearman(pd.to_numeric(u[c1], errors="coerce"),
                            pd.to_numeric(u[c2], errors="coerce"))
            red.append(dict(variable_a=l1, variable_b=l2, spearman=r, n=n))
    red = pd.DataFrame(red)
    red.to_csv(out / "urbanization_redundancy_spearman.csv", index=False)
    print(red.to_string(index=False))

    meta = dict(
        n_sampled_coordinates=int(len(u)),
        vulnerability="V = 1 - soc_locality_area_buffer5km_imn_popweighted (CONAPO IMN 2020, locality-area, population-weighted, 5 km)",
        population="population_5km (AGEB areal, fallback locality-area areal, fallback locality centroid; positive values only)",
        distance_note="Euclidean nearest-feature distance from the sampling point in the OSM extract; missing means no feature found for that coordinate, correlations conditional on found features",
        reading="Descriptive territorial associations at 48 locations; no causal interpretation. Mining proximity is anthropic pressure conditional on hydrological connectivity, outside social vulnerability. Service access should ideally be road-network travel time from exposed communities.",
    )
    (out / "accessibility_development_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False))
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
