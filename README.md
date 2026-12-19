# Where to sample first? Low-cost probe nowcasting and equity-aware allocation for fecal contamination monitoring in Jalisco, Mexico

Research repository for a retrospective study of fecal contamination nowcasting with a low-cost multiparameter probe, antecedent hydroclimatic and landscape context, and vulnerability-weighted allocation of a fixed laboratory budget across five water bodies in Jalisco, Mexico: Laguna de Cajititlan, Laguna de Zapotlan, Rio Santiago, Rio Verde and Rio Zula-Lerma.

The central question: with a short laboratory budget, where should sampling happen first to detect fecal contamination without leaving vulnerable communities invisible?

This is a research prototype. It supports sampling prioritization and triage. Laboratory confirmation remains required for regulatory and public-health decisions.

## Data

- 3,981 environmental records, 50 unique station coordinates, 2009 to 2024, collected in same-date campaigns: 890 water-body and date combinations.
- Target: fecal coliforms above 10,000 MPN/100 mL, with sensitivity at 1,000 MPN/100 mL and log10 concentration.
- Fecal coliforms are observed in 3,906 of 3,981 records; 75 missing outcomes stay missing and never become negatives. Prevalence above 10,000 among observed outcomes separates regimes: Cajititlan 17.8%, Zapotlan 16.6%, Rio Verde 26.4%, Rio Zula-Lerma 73.6%, Rio Santiago 77.1%. Eligible cases in the socio-environmental table: probe4 3,648 and core5 3,170.
- Reference dataset: Camarena-Orozco et al. 2024, Limnological data from Jalisco (Mexico) main eastern basins, Zenodo, https://doi.org/10.5281/zenodo.13731121. The exact version and license of the working files extending to 2024 are still to confirm before publication.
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

Objective: find the minimum field set. All subsets of the five probe variables are compared under leave-one-body-out and combined spatial and temporal transfer. Finding: pH, dissolved oxygen and turbidity form the minimum field set, logistic macro AUC 0.705 in a new body and 0.771 in a new body in the future. Core5 remains the recommended set because temperature and conductivity come almost free in a multiparameter probe and support quality control.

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

Objective: test which context layers buy transfer to a new water body, and where social vulnerability belongs. Layers: NASA POWER antecedent climate, CONAPO and INEGI social vulnerability, ERA5-Land soil and weather, MODIS NDVI, EVI and land surface temperature with ESA WorldCover land cover, pressure layers from REPDA, PTAR, SIH, HydroRIVERS, SEMARNAT, SoilGrids and VIIRS night lights, and OpenStreetMap infrastructure with SRTM terrain. Provisional central result after corrections 2.1 to 2.3, after the MODIS QA rerun in item 2.5: probe4 HGB transfer AUC rises from 0.648 with the probe alone to 0.750 with dynamic context and landscape, and 0.753 with the full reduced context. More variables do not always improve generalization. The representation of the social and pressure variables, in the configurations and conditions tested, did not favour spatial transfer; this says nothing intrinsic about those domains. Vulnerability V = 1 - CONAPO IMN, since IMN near 0 means greater marginalization. With alpha 0.75, meaning 75% predicted risk and 25% vulnerability, capture in the true high-vulnerability tercile rises from 0.458 to 0.555 at a 30% budget, while overall capture moves from 0.387 to 0.378, a cost of about 0.9 percentage points. Population times V is reported as a marginalization-adjusted population weight, a weight and not a count of vulnerable inhabitants. Stored zero population without census coverage is missing and falls back to the next source, with the source flagged.

![Socio-environmental water-justice heat map for Jalisco](socioambiental/heat_map/jalisco_socioenvironmental_water_justice_heat_map.png)

*Socio-environmental water-justice heat map for the five Jalisco water bodies. The continuous surface combines extrapolated fecal-contamination risk, exposed population, social vulnerability and monitoring deficit over a professional basemap. Hatching and the dashed contour mark composite uncertainty of at least 0.55, and station symbols identify the water bodies, with zooms for Laguna de Cajititlan and Laguna de Zapotlan. The surface is a sampling-prioritization hypothesis and must be read with its uncertainty.*

```bash
pip install -r socioambiental/requirements.txt
python3 socioambiental/run_all.py --list
python3 socioambiental/run_all.py
```

Requirements: pandas, numpy, scikit-learn, matplotlib, requests, rasterio, shapely, pyproj, pyshp, pillow, scipy, numexpr and bottleneck. A recent scikit-learn is required for the `alpha` parameter in logistic regression.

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

Index = 100 x (0.35 risk + 0.25 exposed population within 5 km + 0.25 CONAPO and INEGI vulnerability + 0.15 monitoring deficit), with percentile components across 50 unique coordinates. Higher means worse. Socio-environmental water justice is the framing for allocation and audit. Top stations after the outcome correction: AA-01 Rio Santiago 82.7, RS-04 71.0, RZ-01 70.0. Weight sensitivity and per-water-body summaries are generated by the `justice_map` step. The 5 km circular buffer is a territorial exposure proxy. The next version calls for upstream contributing area and real water use.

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
- Open items: confirm dataset version and license for files extending to 2024, threshold justification and sensitivity, upstream pressure with contributing area, ERA5 runoff and evaporation from Copernicus CDS, external or prospective validation.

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
