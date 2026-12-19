#!/usr/bin/env python3
"""Infrastructure/access (OSM Overpass) + terrain (SRTM 30 m) for Jalisco stations.

Inputs : ../stations_inventory.csv (55 rows, 50 unique coordinates)
Outputs: station_features.csv (50 unique coordinates)
         features_by_clave.csv (55 station labels, aliases share features)
         osm_category_summary.csv, metadata.json, report.md
Cache  : cache/osm_<lat>_<lon>.json.gz, cache/srtm30m_samples.json

OSM is a current snapshot. It describes present access/pressure context and
must not be read as infrastructure present at every 2009-2024 sampling date.
Distances are Euclidean point-to-geometry distances, not travel times.
"""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from pipeline.paths import ROOT, RUN, TABLE, OOF, output
import argparse, gzip, hashlib, json, math, re, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests

BASE = ROOT / "infrastructure_terrain"
CACHE = BASE / "cache"
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.fr/api/interpreter",
]
HEADERS = {"User-Agent": "jalisco-socioambiental-research/1.0 (OSM access layer)",
           "Content-Type": "text/plain; charset=utf-8"}
BUFFERS = [500, 1000, 3000, 5000]
SPARSE_BUFFERS = BUFFERS + [10000]
MAJOR = {"motorway","trunk","primary","secondary","motorway_link","trunk_link","primary_link","secondary_link"}

# category -> (query radius m, buffers for counts)
CATEGORIES = {
    "road": (5000, BUFFERS), "major_road": (5000, BUFFERS), "bridge": (10000, SPARSE_BUFFERS),
    "hospital": (10000, SPARSE_BUFFERS), "health": (10000, SPARSE_BUFFERS),
    "school": (10000, SPARSE_BUFFERS), "wastewater": (10000, SPARSE_BUFFERS),
    "water_works": (10000, SPARSE_BUFFERS), "industrial": (5000, BUFFERS),
    "urban_landuse": (5000, BUFFERS), "settlement": (10000, SPARSE_BUFFERS),
    "water_body": (5000, BUFFERS), "waterway": (5000, BUFFERS),
    "drinking_water": (10000, SPARSE_BUFFERS), "public_transport": (10000, SPARSE_BUFFERS),
    "railway_station": (10000, SPARSE_BUFFERS), "dam": (10000, SPARSE_BUFFERS),
    "landfill": (10000, SPARSE_BUFFERS), "mining": (10000, SPARSE_BUFFERS),
}

def overpass_query(lat, lon):
    return overpass_query_area(f"around:5000,{lat:.6f},{lon:.6f}",
                               f"around:10000,{lat:.6f},{lon:.6f}")

def overpass_query_area(area5, area10):
    return f"""[out:json][timeout:180];
(
  way["highway"]({area5});
  nwr["bridge"]({area10});
  nwr["man_made"="bridge"]({area10});
  nwr["amenity"~"^(hospital|clinic|doctors|school|university|college|kindergarten|drinking_water)$"]({area10});
  nwr["healthcare"]({area10});
  nwr["man_made"~"^(wastewater_plant|water_works|works|dam)$"]({area10});
  nwr["landuse"~"^(industrial|residential|commercial|retail|landfill|quarry)$"]({area5});
  node["place"~"^(city|town|village|hamlet|suburb|neighbourhood)$"]({area10});
  nwr["natural"="water"]({area5});
  way["waterway"~"^(river|stream|canal|dam)$"]({area5});
  nwr["public_transport"~"^(station|stop_position|platform)$"]({area10});
  node["highway"="bus_stop"]({area10});
  nwr["railway"~"^(station|halt)$"]({area10});
  nwr["landuse"="landfill"]({area10});
);
out geom tags;"""

CLUSTER_BASINS = {"Laguna de Cajititlán": "cajititlan", "Laguna de Zapotlán": "zapotlan"}

def fetch_overpass(lat, lon, refresh=False):
    return fetch_query(overpass_query(lat, lon), f"osm_{lat:.6f}_{lon:.6f}.json.gz", refresh)

def fetch_cluster(slug, group, refresh=False):
    # bbox = station bounds expanded ~10.5 km, covering every 10 km search radius
    south, north = group.latitud.min() - 0.095, group.latitud.max() + 0.095
    west, east = group.longitud.min() - 0.102, group.longitud.max() + 0.102
    bbox = f"{south:.6f},{west:.6f},{north:.6f},{east:.6f}"
    return fetch_query(overpass_query_area(bbox, bbox), f"osm_cluster_{slug}.json.gz", refresh)

