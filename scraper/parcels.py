#!/usr/bin/env python3
"""
Lots and property values for both maps:

  docs/data/lots.pmtiles       every lot's outline, address, size, assessed value and last sale
  docs/data/value_areas.json   the same, summed by hexagon (a third of a mile across) and by neighborhood

    python3 scraper/parcels.py work_dir

Outlines: city open data (OpenData Boundaries, layer 3). Assessed values: the city's parcel layer
(MapIndyProperty, layer 10). Sale prices: Indiana's sales disclosure forms, published by STATS Indiana
(stats.indiana.edu/topic/sdf.asp, refreshed every Friday). Sales count only if the assessor marked them
valid, they cover one parcel, and nothing on the form is marked confidential.

The value layer has owner names, and the sale files have buyers and sellers. Neither is ever requested,
read or stored. Run again every month or two; delete raw_* and the .zip files first to refresh them.
If work_dir/indexes.json is there (scraper/indexes), its two indexes are attached to the lots and areas too.
Needs: pmtiles, numpy, shapely.
"""
import csv, gzip, io, json, math, os, re, statistics, sys, time, zipfile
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


VAL = "https://gis.indy.gov/server/rest/services/MapIndy/MapIndyProperty/MapServer/10/query"
SDF = "https://www.stats.indiana.edu/sdfdata/SDF_%d.zip"
HOUSE = {"510", "511"}
digits = lambda v: re.sub(r"\D", "", v or "")


def values(raw):
    """parcel number -> land, total, class; and state parcel number -> parcel number"""
    os.makedirs(raw, exist_ok=True)
    ids = sorted(requests.get(VAL, params={"where": "1=1", "returnIdsOnly": "true", "f": "json"}, timeout=120).json()["objectIds"])

    def part(i):
        f = f"{raw}/{i}.json"
        if os.path.exists(f):
            return
        for t in range(6):
            try:
                r = requests.post(VAL, timeout=120, data={
                    "where": f"OBJECTID>={ids[i]} AND OBJECTID<={ids[min(i + 999, len(ids) - 1)]}", "returnGeometry": "false", "f": "json",
                    "outFields": "PARCEL_C,STATEPARCELNUMBER,PROPERTY_SUB_CLASS,ASSESSORYEAR_LANDTOTAL,ASSESSORYEAR_TOTALAV"})
                json.dump([q["attributes"] for q in r.json()["features"]], open(f, "w"))
                return
            except (requests.RequestException, KeyError, ValueError):
                time.sleep(5 * (t + 1))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(part, range(0, len(ids), 1000)))
    val, state = {}, {}
    for f in Path(raw).glob("*.json"):
        for a in json.load(open(f)):
            k = a["PARCEL_C"]
            if k not in val or (a["ASSESSORYEAR_TOTALAV"] or 0) > val[k][1]:
                val[k] = (a["ASSESSORYEAR_LANDTOTAL"] or 0, a["ASSESSORYEAR_TOTALAV"] or 0, str(a["PROPERTY_SUB_CLASS"] or ""))
            state[digits(a["STATEPARCELNUMBER"])] = k
    return val, state


