# Indy Entitlement Tracker

A self-updating map of development filings before the Indianapolis Department of
Metropolitan Development — MDC, Hearing Examiner, BZA I–III, and the Plat
Committee. Every Monday morning a GitHub Action pulls the newest agenda PDFs
from the [DMD meetings portal](https://indianapolis-in.municodemeetings.com/DMDmeetings),
extracts each petition, geocodes it, and republishes the map. 

## How the pipeline works

1. **Discover** — `scraper/scrape.py` loads the DMD meetings listing page and
   collects every agenda PDF link it hasn't seen before (tracked in
   `data/processed.json`, so runs are incremental).
2. **Parse** — each PDF is read with `pdfplumber`. The text is split into
   petition blocks anchored on case numbers (`2026-ZON-045`, `2026-DV1-014`,
   etc.). From each block it extracts the address, township, council district,
   requested rezoning ("D-8 to MU-2"), and a summary, and classifies the
   filing type from the case prefix.
3. **Geocode** — addresses go to the free **US Census Geocoder** (no API key),
   with OpenStreetMap's Nominatim as a fallback. Results are cached in
   `data/geocode_cache.json` so an address is only ever geocoded once.
   Petitions that fail to geocode land in `data/unmatched.json` for manual
   review — nothing is silently dropped.
4. **Publish** — everything is written to `docs/data/filings.geojson`, which
   GitHub Pages serves alongside `docs/index.html`, the map (flat or in 3D).
   `docs/classic.html` is a simple 2D version for devices that can't draw it, and
   the weekly email's map picture is taken from it.
5. **Automate** — `.github/workflows/update.yml` runs the whole thing every
   Monday at 6 AM Eastern and commits the result. 


## Caveats

- Locations are geocoded from agenda address strings and may be approximate;
  every popup links to the source PDF for verification.
- This reads *public agendas*, which are published in advance of hearings —
  it shows what's filed and scheduled, not what's decided.


## City GIS layers (v1.1)

`scraper/arcgis_pull.py` pulls point layers straight from the city's MapIndy
ArcGIS services into `docs/data/city_layers.geojson`, shown on the map as ring
markers with their own toggle group. Four zoning case layers (Variances,
Approvals, historical Rezonings, Legal Non-Conforming Use) ship enabled in
`scraper/layers_config.json`.





## Lot study on the Build page

`docs/build.html` answers two questions for any address: does zoning allow the
use, and how much building can the lot hold. The second part is the lot study.

- `docs/lot-yield.js` does the work. It reads the parcel, its neighbours, the
  zoning across each lot line and the street centerlines (all live from the
  MapIndy Zoning service), decides which lines are front, side, rear, alley or
  corner, applies the yards, and solves for the largest floorplate, floor area
  and unit count. It solves twice: under zoning alone, and with the required
  parking laid out on the surface.
- `docs/data/dimensional.json` holds every standard, transcribed from the
  City's consolidated ordinance (effective August 19, 2026), with the table or
  section each one came from. The page prints that citation beside the number.
- The `assumptions` and `use_models` blocks in that file are not code: stall
  size, floor heights, average apartment size, and which floor count each use
  starts at. Edit them there to recalibrate.

- The card draws the result three ways: a context model, a close-up massing
  view and a plan with the yard on each lot line. The first two are an
  axonometric SVG (drag to turn) that stacks the floors inside the dashed
  as-of-right envelope. The context model sets that among the neighbouring
  lots, street names and the City's building footprints (Zoning layer 4). That
  layer has no heights, so neighbours stand at the nominal heights in
  `assumptions.context_heights`; the card says so.
- The transit-oriented development overlay is checked for every lot: the
  boundary (Zoning layer 32), the exemptions for D-, CBD- and I- districts and
  IHPC historic areas (layer 18), the size tiers of Table 742-207-1, which cap
  what a commercial use can be by right, and the use restrictions of Table
  742-207-2. These live in the `tod` block of `dimensional.json`. The 30%
  transit parking cut (Sec. 744-403.D) is a tick box, because the City
  publishes no layer of qualifying stops.

When the ordinance is amended, update `dimensional.json` and its `source`
lines. Nothing in the pipeline regenerates it.
