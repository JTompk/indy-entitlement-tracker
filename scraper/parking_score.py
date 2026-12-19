#!/usr/bin/env python3
"""
Build docs/data/parking_score.json: the parking share of the mile around every
point in Marion County, on a grid fine enough to read off instantly.

The parking map measures a mile exactly, but needs the 3.7 MB lot file to do
it. This grid (about 70 KB) lets any page answer "how much of the mile around
this address is surface parking, and where does that rank?" with one small
download and no geometry.

Method (same definitions as parking_map.py and docs/parking.html):
  share = surface-lot area inside the one-mile circle
          / land inside the circle that is inside Marion County
  score = where that share ranks among the miles around the county's
          residents (parking_context.json -> share_percentiles), 0 to 100

How: every lot is drawn onto a 10 m raster carrying its true area, the county
outline likewise, and both are summed over a one-mile disc (one FFT each).
The two sums are sampled at the grid nodes and divided.

Not part of the Mon/Wed/Fri pipeline. Run after parking_map.py:
    python scraper/parking_score.py
Requires: numpy, scipy, opencv-python-headless
"""
import base64
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import fftconvolve

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
PX = 10.0                 # raster cell, metres
SUB = 2                   # lots are drawn at PX/SUB before being binned
DLAT, DLNG = 0.002, 0.0026   # output grid step: about 222 m each way
SQFT_M2 = 10.763910416709722
NODATA = 65535


def decode(r, q):
    a = np.cumsum(np.asarray(r, dtype=np.float64).reshape(-1, 2), axis=0) / q
    return a                                   # [[lon, lat], ...]


