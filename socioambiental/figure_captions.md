# Figure and table captions, new pipeline

Resolve all relative paths against a single completed `runs/<id>/` directory.
Check `artifact_registry.csv` for the exact generating command, script, inputs,
hash and run ID. Legacy numbers/plots in the repository are archived evidence;
do not copy their values into these captions. The static list of planned
outputs is `MANUSCRIPT_REGISTRY.csv`.

- **Final ablation and efficiency-equity frontier** (`final/final_ablation_frontier.{png,pdf}`):
  mean AUC across held-out water bodies, and retrospective within-body allocation
  under different risk/vulnerability weights. Terciles at distinct body-coordinate
  sites; actual budget recorded. Core5 and Probe4 all-body estimates are not a
  paired turbidity comparison.
- **Layer coverage** (`final/layer_coverage.csv`): fraction of recorded values
  for the declared reduced feature layers; not proof of satellite QA.
- **Ablation performance** (`final/ablation_macro.csv`, `final/ablation_per_fold.csv`):
  macro across held-out bodies, plus per-body AUC, AP, Brier and expected capture
  with uniform tie-breaking at a retrospective 30% rounded quota.
- **Equity checks** (`out07/justice_checks.json`, `out07/justice_checks.txt`):
  mechanical placebo with redefined groups and fixed-reference placebo, both
  conditional on the same fitted predictions and retained localities. No causal claim.
- **Model dependence** (`block_importance/block_dependence_ablation.png`, corresponding
  tables): permutation dependence vs retrained paired ablation gain, macro AUC
  throughout for base, per-body points and campaign-block bootstrap intervals.
  Probe4 and core5 use exactly the same 3,169 rows in the four-body contrast.
  Axis clipped with the clipped extreme labelled. MODIS QA depends on source
  snapshot; no causal or feature-selection claim.
- **Rain beyond seasonality** (`rain_seasonality/rain_seasonality_models.{png,pdf}`,
  corresponding tables): leave-one-body-out macro AUC for month climatology,
  rain climatology, raw antecedent rain, anomaly and adjusted variants, with
  nested window selection inside training bodies. Universe is outcome observed
  with pH in [0, 14], n = 3,903, wider than the probe eligible sets.
- **Turbidity on identical rows** (`turbidity_same_rows/` tables): probe4 vs
  core5 trained and tested on the same 3,169 core5 eligible rows, paired
  campaign bootstrap contrasts for AUC and normalised capture across context
  configurations.
- **Accessibility and development** (`accessibility_development/` tables):
  Spearman correlations at 48 sampled coordinates, descriptive only, distance
  correlations conditional on the feature being found in the OSM extract.
- **Rain association** (`rain_dose_response/rain_dose_response_by_body.{png,pdf}`):
  descriptive within-body quintiles and unadjusted rain ranking performance.
  Not a causal dose-response; available windows depend on NASA cache coverage.
- **Socioenvironmental station prioritization** (all `justice_map/` and
  `professional_map/` outputs): descriptive geographic indices, not observed
  population exposure to contaminated water.
- **Continuous context-only surfaces and heat maps** (`continuous_map/`,
  `heat_map/`): supplementary exploratory surfaces. No water mask; composite
  uncertainty is heuristic and not a calibrated probability of spatial error.

All outputs, including tables from validation and sensitivity analysis, are listed
by script and stage in the static/dynamic registry. Final manuscript use requires
scientific sign-off, clean-environment rerun and appropriate temporal restrictions.
