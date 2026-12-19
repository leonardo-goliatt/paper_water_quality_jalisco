#!/usr/bin/env python3
"""Professional lat/lon map of Jalisco socio-environmental water vulnerability index.
Basemap: Esri World Street Map blended over World Light Gray, with enhanced line contrast. Inset boundaries: Mexico states GeoJSON.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
from pipeline.contract import read_official, read_oof
from pathlib import Path
import io, json, math, requests
import numpy as np, pandas as pd
import warnings; warnings.filterwarnings('ignore',message='Unable to import Axes3D.*')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon as MplPolygon, Rectangle, FancyArrow
import matplotlib.patheffects as pe
from PIL import Image, ImageEnhance

OUT=output('professional_map'); CACHE=ROOT/'professional_map'/'cache'; CACHE.mkdir(parents=True,exist_ok=True)
DATA=RUN/'justice_map/justice_index_stations.csv'
R=6378137.0
HEAD={'User-Agent':'Muse research cartography (contact: local workspace)'}

def merc(lon,lat):
    lon=np.asarray(lon,float);lat=np.clip(np.asarray(lat,float),-85,85)
    return R*np.radians(lon), R*np.log(np.tan(np.pi/4+np.radians(lat)/2))
def tile_xy(lon,lat,z):
    n=2**z;x=(lon+180)/360*n;latr=math.radians(lat);y=(1-math.asinh(math.tan(latr))/math.pi)/2*n;return x,y
def tile_bounds(x,y,z):
    n=2**z;lon0=x/n*360-180;lon1=(x+1)/n*360-180
    lat=lambda yy:math.degrees(math.atan(math.sinh(math.pi*(1-2*yy/n))))
    return lon0,lat(y+1),lon1,lat(y)

def get_tile(z,x,y):
    # Strong-line basemap: detailed street/river/boundary cartography kept
    # dominant over a pale gray base, then contrast/sharpness enhanced so
    # roads, rivers and administrative lines remain visible under overlays.
    p=CACHE/f'esri_street_strong_{z}_{x}_{y}.png'
    if not p.exists():
        light_url=f'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}'
        street_url=f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}'
        if __import__('os').environ.get('JALISCO_ALLOW_NETWORK')!='1': raise RuntimeError('Missing basemap tile; run maps with --allow-network or restore cache')
        rl=requests.get(light_url,headers=HEAD,timeout=30);rl.raise_for_status()
        rs=requests.get(street_url,headers=HEAD,timeout=30);rs.raise_for_status()
        light=Image.open(io.BytesIO(rl.content)).convert('RGB')
        street=Image.open(io.BytesIO(rs.content)).convert('RGB').resize(light.size)
        im=Image.blend(light,street,0.78)
        im=ImageEnhance.Contrast(im).enhance(1.22)
        im=ImageEnhance.Color(im).enhance(0.82)
        im=ImageEnhance.Sharpness(im).enhance(1.8)
        im.save(p)
    return Image.open(p).convert('RGB')

def basemap(ax,extent,z):
    lon0,lat0,lon1,lat1=extent
    x0,y0=tile_xy(lon0,lat1,z);x1,y1=tile_xy(lon1,lat0,z)
    tx0,tx1=int(math.floor(x0)),int(math.floor(x1));ty0,ty1=int(math.floor(y0)),int(math.floor(y1))
    # stitch in tile pixel space, then place by mercator bounds of stitched tile block
    tiles={(x,y):get_tile(z,x,y) for x in range(tx0,tx1+1) for y in range(ty0,ty1+1)}
    tw,th=next(iter(tiles.values())).size
    canvas=Image.new('RGB',((tx1-tx0+1)*tw,(ty1-ty0+1)*th),'white')
    for (x,y),im in tiles.items():canvas.paste(im,((x-tx0)*tw,(y-ty0)*th))
    blon0,blat0,_,_=tile_bounds(tx0,ty1,z);_,_,blon1,blat1=tile_bounds(tx1,ty0,z)
    bx0,by0=merc(blon0,blat0);bx1,by1=merc(blon1,blat1)
    ax.imshow(np.asarray(canvas),extent=[bx0,bx1,by0,by1],origin='upper',interpolation='bilinear',zorder=0)
    X0,Y0=merc(lon0,lat0);X1,Y1=merc(lon1,lat1);ax.set_xlim(X0,X1);ax.set_ylim(Y0,Y1);ax.set_aspect('equal');state_boundaries(ax,extent,zorder=2)

def state_boundaries(ax,extent,zorder=7):
    lon0,lat0,lon1,lat1=extent
    try: gj=states()
    except Exception: return
    for f in gj['features']:
        name=f['properties'].get('name')
        geom=f['geometry']; polys=[geom['coordinates']] if geom['type']=='Polygon' else geom['coordinates'] if geom['type']=='MultiPolygon' else []
        for poly in polys:
            for ring in poly:
                a=np.asarray(ring,float)
                if len(a)==0 or a[:,0].max()<lon0 or a[:,0].min()>lon1 or a[:,1].max()<lat0 or a[:,1].min()>lat1: continue
                x,y=merc(a[:,0],a[:,1])
                ax.plot(x,y,color='white',lw=3.4 if name=='Jalisco' else 2.4,alpha=.75,zorder=zorder,solid_capstyle='round')
                ax.plot(x,y,color='#111827' if name=='Jalisco' else '#374151',lw=1.9 if name=='Jalisco' else 1.15,alpha=.95,zorder=zorder+0.1,solid_capstyle='round')

def graticule(ax,extent,dx,dy,labels=True,fs=7):
    lon0,lat0,lon1,lat1=extent
    lons=np.arange(math.ceil(lon0/dx)*dx,lon1+1e-9,dx);lats=np.arange(math.ceil(lat0/dy)*dy,lat1+1e-9,dy)
    for lon in lons:
        x,_=merc(lon,lat0);ax.axvline(x,color='white',lw=2.2,alpha=.55,zorder=1);ax.axvline(x,color='#6b7280',lw=.55,ls=(0,(4,3)),alpha=.75,zorder=2)
    for lat in lats:
        _,y=merc(lon0,lat);ax.axhline(y,color='white',lw=2.2,alpha=.55,zorder=1);ax.axhline(y,color='#6b7280',lw=.55,ls=(0,(4,3)),alpha=.75,zorder=2)
    if labels:
        ax.set_xticks([merc(x,lat0)[0] for x in lons]);ax.set_xticklabels([f'{abs(x):.2f}°W' if dx<1 else f'{abs(x):.1f}°W' for x in lons],fontsize=fs)
        ax.set_yticks([merc(lon0,y)[1] for y in lats]);ax.set_yticklabels([f'{y:.2f}°N' if dy<1 else f'{y:.1f}°N' for y in lats],fontsize=fs)
        ax.tick_params(length=0,pad=3,colors='#374151')
    else:ax.set_xticks([]);ax.set_yticks([])
    for s in ax.spines.values():s.set_color('#374151');s.set_linewidth(.9)

def scalebar(ax,extent,total_km,segments=2):
    lon0,lat0,lon1,lat1=extent;X0,Y0=merc(lon0,lat0);X1,Y1=merc(lon1,lat1)
    # Web Mercator metres are inflated by 1/cos(lat); ground km -> mercator m
    length=total_km*1000/math.cos(math.radians((lat0+lat1)/2));seg=length/segments
    x=X0+.035*(X1-X0);y=Y0+.045*(Y1-Y0);h=.012*(Y1-Y0)
    for i in range(segments):
        ax.add_patch(Rectangle((x+i*seg,y),seg,h,facecolor='#111827' if i%2==0 else 'white',edgecolor='#111827',lw=.8,zorder=20))
    for i in range(segments+1):
        val=total_km*i/segments;lab=f'{val:g} km' if i==segments else f'{val:g}'
        ax.text(x+i*seg,y+h*1.45,lab,ha='center',va='bottom',fontsize=7,color='#111827',zorder=21,path_effects=[pe.withStroke(linewidth=2.5,foreground='white')])

def north(ax):
    ax.annotate('',xy=(.955,.93),xytext=(.955,.845),xycoords='axes fraction',arrowprops=dict(facecolor='#111827',edgecolor='#111827',width=2.2,headwidth=9,headlength=11),zorder=30)
    ax.text(.955,.945,'N',transform=ax.transAxes,ha='center',va='bottom',fontsize=11,fontweight='bold',color='#111827',zorder=30,path_effects=[pe.withStroke(linewidth=3,foreground='white')])

def plot_points(ax,d,cmap,norm,label_keys=None,label_fs=7,offsets=None):
    markers={'Laguna de Cajititlán':'o','Laguna de Zapotlán':'s','Río Santiago':'^','Río Verde':'D','Río Zula-Lerma':'P'}
    offsets=offsets or {}
    for body,g in d.groupby('bodies'):
        x,y=merc(g.lon,g.lat)
        ax.scatter(x,y,s=38+g.justice_priority_index*1.55,c=g.justice_priority_index,cmap=cmap,norm=norm,marker=markers[body],edgecolors='#111827',linewidths=1.05,zorder=10)
    if label_keys:
        for _,r in d[d.station_keys.isin(label_keys)].iterrows():
            x,y=merc(r.lon,r.lat);dx,dy=offsets.get(r.station_keys,(7,7))
            ax.annotate(str(r.station_keys),(x,y),xytext=(dx,dy),textcoords='offset points',fontsize=label_fs,fontweight='bold',color='#111827',zorder=15,
                        path_effects=[pe.withStroke(linewidth=3,foreground='white',alpha=.92)],
                        arrowprops=dict(arrowstyle='-',color='#374151',lw=.55,shrinkA=1,shrinkB=2) if abs(dx)>14 or abs(dy)>14 else None)

def states():
    p=CACHE/'mexico_states.geojson'
    if not p.exists():
        if __import__('os').environ.get('JALISCO_ALLOW_NETWORK')!='1': raise RuntimeError('Missing Mexico boundary; run maps with --allow-network or restore cache')
        u='https://raw.githubusercontent.com/angelnmara/geojson/master/mexicoHigh.json';r=requests.get(u,headers=HEAD,timeout=30);r.raise_for_status();p.write_bytes(r.content)
    return json.loads(p.read_text())

def draw_geom(ax,geom,**kw):
    polys=[]
    if geom['type']=='Polygon':polys=[geom['coordinates']]
    elif geom['type']=='MultiPolygon':polys=geom['coordinates']
    for poly in polys:
        for ring in poly:
            a=np.array(ring);ax.add_patch(MplPolygon(a,closed=True,**kw))

def inset(ax,extent):
    gj=states();ax.set_facecolor('#eef6f8')
    for f in gj['features']:
        jal=f['properties'].get('name')=='Jalisco'
        draw_geom(ax,f['geometry'],facecolor='#f59e0b' if jal else '#e5e7eb',edgecolor='#111827' if jal else '#4b5563',linewidth=1.35 if jal else .7,zorder=2)
    lon0,lat0,lon1,lat1=extent
    ax.add_patch(Rectangle((lon0,lat0),lon1-lon0,lat1-lat0,fill=False,edgecolor='#b91c1c',lw=1.4,zorder=5))
    ax.set_xlim(-118,-86);ax.set_ylim(14,33);ax.set_aspect(1/math.cos(math.radians(23.5)));ax.set_xticks([]);ax.set_yticks([])
    ax.set_title('Mexico · Jalisco in orange',fontsize=8.5,fontweight='bold',color='#111827',pad=4)
    for s in ax.spines.values():s.set_color('#6b7280');s.set_linewidth(.8)

def main():
    if __import__("os").environ.get("JALISCO_ALLOW_NETWORK") != "1":
        print("Using cached basemap only; missing resources will stop this step.")
    d=pd.read_csv(DATA)
    cmap=plt.get_cmap('YlOrRd');norm=plt.Normalize(25,85)
    fig=plt.figure(figsize=(17,11),facecolor='white')
    gs=fig.add_gridspec(2,3,width_ratios=[2.35,1.05,1.05],height_ratios=[1.65,1],hspace=.22,wspace=.16,left=.055,right=.975,top=.885,bottom=.075)
    ax=fig.add_subplot(gs[:,0]);axins=fig.add_subplot(gs[0,1]);axleg=fig.add_subplot(gs[0,2]);axc=fig.add_subplot(gs[1,1]);axz=fig.add_subplot(gs[1,2])
    extent=(-104.22,19.58,-102.22,21.78)
    basemap(ax,extent,9);graticule(ax,extent,.5,.5,fs=8)
    # zoom footprints
    for ext in [(-103.40,20.39,-103.27,20.45),(-103.515,19.725,-103.44,19.785)]:
        x0,y0=merc(ext[0],ext[1]);x1,y1=merc(ext[2],ext[3]);ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='#0369a1',lw=1.5,ls='--',zorder=8))
    offsets={'AA-01':(-42,12),'RS-04':(10,10),'RZ-01':(10,-16),'AA-02':(-46,-18),'RS-01':(-48,8),'CS-01':(12,8),'18':(-28,10),'RS-06':(10,8)}
    plot_points(ax,d,cmap,norm,label_keys=list(offsets),label_fs=8,offsets=offsets)
    # body labels
    labels=[('Río Verde',-102.78,21.38),('Río Santiago',-103.72,20.88),('Río Zula-Lerma',-102.48,20.48),('Cajititlán',-103.48,20.42),('Zapotlán',-103.62,19.76),('Guadalajara',-103.43,20.65)]
    for t,lon,lat in labels:
        x,y=merc(lon,lat);ax.text(x,y,t,fontsize=9.5,fontweight='bold',color='#164e63',ha='center',zorder=9,path_effects=[pe.withStroke(linewidth=3.5,foreground='white',alpha=.9)])
    scalebar(ax,extent,50,2);north(ax);ax.set_title('Stations and socio-environmental water vulnerability index',fontsize=13,fontweight='bold',loc='left',color='#111827',pad=8)
    ax.set_xlabel('Longitude',fontsize=9);ax.set_ylabel('Latitude',fontsize=9)
    inset(axins,extent)
    # legend panel
    axleg.axis('off');axleg.set_title('How to read the map',fontsize=11,fontweight='bold',loc='left',color='#111827')
    markers={'Laguna de Cajititlán':'o','Laguna de Zapotlán':'s','Río Santiago':'^','Río Verde':'D','Río Zula-Lerma':'P'}
    handles=[Line2D([0],[0],marker=m,color='none',markerfacecolor='#fca5a5',markeredgecolor='#111827',markersize=9,label=b) for b,m in markers.items()]
    leg=axleg.legend(handles=handles,title='Water body (symbol shape)',loc='upper left',frameon=False,fontsize=8.5,title_fontsize=9)
    axleg.add_artist(leg)
    # size examples manually
    axleg.text(0,.43,'Color and size: socio-environmental water vulnerability index',fontsize=9,fontweight='bold',transform=axleg.transAxes)
    for i,val in enumerate([30,50,70]):
        axleg.scatter([.12+i*.28],[.32],s=38+val*1.55,c=[val],cmap=cmap,norm=norm,edgecolors='#111827',transform=axleg.transAxes,clip_on=False)
        axleg.text(.12+i*.28,.235,str(val),ha='center',fontsize=8.5,transform=axleg.transAxes)
    sm=plt.cm.ScalarMappable(norm=norm,cmap=cmap);cb=fig.colorbar(sm,ax=axleg,orientation='horizontal',fraction=.055,pad=.02,aspect=22)
    cb.set_label('Socio-environmental water vulnerability index (0-100)',fontsize=8.5);cb.ax.tick_params(labelsize=8)
    axleg.text(0,.015,'Index = 100 x (0.35 risk + 0.25 population\n+ 0.25 vulnerability + 0.15 deficit).\nComponents are percentiles across 50 coordinates.',fontsize=8.2,color='#374151',transform=axleg.transAxes,va='bottom')
    # zooms
    zooms=[(axc,'Zoom · Laguna de Cajititlán',(-103.40,20.39,-103.27,20.45),13,2), (axz,'Zoom · Laguna de Zapotlán',(-103.515,19.725,-103.44,19.785),13,2)]
    for a,title,ext,z,km in zooms:
        basemap(a,ext,z);graticule(a,ext,.02,.02,fs=6.5)
        sub=d[(d.lon>=ext[0])&(d.lon<=ext[2])&(d.lat>=ext[1])&(d.lat<=ext[3])]
        offs={k:v for k,v in zip(sub.station_keys,[(7,7),(-34,7),(7,-15),(-34,-15)]*10)};offs.update({'LC-02;15':(-52,8),'LC-03;20':(8,8),'LC-05;22':(8,-14),'LC-04;16':(-52,-14),'18':(8,-15),'17':(8,-15)});plot_points(a,sub,cmap,norm,label_keys=list(sub.station_keys),label_fs=6.7,offsets=offs)
        scalebar(a,ext,km,2);north(a);a.set_title(title,fontsize=10.5,fontweight='bold',loc='left',color='#111827',pad=6)
    fig.suptitle('Jalisco, Mexico: equitable water-quality monitoring priority',fontsize=19,fontweight='bold',color='#111827',x=.055,ha='left',y=.965)
    fig.text(.055,.925,'50 unique coordinates · fecal coliforms above 10,000 MPN/100 mL · observed risk, exposed population, vulnerability, and monitoring deficit',fontsize=11,color='#374151')
    fig.text(.055,.025,'Basemap: Esri, HERE, Garmin, FAO, NOAA, USGS, © OpenStreetMap contributors · Inset boundaries: Mexico states GeoJSON (angelnmara/geojson) · Data: justice_index_stations.csv · Web Mercator projection; WGS84 latitude/longitude graticule.',fontsize=7.5,color='#4b5563')
    fig.text(.975,.025,'2026-12-18',fontsize=7.5,color='#4b5563',ha='right')
    fig.savefig(OUT/'jalisco_justice_index_professional_map.png',dpi=300,bbox_inches='tight',facecolor='white')
    fig.savefig(OUT/'jalisco_justice_index_professional_map.pdf',bbox_inches='tight',facecolor='white')
    print('saved',OUT)

if __name__=='__main__':main()
