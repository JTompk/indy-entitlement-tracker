#!/usr/bin/env python3
"""
Build the data behind docs/parking.html ("Map your mile").

Not part of the Mon/Wed/Fri pipeline. Run it by hand when IndyGIS updates the
Parking layer or a new Census count lands, then commit the two outputs.

Inputs (both downloaded here, nothing local needed):
  - IndyGIS open data "Parking" polygons: the same surface-lot layer the
    Proformus study "Required Parking in Indianapolis" (Dec. 2026) is built on.
  - 2020 Census blocks for Indiana (TIGER TABBLOCK20, carries POP20).

Outputs:
  docs/data/parking_lots.json     every mapped surface lot inside Marion County,
                                  simplified for the web, each carrying its true
                                  (unsimplified) area in square feet
  docs/data/parking_context.json  county outline, populated census blocks,
                                  county totals, and the percentile table the
                                  page uses for "more than N% of residents"

Method, kept identical to the study so the page backs the report:
  - lots are clipped to the Marion County line (15,680 acres; the study prints
    15,689 from the same layer)
  - stalls = lot square feet / 330 (a stall plus its share of the aisle)
  - residents = 2020 Census block population, counted where the block's
    internal point falls inside the circle

After this, run scraper/parking_score.py: it turns these two files into the
Parking Score grid (docs/data/parking_score.json).

Requires: geopandas, pyogrio, shapely>=2  (pip install geopandas pyogrio)
Usage:    python scraper/parking_map.py            (writes into docs/data/)

Downloads are cached in the system temp folder, outside the repo; set
PARKING_CACHE to point somewhere else, or delete the folder to force a
fresh pull from IndyGIS.
"""

import io
import json
import os
import sys
import tempfile
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data"
CACHE = Path(os.environ.get("PARKING_CACHE", tempfile.gettempdir())) / "indyimby_parking"

PARKING_URL = ("https://gis.indy.gov/server/rest/services/OpenData/"
               "OpenData_Transportation/MapServer/19/query")
BLOCKS_URL = ("https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/"
              "tl_2020_18_tabblock20.zip")

SQFT_PER_STALL = 330          # the study's figure: stall + share of aisle
RADIUS_M = 1609.344           # one mile
SIMPLIFY_M = 1.0              # web geometry tolerance; areas come from the original
Q = 500000                    # coordinate quantum: 1/Q degree, about 0.2 m
UTM = 26916                   # metres, for geometry work
SPE = 2965                    # Indiana East, US feet: the layer's native grid, for areas
M2_PER_ACRE = 4046.8564224


def fetch_parking() -> gpd.GeoDataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    parts, offset = [], 0
    while True:
        f = CACHE / f"parking_{offset}.geojson"
        if not f.exists():
            url = (f"{PARKING_URL}?where=1%3D1&outFields=OBJECTID&orderByFields=OBJECTID"
                   f"&resultOffset={offset}&resultRecordCount=1000&outSR={UTM}"
                   f"&geometryPrecision=2&f=geojson")
            print(f"[parking] page at {offset}")
            f.write_bytes(urllib.request.urlopen(url, timeout=300).read())
        page = gpd.read_file(f)
        if len(page) == 0:
            break
        parts.append(page)
        if len(page) < 1000:
            break
        offset += 1000
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs=UTM)
    g = g[~g.geometry.isna()].copy()
    g["geometry"] = g.make_valid()
    return g


def fetch_blocks() -> gpd.GeoDataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    shp = CACHE / "tl_2020_18_tabblock20.shp"
    if not shp.exists():
        print("[blocks] downloading TABBLOCK20 for Indiana (about 200 MB)")
        raw = urllib.request.urlopen(BLOCKS_URL, timeout=900).read()
        zipfile.ZipFile(io.BytesIO(raw)).extractall(CACHE)
    return gpd.read_file(shp, where="COUNTYFP20='097'")


