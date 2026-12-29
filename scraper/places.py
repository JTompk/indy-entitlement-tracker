"""Outlines for the map's "Focus on an area" menu: neighborhoods, council districts
and townships, from IndyGIS, simplified to about 10 metres.

    python scraper/places.py        -> docs/data/places.json

These lines rarely move. Rerun after redistricting or when the city redraws them.
"""
import json
import pathlib
import urllib.parse
import urllib.request

BASE = "https://gis.indy.gov/server/rest/services/OpenData/"
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs/data/places.json"
SETS = [
    ("Neighborhoods", "OpenData_Boundaries/MapServer/10", "NAME", str.strip),
    ("Council districts", "OpenData_Political/MapServer/1", "COUNCIL", lambda v: f"Council District {int(v)}"),
    ("Townships", "OpenData_Boundaries/MapServer/8", "TOWNSHIP", lambda v: f"{v.strip().title()} Township"),
]


def fetch(layer, field):
    q = urllib.parse.urlencode({"where": "1=1", "outFields": field, "outSR": 4326, "f": "json",
                                "geometryPrecision": 5, "maxAllowableOffset": 0.0001})
    with urllib.request.urlopen(f"{BASE}{layer}/query?{q}", timeout=120) as r:
        j = json.load(r)
    if j.get("error") or j.get("exceededTransferLimit"):
        raise SystemExit(f"{layer}: {j.get('error') or 'more shapes than one answer holds'}")
    return j["features"]


out = []
for group, layer, field, name in SETS:
    seen = {}
    for f in fetch(layer, field):
        rings = [[[y, x] for x, y in r] for r in f.get("geometry", {}).get("rings", []) if len(r) > 3]
        if rings and f["attributes"][field]:
            seen.setdefault(name(str(f["attributes"][field])), []).extend(rings)
    key = (lambda n: int(n.split()[-1])) if group == "Council districts" else str.lower
    out += [{"g": group, "n": n, "r": seen[n]} for n in sorted(seen, key=key)]
    print(f"[places] {group}: {len(seen)}")
OUT.write_text(json.dumps(out, separators=(",", ":")))
print(f"[places] {OUT.stat().st_size // 1024} KB")
