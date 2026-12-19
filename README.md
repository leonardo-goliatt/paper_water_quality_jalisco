# Antecedent hydroclimatic context improves low-cost probe nowcasting transfer for fecal contamination in Jalisco, Mexico

Working title, narrowed after the 19/12/2026 audit: antecedent hydroclimatic context improves transfer of a low-cost probe nowcast to a new water body; the probe adds little over antecedent context, and vulnerability-weighted ranking of a fixed laboratory budget mostly reallocates capture mechanically: a permuted-vulnerability placebo gains almost as much in the high tercile, so equity enters as a minimum-coverage constraint and audit metric, conditionally on within-body allocation and a single-source vulnerability measure. Audit package: `socioambiental/audit/`.

Research repository for a retrospective study of fecal contamination nowcasting with a low-cost multiparameter probe, antecedent hydroclimatic and landscape context, and vulnerability-weighted allocation of a fixed laboratory budget across five water bodies in Jalisco, Mexico: Laguna de Cajititlan, Laguna de Zapotlan, Rio Santiago, Rio Verde and Rio Zula-Lerma.

The central question: with a short laboratory budget, where should sampling happen first to detect fecal contamination without leaving vulnerable communities invisible?

This is a research prototype. It supports sampling prioritization and triage. Laboratory confirmation remains required for regulatory and public-health decisions.

## Data

- 3,981 environmental records, 50 unique station coordinates, 2009 to 2024, collected in same-date campaigns: 890 water-body and date combinations.
- Target: fecal coliforms above 10,000 MPN/100 mL, with sensitivity at 1,000 MPN/100 mL and log10 concentration.
- Fecal coliforms are observed in 3,906 of 3,981 records; 75 missing outcomes stay missing and never become negatives. Prevalence above 10,000 among observed outcomes separates regimes: Cajititlan 17.8%, Zapotlan 16.6%, Rio Verde 26.4%, Rio Zula-Lerma 73.6%, Rio Santiago 77.1%. Eligible cases in the socio-environmental table after pH domain QC in [0, 14] (one stored pH of 848 excluded): probe4 3,647 and core5 3,169.
- Reference dataset: Camarena-Orozco et al. 2024, Limnological data from Jalisco (Mexico) main eastern basins, Zenodo, https://doi.org/10.5281/zenodo.13731121. The working files are bit-identical (MD5) to Zenodo record 13731121, version 1.1.0, published 07/09/2024, DOI 10.5281/zenodo.13731121, covering collections to February 2024. The license field still needs visual confirmation on the record page before submission; working assumption CC BY 4.0.
- Raw files live in `data/raw/`: `caji_amb_tidy.csv`, `caji_fito_tidy.csv`, `zapo_amb_tidy.csv`, `verde_amb_tidy.csv`, `lerma_amb_tidy.csv`, `santi_amb_tidy.csv`, `sitios.csv`, `unidades.csv`.

## Experiment 1: core5 probe nowcasting

