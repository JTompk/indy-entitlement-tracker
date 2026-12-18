#!/usr/bin/env python3
"""
mile_alerts.py - tell people when a new case lands near them.

Someone who signs up on map.indyimby.com/report is stored in Buttondown with
one extra field, `cell`: the hundredth-of-a-degree map square their address
falls in (about 0.7 by 0.5 mile here), written "3978_-8616". The address
itself is never sent or stored.

Each pipeline run this script:
  1. finds cases that are new (first ingested inside the window, and not
     already alerted - see data/mile_alerts.json);
  2. reads the subscriber list and collects the squares people signed up in;
  3. for each square with a new case inside its reach, makes sure the square
     has a Buttondown tag ("mile 3978_-8616") and that its subscribers carry
     it, then creates ONE email addressed to that tag only.

It creates DRAFTS unless MILE_ALERTS_STATUS=about_to_send. A draft that comes
back from Buttondown without its audience filter is deleted on the spot, so
an alert can never be addressed to the whole list by accident.

Reach: one mile plus the square's half-diagonal, measured from the square's
centre, so nothing within a mile of any address in the square is missed.
That means an alert can include a case a little beyond a mile.

Usage:
  python scraper/mile_alerts.py                 # normal run (needs the key)
  python scraper/mile_alerts.py --dry-run       # read-only: report, no writes
  python scraper/mile_alerts.py --cells 3978_-8616 --preview out.html
                                                # no key needed: pretend these
                                                # squares have a subscriber
  python scraper/mile_alerts.py --days 60 --replay   # test: ignore the record
                                                # of what was already alerted

Env:
  BUTTONDOWN_API_KEY    required for a real run
  MILE_ALERTS_STATUS    draft (default) | about_to_send
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import digest as dg                      # noqa: E402
from agenda_items import score_item      # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "data" / "mile_alerts.json"
MAP_URL = dg.MAP_URL
API = "https://api.buttondown.com/v1"
API_VERSION = "2026-04-01"               # same pin as the Monday digest

WINDOW_DAYS = 10          # "new" = first ingested this recently
KEEP_DAYS = 60            # how long a case stays in the already-alerted record
MAX_EMAILS = 40           # per run; more than this and something is wrong
MAX_ITEMS = 8             # cases listed per email; the rest are counted
MILE_M = 1609.344
CELL_RE = re.compile(r"^(\d{4})_(-\d{4})$")
TAG_PREFIX = "mile "
TAG_COLOR = "#FAD980"
INACTIVE = {"unactivated", "unsubscribed", "removed", "blocked", "complained",
            "undeliverable", "paused", "upcoming"}

INK, PAPER, ACCENT, TINT = "#232320", "#FBFBF8", "#FAD980", "#FDF2D7"
SOFT, MUTED, HAIR = "#6E6E68", "#8A8A84", "#E3E2DB"
SERIF = "Georgia,'Times New Roman',serif"
SANS = "Helvetica,Arial,sans-serif"
MONO = "'Courier New',Courier,monospace"


def esc(s):
    return dg.esc(s)


# ------------------------------------------------------------- geometry --

def parse_cell(cell):
    """'3978_-8616' -> (centre_lat, centre_lng), or None if it is not a
    well-formed square inside the county's bounding box. The value arrives
    from a public form, so anything else is ignored."""
    m = CELL_RE.match(str(cell or "").strip())
    if not m:
        return None
    lat = (int(m.group(1)) + 0.5) / 100
    lng = (int(m.group(2)) + 0.5) / 100
    if not (dg.LAT_MIN - 0.02 <= lat <= dg.LAT_MAX + 0.02 and
            dg.LON_MIN - 0.02 <= lng <= dg.LON_MAX + 0.02):
        return None
    return lat, lng


def cell_of(lat, lng):
    """Must match the report page: Math.floor(lat*100)+'_'+Math.floor(lng*100)."""
    return f"{math.floor(lat * 100)}_{math.floor(lng * 100)}"


def metres(lat1, lng1, lat2, lng2):
    ky = 111132.92 - 559.82 * math.cos(2 * math.radians(lat1))
    kx = 111412.84 * math.cos(math.radians(lat1))
    return math.hypot((lng2 - lng1) * kx, (lat2 - lat1) * ky)


def reach_m(lat):
    """One mile plus the square's half-diagonal."""
    ky = 111132.92 - 559.82 * math.cos(2 * math.radians(lat))
    kx = 111412.84 * math.cos(math.radians(lat))
    return MILE_M + math.hypot(0.005 * kx, 0.005 * ky)


