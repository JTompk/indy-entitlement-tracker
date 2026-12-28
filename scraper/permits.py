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
from collections import defaultdict
from datetime import datetime, timezone

import requests

from scrape import ROOT, census_geocode, load_json, save_json

IN_DIR = ROOT / "data" / "permits"
OUT_PATH = ROOT / "docs" / "data" / "permits.geojson"
MISSED_PATH = ROOT / "data" / "permits_unmatched.json"
LOCATOR = "https://gis.indy.gov/server/rest/services/Locators/IndyComposite/GeocodeServer/geocodeAddresses"
SPOTS_PATH = ROOT / "data" / "permits_geocoded.json"

TYPES = [  # first match wins
    (re.compile(r"wreck|demol", re.I), "Demolition permits"),
    (re.compile(r"multi-?family", re.I), "Multifamily permits"),
    (re.compile(r"non-?residential", re.I), "Commercial permits"),
    (re.compile(r"one or two family|1-2 family", re.I), "House and duplex permits"),
]
DROP = {"cancelled", "transferred", "void", "withdrawn", "denied"}
STAGE = {"issued": "Issued", "permit amendment": "Issued", "closed": "Closed",
         "ready to issue": "Ready to issue"}   # all else: In review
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
            stages[STAGE.get(status.lower(), "In review")] += 1
        feats.append({"type": "Feature",
                      "geometry": {"type": "Point", "coordinates": [round(c[0], 6), round(c[1], 6)]},
                      "properties": {
                          "case": f"{key} // {kind}", "type": kind, "address": where[key].split(",")[0],
                          "year": int(rows[0][0][:4]), "meeting_date": rows[0][0], "board": None,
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
