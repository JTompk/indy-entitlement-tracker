#!/usr/bin/env python3
"""
Building permits -> docs/data/permits.geojson

Reads the CSV exports in data/permits/ (Accela Citizen Access > Permits >
search > "Download results") and writes one map point per ADDRESS and permit
type, holding every live permit filed there. One apartment complex can file
dozens of permits, one per building; mapping permits would show paperwork.

Weekly routine: export the year to date for each permit type, upload the files
to data/permits/, commit. The "Permits import" workflow does the rest. Always
export the whole year, not just the new week: that is how a permit filed in
March gets its status changed from Review to Issued. Newer exports win.

Left out: temporary records (26TMP-..., which carry no status), and transferred permits, and rows with no usable address.
"""

import csv
import json
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

from scrape import ROOT, census_geocode, load_json, save_json

IN_DIR = ROOT / "data" / "permits"
OUT_PATH = ROOT / "docs" / "data" / "permits.geojson"
MISSED_PATH = ROOT / "data" / "permits_unmatched.json"
LOCATOR = "https://gis.indy.gov/server/rest/services/Locators/IndyComposite/GeocodeServer/geocodeAddresses"
PARCELS = "https://gis.indy.gov/server/rest/services/MapIndy/MapIndyProperty/MapServer/10/query"
FOOTPRINTS = "https://gis.indy.gov/server/rest/services/OpenData/OpenData_Boundaries/MapServer/12/query"
PARCELS_PATH = ROOT / "data" / "permits_parcels.json"
SPOTS_PATH = ROOT / "data" / "permits_geocoded.json"

TYPES = [  # first match wins
    (re.compile(r"wreck|demol", re.I), "Demolition permits"),
    (re.compile(r"multi-?family", re.I), "Multifamily permits"),
    (re.compile(r"non-?residential", re.I), "Commercial permits"),
    (re.compile(r"one or two family|1-2 family", re.I), "House and duplex permits"),
]
DROP = {"cancelled", "transferred", "void", "withdrawn", "denied"}
STAGE = {"issued": "Issued", "permit amendment": "Issued", "closed": "Closed",
         "ready to issue": "Ready to issue"}   # "Extension - 45" is an issued permit given more time; all else: In review
WORDS = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "STREET": "ST", "AVENUE": "AVE",
         "ROAD": "RD", "DRIVE": "DR", "LANE": "LN", "BOULEVARD": "BLVD", "COURT": "CT",
         "PLACE": "PL", "CIRCLE": "CIR", "PARKWAY": "PKWY", "TERRACE": "TER"}


def street_key(address):
    """'1395 North Pennsylvania Street' and '1395 N PENNSYLVANIA ST, ...' -> same key."""
    street = re.sub(r"[^A-Z0-9 ]", " ", (address or "").upper().split(",")[0])
    return " ".join(WORDS.get(w, w) for w in street.split())


def read_exports():
    """Every permit once, from the newest export that lists it."""
    files = sorted(IN_DIR.glob("*.csv"),
                   key=lambda p: (re.search(r"(20\d{6})", p.name) or [""])[0] + p.name)
    permits = {}
    for path in files:
        n = 0
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                num = (r.get("Case Number") or "").strip()
                if num and "TMP" not in num:
                    permits[num] = r
                    n += 1
        print(f"[permits] {path.name}: {n} permits" + ("  <- EMPTY, check the search" if not n else ""))
    return permits


def city_geocode(addresses, cache):
    """The city's own address locator, in batches. Keeps exact house numbers only."""
    todo = [a for a in addresses if a not in cache]
    for i in range(0, len(todo), 200):
        part = todo[i:i + 200]
        recs = {"records": [{"attributes": {"OBJECTID": j, "SingleLine": re.sub(r",\s*(SUITE|APT|STE)[^,]*", "", a, flags=re.I)}}
                            for j, a in enumerate(part)]}
        try:
            r = requests.post(LOCATOR, data={"addresses": json.dumps(recs), "outSR": 4326, "f": "json"}, timeout=120)
            r.raise_for_status()
            found = r.json()["locations"]
        except (requests.RequestException, KeyError, ValueError) as e:
            print(f"[warn] city locator failed: {e}")
            return
        for hit in found:
            a, at = part[hit["attributes"]["ResultID"]], hit.get("location") or {}
            # New lots come back with a parcel number in front: "6031395, 4144 FLOWERING WAY, ..."
            same = re.search(r"(^|, )" + re.escape(a.split(" ")[0]) + " ", hit.get("address", ""))
            if hit.get("score", 0) >= 85 and same and isinstance(at.get("x"), float):
                cache[a] = [round(at["x"], 6), round(at["y"], 6)]


def parcel_query(**where):
    r = requests.post(PARCELS, timeout=90, data={
        **where, "returnGeometry": "false", "f": "json",
        "outFields": "PARCEL_C,PROPERTY_SUB_CLASS_DESCRIPTION,ASSESSORYEAR_LANDTOTAL,ASSESSORYEAR_IMPTOTAL,ESTSQFT"})
    r.raise_for_status()
    return [f["attributes"] for f in r.json()["features"]]