# ------------------------------------------------------------ new cases --

def new_cases(today, days, alerted, include_heard=False):
    """One entry per case first ingested in the window and not yet alerted:
    (record with the latest hearing date, tier, (lat, lng)). A case whose
    hearing has already been held is left out: there is nothing to act on."""
    cutoff = (today - timedelta(days=days)).isoformat()
    by_case = defaultdict(list)
    for r in dg.load_all():
        if r.get("case"):
            by_case[r["case"]].append(r)
    out = []
    for case, rows in by_case.items():
        first = min((r.get("ingested") or "9999") for r in rows)
        if first < cutoff or first == "9999" or case in alerted:
            continue
        pt = next((r["_lonlat"] for r in rows if r.get("_lonlat")), None)
        if not pt:
            continue                      # nothing to measure a mile from
        best = max(rows, key=lambda r: r.get("meeting_date") or "")
        if not include_heard and (best.get("meeting_date") or "9999") < today.isoformat():
            continue
        best = dict(best, _lonlat=pt, _first=first)
        _, tier = score_item(best)
        out.append((best, tier, (pt[1], pt[0])))
    return out


def match(cases, cells):
    """{cell: [(record, tier, metres from the square's centre)...]}"""
    hits = {}
    for cell in sorted(cells):
        c = parse_cell(cell)
        if not c:
            continue
        lim = reach_m(c[0])
        near = [(r, t, metres(c[0], c[1], la, lo)) for r, t, (la, lo) in cases
                if metres(c[0], c[1], la, lo) <= lim]
        if near:
            near.sort(key=lambda x: (x[0].get("meeting_date") or "9999", x[2]))
            hits[cell] = near
    return hits


# ---------------------------------------------------------------- email --

def headline(r):
    addr = dg.item_addr(r)
    kind = (r.get("type") or "").strip()
    if kind.lower() in ("", "other"):
        kind = "Filing"
    if r.get("zoning_from") and r.get("zoning_to"):
        kind = f"Rezoning from {r['zoning_from']} to {r['zoning_to']}"
    return f"{kind} at {addr}" if addr else kind


def subject_for(items):
    if len(items) == 1:
        return f"New near you: {headline(items[0][0])}"
    return f"{len(items)} new proposals near you"


def item_html(r, tier, today):
    case = r.get("case") or ""
    when = r.get("meeting_date") or ""
    meta = [x for x in [
        esc(case),
        esc(r.get("board")) if r.get("board") else None,
        (("Hearing " if when >= today else "Heard ") + esc(dg.short_meeting_date(when))) if when else None,
    ] if x]
    plain = dg.plain_summary(r, tier)
    if not plain:
        raw = (r.get("summary") or "").strip()
        plain = (raw[:200].rstrip() + "\u2026") if len(raw) > 200 else raw
    ls = (f'style="color:{INK};text-decoration:none;border-bottom:3px solid {ACCENT};'
          f'padding-bottom:1px"')
    links = [f'<a href="{MAP_URL}/?case={esc(case)}" {ls}>See it on the map</a>']
    if r.get("agenda_url"):
        links.append(f'<a href="{esc(r["agenda_url"])}" {ls}>Agenda (PDF)</a>')
    return (
        f'<tr><td style="padding:14px 0;border-top:1px solid {HAIR}">'
        f'<div style="font-family:{MONO};font-size:11px;line-height:1.4;color:{MUTED};'
        f'letter-spacing:.03em">{" &middot; ".join(meta)}</div>'
        f'<div style="font-family:{SERIF};font-size:18px;line-height:1.3;color:{INK};'
        f'margin-top:4px">{esc(headline(r))}</div>'
        + (f'<div style="font-family:{SERIF};font-size:15px;line-height:1.5;color:{INK};'
           f'margin-top:5px">{esc(plain)}</div>' if plain else "")
        + f'<div style="font-family:{SANS};font-size:12px;font-weight:700;letter-spacing:.02em;'
          f'margin-top:8px">{" &nbsp;&middot;&nbsp; ".join(links)}</div></td></tr>')


