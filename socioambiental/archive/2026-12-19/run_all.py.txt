#!/usr/bin/env python3
"""Run the Jalisco socioenvironmental model pipeline in order."""
import argparse, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STEPS=[
 ('climate','01_nasa_power_climate_ablation.py'),
 ('social','social/02_social_layer.py'),
 ('era5','era5/02_era5_land_ablation.py'),
 ('landscape','landscape/02_modis_landcover_ablation.py'),
 ('pressure','pressure/01_extract_pressure_layers.py'),
 ('soil_nightlights','pressure/02_extract_soil_nightlights.py'),
 ('infrastructure','infrastructure_terrain/03_infrastructure_terrain.py'),
 ('final','final/04_final_socioenvironmental_ablation.py'),
 ('justice_map','justice_map/05_justice_index_map.py'),
 ('professional_map','professional_map/06_professional_latlon_map.py'),
 ('continuous_map','continuous_map/07_continuous_surface.py'),
 ('heat_map','heat_map/08_socioenvironmental_water_justice_heat_map.py'),
]
DOWNLOAD_STEPS={'climate','social','era5','landscape','pressure','soil_nightlights','infrastructure'}
# Existing outputs mean the download/rebuild for that step is skipped.
# --force bypasses this check and is propagated to the step script.
STEP_OUTPUTS={
 'climate':['analytic_table_climate.csv','climate_ablation_results.json'],
 'social':['social/stations_social.csv','social/social_summary.json','social/source_manifest.json'],
 'era5':['era5/analytic_table_era5.csv'],
 'landscape':['landscape/analytic_table_landscape.csv'],
 'pressure':['pressure/station_pressure_features.csv','pressure/unique_coordinate_pressure_features.csv','pressure/extraction_summary.json'],
 'soil_nightlights':['pressure/station_soil_nightlights.csv','pressure/soil_nightlights_summary.json'],
 'infrastructure':['infrastructure_terrain/station_features.csv','infrastructure_terrain/features_by_clave.csv','infrastructure_terrain/metadata.json'],
}
def main():
 ap=argparse.ArgumentParser(description='Run Jalisco socioenvironmental pipeline. Download steps skip when outputs exist; --force downloads again.'); ap.add_argument('--from',dest='start',choices=[s[0] for s in STEPS]); ap.add_argument('--only',choices=[s[0] for s in STEPS]); ap.add_argument('--list',action='store_true'); ap.add_argument('--force',action='store_true',help='force download steps to fetch sources again instead of skipping existing outputs'); a=ap.parse_args()
 steps=STEPS
 if a.list:
  print('\n'.join(s[0] for s in steps)); return
 if a.only: steps=[s for s in steps if s[0]==a.only]
 elif a.start: steps=steps[[s[0] for s in steps].index(a.start):]
 for name,rel in steps:
  path=ROOT/rel; print(f'\n=== {name}: {rel} ===',flush=True)
  if not path.exists(): print(f'SKIP missing {path}'); continue
  outputs=STEP_OUTPUTS.get(name,[])
  if outputs and not a.force and all((ROOT/o).exists() for o in outputs):
   print(f'{name} outputs already present; skipping download and rebuild. Use --force to download again.'); continue
  cmd=[sys.executable,str(path)]
  if a.force and name in DOWNLOAD_STEPS: cmd.append('--force')
  subprocess.run(cmd,check=True,cwd=ROOT.parent)
 print('\nDone.')
if __name__=='__main__': main()