def sales(work, val, state, years):
    """[(parcel, price, date, is a house)] from the state's files. Reads named columns only, never the people."""
    csv.field_size_limit(10 ** 9)
    out = []
    for y in years:
        z = Path(work) / f"SDF_{y}.zip"
        if not z.exists():
            r = requests.get(SDF % y, timeout=600)
            if r.status_code != 200:
                continue
            z.write_bytes(r.content)
        with zipfile.ZipFile(z) as zf:
            def rows(name):
                raw = zf.open(name)
                head = raw.read(4)
                raw.close()
                enc = "utf-16" if head[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-16-le" if head[1:2] == b"\0" else "utf-8-sig"
                return csv.DictReader(io.TextIOWrapper(zf.open(name), encoding=enc, errors="replace", newline=""), delimiter="\t")
            good = {}
            for r in rows("SALEDISC.txt"):
                if (r["County_ID"] or "").strip() != "49" or r["P2_16_Valid_Trending"] != "Y" or (r["C9_Num_Parcels"] or "1").strip() not in ("1", ""):
                    continue
                if "Y" in (r["D_Confidential_Use"], r["F_Confidential_Use"], r["G_Confidential_Finance"], r["B6_Partial_Interest"], r["G4_Portfolio_Sale"], r["C1_Sheriff_Sale"]):
                    continue
                cents = int(digits(r["E1_Sales_Price"]) or 0) or int(digits(r["G1_Sales_Price"]) or 0)
                day = (r["C7_Conveyance_Date"] or "")[:10]
                if cents >= 500000 and "2020" < day[:4] <= str(max(years)):
                    good[r["SDF_ID"]] = (cents / 100, day)
            lots = defaultdict(list)
            for r in rows("SALEPARCEL.txt"):
                if r["SDF_ID"] in good:
                    lots[r["SDF_ID"]].append((digits(r["P2_1_Parcel_Num_Verified"] or r["A1_Parcel_Number"]), (r["P2_6_Prop_Class_Code"] or "").strip()))
            for i, p in lots.items():
                if len(p) != 1:
                    continue
                k = state.get(p[0][0]) or (p[0][0] if p[0][0] in val else None)
                if not k or k not in val:
                    continue
                price, av = good[i][0], val[k][1]
                if av > 20000 and price > av * 8:            # several properties written on one form, or a slip of the pen
                    continue
                out.append((k, price, good[i][1], p[0][1] in HOUSE))
    return out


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


def ground(r):
    """square feet inside a ring of longitude, latitude"""
    ky = 111132.0 * 3.28084
    kx = 111320.0 * math.cos(math.radians(r[0][1])) * 3.28084
    return abs(sum((a[0] - r[0][0]) * (b[1] - r[0][1]) - (b[0] - r[0][0]) * (a[1] - r[0][1]) for a, b in zip(r, r[1:] + r[:1])) / 2) * kx * ky


def middle(r):
    xs, ys = [p[0] for p in r], [p[1] for p in r]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def areas(facts, sold, place, index):
    """Hexagons and neighborhoods."""
    from shapely import STRtree
    from shapely.geometry import Point, Polygon
    lat0, size = 39.77, 320.0                                # metres, center to corner
    kx, ky = 111320.0 * math.cos(math.radians(lat0)), 111132.0

    def cell(x, y):
        X, Y = (x + 86.158) * kx, (y - lat0) * ky
        q, r = 2 / 3 * X / size, (-X / 3 + math.sqrt(3) / 3 * Y) / size
        a, c = round(q), round(r)
        b = round(-q - r)
        da, dc, db = abs(a - q), abs(c - r), abs(b + q + r)
        if da > dc and da > db:
            a = -b - c
        elif dc > db:
            c = -a - b
        return a, c

    def corner(a, c):
        return round(-86.158 + size * 1.5 * a / kx, 5), round(lat0 + size * math.sqrt(3) * (c + a / 2) / ky, 5)
    end = max(d for _, _, d, _ in sold)
    y, m = int(end[:4]), int(end[5:7])
    lots_ix, blocks = index.get("lots", {}), index.get("blocks", [])
    one, two = f"{y - 1}-{m:02d}-31", f"{y - 2}-{m:02d}-31"    # the past 12 months, and the 12 before
    H = defaultdict(lambda: [0, 0, 0, 0, []])
    nb = [p for p in json.load(open(OUT.parent / "places.json")) if p["g"] == "Neighborhoods"]
    shapes = [Polygon([(q[1], q[0]) for q in r]).buffer(0) for p in nb for r in p["r"]]
    owner = [i for i, p in enumerate(nb) for _ in p["r"]]
    tree = STRtree(shapes)
    N = [dict(land=0, total=0, sf=0, lots=0, av=[], now=[], was=[], ratio=[], w=[], gs=0, ga=0, open=0, people=0, near=0) for _ in nb]
    # homes that could fit on empty lots and parking lots under each mix of the four "what if" switches:
    # 1 no parking minimums, 2 four homes on house lots, 4 homes on commercial land, 8 apartments near rapid transit
    IH, IN, houses = defaultdict(lambda: [0] * 16), [[0] * 16 for _ in range(len(nb) + 1)], [0] * (len(nb) + 1)
    HX = defaultdict(lambda: [[], 0, 0])                     # per hexagon: 15-minute scores, potential times acres, acres
    counted = set()

    def home(x, y):
        pt = Point(x, y)
        return next((owner[i] for i in tree.query(pt) if shapes[i].contains(pt)), None)
    where, av = {}, {}
    for k, x, y, sf, land, total, cls, own in facts:
        h, n = cell(x, y), home(x, y)
        where.setdefault(k, (h, n))
        av[k] = max(av.get(k, 0), own)
        ix = lots_ix.get(f"{k}|{x:.6f}")
        if ix and (x, y) not in counted:
            counted.add((x, y))
            ac = place[k][2] / 43560
            HX[h][0].append(ix["w"])
            at = len(nb) if n is None else n
            houses[at] += ix.get("o", 0)
            if ix.get("k") in ("e", "p") and any(c in ix for c in "ABCDEFGH"):
                for b in range(16):
                    use = "A" + "B" * (b & 1) + ("C" + "D" * (b & 1)) * (b >> 1 & 1) + ("E" + "F" * (b & 1)) * (b >> 2 & 1) + ("G" + "H" * (b & 1)) * (b >> 3 & 1)
                    m = max(ix.get(c, 0) for c in use)
                    IH[h][b] += m
                    IN[at][b] += m
            for o in [HX[h]] + ([N[n]] if n is not None else []):
                if "g" in ix:
                    if o is HX[h]:
                        o[1] += ix["g"] * ac; o[2] += ac
                    else:
                        o["gs"] += ix["g"] * ac; o["ga"] += ac
                        if ix["k"] in "ep":
                            o["open"] += ac
            if n is not None:
                N[n]["w"].append(ix["w"])
        if n is not None and own and cls in HOUSE:
            N[n]["av"].append(own)
        if total:
            q = H[h]
            q[0] += total; q[1] += land; q[2] += sf; q[3] += 1
            if n is not None:
                o = N[n]
                o["total"] += total; o["land"] += land; o["sf"] += sf; o["lots"] += 1
    for k, price, day, house in sold:
        if not house or k not in where:
            continue
        h, n = where[k]
        H[h][4].append(price)                                # a hexagon has few sales, so it uses every year we have
        if day <= two:
            continue
        if n is not None:
            N[n]["now" if day > one else "was"].append(price)
            if day > one and av[k]:
                N[n]["ratio"].append(price / av[k])
    for x, y, people, score, full in blocks:
        n = home(x, y)
        if n is not None:
            N[n]["people"] += people
            N[n]["near"] += people * (full >= 8)
    med = lambda v, least=8: round(statistics.median(v)) if len(v) >= least else None
    ring = lambda h: [round(statistics.mean(HX[h][0])) if len(HX[h][0]) >= 3 else None, round(HX[h][1] / HX[h][2]) if HX[h][2] >= 2 else None]
    hexes = [[*corner(*h), round(t / sf, 1), round(l / sf, 2), med(p, 4), len(p), c, *ring(h)] for h, (t, l, sf, c, p) in H.items() if sf > 60000]
    hoods = [{"n": p["n"], "r": round(o["total"] / o["sf"], 1), "q": round(o["land"] / o["sf"], 2), "p": med(o["now"]), "was": med(o["was"], 15) if len(o["now"]) >= 15 else None, "sold": len(o["now"]),
              "av": med(o["av"]), "ratio": round(statistics.median(o["ratio"]), 2) if len(o["ratio"]) >= 15 else None, "total": round(o["total"]), "lots": o["lots"],
              "w": round(statistics.mean(o["w"])) if o["w"] else None, "g": round(o["gs"] / o["ga"]) if o["ga"] else None, "fit": IN[nb.index(p)][0], "open": round(o["open"]),
              "near": round(o["near"] / o["people"], 3) if o["people"] >= 200 else None}
             for p, o in zip(nb, N) if o["sf"]]
    county = [p for _, p, d, h in sold if h and d > one]
    before = [p for _, p, d, h in sold if h and two < d <= one]
    if lots_ix:
        cells = {corner(*h): v for h, v in IH.items()}
        json.dump({"county": [sum(v[b] for v in IN) for b in range(16)], "houses": sum(houses), "hoods": {p["n"]: [*v, c] for p, v, c in zip(nb, IN, houses)},
                   "hexes": [cells.get((x[0], x[1]), 0) if any(cells.get((x[0], x[1]), [0])) else 0 for x in hexes]}, open(OUT.parent / "whatif.json", "w"), separators=(",", ":"))
    people = sum(b[2] for b in blocks) or 1
    json.dump({"walk": {"w": round(sum(b[2] * b[3] for b in blocks) / people), "near": round(sum(b[2] for b in blocks if b[4] >= 8) / people, 3), "all": round(sum(b[2] for b in blocks if b[4] == 10) / people, 3)},
               "fit": sum(v[0] for v in IN), "open": round(sum(o["open"] for o in N)), "through": end, "size": size, "hexes": hexes, "hoods": hoods, "county": {
        "p": med(county), "was": med(before), "sold": len(county), "total": sum(f[5] for f in facts),
        "r": round(sum(f[5] for f in facts) / sum(f[3] for f in facts if f[5]), 1), "q": round(sum(f[4] for f in facts) / sum(f[3] for f in facts if f[5]), 2)}},
        open(OUT.parent / "value_areas.json", "w"), separators=(",", ":"))
    print(f"[values] {len(sold):,} sales through {end}; {len(hexes):,} hexagons, {len(hoods)} neighborhoods")


def main(work):
    raw = Path(work) / "raw"
    download(raw)
    val, state = values(f"{work}/raw_values")
    year = time.localtime().tm_year
    sold = sales(work, val, state, range(year - 2, year + 1))
    last = {}
    for k, price, day, house in sold:
        if k not in last or day > last[k][1]:
            last[k] = (price, day)
    index = json.load(open(f"{work}/indexes.json")) if os.path.exists(f"{work}/indexes.json") else {}
    lots, facts, place, rows, pile = [], [], {}, [], {}
    ground_at, spots, here = {}, defaultdict(list), defaultdict(list)
    for f in sorted(raw.glob("*.json"), key=lambda p: int(p.stem)):
        for q in json.load(open(f)):
            g, a = q.get("geometry"), q["properties"]
            if not g or not g["coordinates"]:
                continue
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            addr = " ".join(str(v).strip() for v in (a["STNUMBER"], a["PRE_DIR"], a["FULL_STNAME"]) if v and str(v).strip() not in ("", "0"))
            k = str(a["PARCEL_C"])
            props = {"i": k, "a": addr, "s": int(a["ESTSQFT"] or 0)}
            sf = sum(ground(r) * (1 if j == 0 else -1) for p in polys for j, r in enumerate(p))
            land, total, cls = val.get(k, (0, 0, ""))
            if k in last:
                props["p"], props["d"] = round(last[k][0]), int(last[k][1][:4]) * 100 + int(last[k][1][5:7])
            lots.append((polys, props))
            x, y = middle(polys[0][0])
            place[k] = (x, y, sf)
            props.update({a: b for a, b in index.get("lots", {}).get(f"{k}|{x:.6f}", {}).items() if b is not None and a != "n"})
            spot = str(polys[0][0][:3]) + str(len(polys[0][0]))
            ground_at[spot] = sf
            if spot not in spots[k]:
                spots[k].append(spot)
                here[spot].append(k)
            rows.append((k, spot, x, y))
    # Condos are filed on top of each other: one piece of ground, many parcels. Some parcels have several pieces.
    # So each parcel's value is spread over its pieces, and each piece adds up its parcels. Public, school and
    # church property (classes 600 to 699) isn't taxed, and its assessments are rough, so it is left out.
    free = lambda k: val.get(k, (0, 0, ""))[2].startswith("6")
    pile = {}
    for spot, ks in here.items():
        land = total = 0
        for k in ks:
            if not free(k):
                share = ground_at[spot] / (sum(ground_at[q] for q in spots[k]) or 1)
                land += val.get(k, (0, 0, ""))[0] * share
                total += val.get(k, (0, 0, ""))[1] * share
        pile[spot] = (land, total)
    done, seen = set(), set()
    for (k, spot, x, y), (_, props) in zip(rows, lots):
        sf, (land, total) = ground_at[spot], pile[spot]
        if free(k):
            props["x"] = 1
        elif total and sf > 50:                              # tenths of a dollar per square foot of ground
            props["r"], props["q"] = round(total / sf * 10), round(land / sf * 10)
        first = spot not in done
        done.add(spot)
        own = val.get(k, (0, 0, ""))
        facts.append((k, x, y, sf if first and total else 0, land if first else 0, total if first else 0, own[2], 0 if k in seen else own[1]))
        seen.add(k)
    areas(facts, sold, place, index)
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
                   {"attribution": "Lots: IndyGIS", "vector_layers": [{"id": "lots", "fields": {"i": "String", "a": "String", "s": "Number", "o": "Number", **{c: "Number" for c in "ABCDEFGH"}, "r": "Number", "q": "Number", "x": "Number", "p": "Number", "d": "Number", "w": "Number", "t": "String", "g": "Number", "h": "String", "k": "String", "y": "Number", "u": "Number", "c": "Number", "z": "String"}}]})
    print(f"[lots] {len(lots):,} lots in {len(tiles):,} tiles, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "lots_work")