def build_email(cell, items, today_date, test=False):
    today = today_date.isoformat()
    lat, lng = parse_cell(cell)
    report = f"{MAP_URL}/report?at={lat:.5f},{lng:.5f}"
    n = len(items)
    L = [f'<div style="background:{PAPER};color:{INK};margin:0;padding:0">',
         f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
         f'style="border-collapse:collapse;background:{PAPER}"><tr><td align="center">',
         '<table role="presentation" width="600" cellpadding="0" cellspacing="0" '
         'style="width:600px;max-width:100%;border-collapse:collapse">',
         f'<tr><td style="padding:26px 24px 0"><table role="presentation" width="100%" '
         f'cellpadding="0" cellspacing="0" style="border-collapse:collapse"><tr>'
         f'<td style="font-family:{SANS};font-size:17px;font-weight:700;letter-spacing:.12em;'
         f'color:{INK}">INDY<span style="background:{ACCENT};padding:1px 5px;margin-left:3px">'
         f'IMBY</span></td>'
         f'<td align="right" style="font-family:{MONO};font-size:11px;letter-spacing:.08em;'
         f'color:{SOFT};text-transform:uppercase">Mile alert &middot; '
         f'{esc(dg.nice_date(today_date))}</td></tr></table></td></tr>',
         f'<tr><td style="padding:22px 24px 0;font-family:{SERIF};font-size:28px;'
         f'line-height:1.15;color:{INK};letter-spacing:-.01em">'
         + ("Something new was filed near you" if n == 1 else f"{n} new proposals near you")
         + '</td></tr>',
         f'<tr><td style="padding:12px 24px 6px;font-family:{SERIF};font-size:16px;'
         f'line-height:1.55;color:{INK}">'
         + ("This case" if n == 1 else "These cases")
         + " reached a city hearing agenda for the first time, in or just beyond the mile "
           "you signed up for.</td></tr>",
         '<tr><td style="padding:8px 24px 0"><table role="presentation" width="100%" '
         'cellpadding="0" cellspacing="0" style="border-collapse:collapse">']
    for r, tier, _ in items[:MAX_ITEMS]:
        L.append(item_html(r, tier, today))
    L.append("</table></td></tr>")
    if n > MAX_ITEMS:
        L.append(f'<tr><td style="padding:4px 24px 0;font-family:{SANS};font-size:13px;'
                 f'color:{SOFT}">And {n - MAX_ITEMS} more on the report below.</td></tr>')
    L.append(f'<tr><td style="padding:22px 24px 0"><a href="{report}" '
             f'style="display:inline-block;background:{INK};color:{PAPER};font-family:{SANS};'
             f'font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;'
             f'text-decoration:none;padding:12px 18px">Open the report for your area</a></td></tr>')
    L.append(f'<tr><td style="padding:28px 24px 30px;font-family:{SANS};font-size:12.5px;'
             f'line-height:1.6;color:{SOFT}"><div style="border-top:1px solid {INK};padding-top:14px">'
             f'You get these because you asked for alerts on '
             f'<a href="{MAP_URL}/report" style="color:{INK}">map.indyimby.com/report</a>. '
             f'We keep a map square about half a mile across, not your address, so an alert can '
             f'reach a little past a mile. Want to speak on one of these? '
             f'<a href="https://indyimby.com/how-to-testify/" style="color:{INK}">Here is how</a>. '
             f'See something we got wrong? Reply and tell us.</div></td></tr>')
    L.append("</table></td></tr></table></div>")
    return ("Test: " if test else "") + subject_for(items), "\n".join(L)


# ----------------------------------------------------------- buttondown --