def lookup_parcels(where, spots, known):
    """What the city has on file for the lot at each address.

    The FIRST answer for an address is kept for good: once a new house is
    assessed, its lot stops looking vacant, and the label must not flip.
    Owner names are in this layer too. They are never requested.
    """
    def keep(key, a):
        known[key] = {"parcel": a["PARCEL_C"], "use": (a["PROPERTY_SUB_CLASS_DESCRIPTION"] or "").strip(),
                      "land": a["ASSESSORYEAR_LANDTOTAL"], "building": a["ASSESSORYEAR_IMPTOTAL"], "sqft": a["ESTSQFT"]}

    todo = [k for k in sorted(where) if k not in known]
    try:
        number = {}                            # address -> parcel number, from the city's parcel locator
        for i in range(0, len(todo), 200):
            part = todo[i:i + 200]
            recs = {"records": [{"attributes": {"OBJECTID": j, "SingleLine": where[k]}} for j, k in enumerate(part)]}
            r = requests.post(LOCATOR.replace("IndyComposite", "IndyParcels"), timeout=120,
                              data={"addresses": json.dumps(recs), "outSR": 4326, "f": "json"})
            r.raise_for_status()
            for hit in r.json()["locations"]:
                k = part[hit["attributes"]["ResultID"]]
                m = re.match(r"(\w+), " + re.escape(where[k].split(" ")[0]) + " ", hit.get("address", ""))
                if m and hit.get("score", 0) >= 90:
                    number[k] = m[1]
        ids = sorted(set(number.values()))
        rec = {}
        for i in range(0, len(ids), 200):
            for a in parcel_query(where="PARCEL_C IN (%s)" % ",".join(f"'{n}'" for n in ids[i:i + 200])):
                old = rec.get(a["PARCEL_C"])
                if not old or (a["ASSESSORYEAR_IMPTOTAL"] or 0) > (old["ASSESSORYEAR_IMPTOTAL"] or 0):
                    rec[a["PARCEL_C"]] = a
        for k, n in number.items():
            if n in rec:
                keep(k, rec[n])
        # The rest by location. Slow, so a limited number each run; the others wait for the next one.
        rest = [k for k in todo if k not in known and in_county(spots[k])][:60]
        for k in rest:
            here = parcel_query(geometry="%f,%f" % tuple(spots[k]), geometryType="esriGeometryPoint", inSR=4326,
                                spatialRel="esriSpatialRelIntersects")
            if here:                           # stacked condo parcels: the one with the most building on it
                keep(k, max(here, key=lambda a: a["ASSESSORYEAR_IMPTOTAL"] or 0))
    except (requests.RequestException, KeyError, ValueError) as e:
        print(f"[warn] parcel lookup stopped early, will pick up next run: {e}")


# The assessor's class codes in plain words. Anything not here is left unsaid.
LOT_WORDS = {
    100: "vacant farmland", 101: "a farm", 300: "vacant industrial land", 340: "a light manufacturing building",
    350: "a warehouse", 400: "vacant commercial land", 401: "a small apartment building", 402: "an apartment building",
    403: "an apartment complex", 411: "a hotel", 412: "a nursing home or hospital", 419: "commercial housing",
    420: "a small store", 421: "a supermarket", 422: "a discount or department store", 425: "a neighborhood shopping center",
    426: "a shopping center", 429: "a retail building", 430: "a restaurant", 431: "a chain restaurant",
    442: "a medical office", 444: "a bank", 447: "an office building", 449: "an office building",
    452: "a gas or service station", 454: "a car dealership or service building", 455: "a commercial garage",
    456: "a parking lot or structure", 480: "a commercial warehouse", 500: "a vacant lot", 501: "a vacant residential lot",
    510: "a one-family house", 511: "a one-family house", 520: "a two-family house", 530: "a three-family house",
    550: "a condo", 610: "state property", 620: "county property", 630: "township property", 640: "city property",
    650: "school property", 670: "a private school or college", 685: "religious property", 686: "a house of worship",
}


def lot_words(lot):
    m = re.search(r"-(\d{3})$", lot["use"])
    return LOT_WORDS.get(int(m[1])) if m else None


def is_vacant(lot):
    return bool(re.search(r"\bVAC(ANT)?\b", lot["use"], re.I)) and not lot["building"]


def check_footprints(spots, known, minutes=12):
    """Second opinion on "vacant": does the city's building map show anything there?"""
    stop = time.time() + minutes * 60

    def ask(k):
        if time.time() > stop:
            return k, None
        try:
            r = requests.get(FOOTPRINTS, timeout=60, params={
                "geometry": "%f,%f" % tuple(spots[k]), "geometryType": "esriGeometryPoint", "inSR": 4326,
                "distance": 4, "units": "esriSRUnit_Meter", "spatialRel": "esriSpatialRelIntersects",
                "returnCountOnly": "true", "f": "json"})
            return k, r.json()["count"] > 0
        except (requests.RequestException, KeyError, ValueError):
            return k, None

    todo = [k for k, a in known.items() if k in spots and in_county(spots[k]) and is_vacant(a) and "footprint" not in a]
    with ThreadPoolExecutor(5) as pool:
        for k, seen in pool.map(ask, todo):
            if seen is not None:
                known[k]["footprint"] = seen


