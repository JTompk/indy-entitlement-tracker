#!/usr/bin/env python3
"""
Lot outlines for both maps -> docs/data/lots.pmtiles

Downloads every parcel outline from the city's open data (OpenData Boundaries,
layer 3), keeping the parcel number, address and lot size only: the layer has no
owner names. Zoom 15 only; the maps enlarge it.

    python3 scraper/parcels.py work_dir

Run again when the lots look out of date, once or twice a year. Needs: pmtiles, numpy.
"""
import gzip, json, math, os, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

SRC = "https://gis.indy.gov/server/rest/services/OpenData/OpenData_Boundaries/MapServer/3/query"
OUT = Path(__file__).resolve().parent.parent / "docs" / "data" / "lots.pmtiles"
R, E, Z = 20037508.342789244, 4096, 15


def download(raw):
    os.makedirs(raw, exist_ok=True)
    ids = sorted(requests.get(SRC, params={"where": "1=1", "returnIdsOnly": "true", "f": "json"}, timeout=120).json()["objectIds"])

    def part(i):
        f = f"{raw}/{i}.json"
        if os.path.exists(f):
            return
        for t in range(6):
            try:
                r = requests.post(SRC, timeout=120, data={
                    "where": f"OBJECTID>={ids[i]} AND OBJECTID<={ids[min(i + 999, len(ids) - 1)]}", "outSR": 4326,
                    "outFields": "PARCEL_C,STNUMBER,PRE_DIR,FULL_STNAME,ESTSQFT", "geometryPrecision": 7, "f": "geojson"})
                json.dump(r.json()["features"], open(f, "w"))
                return
            except (requests.RequestException, KeyError, ValueError):
                time.sleep(5 * (t + 1))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(part, range(0, len(ids), 1000)))


def vi(n):
    o = bytearray()
    while n > 127:
        o.append(n & 127 | 128)
        n >>= 7
    o.append(n)
    return bytes(o)


zz = lambda n: (n << 1) ^ (n >> 63)
fld = lambda n, b: vi(n << 3 | 2) + vi(len(b)) + b


def layer(name, feats):
    keys, vals, body = {}, {}, []
    for geom, props in feats:
        tags = b"".join(vi(keys.setdefault(k, len(keys))) + vi(vals.setdefault(v, len(vals))) for k, v in props.items())
        body.append(fld(2, fld(2, tags) + vi(3 << 3) + vi(3) + fld(4, geom)))
    b = vi(15 << 3) + vi(2) + fld(1, name.encode()) + b"".join(body) + b"".join(fld(3, k.encode()) for k in keys)
    b += b"".join(fld(4, fld(1, v.encode()) if isinstance(v, str) else vi(5 << 3) + vi(v)) for v in vals) + vi(5 << 3) + vi(E)
    return fld(3, b)


def clip(pts, lo, hi, ax):
    """One pass of Sutherland-Hodgman against lo<=p[ax]<=hi."""
    for sign, lim in ((1, lo), (-1, -hi)):
        out = []
        for i, q in enumerate(pts):
            p = pts[i - 1]
            a, b = sign * p[ax] - lim, sign * q[ax] - lim
            if (a < 0) != (b < 0):
                t = a / (a - b)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
            if b >= 0:
                out.append(q)
        pts = out
        if not pts:
            break
    return pts


def main(work):
    raw = Path(work) / "raw"
    download(raw)
    lots = []
    for f in sorted(raw.glob("*.json"), key=lambda p: int(p.stem)):
        for q in json.load(open(f)):
            g, a = q.get("geometry"), q["properties"]
            if not g or not g["coordinates"]:
                continue
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            addr = " ".join(str(v).strip() for v in (a["STNUMBER"], a["PRE_DIR"], a["FULL_STNAME"]) if v and str(v).strip() not in ("", "0"))
            lots.append((polys, {"i": str(a["PARCEL_C"]), "a": addr, "s": int(a["ESTSQFT"] or 0)}))
    n = 2 ** Z
    tiles = defaultdict(list)
    for polys, props in lots:
        world = [[[((x + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(y))) / math.pi) / 2 * n) for x, y in r[:-1]] for r in p] for p in polys]
        xs = [x for p in world for x, _ in p[0]]
        ys = [y for p in world for _, y in p[0]]
        for tx in range(int(min(xs)), int(max(xs)) + 1):
            for ty in range(int(min(ys)), int(max(ys)) + 1):
                geom, cx, cy = b"", 0, 0
                for p in world:
                    for k, r in enumerate(p):
                        c = clip(clip(r, tx - .02, tx + 1.02, 0), ty - .02, ty + 1.02, 1)
                        if len(c) < 3:
                            continue
                        a = np.round((np.array(c) - (tx, ty)) * E).astype(int)
                        a = a[np.any(a != np.roll(a, 1, 0), 1)]
                        if len(a) < 3:
                            continue
                        area = int((a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1]).sum())
                        if not area:
                            continue
                        if (area > 0) != (k == 0):
                            a = a[::-1]
                        geom += vi(9) + vi(zz(int(a[0, 0]) - cx)) + vi(zz(int(a[0, 1]) - cy)) + vi((len(a) - 1) << 3 | 2)
                        geom += b"".join(vi(zz(int(u))) + vi(zz(int(v))) for u, v in np.diff(a, axis=0)) + vi(15)
                        cx, cy = int(a[-1, 0]), int(a[-1, 1])
                if geom:
                    tiles[tx, ty].append((geom, props))
    with open(OUT, "wb") as fh:
        w = Writer(fh)
        for tid, (x, y) in sorted((zxy_to_tileid(Z, *k), k) for k in tiles):
            w.write_tile(tid, gzip.compress(layer("lots", tiles[x, y]), 9))
        xs, ys = [k[0] for k in tiles], [k[1] for k in tiles]
        lng = lambda x: int((x / n * 360 - 180) * 1e7)
        lat = lambda y: int(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))) * 1e7)
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": Z, "max_zoom": Z,
                    "min_lon_e7": lng(min(xs)), "max_lon_e7": lng(max(xs) + 1), "min_lat_e7": lat(max(ys) + 1), "max_lat_e7": lat(min(ys)),
                    "center_zoom": Z, "center_lon_e7": -861580000, "center_lat_e7": 397685000},
                   {"attribution": "Lots: IndyGIS", "vector_layers": [{"id": "lots", "fields": {"i": "String", "a": "String", "s": "Number"}}]})
    print(f"[lots] {len(lots):,} lots in {len(tiles):,} tiles, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "lots_work")