def main():
    lots = json.loads((DATA / "parking_lots.json").read_text())
    ctx = json.loads((DATA / "parking_context.json").read_text())
    q, R = ctx["q"], ctx["radius_m"]
    outline = decode(ctx["outline"], q)
    rows = lots["lots"] if isinstance(lots, dict) else lots

    lon0, lat0 = outline[:, 0].mean(), outline[:, 1].mean()
    ky = 111132.92 - 559.82 * math.cos(2 * math.radians(lat0))
    kx = 111412.84 * math.cos(math.radians(lat0))
    pad = R + 400
    xmin = (outline[:, 0].min() - lon0) * kx - pad
    ymin = (outline[:, 1].min() - lat0) * ky - pad
    W = int(math.ceil(((outline[:, 0].max() - lon0) * kx + pad - xmin) / PX))
    H = int(math.ceil(((outline[:, 1].max() - lat0) * ky + pad - ymin) / PX))

    def to_px(ll, scale=1.0):                  # lon/lat -> raster col,row (row 0 = south)
        return np.stack([((ll[:, 0] - lon0) * kx - xmin) / PX * scale,
                         ((ll[:, 1] - lat0) * ky - ymin) / PX * scale], axis=1)

    # ---- every lot onto the raster, carrying its true area -----------------
    park = np.zeros((H, W), np.float32)
    total = 0.0
    for lot in rows:
        m2 = lot[0] / SQFT_M2
        rings = [to_px(decode(r, q), SUB) for r in lot[1:]]
        lo = np.floor(np.min([r.min(axis=0) for r in rings], axis=0)).astype(int)
        hi = np.ceil(np.max([r.max(axis=0) for r in rings], axis=0)).astype(int) + 1
        lo -= lo % SUB                                       # align the tile to whole raster cells
        w, h = (hi - lo + SUB) // SUB * SUB
        tile = np.zeros((h, w), np.uint8)
        cv2.fillPoly(tile, [np.round(r - lo).astype(np.int32) for r in rings], 1)   # even-odd: holes stay empty
        n = int(tile.sum())
        c0, r0 = lo // SUB
        if n == 0:                                           # smaller than a sub-cell
            c, r = np.clip((rings[0].mean(axis=0) / SUB).astype(int), 0, [W - 1, H - 1])
            park[r, c] += m2
        else:
            binned = tile.reshape(h // SUB, SUB, w // SUB, SUB).sum(axis=(1, 3)).astype(np.float32)
            rr, cc = slice(max(r0, 0), min(r0 + h // SUB, H)), slice(max(c0, 0), min(c0 + w // SUB, W))
            park[rr, cc] += binned[rr.start - r0:rr.stop - r0, cc.start - c0:cc.stop - c0] * (m2 / n)
        total += m2

    land = np.zeros((H, W), np.uint8)
    cv2.fillPoly(land, [np.round(to_px(outline)).astype(np.int32)], 1)

    # ---- sum both over a one-mile disc --------------------------------------
    rp = R / PX
    k = int(math.ceil(rp)) + 1
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    ss = 4                                                    # soft edge: sub-sample the rim
    off = (np.arange(ss) + .5) / ss - .5
    disc = np.zeros(yy.shape, np.float32)
    for dy in off:
        for dx in off:
            disc += ((xx + dx) ** 2 + (yy + dy) ** 2 <= rp * rp)
    disc /= ss * ss
    park_in = fftconvolve(park, disc, mode="same")            # m2 of lots within a mile of each cell
    land_in = fftconvolve(land.astype(np.float32), disc, mode="same") * (PX * PX)

    # ---- sample at the output nodes -----------------------------------------
    lat_s = math.floor(outline[:, 1].min() / DLAT) * DLAT
    lng_w = math.floor(outline[:, 0].min() / DLNG) * DLNG
    ny = int(math.ceil((outline[:, 1].max() - lat_s) / DLAT)) + 1
    nx = int(math.ceil((outline[:, 0].max() - lng_w) / DLNG)) + 1
    lats = lat_s + DLAT * np.arange(ny)
    lngs = lng_w + DLNG * np.arange(nx)
    gx, gy = np.meshgrid(lngs, lats)
    node = to_px(np.stack([gx.ravel(), gy.ravel()], axis=1)).astype(np.float32)
    mx, my = node[:, 0].reshape(ny, nx) - .5, node[:, 1].reshape(ny, nx) - .5
    p = cv2.remap(park_in, mx, my, cv2.INTER_LINEAR)
    l = cv2.remap(land_in, mx, my, cv2.INTER_LINEAR)
    near = cv2.remap(cv2.dilate(land, np.ones((61, 61), np.uint8)), mx, my, cv2.INTER_NEAREST)   # within ~300 m of the county
    share = np.where(l > 1, 100.0 * p / np.maximum(l, 1), 0)
    vals = np.where(near > 0, np.clip(np.round(share * 100), 0, NODATA - 1), NODATA).astype("<u2")

    out = {
        "generated": ctx["generated"],
        "what": "Percent of the land within one mile that is surface parking lot, on a grid. "
                "share_pct = value / 100; 65535 = outside Marion County. Row 0 is the south edge.",
        "lat0": round(lat_s, 6), "lng0": round(lng_w, 6), "dlat": DLAT, "dlng": DLNG, "ny": ny, "nx": nx,
        "radius_m": R,
        "share_percentiles": ctx["share_percentiles"],
        "county_share_pct": ctx["county"]["parking_share_pct"],
        "grid": base64.b64encode(vals.tobytes()).decode(),
    }
    (DATA / "parking_score.json").write_text(json.dumps(out, separators=(",", ":")))
    ok = vals != NODATA
    print(f"raster {W}x{H} at {PX:.0f} m; {len(rows)} lots, {total / 4046.8564224:,.0f} acres drawn "
          f"(county figure {ctx['county']['parking_acres']:,})")
    print(f"grid {nx}x{ny} = {nx * ny:,} nodes, {int(ok.sum()):,} in or beside the county; "
          f"share min/median/max {vals[ok].min() / 100:.2f}/{np.median(vals[ok]) / 100:.2f}/{vals[ok].max() / 100:.2f}%")
    print(f"wrote {DATA / 'parking_score.json'} ({(DATA / 'parking_score.json').stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    sys.exit(main())