def fetch_query(q, cache_name, refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / cache_name
    if path.exists() and not refresh:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f), "cache", str(path)
    errors = []
    for attempt in range(18):
        endpoint = OVERPASS_ENDPOINTS[attempt % len(OVERPASS_ENDPOINTS)]
        try:
            r = requests.post(endpoint, data=q.encode("utf-8"), headers=HEADERS, timeout=180)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                data = r.json()
                with gzip.open(path, "wt", encoding="utf-8") as f:
                    json.dump(data, f)
                return data, endpoint, str(path)
            errors.append(f"{endpoint} HTTP {r.status_code}: {r.text[:160]!r}")
        except Exception as e:
            errors.append(f"{endpoint} {type(e).__name__}: {e}")
        time.sleep(min(45, 5 * (attempt + 1)))
    raise RuntimeError("Overpass failed: " + " | ".join(errors))

def classify(tags):
    cats = []
    hw = tags.get("highway"); amen = tags.get("amenity"); man = tags.get("man_made")
    land = tags.get("landuse")
    if hw and hw != "bus_stop":
        cats.append("road")
        if hw in MAJOR: cats.append("major_road")
    if tags.get("bridge") not in (None, "no") or man == "bridge": cats.append("bridge")
    if amen == "hospital": cats.append("hospital")
    if amen in ("hospital", "clinic", "doctors") or "healthcare" in tags: cats.append("health")
    if amen in ("school", "university", "college", "kindergarten"): cats.append("school")
    if man == "wastewater_plant": cats.append("wastewater")
    if man == "water_works": cats.append("water_works")
    if land == "industrial" or man == "works": cats.append("industrial")
    if land in ("residential", "commercial", "retail", "industrial"): cats.append("urban_landuse")
    if tags.get("place") in ("city","town","village","hamlet","suburb","neighbourhood"): cats.append("settlement")
    if tags.get("natural") == "water": cats.append("water_body")
    if tags.get("waterway") in ("river","stream","canal"): cats.append("waterway")
    if amen == "drinking_water": cats.append("drinking_water")
    if "public_transport" in tags or hw == "bus_stop": cats.append("public_transport")
    if tags.get("railway") in ("station","halt"): cats.append("railway_station")
    if tags.get("waterway") == "dam" or man == "dam": cats.append("dam")
    if land == "landfill": cats.append("landfill")
    if land == "quarry": cats.append("mining")
    return cats

def element_polylines(el):
    """Return list of (coords Nx2 lat/lon, closed bool)."""
    if el["type"] == "node" and "lat" in el:
        return [(np.array([[el["lat"], el["lon"]]], float), False)]
    out = []
    geoms = []
    if el.get("geometry"): geoms.append(el["geometry"])
    for m in el.get("members", []):
        if m.get("geometry"): geoms.append(m["geometry"])
    for g in geoms:
        pts = np.array([[p["lat"], p["lon"]] for p in g], float)
        if len(pts):
            closed = len(pts) > 3 and np.allclose(pts[0], pts[-1])
            out.append((pts, closed))
    return out

def to_xy(pts, lat0, lon0):
    x = np.radians(pts[:,1] - lon0) * 6371008.8 * math.cos(math.radians(lat0))
    y = np.radians(pts[:,0] - lat0) * 6371008.8
    return np.column_stack([x, y])

def point_in_polygon(xy):
    # station at origin; ray casting
    x, y = xy[:,0], xy[:,1]
    inside = False
    j = len(xy) - 1
    for i in range(len(xy)):
        if ((y[i] > 0) != (y[j] > 0)) and (0 < (x[j]-x[i]) * (0-y[i]) / (y[j]-y[i] + 1e-12) + x[i]):
            inside = not inside
        j = i
    return inside

def seg_distances(a, b):
    """Distance from origin to segments a->b (arrays Nx2), and segment lengths."""
    ab = b - a
    denom = np.einsum("ij,ij->i", ab, ab)
    t = np.where(denom > 0, -np.einsum("ij,ij->i", a, ab) / np.maximum(denom, 1e-12), 0.0)
    t = np.clip(t, 0, 1)
    proj = a + ab * t[:,None]
    return np.hypot(proj[:,0], proj[:,1]), np.sqrt(denom)