class Buttondown:
    def __init__(self, key, base=API):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Token {key}", "X-API-Version": API_VERSION})
        self.base = base.rstrip("/")

    def call(self, method, path, **kw):
        r = self.s.request(method, self.base + path, timeout=60, **kw)
        if r.status_code >= 300:
            raise RuntimeError(f"Buttondown {method} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else {}

    def pages(self, path, params=None):
        out, page = [], 1
        while page <= 500:
            d = self.call("GET", path, params=dict(params or {}, page=page))
            res = d.get("results") or []
            out += res
            if not res or ("next" in d and not d["next"]) or \
                    ("count" in d and len(out) >= (d["count"] or 0)):
                break
            page += 1
        return out


def tag_names(sub_tags, id_to_name):
    """A subscriber's tags as names, whatever shape the API returned them in."""
    names = []
    for t in sub_tags or []:
        if isinstance(t, dict):
            t = t.get("name") or id_to_name.get(t.get("id"))
        elif t in id_to_name:
            t = id_to_name[t]
        if t and t not in names:
            names.append(t)
    return names


def filter_for(tag_id):
    return {"filters": [{"field": "subscriber.tags", "operator": "contains", "value": tag_id}],
            "groups": [], "predicate": "and"}


def carries_filter(email, tag_id):
    """True if the email Buttondown stored is limited to one tag. The id may
    come back in another format than it was sent in, so only its presence is
    checked, along with there being no "or" that could widen the audience."""
    f = (email or {}).get("filters") or {}
    rules = f.get("filters") or []
    return (len(rules) == 1 and not f.get("groups") and f.get("predicate", "and") == "and"
            and rules[0].get("field") == "subscriber.tags"
            and rules[0].get("operator") == "contains" and bool(rules[0].get("value")))


def push(bd, hits, subs_by_cell, today_date, status, test=False):
    """Create one email per square. Returns the cases that went out (or were
    already waiting as a draft); raises if anything failed, so the record of
    what has been alerted is only updated after a clean run."""
    tags = {t["name"]: t["id"] for t in bd.pages("/tags") if t.get("name")}
    id_to_name = {v: k for k, v in tags.items()}
    drafts = bd.pages("/emails", {"status": "draft"})
    waiting = {(e.get("metadata") or {}).get("alert_key") for e in drafts}
    done, made = set(), 0
    for cell, items in hits.items():
        if made >= MAX_EMAILS:
            print(f"[alerts] stopping at {MAX_EMAILS} emails this run; the rest go next run")
            break
        cases = sorted(r["case"] for r, _, _ in items)
        key = ("test:" if test else "") + cell + ":" + hashlib.sha1("|".join(cases).encode()).hexdigest()[:12]
        if key in waiting:
            print(f"[alerts] {cell}: a draft for these cases is already waiting")
            done.update(cases)
            continue
        name = TAG_PREFIX + cell
        if name not in tags:
            t = bd.call("POST", "/tags", json={
                "name": name, "color": TAG_COLOR,
                "description": "Mile alerts for this map square. Managed by the pipeline."})
            tags[name] = t["id"]
            id_to_name[t["id"]] = name
        for s in subs_by_cell[cell]:
            have = tag_names(s.get("tags"), id_to_name)
            if name not in have:
                bd.call("PATCH", f"/subscribers/{s['id']}", json={"tags": have + [name]})
        subject, body = build_email(cell, items, today_date, test)
        headers = {"X-Buttondown-Live-Dangerously": "true"} if status == "about_to_send" else {}
        # always created as a draft first, so the audience can be checked before anything sends
        e = bd.call("POST", "/emails", json={
            "subject": subject, "body": body, "status": "draft",
            "filters": filter_for(tags[name]), "archival_mode": "disabled",
            "metadata": {"alert_key": key, "alert_cell": cell}})
        if not carries_filter(e, tags[name]):
            bd.call("DELETE", f"/emails/{e['id']}")
            raise RuntimeError(f"{cell}: Buttondown returned the draft without its audience "
                               f"filter, so it was deleted. Nothing was sent.")
        if status == "about_to_send":
            bd.call("PATCH", f"/emails/{e['id']}", json={"status": "about_to_send"}, headers=headers)
        made += 1
        done.update(cases)
        print(f"[alerts] {cell}: {status} created for {len(subs_by_cell[cell])} subscriber(s), "
              f"{len(cases)} case(s): {subject!r}")
    return done


# ----------------------------------------------------------------- main --

def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"alerted": {}}


