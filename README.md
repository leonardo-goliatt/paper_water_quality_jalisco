# Probabilistic virtual sensors for fecal contamination detection in Jalisco

Research question: can low-cost physicochemical measurements identify high fecal contamination events, transfer to a new water body, calibrate with a few local campaigns, and prioritize laboratory analyses under a fixed budget?

## Data

Five environmental tables from Jalisco, Mexico: Cajititlán, Zapotlán, Río Verde, Río Zula-Lerma, and Río Santiago.
Total: 3,981 environmental records and 50 stations.
Cajititlán phytoplankton, station coordinates, and units are kept as supporting tables.

Source dataset: Camarena-Orozco et al. (2024), Limnological data from Jalisco (Mexico) main eastern basins, Zenodo, https://doi.org/10.5281/zenodo.13731121
Dataset paper: Camarena-Orozco et al. (2024), Geoscience Data Journal, https://doi.org/10.1002/gdj3.277

License and exact version for the files extending to 2024: [to confirm before submission].

## Design

- Main target: probability of fecal coliforms above 10,000 NMP/100 mL, subject to unit confirmation.
- Sensitivity targets: above 1,000 NMP/100 mL and log concentration.
- Inputs: probe4, temperature, pH, dissolved oxygen, and log electrical conductivity.
- Ablation: probe5 adds log turbidity. Río Verde represents the missing-turbidity sensor configuration.
- Validation: new campaign, new station, future year, new water body, and new water body in future years.
- Baselines: water-body prevalence, station historical prevalence, low dissolved oxygen, stratified selection, and logistic regression.
- Local adaptation: whole campaigns, intercept recalibration, regularized Platt scaling, weighted refit, local-only model, and blends.
- Laboratory prioritization: capture of critical events at 10%, 20%, 30%, and 50% budgets.

## Pilot result, 2026-12-18

Leave-one-water-body-out, fecal coliforms above 10,000:

| Configuration | Median AUC | Median AP | Capture at 30% budget |
|---|---:|---:|---:|
| Random Forest probe4 | 0.632 | 0.461 | 42.0% |
| Random Forest probe5 | 0.679 | 0.529 | 44.3% |
| Logistic regression probe5 | 0.708 | 0.431 | 43.2% |

Five local campaigns for intercept recalibration kept AUC at 0.682 and capture at 44.4%, while Brier score improved from 0.207 to 0.192.

## Layout

- `data/raw/`: source CSV files.
- `scripts/`: numbered experiments.
- `results/`: machine-readable outputs.
- `paper/`: manuscript material.
- `docs/`: design and critique notes.
