"""Declarative execution graph and manuscript artifact index."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Stage:
    script: str
    deps: tuple=()
    outputs: tuple=()
    category: str="primary"
    extra_inputs: tuple=()

STAGES={
    "integrate":Stage("scripts/06_integration/01_build_official_table.py",outputs=("final/analytic_table_all_layers.csv","final/analytic_table_all_layers.csv.contract.json","final/layer_coverage.csv"),category="input"),
    "contract_tests":Stage("tests/test_contract.py",("integrate",),category="qa"),
    "aliases":Stage("scripts/06_integration/02_station_aliases.py",("integrate",),("audit/station_denominators.csv","audit/station_alias_coordinates.csv","audit/station_inventory_never_sampled.csv"),"qa"),
    "vulnerability":Stage("scripts/09_equity/01_vulnerability_construction.py",("integrate",),("audit/vulnerability_stations_single_source.csv","audit/vulnerability_tertile_cells_single_source.csv","audit/vulnerability_construction_summary.json","audit/index_vulnerability_component_single_source.csv"),"context",("social/stations_social.csv",)),
    "ablation":Stage("scripts/07_modeling/01_ablation.py",("contract_tests","aliases","vulnerability"),("final/ablation_per_fold.csv","final/ablation_macro.csv","final/oof_predictions_selected_configs.csv","final/oof_predictions_selected_configs.csv.contract.json","final/final_results.json"),"primary"),
    "frontier":Stage("scripts/09_equity/02_equity_frontier.py",("ablation",),("final/justice_by_vulnerability.csv","final/efficiency_equity_frontier.csv","final/final_ablation_frontier.png","final/final_ablation_frontier.pdf"),"retrospective_policy"),
    "justice":Stage("scripts/09_equity/03_justice_checks.py",("ablation","vulnerability","aliases"),("out07/justice_checks.txt","out07/justice_checks.json"),"retrospective_policy"),
    "golden":Stage("tests/golden_check.py",("justice",),("validation/golden_results.json",),"qa"),
    "baselines":Stage("scripts/08_validation/01_baselines_bootstrap.py",("integrate",),("out06/baselines_per_fold.csv","out06/baselines_macro_ci.csv","out06/paired_delta_ci.csv"),"validation"),
    "transfer":Stage("scripts/08_validation/02_transfer_equity.py",("ablation",),("audit/01_auc_por_fold.csv","audit/01_ganhos_bootstrap.csv","audit/01_ganhos_por_fold.csv","audit/02_transferencia_regime_loso.csv","audit/03_captura_por_fold.csv","audit/03_captura_baselines.csv","audit/04_equidade_correlacoes.csv","audit/04_equidade_alocacoes.csv","audit/04_equidade_celulas_corpo_tercil.csv","audit/resultados.json"),"validation"),
    "block_importance":Stage("scripts/08_validation/03_block_importance.py",("integrate",),("block_importance/block_dependence_ablation.csv","block_importance/block_dependence_by_body.csv","block_importance/block_dependence_ablation.png","block_importance/block_dependence_meta.json"),"validation"),
    "sensor_selection":Stage("scripts/08_validation/04_sensor_selection.py",("integrate",),("audit/cheap_subsets_corrected_per_fold.csv","audit/cheap_subsets_corrected_macro.csv","audit/nested_sensor_selection_qc3169.csv","audit/threshold_prevalence.csv","audit/threshold_sensitivity_per_fold.csv","audit/campaign_recalibration_pilot_platt.csv","audit/nowcast_equation_coefficients_sensor_selection_core5.json"),"sensitivity"),
    "qc_recalibration":Stage("scripts/08_validation/05_qc_recalibration_ensemble.py",("integrate",),("audit/qc_ph848_sensitivity_per_fold.csv","audit/campaign_recalibration_pilot_qc3169.csv","audit/ensemble_map_lobo.csv","audit/nowcast_equation_coefficients_qc_recalibration.json"),"sensitivity"),
    "rain":Stage("scripts/08_validation/06_rain_response.py",("integrate",),("rain_dose_response/rain_quintiles_by_body.csv","rain_dose_response/rain_windows_auc.csv","rain_dose_response/rain_dose_response_by_body.png","rain_dose_response/rain_dose_response_by_body.pdf","rain_dose_response/rain_dose_response_meta.json"),"exploratory",("nasa_power_cache",)),
    "rain_seasonality":Stage("scripts/08_validation/07_rain_seasonality.py",("integrate",),("rain_seasonality/seasonality_models_lobo.csv","rain_seasonality/seasonality_paired_differences.csv","rain_seasonality/nested_window_selection.csv","rain_seasonality/station_influence.csv","rain_seasonality/adjusted_quintile_odds_ratios.csv","rain_seasonality/rain_seasonality_models.png","rain_seasonality/rain_seasonality_models.pdf","rain_seasonality/rain_seasonality_meta.json"),"exploratory",("nasa_power_cache",)),
    "turbidity_same_rows":Stage("scripts/08_validation/08_turbidity_same_rows.py",("integrate",),("turbidity_same_rows/turbidity_same_rows.csv","turbidity_same_rows/turbidity_compensation_contrasts.csv","turbidity_same_rows/turbidity_per_body.csv","turbidity_same_rows/turbidity_same_rows_meta.json"),"validation"),
    "accessibility_development":Stage("scripts/08_validation/09_accessibility_development.py",("integrate",),("accessibility_development/accessibility_development_correlations.csv","accessibility_development/urbanization_redundancy_spearman.csv","accessibility_development/accessibility_development_meta.json"),"context"),
    "boosting_sensitivity":Stage("scripts/08_validation/10_boosting_sensitivity.py",("integrate",),("boosting_sensitivity/boosting_sensitivity_per_fold.csv","boosting_sensitivity/boosting_sensitivity_macro.csv","boosting_sensitivity/boosting_sensitivity_paired_deltas.csv","boosting_sensitivity/boosting_sensitivity_meta.json"),"sensitivity"),
    "station_map":Stage("scripts/10_mapping/01_station_index.py",("integrate",),("justice_map/justice_index_stations.csv","justice_map/justice_index_by_body.csv","justice_map/weight_sensitivity.csv","justice_map/justice_index_summary.json",*(f"justice_map/{n}.{ext}" for n in ("justice_index_map","justice_index_top15_components","justice_index_components_map") for ext in ("png","pdf"))),"exploratory",("social/stations_social.csv",)),
    "professional_map":Stage("scripts/10_mapping/02_professional_map.py",("station_map",),("professional_map/jalisco_justice_index_professional_map.png","professional_map/jalisco_justice_index_professional_map.pdf"),"exploratory",("professional_map/cache",)),
    "continuous_map":Stage("scripts/10_mapping/03_continuous_surface.py",("integrate",),("continuous_map/validation_context_only.csv","continuous_map/station_context_features.csv","continuous_map/grid_continuous_risk.csv","continuous_map/summary.json",*(f"continuous_map/{n}.{ext}" for n in ("map_continuous_risk","map_uncertainty","map_distance_station","map_semicontinuous","map_continuous_risk_full_window","map_uncertainty_composite","map_uncertainty_panel") for ext in ("png","pdf"))),"supplement_exploratory"),
    "heatmap":Stage("scripts/10_mapping/04_justice_heatmap.py",("professional_map","continuous_map"),("heat_map/grid_justice_heat.csv","heat_map/jalisco_socioenvironmental_water_justice_heat_map.png","heat_map/jalisco_socioenvironmental_water_justice_heat_map.pdf"),"supplement_exploratory",("professional_map/cache",)),
}
ACQUISITION={
    "nasa_power":"scripts/01_hydroclimate/01_nasa_power.py",
    "era5":"scripts/01_hydroclimate/02_era5_land.py",
    "landscape":"scripts/02_landscape/01_modis_worldcover.py",
    "pressure":"scripts/03_pressure/01_pressure_layers.py",
    "soil_nightlights":"scripts/03_pressure/02_soil_nightlights.py",
    "social":"scripts/04_social/01_social_layer.py",
    "infrastructure":"scripts/05_accessibility/01_infrastructure_terrain.py",
}
PROFILES={
  "core":("frontier","golden"),
  "full":("frontier","golden","baselines","transfer","block_importance","sensor_selection","qc_recalibration","rain","rain_seasonality","turbidity_same_rows","accessibility_development"),
  "maps":("heatmap",),
  "acquire":tuple(ACQUISITION),
}
def plan(targets):
    completed=[]
    def visit(name):
        if name in completed:return
        for d in STAGES[name].deps:visit(d)
        completed.append(name)
    for name in targets:visit(name)
    return completed