def save_state(state, today):
    keep = (today - timedelta(days=KEEP_DAYS)).isoformat()
    state["alerted"] = {c: d for c, d in sorted(state["alerted"].items()) if d >= keep}
    state["updated"] = today.isoformat()
    STATE_PATH.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=WINDOW_DAYS)
    ap.add_argument("--replay", action="store_true",
                    help="test: ignore and leave untouched the record of what was alerted, "
                         "include cases already heard, mark subjects 'Test:', drafts only")
    ap.add_argument("--dry-run", action="store_true", help="read-only; change nothing")
    ap.add_argument("--cells", type=str, default="",
                    help="comma-separated squares to pretend have a subscriber (implies --dry-run)")
    ap.add_argument("--preview", type=str, default="", help="write the first email's HTML here")
    ap.add_argument("--api", type=str, default=API, help=argparse.SUPPRESS)
    a = ap.parse_args()

    today = datetime.now(timezone.utc).date()
    state = load_state()
    alerted = {} if a.replay else state["alerted"]
    cases = new_cases(today, a.days, alerted, include_heard=a.replay)
    print(f"[alerts] {len(cases)} new mappable case(s) in the past {a.days} days"
          + (" (replay: ignoring the alerted record)" if a.replay else ""))

    key = os.environ.get("BUTTONDOWN_API_KEY", "").strip()
    status = os.environ.get("MILE_ALERTS_STATUS", "draft").strip() or "draft"
    if status not in ("draft", "about_to_send"):
        sys.exit(f"[alerts] MILE_ALERTS_STATUS must be draft or about_to_send, not {status!r}")
    bd, subs_by_cell = None, defaultdict(list)

    if a.cells:
        a.dry_run = True
        for c in a.cells.split(","):
            if parse_cell(c):
                subs_by_cell[c.strip()].append({"id": "pretend", "tags": []})
            else:
                print(f"[alerts] ignoring malformed square {c!r}")
    elif key:
        bd = Buttondown(key, a.api)
        n_all = 0
        for s in bd.pages("/subscribers"):
            n_all += 1
            cell = str((s.get("metadata") or {}).get("cell") or "").strip()
            if parse_cell(cell) and (s.get("type") or "regular") not in INACTIVE:
                subs_by_cell[cell].append(s)
        print(f"[alerts] {n_all} subscriber(s) read; "
              f"{sum(map(len, subs_by_cell.values()))} signed up for alerts "
              f"across {len(subs_by_cell)} square(s)")
    else:
        print("[alerts] BUTTONDOWN_API_KEY not set - nothing to match against")

    hits = match(cases, subs_by_cell)
    for cell, items in hits.items():
        print(f"[alerts]   {cell}: {len(items)} case(s) -> " +
              ", ".join(f"{r['case']} ({d / MILE_M:.2f} mi)" for r, _, d in items[:6]))
    if a.preview and hits:
        cell, items = next(iter(hits.items()))
        subject, body = build_email(cell, items, today, a.replay)
        Path(a.preview).write_text(f"<!-- {subject} -->\n{body}", encoding="utf-8")
        print(f"[alerts] preview written: {a.preview} ({subject!r})")

    if a.dry_run:
        print(f"[alerts] dry run: {len(hits)} email(s) would be created; nothing changed")
        return
    if bd is None:
        return                                    # no key: leave the record alone

    if a.replay:
        status = "draft"                          # a test run never sends
    done = push(bd, hits, subs_by_cell, today, status, a.replay) if hits else set()
    if not a.replay:
        # every new case is now settled: alerted where someone was in reach,
        # and not owed to people who sign up later
        capped = {r["case"] for items in hits.values() for r, _, _ in items} - done
        for r, _, _ in cases:
            if r["case"] not in capped:
                state["alerted"][r["case"]] = today.isoformat()
        save_state(state, today)
    print(f"[alerts] done: {len(done)} case(s) alerted")


if __name__ == "__main__":
    main()