Objective: test whether five cheap probe variables, temperature, pH, dissolved oxygen, electrical conductivity and turbidity, order fecal exceedance in a new water body and in a new water body in the future. Rio Verde leaves the primary analysis because turbidity is absent there. Primary base: 3,169 complete cases, 4 water bodies, 44 stations. Ablations on the same cases: core4 without dissolved oxygen, core4, and core5. Validation covers random, station-out, campaign-out, temporal, leave-one-body-out and leave-one-body-out in the future. Campaigns stay whole in local recalibration to avoid leaking the hydrological state of the same date.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 run_experiments.py --data-dir data/raw --out-dir results --config configs/article.json
python3 validate_results.py --results results
```

Expected first line: `Eligible cases: 3169, bodies: 4, stations: 44`. Outputs land in `results/` with tables, JSON summaries and validation checks. A smoke run uses `configs/smoke.json` and a separate output directory.

## Experiment 2: cheap sensor subsets

Objective: find the minimum field set. All subsets of the five probe variables are compared under leave-one-body-out and combined spatial and temporal transfer. Finding: pH, dissolved oxygen and turbidity form the minimum field set, logistic macro AUC 0.705 in a new body and 0.771 in a new body in the future for the fixed trio; nested subset selection gives 0.705 and 0.766, so the future fixed-trio number carries about 0.005 selection optimism. Core5 remains the recommended set because temperature and conductivity come almost free in a multiparameter probe and support quality control.

```bash
python3 run_cheap_sensors.py --data-dir data/raw --out results_cheap_sensors.csv
```

Output: `results_cheap_sensors.csv` with AUC, average precision, Brier score and capture at a 30% laboratory budget per subset and validation design.

## Experiment 3: paper figures from core5 results

Objective: regenerate the six diagnostic figures from saved results: sample and prevalence, transfer gap, cheap subsets, local adaptation, laboratory budget, calibration and log10 regression. These figures support analysis and supplement material. The four main article figures come from the socio-environmental pipeline below.

```bash
python3 make_paper_figures.py --results results --cheap results_cheap_sensors.csv --out paper_figures
```

Outputs: PNG and PDF figures, `figures_data.json` and English captions in `paper_figures/`.

## Experiment 4: socio-environmental context pipeline

Objective: test which context layers buy transfer to a new water body, and where social vulnerability belongs. Layers: NASA POWER antecedent climate, CONAPO and INEGI social vulnerability, ERA5-Land soil and weather, MODIS NDVI, EVI and land surface temperature with ESA WorldCover land cover, pressure layers from REPDA, PTAR, SIH, HydroRIVERS, SEMARNAT, SoilGrids and VIIRS night lights, and OpenStreetMap infrastructure with SRTM terrain. Corrected central result after the 19/12/2026 audit (pH QC, single-source vulnerability; see `socioambiental/audit/README.md`): probe4 HGB transfer AUC rises from 0.654 with the probe alone to 0.754 with dynamic context and landscape and 0.754 with the full reduced context; core5 from 0.664 to 0.726 and 0.751. Context over probe gains +0.100 (95% CI 0.074 to 0.125) in probe4 and +0.086 (0.054 to 0.121) in core5 by campaign-block bootstrap. The probe gain over full context is +0.026 and +0.028 in a new body and vanishes or reverses in the future scenario. More variables do not always improve generalization. The representation of the social and pressure variables, in the configurations and conditions tested, did not favour spatial transfer; this says nothing intrinsic about those domains. Vulnerability V = 1 - CONAPO locality-area IMN, single source for all 50 coordinates, since IMN near 0 means greater marginalization and AGEB and locality IMN scales must never mix. With alpha 0.75 on within-body percentile ranks, 75% predicted risk and 25% vulnerability, high-tertile capture rises from 0.323 to 0.419 in probe4 and 0.295 to 0.400 in core5 at a 30% budget, overall capture 0.411 to 0.413 and 0.397 to 0.406, while low-tertile capture falls. Alpha 0.50 displaces budget strongly and drops overall and low-tertile capture. Population times V is reported as a marginalization-adjusted population weight, a weight and not a count of vulnerable inhabitants. Stored zero population without census coverage is missing and falls back to the next source, with the source flagged.

Decisive baselines (scripts `socioambiental/06_baselines_block_bootstrap.py` and `socioambiental/07_justice_checks.py`, Leo local run preferred where values diverge, campaign-block bootstrap): probe plus dynamic context over probe alone gains AUC +0.080 in probe4 body_new (95% CI 0.066 to 0.097) and +0.056 in core5 (0.037 to 0.076), HGB. Antecedent rain API30 alone reaches AUC 0.658 against 0.666 for the five-sensor probe in core5, difference -0.008 (CI -0.044 to +0.036); in probe4 rain beats the probe by 0.068 (0.032 to 0.103). Probe logistic loses to rain_api30 in probe4 (-0.065) and ties in core5 (+0.004) in Leo run. Probe plus full context over context only crosses zero in AUC in most HGB comparisons, while normalized capture gains +0.105 in probe4 and +0.102 in core5: the probe helps capture at a fixed budget more than AUC. Turbidity alone is below chance in transfer (AUC 0.455 core5 body_new, 0.388 in the future scenario), a sign inversion across bodies. The pH, dissolved oxygen and turbidity trio reaches 0.694 and 0.775 in those scenarios. At monitored stations, station historical rate reaches AUC 0.804 and probe plus dynamic does not beat it (-0.039, CI -0.105 to +0.015). Normalized capture of probe plus dynamic HGB is 0.56 (CI 0.45 to 0.63) in core5 and 0.60 (0.46 to 0.70) in probe4, random 0, ceiling-normalized because raw capture 0.387 sits under a prevalence ceiling of 0.40 to 0.47.

Grouped permutation importance by block (script `socioambiental/08_block_permutation_importance.py`, no SHAP; joint block permutation in the held-out body, 10 repeats, campaign-block bootstrap B=200, full curated model): in body_new HGB, permuting antecedent rain drops macro AUC by 0.031 (95% CI 0.018 to 0.046) in probe4, followed by infrastructure and terrain 0.021 (0.006 to 0.038), ERA5 0.021 (0.013 to 0.027) and WorldCover 0.015 (0.010 to 0.021), while probe drops 0.006 (-0.013 to 0.025) and social and pressure are negative. In core5, WorldCover leads at 0.023 (0.014 to 0.033), infrastructure and terrain 0.019 (0.008 to 0.031), rain 0.017 (0.001 to 0.033) and probe 0.015 (0.001 to 0.031). Static blocks can act as a body fingerprint, so their importance is read with the ablation, never alone. Variable level inside rain and probe: turbidity, 7 and 14 day rain sums and dissolved oxygen lead; API30 alone is near zero once the other rain windows are present, since correlated windows share credit. Outputs in `socioambiental/block_importance/`.

Equity is mostly mechanical in the weighted score. Spearman correlations of V with outcome and predicted risk are -0.080 and -0.033 at row level, -0.022 and -0.007 at station level (core5, body_new, probe+dynamic, HGB); within bodies, Cajititlan +0.401, Rio Santiago -0.322, Rio Zula-Lerma -0.429. At alpha 0.75 the real high-tertile capture gain is +0.116 at overall cost -0.009, while permuted V within body gains +0.109 (95% CI 0.085 to 0.138, p=0.316 for placebo at least real). At alpha 0.50 real and placebo both gain about +0.290. A minimum coverage of 0.30 per tercile gives overall capture 0.387, high-tertile 0.465 and low-tertile 0.344, and is the defensible equity metric. The station index is driven by risk (Spearman rho 0.78 with the index) over vulnerability (rho 0.23); V ranges 0.05 to 0.21, 43 of 50 coordinates are Muy bajo marginalization, and seven of the top 10 index stations are in Rio Santiago, so the index partly encodes body identity. IMN orientation is validated: Muy bajo mean IMN 0.92, Muy alto 0.38. Station denominators: Cajititlan inventory 15 labels over 10 coordinates, 12 labels sampled; Zapotlan 14 coordinates, 12 sampled, LZ-10 and LZ-13 never sampled with imputed risk in the index.

![Socio-environmental water-justice heat map for Jalisco](socioambiental/heat_map/jalisco_socioenvironmental_water_justice_heat_map.png)

*Socio-environmental water-justice heat map for the five Jalisco water bodies. The continuous surface combines extrapolated fecal-contamination risk, exposed population, social vulnerability and monitoring deficit over a professional basemap. Hatching and the dashed contour mark composite uncertainty of at least 0.55, and station symbols identify the water bodies, with zooms for Laguna de Cajititlan and Laguna de Zapotlan. The surface is a sampling-prioritization hypothesis and must be read with its uncertainty.*

```bash
pip install -r socioambiental/requirements.txt
python3 socioambiental/run_all.py --list
python3 socioambiental/run_all.py
```

Requirements: pandas, numpy, scikit-learn, matplotlib, requests, rasterio, shapely, pyproj, pyshp, pillow, scipy, numexpr and bottleneck. Logistic regression uses `C=1` throughout.

### Pipeline steps

| Step | Script | Objective | Main outputs |
|---|---|---|---|
| `climate` | `socioambiental/01_nasa_power_climate_ablation.py` | Antecedent rainfall and weather lags strictly before each collection | `analytic_table_climate.csv`, ablation tables and JSON |
| `social` | `socioambiental/social/02_social_layer.py` | CONAPO marginalization and INEGI population, water and drainage in 1, 3, 5 and 10 km buffers | `stations_social.csv`, `social_summary.json`, source manifest |
| `era5` | `socioambiental/era5/02_era5_land_ablation.py` | ERA5-Land soil moisture and temperature, ERA5 rainfall, wind and ET0 lags | `analytic_table_era5.csv`, ablation tables |
| `landscape` | `socioambiental/landscape/02_modis_landcover_ablation.py` | MODIS NDVI, EVI and LST before collection, WorldCover fractions by buffer | `analytic_table_landscape.csv`, buffer time series |
| `pressure` | `socioambiental/pressure/01_extract_pressure_layers.py` | Discharges, abstractions, treatment plants, dams, rivers, mining, elevation | `station_pressure_all.csv`, source inventory |
| `soil_nightlights` | `socioambiental/pressure/02_extract_soil_nightlights.py` | SoilGrids properties and VIIRS night lights | soil and night-light station tables |
| `infrastructure` | `socioambiental/infrastructure_terrain/03_infrastructure_terrain.py` | OpenStreetMap access and services, SRTM slope and relief | `station_features.csv`, `features_by_clave.csv` |
| `final` | `socioambiental/final/04_final_socioenvironmental_ablation.py` | Joined table of 3,981 collections and 742 columns, ablations, justice audit, efficiency-equity frontier | `analytic_table_all_layers.csv`, `ablation_macro.csv`, `final_results.json`, frontier figure |
| `justice_map` | `socioambiental/justice_map/05_justice_index_map.py` | Socio-environmental water vulnerability index by station and its components | index maps, top 15 table, weight sensitivity |
| `professional_map` | `socioambiental/professional_map/06_professional_latlon_map.py` | Publication map with basemap, graticule, scale, north arrow and lake zooms | professional map PNG and PDF |
| `continuous_map` | `socioambiental/continuous_map/07_continuous_surface.py` | Context-only risk surface over 7,047 grid cells with composite uncertainty | continuous risk and uncertainty maps, grid CSV |
| `heat_map` | `socioambiental/heat_map/08_socioenvironmental_water_justice_heat_map.py` | Heat map combining risk, exposed population, vulnerability and monitoring deficit, hatching where uncertainty is at least 0.55 | heat map PNG and PDF, grid CSV |

Script numbering: prefixes inside pipeline subfolders mark the local stage of that layer, so `social/02`, `era5/02` and `landscape/02` run in parallel as layer builders, and `final/04`, `justice_map/05` and the map scripts `06` to `08` close the pipeline in `run_all.py` order. Top-level scripts in `socioambiental/` form the analysis sequence that reads the final analytic table: `01_nasa_power_climate_ablation.py` (also the `climate` pipeline step), `06_baselines_block_bootstrap.py`, `07_justice_checks.py`, `08_block_permutation_importance.py`, `09_rain_dose_response.py`, `10_rain_seasonality.py`, `11_turbidity_same_rows.py` and `12_accessibility_development_correlations.py`. The audit package keeps its own `01` to `05` sequence in `socioambiental/audit/`. Renumbered on 19/12/2026: accessibility correlations moved from `10_` to `12_`, removing a duplicate `10_` with rain seasonality; output folders keep their names.

Run a subset:

```bash
python3 socioambiental/run_all.py --only final
python3 socioambiental/run_all.py --from social
python3 socioambiental/run_all.py --from era5
python3 socioambiental/run_all.py --from justice_map
```

### Cache, skip and --force

Download steps, `climate`, `social`, `era5`, `landscape`, `pressure`, `soil_nightlights` and `infrastructure`, skip download and rebuild when their outputs already exist. Compact derived ERA5 and landscape tables are versioned, so a fresh clone runs without hitting Open-Meteo or Planetary Computer rate limits. Use `--force` to download again and bypass caches:

```bash
python3 socioambiental/run_all.py --force
python3 socioambiental/run_all.py --only pressure --force
```

A full local run ends with `Done.` after the heat map step. The final ablation runs 720 tasks. External APIs carry scientific and reproducibility risks, documented in the proposal: OpenStreetMap completeness varies between urban and rural areas, recent structural layers applied to 2009 to 2024 collections carry anachronism, and static context can act as a water-body fingerprint. Defenses: leave-one-body-out ablation, sensitivity without static layers, dated snapshots, saved queries, hashes and versioned derived tables.

## Socio-environmental water vulnerability index

Index = 100 x (0.35 risk + 0.25 exposed population within 5 km + 0.25 CONAPO and INEGI vulnerability + 0.15 monitoring deficit), with percentile components across 50 unique coordinates. Higher means worse. Socio-environmental water justice is the framing for allocation and audit. Top stations after the outcome and single-source corrections: AA-01 Rio Santiago 82.7, RS-04 71.0, RZ-01 70.0 (audit rerun; the outputs pushed at 595c0d1 report AA-01 79.8 and are preserved, see audit README divergence note). Weight sensitivity and per-water-body summaries are generated by the `justice_map` step. The 5 km circular buffer is a territorial exposure proxy. The next version calls for upstream contributing area and real water use.

## Main article figures

Four figures carry the article, all in English:

1. `socioambiental/final/final_ablation_frontier.png`: ablation in a new water body and the efficiency-equity frontier.
2. `socioambiental/professional_map/jalisco_justice_index_professional_map.png`: stations and vulnerability index by water body.
3. `socioambiental/heat_map/jalisco_socioenvironmental_water_justice_heat_map.png`: decision heat map with uncertainty hatching.
4. `socioambiental/justice_map/justice_index_components_map.png`: index components side by side.

Captions live in `socioambiental/figure_captions.md`. Uncertainty panels, top 15 decomposition and the continuous surface support supplement material.

## Repository state

- Core5, cheap sensors and socio-environmental pipeline are versioned and pushed. The full socio-environmental pipeline ran end to end locally, through the heat map, with `Done.` at the end.
- Cache, skip and `--force` behavior is standardized across download steps, warnings cleaned, commit `0532b55`.
- Figures and tables are generated in English. Internal reports remain in Portuguese.
- Large analytic tables, raw caches, PNG and PDF files regenerate from scripts. Compact derived tables are versioned where downloads are rate limited.
- Methodological corrections on 18/12/2026: missing fecal coliforms stay missing, vulnerability is V = 1 - IMN in terciles, ranking and weights, zero population without census coverage falls back with a source flag, weather windows require 80% daily coverage, and MODIS extraction uses QA bands, native resolution, buffer-coverage and QA-valid fractions with imputation inside each training fold. QA-valid fractions average 0.96 for NDVI/EVI at 3 km, 0.97 for daytime LST and 0.89 for nighttime LST; buffer coverage averages above 0.98 at 3 km.
- Audit package `socioambiental/audit/` (19/12/2026): LOBO ablation with campaign-block bootstrap, regime and leave-one-system-out transfer, capture baselines, alpha/floor/max-min allocation, single-source vulnerability construction, station aliases, nested cheap-sensor selection, pH QC, threshold sensitivity, campaign recalibration and ensemble validation, with summarized results in `socioambiental/audit/results/`. Corrected rerun outputs live there only; outputs pushed at 595c0d1 are preserved untouched and diverge (eligible 3,712/3,222 there, 3,647/3,169 corrected).
- Open items: visual confirmation of the Zenodo license field, water mask for the continuous surface, upstream pressure with contributing area, ERA5 runoff and evaporation from Copernicus CDS, external or prospective validation, fresh full-pipeline outputs and figures from the corrected code.

## Future replication perspective

Audits of public data for four replication cases guide the next collaborations, outside the scope of the Jalisco article:

- Apatlaco, Morelos, Mexico: saturated regime, 17 of 18 main-stem RENAMECA sites above 10,000 MPN/100 mL in the period geometric mean, zero public paired probe and coliform collections. Prospective sampling or raw data through IMTA partners closes the case.
- Nazas, Durango and Coahuila, Mexico: public sites sit upstream and at dams, median 785 MPN/100 mL, with the urban dry bed of Torreon, Gomez Palacio and Lerdo unmeasured. New downstream sites are the scientific gain.
- Paraiba do Sul, Brazil: official networks INEA, CETESB and IGAM hold paired probe and coliform collections at scale. Harmonization across agencies is the bottleneck.
- Catalao, Goias, Brazil: prospective monthly sampling with UFCat partners in the Sao Bento and Pirapitinga basins, same protocol, IBGE vulnerability and Cerrado mining and agriculture pressure.

The shared procedure trains in Jalisco, tests zero-shot in each new basin, recalibrates with whole local campaigns and measures capture under a fixed laboratory budget, learning jointly between Brazil and Mexico.

## Clone

```bash
git clone https://github.com/leonardo-goliatt/paper_water_quality_jalisco.git
cd paper_water_quality_jalisco
```
