#!/usr/bin/env python3
"""
Neighborhood group websites that actually work -> docs/data/org_links.json

The city's registry of community organizations is years out of date in places.
Some domains have lapsed and been bought by strangers: in Dec 2026 two of them
opened overseas gambling sites. The mile report only links a group if it is in
the file this writes; every other group is shown by name alone.

A link is kept when the site answers and stays on its own domain. It is dropped
when the domain is gone, the page is missing, the domain is parked, or it sends
visitors to some other site. If a site is merely down today, last week's answer
stands. Hand corrections go in data/org_link_fixes.json.
"""

import json
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

from scrape import HEADERS, ROOT, load_json, save_json

REGISTRY = "https://gis.indy.gov/server/rest/services/OpenData/OpenData_Boundaries/MapServer/4/query"
OUT = ROOT / "docs" / "data" / "org_links.json"
FIXES = ROOT / "data" / "org_link_fixes.json"
REPORT = ROOT / "data" / "org_links_dropped.json"      # what was dropped and why

SOCIAL = ("facebook.com", "instagram.com", "nextdoor.com", "groups.google.com")
GONE = ("geocities.com", "yahoo.com", "googlepages.com", "mac.com")      # free hosts that closed
SHORT = ("tinyurl.com", "bit.ly")
PARKED = re.compile(r'href\s*=\s*"/lander"|domain (is|may be) for sale|buy this domain|hugedomains|'
                    r'\bslot (gacor|online)|situs slot|judi online|togel', re.I)


def clean(raw):
    u = (raw or "").strip()
    if u and not re.match(r"https?://", u, re.I):
        u = "https://" + u
    ok = re.match(r'^https?://[^\s"<>@]+\.[^\s"<>@]+$', u, re.I)
    return u if ok else ""


def name_of(host):
    """meridianstreetfoundation.net and .org are the same group; bandotslotgacor.co is not."""
    parts = re.sub(r"^www\.", "", (host or "").lower()).split(".")
    return parts[-2] if len(parts) > 1 else parts[0]


def variants(u):
    p = urlparse(u)
    other = p.netloc[4:] if p.netloc.startswith("www.") else "www." + p.netloc
    rest = u.split(p.netloc, 1)[1]
    return [f"{s}://{h}{rest}" for s in ("https", "http") for h in (p.netloc, other)]


def check(u):
    """-> (working address or None, reason, certain?)"""
    host = urlparse(u).hostname or ""
    if any(host.endswith(s) for s in SOCIAL):
        return u, "social page, not checked", True
    if any(host.endswith(g) for g in GONE):
        return None, "that web host has shut down", True
    why, certain = "no answer", False
    for v in variants(u):
        try:
            r = requests.get(v, headers=HEADERS, timeout=20)
        except requests.RequestException as e:
            if "resolve" in str(e) or "Name or service" in str(e):
                why = "domain is gone"
            continue
        end = urlparse(r.url).hostname or ""
        if name_of(end) != name_of(host) and not any(end.endswith(s) for s in SOCIAL) and host not in SHORT:
            return None, f"redirects to {end}", True
        if any(end.endswith(s) for s in SOCIAL):
            return u, "goes to a social page", True
        if PARKED.search(r.text[:200_000]):
            return None, "parked or taken over", True
        if r.status_code == 200:
            return (v if urlparse(r.url).path in ("", "/") or r.url != v else r.url), "ok", True
        if r.status_code in (202, 403, 429):     # there, but turning robots away
            return v, f"answers with {r.status_code}", True
        if r.status_code in (404, 410):
            why, certain = "page is missing", True
        elif not certain:
            why = f"error {r.status_code}"
    if why in ("no answer", "domain is gone"):
        try:
            for h in {urlparse(v).hostname for v in variants(u)}:
                socket.getaddrinfo(h, 443)
                break
        except OSError:
            why, certain = "domain is gone", True
    return None, why, certain


def main():
    r = requests.get(REGISTRY, params={"where": "OBJECTID>0", "outFields": "ORG_NAME,URL",
                                       "returnGeometry": "false", "f": "json"}, timeout=90)
    r.raise_for_status()
    rows = [f["attributes"] for f in r.json()["features"]]
    links = {(o["ORG_NAME"] or "").strip(): clean(o["URL"]) for o in rows if clean(o["URL"])}
    fixes = {k: v for k, v in load_json(FIXES, {}).items() if not k.startswith("_")}
    links.update(fixes)
    todo = {k: v for k, v in links.items() if k and v}
    before = load_json(OUT, {}).get("links", {})

    with ThreadPoolExecutor(8) as pool:
        results = dict(zip(todo, pool.map(check, todo.values())))
    if sum(bool(v[0]) for v in results.values()) < len(todo) * 0.3:
        raise SystemExit("[links] most sites failed: that is our connection, not theirs. Nothing changed.")

    good, dropped = {}, {}
    for name, (url, why, certain) in results.items():
        if url:
            good[name] = url
        elif not certain and before.get(name):
            good[name] = before[name]
        else:
            dropped[name] = f"{todo[name]}  ({why})"
    dropped.update({k: "no link, set by hand" for k, v in fixes.items() if not v})
    OUT.write_text(json.dumps({"links": dict(sorted(good.items()))}, ensure_ascii=False, separators=(",", ":")))
    save_json(REPORT, dict(sorted(dropped.items())))
    print(f"[links] {len(good)} of {len(todo)} links work; {len(dropped)} dropped (data/org_links_dropped.json)")


if __name__ == "__main__":
    main()
