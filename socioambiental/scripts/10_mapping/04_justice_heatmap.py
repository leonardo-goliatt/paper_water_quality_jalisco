#!/usr/bin/env python3
"""Socio-environmental water-justice heat map overlaid on a professional basemap, Jalisco."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
from pathlib import Path
import sys, math
import numpy as np, pandas as pd
import warnings; warnings.filterwarnings('ignore',message='Unable to import Axes3D.*')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import matplotlib.patheffects as pe
from scipy.spatial import cKDTree

OUT=output('heat_map'); OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'scripts/10_mapping'))
import importlib.util
spec=importlib.util.spec_from_file_location('prof',ROOT/'scripts/10_mapping/02_professional_map.py'); prof=importlib.util.module_from_spec(spec); spec.loader.exec_module(prof)
merc,basemap,graticule,scalebar,north,inset,state_boundaries=prof.merc,prof.basemap,prof.graticule,prof.scalebar,prof.north,prof.inset,prof.state_boundaries

grid=pd.read_csv(RUN/'continuous_map/grid_continuous_risk.csv')
st=pd.read_csv(RUN/'justice_map/justice_index_stations.csv')
# IDW interpolate justice components from stations to grid
xy=np.c_[st.lon*np.cos(np.radians(20.6)),st.lat]; q=np.c_[grid.lon*np.cos(np.radians(20.6)),grid.lat]
dist,idx=cKDTree(xy).query(q,k=8); w=1/np.maximum(dist,1e-6)**2; w/=w.sum(1,keepdims=True)
for c in ['component_population','component_vulnerability','component_monitoring_deficit']:
    grid[c+'_idw']=(st[c].values[idx]*w).sum(1)
grid['component_risk_grid']=grid.risk_context_only.rank(pct=True)
grid['justice_heat_index']=100*(.35*grid.component_risk_grid+.25*grid.component_population_idw+.25*grid.component_vulnerability_idw+.15*grid.component_monitoring_deficit_idw)
grid.to_csv(OUT/'grid_justice_heat.csv',index=False)

lons=np.sort(grid.lon.unique()); lats=np.sort(grid.lat.unique())
def mat(col):
    return grid.pivot(index='lat',columns='lon',values=col).reindex(index=lats,columns=lons).values
Z=mat('justice_heat_index'); U=mat('uncertainty_0_1')
X,Y=merc(*np.meshgrid(lons,lats))
cmap=plt.get_cmap('YlOrRd'); norm=plt.Normalize(20,80)
markers={'Laguna de Cajititlán':'o','Laguna de Zapotlán':'s','Río Santiago':'^','Río Verde':'D','Río Zula-Lerma':'P'}

def overlay(ax,extent,z,labels=False):
    basemap(ax,extent,z)
    m=ax.pcolormesh(X,Y,Z,cmap=cmap,norm=norm,alpha=.46,shading='nearest',zorder=3)
    # high uncertainty hatch/contour
    ax.contourf(X,Y,U,levels=[.55,1.01],colors='none',hatches=['///'],zorder=5)
    ax.contour(X,Y,U,levels=[.55],colors=['#1f2937'],linewidths=1.25,linestyles='--',zorder=6)
    state_boundaries(ax,extent,zorder=7)
    graticule(ax,extent,.5 if extent[2]-extent[0]>1 else .02,.5 if extent[3]-extent[1]>1 else .02,fs=8 if extent[2]-extent[0]>1 else 6.5)
    sub=st[(st.lon>=extent[0])&(st.lon<=extent[2])&(st.lat>=extent[1])&(st.lat<=extent[3])]
    for body,g in sub.groupby('bodies'):
        x,y=merc(g.lon,g.lat); ax.scatter(x,y,s=55,c='white',marker=markers[body],edgecolors='#111827',linewidths=1.25,zorder=10)
        ax.scatter(x,y,s=18,c=g.justice_priority_index,cmap=cmap,norm=norm,marker=markers[body],edgecolors='none',zorder=11)
    if labels:
        for _,r in sub.nsmallest(8,'rank').iterrows():
            x,y=merc(r.lon,r.lat); ax.annotate(str(r.station_keys),(x,y),xytext=(7,7),textcoords='offset points',fontsize=8,fontweight='bold',zorder=15,path_effects=[pe.withStroke(linewidth=3,foreground='white',alpha=.9)])
    return m

fig=plt.figure(figsize=(17,11),facecolor='white')
gs=fig.add_gridspec(2,3,width_ratios=[2.35,1.05,1.05],height_ratios=[1.65,1],hspace=.22,wspace=.16,left=.055,right=.975,top=.885,bottom=.075)
ax=fig.add_subplot(gs[:,0]); axins=fig.add_subplot(gs[0,1]); axleg=fig.add_subplot(gs[0,2]); axc=fig.add_subplot(gs[1,1]); axz=fig.add_subplot(gs[1,2])
extent=(-104.22,19.58,-102.22,21.78)
m=overlay(ax,extent,9,labels=True)
for ext in [(-103.40,20.39,-103.27,20.45),(-103.515,19.725,-103.44,19.785)]:
    x0,y0=merc(ext[0],ext[1]);x1,y1=merc(ext[2],ext[3]);ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='#0369a1',lw=1.5,ls='--',zorder=8))
scalebar(ax,extent,50,2); north(ax)
ax.set_title('Continuous surface overlaid on the basemap',fontsize=13,fontweight='bold',loc='left',pad=8)
ax.set_xlabel('Longitude'); ax.set_ylabel('Latitude')
inset(axins,extent)
axleg.axis('off'); axleg.set_title('How to read the map',fontsize=11,fontweight='bold',loc='left')
cb=fig.colorbar(m,ax=axleg,orientation='horizontal',fraction=.07,pad=.02,aspect=22)
cb.set_label('Socio-environmental water vulnerability heat index (0-100)',fontsize=8.5)
handles=[Line2D([0],[0],marker=v,color='none',markerfacecolor='white',markeredgecolor='#111827',markersize=9,label=k) for k,v in markers.items()]
handles.append(Line2D([0],[0],color='#1f2937',ls='--',lw=1.2,label='High uncertainty ≥ 0.55 (hatching)'))
axleg.legend(handles=handles,title='Stations and uncertainty',loc='upper left',bbox_to_anchor=(0,.82),frameon=False,fontsize=8.5,title_fontsize=9)
axleg.text(0,.02,'Vulnerability index = 100 x (0.35 continuous risk + 0.25 population\n+ 0.25 vulnerability + 0.15 deficit).\nRisk: context-only model extrapolated over the grid.\nSocial components interpolated from stations (IDW).\nThe surface is a prioritization hypothesis, with explicit\nuncertainty where support is weak.',fontsize=8.2,color='#374151',transform=axleg.transAxes,va='bottom')
for a,title,ext in [(axc,'Zoom · Laguna de Cajititlán',(-103.40,20.39,-103.27,20.45)),(axz,'Zoom · Laguna de Zapotlán',(-103.515,19.725,-103.44,19.785))]:
    overlay(a,ext,13); scalebar(a,ext,2,2); north(a); a.set_title(title,fontsize=10.5,fontweight='bold',loc='left',pad=6)
fig.suptitle('Jalisco, Mexico: socio-environmental water-justice heat map',fontsize=19,fontweight='bold',x=.055,ha='left',y=.965)
fig.text(.055,.925,'Extrapolated fecal-contamination risk, exposed population, vulnerability, and monitoring deficit over a professional basemap',fontsize=11,color='#374151')
fig.text(.055,.025,'Basemap: Esri, HERE, Garmin, FAO, NOAA, USGS, © OpenStreetMap contributors · Grid: continuous_map/grid_continuous_risk.csv · Stations: justice_map/justice_index_stations.csv · Web Mercator projection; WGS84 graticule.',fontsize=7.5,color='#4b5563')
fig.text(.975,.025,'2026-12-18',fontsize=7.5,color='#4b5563',ha='right')
fig.savefig(OUT/'jalisco_socioenvironmental_water_justice_heat_map.png',dpi=300,bbox_inches='tight',facecolor='white')
fig.savefig(OUT/'jalisco_socioenvironmental_water_justice_heat_map.pdf',bbox_inches='tight',facecolor='white')
print(grid.justice_heat_index.describe().to_string()); print('uncertainty>=.55 cells',(grid.uncertainty_0_1>=.55).mean())
