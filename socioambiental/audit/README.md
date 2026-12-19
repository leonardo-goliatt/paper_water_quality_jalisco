# Audit package, 19/12/2026

Reviewer-facing audit of the Jalisco paper pipeline: leave-one-body-out
ablation with campaign-block bootstrap, regime transfer and
leave-one-system-out, capture baselines, equity allocation (alpha by
within-body percentile rank, coverage floor, max-min), vulnerability
construction, station aliases, cheap-sensor nested selection, pH quality
control, threshold sensitivity, campaign recalibration, nowcast equation
and continuous-map ensemble validation.

## Corrections implemented with this package

1. **pH domain QC.** One stored pH of 848 (Zapotlan LZ-04, 2014-10-03) is
   outside the physical domain [0, 14]. It is set missing in the final
   ablation and excluded by eligibility everywhere. Defensible counts:
   probe4 3,647 and core5 3,169 (not 3,648/3,170). With 848 included,
   logistic core5 transfer AUC falls from 0.696 to 0.666 and the trio from
   0.705 to 0.694; HGB barely moves. Regression tests in
   `tests/test_target_vulnerability_population.py`.
2. **Single-source vulnerability.** AGEB and locality CONAPO IMN are
   different indices (indicators, universes, grade cutoffs). The previous
   fallback mix (AGEB where present, locality-area otherwise) placed all
   9 stations without AGEB in 5 km at the top of V = 1 - IMN by scale
   construction: AGEB V 0.046-0.076 (41 stations) against locality-area
   V 0.103-0.207 (9 stations), disjoint ranges. Orientation is correct in
   both sources (2020 DP2 index: IMN near 0, greater marginalization,
   validated grade by grade). Everywhere now: V from locality-area IMN
   only, 5 km population-weighted, covering all 50 inventory coordinates.
   Under the single source, 7 of the 9 no-AGEB stations remain in the
   top 9 and two fall to ranks 14-15, on a comparable scale.
3. **Outcome.** Missing fecal coliforms (75 of 3,981) stay missing, never
   negatives; scripts recompute the outcome from `cf` where cached tables
   may be stale.

## Divergence from the outputs pushed at 595c0d1

The CSV/PNG/PDF outputs pushed by Leo at commit 595c0d1 (and the final
ablation outputs at 364e33f) are preserved untouched. They diverge from
the corrected table: their `final_results.json` reports eligible
probe4 3,712 and core5 3,222 over 745 columns, and the justice index top
station AA-01 at 79.8. The corrected rerun in `results/final_rerun_*`
reports 3,647/3,169 over 798 columns and AA-01 at 82.7. New numbers live
only in this audit folder until Leo reruns the full pipeline locally and
pushes fresh outputs; figures in the proposal document are the previous
generation and are declared as such there.

## How to run

Inputs: `socioambiental/final/analytic_table_all_layers.csv` (regenerated
by `04_final_socioenvironmental_ablation.py`), plus
`socioambiental/social/stations_social.csv` and
`socioambiental/stations_inventory.csv` for scripts 02 and 03. Each
script also accepts `--table` and `--out`. Logistic regression uses
`C=1` throughout.

```bash
python3 socioambiental/audit/01_lobo_ablation_bootstrap_equity.py
python3 socioambiental/audit/02_vulnerability_construction.py
python3 socioambiental/audit/03_station_aliases.py
python3 socioambiental/audit/04_cheap_subsets_nested_selection.py
python3 socioambiental/audit/05_qc_threshold_campaigns_ensemble.py
```

Bootstrap: campaign (body-date) blocks resampled within each held body,
B=5,000, seed 20261219, percentile 95% intervals, conditional on fitted
models and observed bodies. It excludes refit uncertainty and sampling of
new bodies, so intervals support paired comparisons on observed campaigns,
not claims about a sixth body.

## Headline corrected numbers (HGB, body_new unless stated)

- Probe alone macro AUC: probe4 0.654, core5 0.664. Probe plus dynamic
  context and landscape: 0.754 and 0.726. Full reduced context: 0.754 and
  0.751. Context only: 0.727 and 0.723.