def polygons_only(geom):
    """Flatten whatever clipping returned into a list of Polygons."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if hasattr(geom, "geoms"):
        out = []
        for part in geom.geoms:
            out.extend(polygons_only(part))
        return out
    return []


def encode_ring(coords) -> list:
    """lon/lat ring -> [x0, y0, dx, dy, ...] in 1/Q degree, closing point dropped."""
    pts = np.round(np.asarray(coords)[:, :2] * Q).astype(np.int64)
    if len(pts) > 1 and (pts[0] == pts[-1]).all():
        pts = pts[:-1]
    keep = np.ones(len(pts), dtype=bool)
    keep[1:] = (np.diff(pts, axis=0) != 0).any(axis=1)
    pts = pts[keep]
    if len(pts) < 3:
        return []
    flat = np.empty((len(pts), 2), dtype=np.int64)
    flat[0] = pts[0]
    flat[1:] = np.diff(pts, axis=0)
    return flat.ravel().tolist()


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    blocks = fetch_blocks()
    b_utm = blocks.to_crs(UTM)
    county = shapely.union_all(b_utm.geometry.values)
    if county.geom_type != "Polygon":
        county = max(county.geoms, key=lambda p: p.area)
    county = shapely.Polygon(county.exterior)
    shapely.prepare(county)
    county_m2 = county.area
    pop_total = int(blocks.POP20.sum())

    lots = fetch_parking()
    print(f"[parking] {len(lots):,} polygons from IndyGIS, "
          f"{lots.area.sum() / M2_PER_ACRE:,.0f} acres before the county clip")

    # clip to the county line, then one row per polygon
    inside = shapely.contains(county, lots.geometry.values)
    clipped = np.where(inside, lots.geometry.values,
                       shapely.intersection(lots.geometry.values, county))
    rows = []
    for geom in clipped:
        rows.extend(p for p in polygons_only(geom) if p.area > 1.0)
    lots = gpd.GeoDataFrame(geometry=rows, crs=UTM)
    lots["sqft"] = lots.to_crs(SPE).area            # true area, native grid, US sq ft
    park_sqft = float(lots.sqft.sum())
    park_acres = park_sqft / 43560
    print(f"[parking] {len(lots):,} lots inside the county, {park_acres:,.0f} acres")

    # web geometry
    simple = lots.geometry.simplify(SIMPLIFY_M, preserve_topology=True)
    ll = gpd.GeoSeries(simple, crs=UTM).to_crs(4326)
    out_lots, nverts = [], 0
    for geom, sqft in zip(ll.values, lots.sqft.values):
        rings = [encode_ring(geom.exterior.coords)]
        if not rings[0]:
            continue
        for hole in geom.interiors:
            r = encode_ring(hole.coords)
            if r:
                rings.append(r)
        nverts += sum(len(r) // 2 for r in rings)
        out_lots.append([int(round(sqft))] + rings)
    # the rounding and dropped slivers must not move the county total
    kept_sqft = sum(l[0] for l in out_lots)
    print(f"[parking] wrote {len(out_lots):,} lots, {nverts:,} vertices, "
          f"{kept_sqft / 43560:,.0f} acres")

    (OUT / "parking_lots.json").write_text(json.dumps({
        "q": Q,
        "format": "lots[i] = [true_sqft, outer_ring, hole_ring...]; ring = [x0,y0,dx,dy,...] in 1/q degrees (lon,lat)",
        "lots": out_lots,
    }, separators=(",", ":")), encoding="utf-8")

    # populated blocks: internal point + residents
    pb = blocks[blocks.POP20 > 0]
    lat = np.round(pb.INTPTLAT20.astype(float).values * 1e5).astype(int)
    lon = np.round(pb.INTPTLON20.astype(float).values * 1e5).astype(int)
    blocks_flat = np.column_stack([lat, lon, pb.POP20.astype(int).values]).ravel().tolist()

    # percentile table: parking share of the mile around each resident
    print("[context] measuring the mile around every populated block")
    pts = gpd.GeoSeries(gpd.points_from_xy(pb.INTPTLON20.astype(float), pb.INTPTLAT20.astype(float)),
                        crs=4326).to_crs(UTM)
    circles = shapely.buffer(pts.values, RADIUS_M, quad_segs=32)
    lot_geoms = lots.geometry.values
    lot_m2 = lots.sqft.values / 10.76391041671
    tree = shapely.STRtree(lot_geoms)
    ci, li = tree.query(circles, predicate="intersects")
    within = shapely.contains_properly(circles[ci], lot_geoms[li])
    area = np.where(within, lot_m2[li], 0.0)
    cross = ~within
    part = shapely.area(shapely.intersection(circles[ci[cross]], lot_geoms[li[cross]]))
    # scale partial areas so each lot's pieces are measured on the same grid as its total
    area[cross] = part * (lot_m2[li[cross]] / shapely.area(lot_geoms[li[cross]]))
    park_in = np.bincount(ci, weights=area, minlength=len(circles))
    land_in = shapely.area(shapely.intersection(circles, county))
    share = 100 * park_in / land_in
    w = pb.POP20.astype(float).values
    order = np.argsort(share)
    cum = np.cumsum(w[order]) / w.sum()
    pct = [round(float(np.interp(p / 100, cum, share[order])), 2) for p in range(101)]

    outline = shapely.simplify(county, 8.0)
    outline_ll = gpd.GeoSeries([outline], crs=UTM).to_crs(4326).iloc[0]

    context = {
        "generated": date.today().isoformat(),
        "radius_m": RADIUS_M,
        "sqft_per_stall": SQFT_PER_STALL,
        "q": Q,
        "sources": {
            "parking": "IndyGIS open data, Parking layer (surface lots), clipped to Marion County",
            "residents": "2020 Census, block population (P1)",
            "report": "https://docs.proformus.com/parking-study/",
        },
        "county": {
            "acres": round(county_m2 / M2_PER_ACRE),
            "parking_acres": round(park_acres),
            "parking_share_pct": round(100 * (park_sqft / 10.76391041671) / county_m2, 2),
            "stalls": int(round(park_sqft / SQFT_PER_STALL, -2)),
            "residents": pop_total,
            "stalls_per_resident": round(park_sqft / SQFT_PER_STALL / pop_total, 2),
            "lots": len(out_lots),
        },
        "outline": encode_ring(outline_ll.exterior.coords),
        "blocks_format": "[lat*1e5, lon*1e5, residents, ...] one triple per populated 2020 block",
        "blocks": blocks_flat,
        "share_percentiles": pct,
    }
    (OUT / "parking_context.json").write_text(
        json.dumps(context, separators=(",", ":")), encoding="utf-8")

    for name in ("parking_lots.json", "parking_context.json"):
        print(f"[done] docs/data/{name}  {(OUT / name).stat().st_size / 1e6:.2f} MB")
    print("[county]", json.dumps(context["county"]))
    print("[percentiles] p10/p50/p90 =", pct[10], pct[50], pct[90])


if __name__ == "__main__":
    sys.exit(main())