def clipped_length(a, b, radius, step=50.0):
    """Approximate polyline length inside circle by subsegment midpoints."""
    lengths = np.hypot(*(b-a).T)
    total = 0.0
    for p, q, L in zip(a, b, lengths):
        if L == 0: continue
        n = max(1, int(math.ceil(L / step)))
        ts = (np.arange(n) + 0.5) / n
        mids = p + (q-p) * ts[:,None]
        total += (L / n) * np.sum(np.hypot(mids[:,0], mids[:,1]) <= radius)
    return total

def polygon_area_fraction(polygons, radius, step=100.0):
    """Grid estimate of union area fraction of polygons inside circle."""
    if not polygons: return 0.0
    ax = np.arange(-radius, radius + 1, step)
    gx, gy = np.meshgrid(ax, ax)
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    pts = pts[np.hypot(pts[:,0], pts[:,1]) <= radius]
    hit = np.zeros(len(pts), bool)
    for poly in polygons:
        lo, hi = poly.min(0), poly.max(0)
        sel = np.where((pts[:,0]>=lo[0])&(pts[:,0]<=hi[0])&(pts[:,1]>=lo[1])&(pts[:,1]<=hi[1])&(~hit))[0]
        if len(sel) == 0: continue
        x, y = poly[:,0], poly[:,1]
        px, py = pts[sel,0], pts[sel,1]
        inside = np.zeros(len(sel), bool)
        j = len(poly) - 1
        for i in range(len(poly)):
            cond = ((y[i] > py) != (y[j] > py)) & (px < (x[j]-x[i])*(py-y[i])/(y[j]-y[i]+1e-12)+x[i])
            inside ^= cond
            j = i
        hit[sel[inside]] = True
    return float(hit.mean()) if len(pts) else 0.0

def osm_features(lat, lon, data):
    # per category: element min distances, names; segments for roads; polygons
    elem_dist = {c: [] for c in CATEGORIES}
    elem_name = {c: [] for c in CATEGORIES}
    road_a, road_b, major_a, major_b = [], [], [], []
    polygons = {"urban_landuse": [], "industrial": [], "water_body": []}
    seen = set(); n_elements = 0
    for el in data.get("elements", []):
        key = (el["type"], el["id"])
        if key in seen: continue
        seen.add(key)
        tags = el.get("tags", {})
        cats = classify(tags)
        if not cats: continue
        polylines = element_polylines(el)
        if not polylines: continue
        n_elements += 1
        best = np.inf
        for pts, closed in polylines:
            xy = to_xy(pts, lat, lon)
            if len(xy) == 1:
                d = float(np.hypot(*xy[0]))
            else:
                d = float(seg_distances(xy[:-1], xy[1:])[0].min())
                if closed and point_in_polygon(xy): d = 0.0
            best = min(best, d)
            if "road" in cats and len(xy) > 1:
                road_a.append(xy[:-1]); road_b.append(xy[1:])
                if "major_road" in cats:
                    major_a.append(xy[:-1]); major_b.append(xy[1:])
            if closed:
                for c in polygons:
                    if c in cats: polygons[c].append(xy)
        for c in cats:
            elem_dist[c].append(best)
            elem_name[c].append(tags.get("name", ""))
    f = {"osm_elements_used": n_elements}
    for c, (radius, buffers) in CATEGORIES.items():
        d = np.array(elem_dist[c], float)
        f[f"{c}_nearest_m"] = float(d.min()) if len(d) else np.nan
        f[f"{c}_nearest_censored_{radius}m"] = int(len(d) == 0 or d.min() > radius)
        if len(d):
            f[f"{c}_nearest_name"] = elem_name[c][int(np.argmin(d))]
        for r in buffers:
            f[f"{c}_count_{r}m"] = int(np.sum(d <= r))
    for label, (aa, bb) in {"road": (road_a, road_b), "major_road": (major_a, major_b)}.items():
        if aa:
            A = np.vstack(aa); B = np.vstack(bb)
            for r in BUFFERS:
                km = clipped_length(A, B, r) / 1000.0
                f[f"{label}_length_km_{r}m"] = km
                f[f"{label}_density_km_km2_{r}m"] = km / (math.pi * (r/1000)**2)
        else:
            for r in BUFFERS:
                f[f"{label}_length_km_{r}m"] = 0.0
                f[f"{label}_density_km_km2_{r}m"] = 0.0
    for c in polygons:
        for r in [1000, 3000, 5000]:
            f[f"{c}_area_fraction_{r}m"] = polygon_area_fraction(polygons[c], r)
    # shore proxy: nearest water polygon edge or waterway line; 0 if inside water polygon
    shore = np.nanmin([f["water_body_nearest_m"], f["waterway_nearest_m"]]) \
        if not (np.isnan(f["water_body_nearest_m"]) and np.isnan(f["waterway_nearest_m"])) else np.nan
    f["shore_or_waterway_nearest_m"] = float(shore) if shore == shore else np.nan
    return f