- Context over probe: +0.100 (95% CI 0.074 to 0.125) probe4, +0.086
  (0.054 to 0.121) core5. Probe over full context: +0.026 (0.009 to
  0.044) and +0.028 (0.006 to 0.048); in body_new_future the core5 probe
  gain is -0.007 (-0.041 to 0.025). Over dynamic-plus-landscape context
  the probe gain is near zero in both sets.
- Landscape (WorldCover, MODIS already in dynamic) over dynamic with
  probe present: +0.018 (-0.001 to 0.036) probe4, +0.009 (-0.016 to
  0.036) core5 in HGB; positive in logistic. Model-dependent.
- Regime transfer is weaker than body transfer: lake-to-river full model
  macro AUC 0.683 probe4, 0.651 core5; river-to-lake 0.625 and 0.667.
  Leave-one-system-out (Lerma-Santiago held together) full model 0.608
  and 0.651, against dynamic-plus-landscape 0.687 and 0.727.
- Capture at 30% budget, body_new macro: antecedent rainfall API30
  (NASA POWER) alone 0.487 probe4, 0.432 core5, lift 1.62 and 1.43 over
  random; full model 0.507 and 0.476, lift 1.69 and 1.58. Station
  history is undefined in a strictly new body (coverage 0); with local
  pre-2022 history it reaches 0.508 and 0.528 in the future scenario.
- Allocation, full HGB, alpha on within-body percentile ranks of risk
  and single-source V: alpha 0.75 raises high-tertile capture from
  0.323 to 0.419 (probe4) and 0.295 to 0.400 (core5) with overall capture
  0.411 to 0.413 and 0.397 to 0.406, while low-tertile capture falls
  from 0.431 to 0.350 and 0.460 to 0.392. Alpha 0.50 pushes high-tertile
  capture to 0.590/0.606 but overall capture falls to 0.394/0.383 and
  low-tertile capture to 0.179/0.194. A 0.25 coverage floor per
  body-tertile cell gives overall 0.399/0.396, high 0.433/0.415, low
  0.367/0.387 and selection gap 0.042/0.048. Equity is conditional:
  global V terciles mix body identity with vulnerability (Santiago
  dominates the low tercile), so the frontier is a within-body ranking
  result, not proof of justice between bodies or communities.
- Cheap trio pH, dissolved oxygen, turbidity: nested selection macro AUC
  0.705 body_new (selected in 4 of 4 folds) and 0.766 body_new_future
  (3 of 4 folds); the fixed trio at 0.771 carries about 0.005 selection
  optimism in the future scenario.
- Campaign recalibration (trio, intercept only): Brier 0.172 source-only,
  0.179 with 1 campaign, 0.161 with 2, 0.152 with 10. A campaign yields
  about 4 eligible core5 records on average.
- Continuous-map ensemble leave-one-body-out: macro AUC 0.720, AP 0.604,
  Brier 0.286, capture30 0.474; pooled AUC 0.595. The surface orders
  within regime better than between regimes and belongs in supplement
  material with a water mask still pending.

## Known limits declared for review

- Full reduced context (57 context variables) was specified by layer
  after exploration on the same bodies; no nested feature selection.
  Static layers (WorldCover 2021, CONAPO/INEGI 2020, VIIRS 2023, PTAR
  2026, OSM current) applied to 2009-2024 collections are structural
  context, not information available at collection time.
- Infrastructure (OSM) does not improve transfer in any cut and damages
  logistic regression; terrain helps HGB only; WorldCover helps in
  body_new. No infrastructure-gain claim is made.
- The 10,000 MPN/100 mL threshold is the CONAGUA communication class
  "fuertemente contaminada", not a discharge or drinking-water norm.
  Sensitivity at 1,000 and 100,000 keeps the trio above core5 logistic.
- Station denominators: 50 sampled labels in 48 coordinates; inventory
  55 labels in 50 coordinates; Cajititlan 12 sampled labels over 10
  coordinates (5 alias pairs), Zapotlan 12 of 14 coordinates sampled
  (LZ-10, LZ-13 never sampled).


## Baselines, placebo and official local run (06/07)

