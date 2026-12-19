#!/usr/bin/env python3
"""Extract MOD13Q1, MOD11A2 and ESA WorldCover buffer features for Jalisco.

Sources are public COGs mirrored by Microsoft Planetary Computer (MODIS
Collection 6.1) and the public ESA WorldCover AWS bucket. MODIS features use
only composites ending strictly before each collection date.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import hashlib, json, math, os, time
import numpy as np
import pandas as pd
import requests
import rasterio
from rasterio.windows import Window

OUT=ROOT/'landscape'
CACHE=OUT/'cache'; CACHE.mkdir(exist_ok=True)
BUFFERS=[500,1000,3000,5000,10000]
STAC='https://planetarycomputer.microsoft.com/api/stac/v1/search'
SIGN='https://planetarycomputer.microsoft.com/api/sas/v1/sign'
R_EARTH=6371007.181
session=requests.Session()
MIN_BUFFER_COVERAGE=0.8  # tile-edge buffers below this are missing, not partial means
MIN_VALID_FRACTION=0.2   # QA-valid share of the full buffer required for a mean
QA_RULES={
 # MOD13Q1 pixel_reliability: -1 fill, 0 good, 1 marginal, 2 snow/ice, 3 cloudy
 "250m_16_days_pixel_reliability": lambda q: np.isin(q,[0,1]),
 # MOD11A2 QC bits 0-1 produced quality (0 good, 1 other), bits 6-7 LST error (<=2 means <=3 K)
 "QC_Day": lambda q: (np.isin(q & 3,[0,1])) & (((q>>6)&3)<=2),
 "QC_Night": lambda q: (np.isin(q & 3,[0,1])) & (((q>>6)&3)<=2),
}
FORCE=False

def sign(href):
    r=session.get(SIGN,params={'href':href},timeout=60);r.raise_for_status();return r.json()['href']

def stac_items(collection,bbox,start,end):
    body={'collections':[collection],'bbox':bbox,'datetime':f'{start}/{end}','limit':1000}
    items=[];url=STAC
    while url:
        r=session.post(url,json=body,timeout=120);r.raise_for_status();d=r.json()
        items += [f for f in d['features'] if f['id'].startswith('MOD')]
        nxt=[l for l in d.get('links',[]) if l.get('rel')=='next']
        if not nxt:break
        url=nxt[0]['href'];body=nxt[0].get('body',body)
    return items

def xy(lon,lat):
    return R_EARTH*np.deg2rad(lon)*np.cos(np.deg2rad(lat)),R_EARTH*np.deg2rad(lat)

def zonal(arr,transform,stations,scale,valid,offset=0.0,qa=None,qa_band=None):
    # arr window, transform affine tuple a,b,c,d,e,f
    a,b,c,d,e,f=transform
    rows=[]
    for _,s in stations.iterrows():
        sx,sy=xy(s.lon,s.lat)
        col=(sx-c)/a;row=(sy-f)/e
        rad=int(np.ceil(10000/abs(a)))+1
        r0,r1=max(0,int(row)-rad),min(arr.shape[0],int(row)+rad+1)
        c0,c1=max(0,int(col)-rad),min(arr.shape[1],int(col)+rad+1)
        sub=arr[r0:r1,c0:c1].astype(float)
        yy,xx=np.mgrid[r0:r1,c0:c1]
        px=c+(xx+0.5)*a;py=f+(yy+0.5)*e
        dist=np.sqrt((px-sx)**2+(py-sy)**2)
        ok=(sub>=valid[0])&(sub<=valid[1])
        if qa is not None: ok &= QA_RULES[qa_band](qa[r0:r1,c0:c1])
        vals=sub*scale+offset
        rec={'station_coord_id':s.station_coord_id}
        pixel_area=abs(a*e)
        for buf in BUFFERS:
            m=ok&(dist<=buf);tot=(dist<=buf).sum()
            expected=max(1.0,math.pi*buf*buf/pixel_area)
            coverage=min(1.0,tot/expected); valid_fraction=m.sum()/expected
            rec[f'buffer_coverage_fraction_{buf}m']=float(coverage)
            rec[f'valid_fraction_{buf}m']=float(valid_fraction)
            usable=m.any() and coverage>=MIN_BUFFER_COVERAGE and valid_fraction>=MIN_VALID_FRACTION
            rec[f'mean_{buf}m']=float(np.mean(vals[m])) if usable else np.nan
            rec[f'median_{buf}m']=float(np.median(vals[m])) if usable else np.nan
            rec[f'std_{buf}m']=float(np.std(vals[m])) if usable else np.nan
        rows.append(rec)
    return rows

def process_item(args):
    item,stations,bands=args
    cache=CACHE/(item['id']+'.qa_v2.json')  # QA/native-resolution cache; old numeric-range cache is not reused
    if cache.exists() and not FORCE:return item['id'],json.loads(cache.read_text())
    # stations whose 10km buffer can intersect tile: use proj geometry bounds
    coords=np.array(item['properties']['proj:geometry']['coordinates'][0])
    xmin,ymin=coords.min(axis=0);xmax,ymax=coords.max(axis=0)
    sx,sy=xy(stations.lon.values,stations.lat.values)
    keep=(sx>=xmin-10000)&(sx<=xmax+10000)&(sy>=ymin-10000)&(sy<=ymax+10000)
    st=stations[keep].copy()
    result={'item_id':item['id'],'start':item['properties']['start_datetime'][:10],'end':item['properties']['end_datetime'][:10],'bands':{}}
    if len(st)==0:
        cache.write_text(json.dumps(result));return item['id'],result
    ssx,ssy=xy(st.lon.values,st.lat.values)
    bounds=(ssx.min()-10000,ssy.min()-10000,ssx.max()+10000,ssy.max()+10000)
    for band,scale,valid,offset,qa_band in bands:
        href=sign(item['assets'][band]['href'])
        with rasterio.open(href) as ds:
            win=rasterio.windows.from_bounds(*bounds,transform=ds.transform)
            win=win.intersection(Window(0,0,ds.width,ds.height))
            tr=ds.window_transform(win)
            arr=ds.read(1,window=win)  # native resolution; no coarse resampling
            transform=(tr.a,tr.b,tr.c,tr.d,tr.e,tr.f)
        qa=None
        if qa_band and qa_band in item['assets']:
            with rasterio.open(sign(item['assets'][qa_band]['href'])) as ds:
                win=rasterio.windows.from_bounds(*bounds,transform=ds.transform)
                win=win.intersection(Window(0,0,ds.width,ds.height))
                qa=ds.read(1,window=win)
            if qa.shape!=arr.shape: raise ValueError(f'QA shape mismatch {item["id"]} {band}')
        result['bands'][band]=zonal(arr,transform,st,scale,valid,offset,qa,qa_band)
    cache.write_text(json.dumps(result))
    return item['id'],result

def extract_modis(collection,bands,stations,bbox):
    items=stac_items(collection,bbox,'2008-12-01','2024-02-29')
    chosen={}
    for it in items:
        key=(it['properties']['modis:horizontal-tile'],it['properties']['modis:vertical-tile'],it['properties']['end_datetime'][:7])
        if key not in chosen or it['properties']['end_datetime']>chosen[key]['properties']['end_datetime']:chosen[key]=it
    items=sorted(chosen.values(),key=lambda x:x['properties']['end_datetime'])
    print(collection,'terra items',len(items),flush=True)
    rows=[]
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs=[ex.submit(process_item,(it,stations,bands)) for it in items]
        for i,f in enumerate(as_completed(futs),1):
            item_id,res=f.result()
            for band,recs in res['bands'].items():
                for rec in recs:rows.append({'product':collection,'item_id':item_id,'composite_start':res['start'],'composite_end':res['end'],'band':band,**rec})
            if i%100==0:print(collection,i,'/',len(items),flush=True)
    return pd.DataFrame(rows)

def landcover(stations):
    # ESA WorldCover 2021 v200 public COGs, 3-degree tiles.
    tiles={}
    for lat0 in [18,21]:
        name=f'N{lat0:02d}W105'
        tiles[lat0]=f'https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{name}_Map.tif'
    classes={10:'tree',20:'shrub',30:'grass',40:'crop',50:'built',60:'bare',70:'snow',80:'water',90:'wetland',95:'mangrove',100:'moss'}
    rows=[]
    datasets={k:rasterio.open(v) for k,v in tiles.items()}
    try:
        for _,s in stations.iterrows():
            # choose tile containing point; buffers crossing 21N use both by reading each and combining counts
            counts={buf:{c:0 for c in classes} for buf in BUFFERS};totals={buf:0 for buf in BUFFERS}
            for ds in datasets.values():
                # window in degrees, decimate x5 to about 50 m for stable fractions
                dlat=10000/111320;dlong=10000/(111320*np.cos(np.deg2rad(s.lat)))
                win=rasterio.windows.from_bounds(s.lon-dlong,s.lat-dlat,s.lon+dlong,s.lat+dlat,transform=ds.transform)
                try:win=win.intersection(Window(0,0,ds.width,ds.height))
                except Exception:continue
                if win.width<=0 or win.height<=0:continue
                out_h=max(1,int(win.height//5));out_w=max(1,int(win.width//5))
                arr=ds.read(1,window=win,out_shape=(out_h,out_w),resampling=rasterio.enums.Resampling.nearest)
                tr=ds.window_transform(win);a=tr.a*win.width/out_w;e=tr.e*win.height/out_h
                yy,xx=np.mgrid[0:out_h,0:out_w]
                px=tr.c+(xx+0.5)*a;py=tr.f+(yy+0.5)*e
                dist=np.sqrt(((px-s.lon)*111320*np.cos(np.deg2rad(s.lat)))**2+((py-s.lat)*111320)**2)
                for buf in BUFFERS:
                    m=dist<=buf;totals[buf]+=int(m.sum())
                    vals,cnts=np.unique(arr[m],return_counts=True)
                    for v,c in zip(vals,cnts):
                        if int(v) in counts[buf]:counts[buf][int(v)]+=int(c)
            rec={'station_coord_id':s.station_coord_id}
            for buf in BUFFERS:
                for code,name in classes.items():rec[f'lc_{name}_{buf}m']=counts[buf][code]/totals[buf] if totals[buf] else np.nan
            rows.append(rec)
    finally:
        for ds in datasets.values():ds.close()
    return pd.DataFrame(rows)

def lagged_features(collections,modis):
    # one row per collection; latest prior composite and mean of prior 90d composites
    out=[]
    band_names={'250m_16_days_NDVI':'ndvi','250m_16_days_EVI':'evi','LST_Day_1km':'lst_day_c','LST_Night_1km':'lst_night_c'}
    modis=modis.copy();modis['composite_end']=pd.to_datetime(modis.composite_end)
    grouped={(sid,band):g.sort_values('composite_end') for (sid,band),g in modis.groupby(['station_coord_id','band'])}
    for idx,c in collections.iterrows():
        rec={'collection_index':idx}
        for band,short in band_names.items():
            g=grouped.get((c.station_coord_id,band))
            if g is None:continue
            prior=g[g.composite_end<c.date]
            if len(prior)==0:continue
            latest=prior.iloc[-1];rec[f'{short}_lag_days']=int((c.date-latest.composite_end).days)
            recent=prior[prior.composite_end>=c.date-pd.Timedelta(days=90)]
            for buf in BUFFERS:
                rec[f'{short}_latest_{buf}m']=latest[f'mean_{buf}m']
                rec[f'{short}_mean90_{buf}m']=recent[f'mean_{buf}m'].mean()
                rec[f'{short}_valid90_{buf}m']=recent[f'valid_fraction_{buf}m'].mean()
                rec[f'{short}_latest_valid_{buf}m']=latest[f'valid_fraction_{buf}m']
                rec[f'{short}_latest_buffer_coverage_{buf}m']=latest[f'buffer_coverage_fraction_{buf}m']
        out.append(rec)
    return pd.DataFrame(out).set_index('collection_index')

def ablation(df):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score,brier_score_loss,roc_auc_score
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    climate=['precip_sum_7d','precip_sum_30d','precip_sum_90d','precip_api30','dry_days_before','month_sin','month_cos']
    landscape=[]
    for short in ['ndvi','evi','lst_day_c','lst_night_c']:
        for buf in [1000,3000,10000]:landscape += [f'{short}_latest_{buf}m',f'{short}_mean90_{buf}m']
    for name in ['tree','crop','built','water','grass','bare']:
        for buf in [1000,3000,10000]:landscape.append(f'lc_{name}_{buf}m')
    sets={
      'core5':['temp','ph','do','ec_log','turb_log1p'],
      'core5_climate':['temp','ph','do','ec_log','turb_log1p']+climate,
      'core5_landscape':['temp','ph','do','ec_log','turb_log1p']+landscape,
      'core5_climate_landscape':['temp','ph','do','ec_log','turb_log1p']+climate+landscape,
      'landscape_only':landscape,
      'probe4':['temp','ph','do','ec_log'],
      'probe4_climate_landscape':['temp','ph','do','ec_log']+climate+landscape,
    }
    models={'Logistic':lambda:make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=1,max_iter=1000)),
            'HGB':lambda:make_pipeline(SimpleImputer(strategy='median'),HistGradientBoostingClassifier(max_iter=120,learning_rate=.06,max_leaf_nodes=15,random_state=42))}  # imputer fitted inside each training fold
    rows=[]
    df=df[df.y.notna() & df.ph.between(0,14)].copy()  # pH domain QC: stored 848 excluded
    for scope,data in [('core5_4bodies',df[df.turb.notna()]),('probe4_5bodies',df)]:
        for scheme in ['body','body_time','temporal']:
            folds=[]
            if scheme=='temporal':folds=[('2022+',data.date<'2022-01-01',data.date>='2022-01-01')]
            else:
                for b in sorted(data.body.unique()):
                    if scheme=='body':folds.append((b,data.body!=b,data.body==b))
                    else:folds.append((b,(data.body!=b)&(data.date<'2022-01-01'),(data.body==b)&(data.date>='2022-01-01')))
            for set_name,feats in sets.items():
                if scope.startswith('probe4') and set_name.startswith('core5'):continue
                if scope.startswith('core5') and set_name.startswith('probe4'):continue
                X=data[feats].copy()  # no global median imputation before the split
                for model_name,make in models.items():
                    fr=[]
                    for fold,tr,te in folds:
                        m=make();m.fit(X[tr.values],data.y[tr.values]);p=m.predict_proba(X[te.values])[:,1];y=data.y[te.values].values
                        k=max(1,int(round(.3*len(y))));cap=y[np.argsort(-p)[:k]].sum()/y.sum()
                        fr.append({'scope':scope,'scheme':scheme,'fold':fold,'feature_set':set_name,'model':model_name,'n_test':len(y),'auc':roc_auc_score(y,p),'ap':average_precision_score(y,p),'brier':brier_score_loss(y,p),'capture30':cap})
                    rows += fr
    per=pd.DataFrame(rows)
    macro=per.groupby(['scope','scheme','feature_set','model'])[['auc','ap','brier','capture30']].mean().reset_index()
    return per,macro

def main():
    global FORCE
    ap=argparse.ArgumentParser(); ap.add_argument('--force',action='store_true',help='download again even if outputs/cache exist'); args=ap.parse_args(); FORCE=args.force
    if not args.force and (OUT/"analytic_table_landscape.csv").exists():
        print("Landscape analytic table already present; skipping download and rebuild. Use --force to download again."); return
    inv=pd.read_csv(ROOT/'stations_inventory.csv')
    stations=inv.drop_duplicates(['latitud','longitud']).copy().reset_index(drop=True)
    stations['station_coord_id']=[f'S{i+1:02d}' for i in range(len(stations))]
    stations=stations.rename(columns={'latitud':'lat','longitud':'lon'})
    stations.to_csv(OUT/'stations_unique.csv',index=False)
    coll=pd.read_csv(ROOT/'analytic_table_climate.csv',parse_dates=['date'])
    key=stations.set_index(['lat','lon'])['station_coord_id'].to_dict()
    coll['station_coord_id']=[key[(lat,lon)] for lat,lon in zip(coll.lat,coll.lon)]
    bbox=[stations.lon.min()-.15,stations.lat.min()-.15,stations.lon.max()+.15,stations.lat.max()+.15]
    mod13=extract_modis('modis-13Q1-061',[('250m_16_days_NDVI',.0001,(-2000,10000),0,'250m_16_days_pixel_reliability'),('250m_16_days_EVI',.0001,(-2000,10000),0,'250m_16_days_pixel_reliability')],stations,bbox)
    mod11=extract_modis('modis-11A2-061',[('LST_Day_1km',.02,(7500,65535),-273.15,'QC_Day'),('LST_Night_1km',.02,(7500,65535),-273.15,'QC_Night')],stations,bbox)
    modis=pd.concat([mod13,mod11],ignore_index=True)
    modis.to_csv(OUT/'modis_buffer_timeseries.csv',index=False)
    lc=landcover(stations);lc.to_csv(OUT/'landcover_buffer_fractions.csv',index=False)
    lag=lagged_features(coll,modis)
    analytic=coll.join(lag).merge(lc,on='station_coord_id',how='left')
    analytic.to_csv(OUT/'analytic_table_landscape.csv',index=False)
    per,macro=ablation(analytic)
    per.to_csv(OUT/'landscape_ablation_per_fold.csv',index=False);macro.to_csv(OUT/'landscape_ablation_macro.csv',index=False)
    coverage={}
    for c in analytic.columns:
        if any(c.startswith(p) for p in ['ndvi_','evi_','lst_','lc_']):coverage[c]=float(analytic[c].notna().mean())
    summary={'stations_unique':int(len(stations)),'collections':int(len(coll)),'modis_rows':int(len(modis)),
      'modis_items':int(modis.item_id.nunique()),'date_range':[str(coll.date.min().date()),str(coll.date.max().date())],
      'coverage':coverage,'qa_valid_fraction_by_band_buffer':{f'{b}_{buf}m':float(g[f'valid_fraction_{buf}m'].mean()) for (b),g in modis.groupby('band') for buf in BUFFERS},'buffer_coverage_by_band_buffer':{f'{b}_{buf}m':float(g[f'buffer_coverage_fraction_{buf}m'].mean()) for (b),g in modis.groupby('band') for buf in BUFFERS},'qa_rules':'MOD13Q1 pixel_reliability in {0,1}; MOD11A2 QC produced quality in {0,1} and LST error code <=2; native resolution; mean requires buffer coverage>=0.8 and QA-valid fraction>=0.2','ablation_macro':macro.to_dict('records'),
      'sources':{'MOD13Q1':'Planetary Computer modis-13Q1-061, Terra only','MOD11A2':'Planetary Computer modis-11A2-061, Terra only','landcover':'ESA WorldCover 2021 v200 public AWS COG, decimated to about 50 m for fractions'}}
    (OUT/'landscape_results.json').write_text(json.dumps(summary,indent=2))
    print(macro.round(3).to_string(index=False))
    print('saved',OUT)

if __name__=='__main__':
    with rasterio.Env(GDAL_HTTP_UNSAFESSL='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'):
        main()