# ---------------- SRTM 30 m via OpenTopoData ----------------
def offset_latlon(lat, lon, dx_m, dy_m):
    return (lat + math.degrees(dy_m / 6371008.8),
            lon + math.degrees(dx_m / (6371008.8 * math.cos(math.radians(lat)))))

def fetch_srtm(points, refresh=False):
    """points: list of (lat,lon). Returns elevations list, with cache keyed by coords."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / "srtm30m_samples.json"
    cache = json.loads(path.read_text()) if path.exists() and not refresh else {}
    todo = []
    for lat, lon in points:
        k = f"{lat:.6f},{lon:.6f}"
        if k not in cache: todo.append((k, lat, lon))
    for i in range(0, len(todo), 100):
        batch = todo[i:i+100]
        locs = "|".join(f"{lat:.6f},{lon:.6f}" for _, lat, lon in batch)
        r = requests.get("https://api.opentopodata.org/v1/srtm30m",
                         params={"locations": locs},
                         headers={"User-Agent": HEADERS["User-Agent"]}, timeout=60)
        r.raise_for_status()
        payload = r.json()
        assert payload["status"] == "OK", payload
        for (k, _, _), res in zip(batch, payload["results"]):
            cache[k] = res["elevation"]
        path.write_text(json.dumps(cache))
        time.sleep(1.1)  # public API limit: 1 call/s, 100 locations/call
    return [cache[f"{lat:.6f},{lon:.6f}"] for lat, lon in points]

def terrain_features(stations, refresh=False):
    offsets_grid = [-1000,-500,-250,0,250,500,1000]
    samples = []  # (station idx, dx, dy)
    points = []
    for idx, (_, s) in enumerate(stations.iterrows()):
        offs = [(dx,dy) for dx in offsets_grid for dy in offsets_grid]
        offs += [(30,0),(-30,0),(0,30),(0,-30),(90,0),(-90,0),(0,90),(0,-90)]
        for dx, dy in offs:
            samples.append((idx, dx, dy))
            points.append(offset_latlon(s.latitud, s.longitud, dx, dy))
    elev = fetch_srtm(points, refresh=refresh)
    by_station = {}
    for (idx, dx, dy), e in zip(samples, elev):
        by_station.setdefault(idx, {})[(dx,dy)] = e
    rows = []
    for idx in range(len(stations)):
        g = by_station[idx]
        f = {}
        center = g[(0,0)]
        f["srtm30_elevation_m"] = center
        for step in (30, 90):
            dzdx = (g[(step,0)] - g[(-step,0)]) / (2*step)
            dzdy = (g[(0,step)] - g[(0,-step)]) / (2*step)
            slope = math.degrees(math.atan(math.hypot(dzdx, dzdy)))
            f[f"srtm30_slope_deg_{step}m"] = slope
            f[f"srtm30_slope_percent_{step}m"] = 100*math.hypot(dzdx, dzdy)
            # aspect: downslope direction, degrees clockwise from north; NaN if flat
            f[f"srtm30_aspect_deg_{step}m"] = (math.degrees(math.atan2(-dzdx, -dzdy)) % 360) \
                if math.hypot(dzdx, dzdy) > 0 else np.nan
        for radius in (250, 500, 1000):
            vals = np.array([e for (dx,dy), e in g.items()
                             if dx in offsets_grid and dy in offsets_grid
                             and math.hypot(dx,dy) <= radius and e is not None], float)
            f[f"srtm30_elev_mean_{radius}m"] = float(vals.mean())
            f[f"srtm30_elev_std_{radius}m"] = float(vals.std())
            f[f"srtm30_relief_{radius}m"] = float(vals.max() - vals.min())
            f[f"srtm30_tpi_{radius}m"] = float(center - vals.mean())
            f[f"srtm30_grid_n_{radius}m"] = int(len(vals))
        f["srtm30_roughness_std_250m"] = f["srtm30_elev_std_250m"]
        rows.append(f)
    return pd.DataFrame(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--force", action="store_true", help="download again even if outputs/cache exist")
    ap.add_argument("--shard", default=None, help="i/n: only prefetch Overpass cache for shard i of n")
    args = ap.parse_args()
    outputs=[BASE/"station_features.csv",BASE/"features_by_clave.csv",BASE/"metadata.json"]
    if not (args.force or args.refresh or args.shard) and all(x.exists() for x in outputs):
        print("Infrastructure outputs already present; skipping download and rebuild. Use --force to download again."); return
    if args.force: args.refresh=True
    inv = pd.read_csv(ROOT / "stations_inventory.csv")
    stations = inv.drop_duplicates(["latitud","longitud"]).reset_index(drop=True)
    aliases = inv.groupby(["latitud","longitud"]).agg(
        claves=("Clave", lambda x: ";".join(map(str,x))),
        descriptions=("Descripción", lambda x: ";".join(map(str,x))),
        n_aliases=("Clave","count")).reset_index()
    stations = stations.merge(aliases, on=["latitud","longitud"], how="left")
    stations.insert(0, "station_coord_id",
                    [f"JAL{i+1:02d}" for i in range(len(stations))])
    if args.shard:
        i, n = map(int, args.shard.split("/"))
        if i == 0:
            for basin, slug in CLUSTER_BASINS.items():
                data, source, _ = fetch_cluster(slug, stations[stations.Cuenca == basin], refresh=args.refresh)
                print("shard", args.shard, "cluster", slug, len(data.get("elements", [])), source, flush=True)
        for idx, s in stations.iterrows():
            if s.Cuenca in CLUSTER_BASINS or idx % n != i: continue
            data, source, _ = fetch_overpass(s.latitud, s.longitud, refresh=args.refresh)
            print("shard", args.shard, s.station_coord_id, s.Clave, len(data.get("elements", [])), source, flush=True)
        return
    rows, sources, timestamps = [], [], []
    cluster_data = {}
    for basin, slug in CLUSTER_BASINS.items():
        cluster_data[basin] = fetch_cluster(slug, stations[stations.Cuenca == basin], refresh=args.refresh)
    for _, s in stations.iterrows():
        if s.Cuenca in cluster_data:
            data, source, _ = cluster_data[s.Cuenca]
        else:
            data, source, _ = fetch_overpass(s.latitud, s.longitud, refresh=args.refresh)
        sources.append(source)
        timestamps.append(data.get("osm3s", {}).get("timestamp_osm_base"))
        rows.append(osm_features(s.latitud, s.longitud, data))
        print(s.station_coord_id, s.Clave, "elements", rows[-1]["osm_elements_used"], flush=True)
    osm = pd.DataFrame(rows)
    terr = terrain_features(stations, refresh=args.refresh)
    out = pd.concat([stations.reset_index(drop=True), osm, terr], axis=1)
    out.to_csv(BASE / "station_features.csv", index=False)
    by_clave = inv.merge(out.drop(columns=["Clave","Descripción","Cuenca"]),
                         on=["latitud","longitud"], how="left")
    by_clave.to_csv(BASE / "features_by_clave.csv", index=False)
    summary = []
    for c in CATEGORIES:
        col = f"{c}_nearest_m"
        summary.append({"category": c, "query_radius_m": CATEGORIES[c][0],
                        "stations_with_feature_in_radius": int((out[col] <= CATEGORIES[c][0]).sum()),
                        "stations_total": len(out),
                        "median_nearest_m": float(out[col].median()) if out[col].notna().any() else None,
                        "max_nearest_m": float(out[col].max()) if out[col].notna().any() else None})
    pd.DataFrame(summary).to_csv(BASE / "osm_category_summary.csv", index=False)
    meta = {
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "stations_unique_coordinates": int(len(out)), "station_labels": int(len(by_clave)),
        "osm_source": "OpenStreetMap via Overpass API (ODbL)",
        "overpass_endpoints_used": sorted(set(sources)), "overpass_endpoint_pool": OVERPASS_ENDPOINTS,
        "osm_base_timestamps_returned": sorted(set(t for t in timestamps if t)),
        "overpass_query_template": overpass_query(0, 0),
        "terrain_source": "SRTM 30 m via OpenTopoData API dataset srtm30m",
        "buffers_m": BUFFERS, "sparse_buffers_m": SPARSE_BUFFERS,
        "notes": ["Euclidean distances, not travel time",
                  "OSM current snapshot, not historical infrastructure at sampling date",
                  "nearest distance NaN means none found inside query radius (censored)",
                  "area fractions are 100 m grid estimates of polygon union inside circle",
                  "road length inside circle approximated by 50 m subsegment midpoints",
                  "SRTM sampled on 250-1000 m grid plus 30/90 m cross for slope/aspect"],
    }
    (BASE / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    write_report(out, summary, meta)
    print("Wrote", len(out), "unique-coordinate rows;", len(by_clave), "clave rows")

def write_report(out, summary, meta):
    lines = ["# Jalisco: infrastructure, access, and terrain", "",
             f"Generated at {meta['generated_utc']}.", "",
             "## Coverage", "",
             f"- {meta['stations_unique_coordinates']} unique coordinates and {meta['station_labels']} station labels (aliases share a row).",
             f"- OSM via Overpass, endpoint pool: {', '.join(meta['overpass_endpoint_pool'])}; the final run read the raw cache.",
             f"- Returned OSM database timestamp: {', '.join(meta['osm_base_timestamps_returned']) or 'not returned'}.",
             "- Terrain: SRTM 30 m via OpenTopoData (`srtm30m`), a 250-1000 m grid, and a 30/90 m cross for slope and aspect.", "",
             "## OSM categories: stations with a feature inside the search radius", "",
             "| Category | Radius (m) | Stations | Median distance to nearest feature (m) |",
             "|---|---:|---:|---:|"]
    for s in summary:
        med = f"{s['median_nearest_m']:.0f}" if s["median_nearest_m"] is not None else "no feature"
        lines.append(f"| {s['category']} | {s['query_radius_m']} | {s['stations_with_feature_in_radius']}/{s['stations_total']} | {med} |")
    lines += ["", "## Terrain by water body (medians)", "",
              "| Water body | SRTM elevation (m) | 90 m slope (degrees) | 1 km relief (m) | Distance to road (m) | Distance to settlement (m) |",
              "|---|---:|---:|---:|---:|---:|"]
    for cuenca, g in out.groupby("Cuenca"):
        lines.append(f"| {cuenca} | {g.srtm30_elevation_m.median():.0f} | {g.srtm30_slope_deg_90m.median():.1f} | "
                     f"{g.srtm30_relief_1000m.median():.0f} | {g.road_nearest_m.median():.0f} | "
                     f"{g.settlement_nearest_m.median():.0f} |")
    lines += ["", "## Files", "",
              "- `03_infrastructure_terrain.py`: reproducible script with the full Overpass query.",
              "- `station_features.csv`: one row per unique coordinate.",
              "- `features_by_clave.csv`: one row per station label, ready to join by the source key `Clave`.",
              "- `osm_category_summary.csv`, `metadata.json`, and `cache/` with raw OSM responses and SRTM samples.", "",
              "## Limitations", "",
              "- OSM is a current snapshot. Present-day infrastructure applied to 2009-2024 samples measures current access and pressure context, with declared anachronism.",
              "- OSM completeness varies between urban and rural areas. Absence of a hospital, school, or treatment plant in OSM may reflect missing mapping.",
              "- Distance is Euclidean to the geometry. Travel time requires a road network and routing, a separate step.",
              "- Distance to shore is a proxy: the nearest OSM water feature or watercourse. A station inside a water polygon receives zero.",
              "- SRTM is a 2000 surface model, with noise over water, vegetation, and urban areas. Slope at a lake or river station measures the sampled surroundings and should be read as context.",
              "- Urban, industrial, and water area fractions are 100 m grid estimates inside the circle. Road length uses 50 m subsegments.",
              "- An empty `nearest_m` means no feature was found. A value above the nominal radius comes from the lake-basin bounding box and is flagged in `*_nearest_censored_*`.",
              "- Overpass mirrors returned different database timestamps, including one from 2026-07-24. The layer mixes nearby OSM snapshots, with dates in `metadata.json`.", ""]
    (BASE / "report.md").write_text("\n".join(lines), encoding="utf-8")

if __name__ == "__main__":
    main()