def reading(lot, cases):
    """new / existing / unclear, from the lot's record. A reading, not a finding."""
    if not lot or not lot["use"]:
        return "unclear"
    vacant, building = bool(re.search(r"\bVAC(ANT)?\b", lot["use"], re.I)), lot["building"] or 0
    if is_vacant(lot):                         # not yet checked, or a building is there after all: unclear
        return "new" if lot.get("footprint") is False else "unclear"
    if "PARKING" in lot["use"].upper():
        return "unclear"                       # the "building" value there is paving
    if vacant or not building:                 # the record disagrees with itself, or is tax-exempt and unassessed
        return "unclear"
    if any(t in ("Rezoning", "Plat / Subdivision") for t in cases.values()):
        return "unclear"                       # rezoned or replatted: could be a teardown
    return "existing"


def in_county(c):
    return bool(c) and -86.34 < c[0] < -85.93 and 39.62 < c[1] < 39.94


def main():
    permits = read_exports()
    sites = defaultdict(list)
    skipped = 0
    for num, r in permits.items():
        status = (r.get("Status") or "").strip()
        kind = next((name for rx, name in TYPES if rx.search(r.get("Case Type") or "")), None)
        key = street_key(r.get("Address"))
        if not kind or status.lower() in DROP or not re.match(r"\d+ \S", key):
            skipped += 1
            continue
        sites[(key, kind)].append((datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat(), num, status, r["Address"]))

    where = {k[0]: re.sub(r"\s+UNITED STATES$", "", v[0][3].strip(), flags=re.I) for k, v in sites.items()}
    cache = load_json(SPOTS_PATH, {})
    city_geocode(sorted(set(where.values())), cache)
    with requests.Session() as s:
        for a in sorted(set(where.values())):
            if a not in cache and (c := census_geocode(s, a.split(",")[0])):
                cache[a] = c      # misses are not cached: new streets get another try next week
    save_json(SPOTS_PATH, cache)
    spots = {k: cache.get(a) for k, a in where.items()}

    parcels = load_json(PARCELS_PATH, {})
    lookup_parcels(where, spots, parcels)
    check_footprints(spots, parcels)
    save_json(PARCELS_PATH, parcels)

    # Tracked zoning cases at the same address: proposed -> permitted.
    cases = defaultdict(dict)
    for f in load_json(ROOT / "docs" / "data" / "filings.geojson", {"features": []})["features"]:
        p = f["properties"]
        k = street_key(p.get("address"))
        if k and p.get("kind") != "resolution":
            cases[k].setdefault(p["case"], p["type"])

    feats, missed = [], []
    for (key, kind), rows in sorted(sites.items()):
        c = spots[key]
        if not in_county(c):
            missed.append({"address": where[key], "type": kind, "permits": len(rows)})
            continue
        rows.sort(reverse=True)
        stages = defaultdict(int)
        for _, _, status, _ in rows:
            stages["Issued" if status.lower().startswith("extension") else STAGE.get(status.lower(), "In review")] += 1
        feats.append({"type": "Feature",
                      "geometry": {"type": "Point", "coordinates": [round(c[0], 6), round(c[1], 6)]},
                      "properties": {
                          "case": f"{key} // {kind}", "type": kind, "address": where[key].split(",")[0],
                          "year": int(rows[0][0][:4]), "meeting_date": rows[0][0], "board": None,
                          "reads": "demolition" if kind == "Demolition permits" else reading(parcels.get(key), cases.get(key, {})),
                          "lot": {"is": lot_words(parcels[key]), "building": int(parcels[key]["building"] or 0),
                                  "sqft": parcels[key]["sqft"] or None,
                                  **({"mapped": True} if parcels[key].get("footprint") else {})} if key in parcels else None,
                          "stages": dict(stages), "count": len(rows),
                          "permits": [[d, n, st] for d, n, st, _ in rows[:6]],
                          "cases": sorted(cases.get(key, {}).items(), reverse=True)[:4],
                          "summary": " ".join(n for _, n, _, _ in rows)}})
    OUT_PATH.write_text(json.dumps({"type": "FeatureCollection",
                                    "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "from": min((r[0] for v in sites.values() for r in v), default=None),
                                    "through": max((f["properties"]["meeting_date"] for f in feats), default=None),
                                    "features": feats}, separators=(",", ":")))
    save_json(MISSED_PATH, missed)
    print(f"[permits] {len(permits)} permits -> {len(feats)} sites; {skipped} left out; "
          f"{len(missed)} addresses not located (data/permits_unmatched.json); "
          f"{sum(bool(f['properties']['cases']) for f in feats)} sites share an address with a tracked case")


if __name__ == "__main__":
    main()