Scripts `socioambiental/06_baselines_block_bootstrap.py` (baselines,
capture ceiling, campaign-block bootstrap, `--qc` pH domain) and
`socioambiental/07_justice_checks.py` (V correlations, station terciles, permuted-V
placebo, coverage-constrained allocation) are integrated with tests in
`tests/test_audit_scripts.py`. Summarized outputs in `results/`:
`baselines_macro_ci.csv`, `paired_delta_ci.csv`, `baselines_per_fold.csv`,
`justice_checks_*.txt`. The audit rerun uses the corrected table and OOF
regenerated here; Leo local run values (commit c6cf960, outputs in `socioambiental/out06`
and `socioambiental/out07`, preserved untouched) are preferred in the
proposal document where they diverge, with configuration declared. That
run predates the pH QC and single-source V correction (core5 probe
logistic 0.666 and trio 0.694 carry the stored pH 848; tercile
composition carries mixed AGEB/locality V). The corrected audit rerun
confirms the placebo verdict with margin: alpha 0.75 real gain +0.099,
placebo +0.105 (CI 0.081 to 0.128, p=0.638); alpha 0.50 corrected real
+0.252, placebo +0.278 (CI 0.226 to 0.338, p=0.806); coverage floor 0.30 overall
0.386, high 0.438, low 0.341, Spearman V with outcome -0.082 and with
predicted risk -0.006. Reconciliation:
probe+dynamic over probe AUC +0.080 probe4 (CI 0.066 to 0.097) and +0.056
core5 (0.037 to 0.076) in Leo run, +0.082 and +0.052 in the audit rerun
(B=200, --qc). Probe+full over context only: AUC crosses zero in most HGB
comparisons, normalized capture +0.105 probe4 and +0.102 core5 in Leo run,
+0.090 and +0.103 in the audit rerun. Probe logistic against rain_api30:
-0.065 probe4 and +0.004 core5 in Leo run, -0.056 and +0.037 in the audit
rerun; direction holds in probe4, core5 ranges from tie to small probe
gain. Rain API30 alone AUC 0.658 against five-sensor probe 0.666 core5
(difference -0.008, CI -0.044 to +0.036); probe4 rain gain 0.068
(0.032 to 0.103). Turbidity alone below chance in transfer, 0.455 and
0.388, sign inversion. Trio pH, dissolved oxygen, turbidity 0.694 and
0.775. Station historical rate 0.804 at monitored stations, probe+dynamic
does not beat it (-0.039, CI -0.105 to +0.015). Normalized capture
probe+dynamic HGB 0.56 (0.45 to 0.63) core5, 0.60 (0.46 to 0.70) probe4.

Placebo verdict: equity gain of the weighted score is mechanical. Core5,
body_new, probe+dynamic, HGB, station terciles: Spearman V with outcome
-0.080, with predicted risk -0.033, station level -0.022 and -0.007;
within Cajititlan +0.401, Santiago -0.322, Zula-Lerma -0.429. Alpha 0.75
real high-tertile gain +0.116, overall cost -0.009, placebo +0.109
(CI 0.085 to 0.138, p=0.316). Alpha 0.50 real and placebo both about
+0.290. Minimum coverage 0.30 per tercile: overall 0.387, high 0.465,
low 0.344. Earlier frontier numbers 0.555 high-tertile at alpha 0.75 and
0.068 low-tertile at alpha 0.50 came from the previous generation (mixed
AGEB/locality V, row terciles, n=3,170); corrected dynamic core5 frontier
gives 0.542 and 0.080, and the station-tercile check gives the gains
above. Old CSVs with missing outcome coded 0 in 75 rows and stale OOF are
superseded by the regenerated chain in this folder; outputs pushed at
595c0d1 stay preserved and untouched.

Index composition: risk rho 0.78 with the index, vulnerability rho 0.23,
V 0.05 to 0.21, 43 of 50 coordinates Muy bajo, seven of top 10 in Rio
Santiago. IMN sign validated by grade: Muy bajo mean 0.92, Muy alto 0.38.
Full reduced context is a manual union specified after exploration, no
leakage in preprocessing, no nested selection. Stations: Cajititlan
inventory 15 labels over 10 coordinates, 12 labels sampled; Zapotlan 14
coordinates, 12 sampled, LZ-10 and LZ-13 never sampled, index risk
imputed from body prevalence.
