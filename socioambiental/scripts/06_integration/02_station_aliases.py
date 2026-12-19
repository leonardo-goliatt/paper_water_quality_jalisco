#!/usr/bin/env python3
"""Station denominators and aliases.

Two different units were being read as a contradiction:
- labels with samples in the analytic table: Cajititlan 12, Zapotlan 12,
  50 labels in 48 coordinates overall;
- inventory coordinates: Cajititlan 10, Zapotlan 14, 50 coordinates,
  with LZ-10 and LZ-13 (Zapotlan) never sampled.
Cajititlan has five coordinates carrying two labels each (LC-01..LC-05 and
the 14-23 numbering). Every table must name its unit: sampled label,
sampled coordinate, or inventory coordinate.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
import argparse, json
from pathlib import Path
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('--table', default=str(TABLE))
ap.add_argument('--inventory', default=str(ROOT/'stations_inventory.csv'))
ap.add_argument('--out', default=str(RUN/'audit'))
args = ap.parse_args()
OUT = Path(args.out); OUT.mkdir(parents=True, exist_ok=True)

df = read_official(args.table)
inv = pd.read_csv(args.inventory)
inv = inv.rename(columns={'latitud': 'lat', 'longitud': 'lon', 'Clave': 'station', 'Cuenca': 'body_name'})
rows = []
bodies = sorted(set(df.body.unique()) | set(inv.body_name.unique()))
body_map = {'Laguna de Cajititlán': 'cajititlan', 'Laguna de Zapotlán': 'zapotlan',
            'Río Santiago': 'santiago', 'Río Verde': 'verde', 'Río Zula-Lerma': 'zula_lerma'}
inv['body'] = inv.body_name.map(body_map).fillna(inv.body_name)
for b in sorted(set(df.body) | set(inv.body)):
    d, i = df[df.body == b], inv[inv.body == b]
    rows.append(dict(body=b, inventory_labels=i.station.nunique(),
                     inventory_coordinates=i.drop_duplicates(['lat', 'lon']).shape[0],
                     sampled_labels=d.station.nunique(),
                     sampled_coordinates=d.drop_duplicates(['lat', 'lon']).shape[0],
                     collections=len(d)))
den = pd.DataFrame(rows)
den.to_csv(OUT/'station_denominators.csv', index=False)
alias = (inv.groupby(['lat', 'lon']).agg(labels=('station', lambda x: ';'.join(map(str, x))),
                                         n_labels=('station', 'nunique'),
                                         body=('body', 'first')).reset_index())
alias[alias.n_labels > 1].to_csv(OUT/'station_alias_coordinates.csv', index=False)
sampled = set(zip(df.lat.round(6), df.lon.round(6)))
inv['sampled'] = [(round(a, 6), round(o, 6)) in sampled for a, o in zip(inv.lat, inv.lon)]
inv[~inv.sampled].to_csv(OUT/'station_inventory_never_sampled.csv', index=False)
print(den.to_string(index=False))
print('alias coordinates:', int((alias.n_labels > 1).sum()))
print('never sampled:', inv.loc[~inv.sampled, ['station', 'body']].to_dict('records'))
