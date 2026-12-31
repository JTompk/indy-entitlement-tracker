# Major projects and transit on the 3D page

## The project list: docs/data/projects.json

Edited by hand, one project per line. Change the text, commit, and the page follows. Update `checked` when you
go through the list. `stage` is one of `planned`, `approved`, `construction`, `stalled`, `done`, `never`.
The `never` ones (proposed and never built) are kept in `never.py`; edit them there and run it. `cost` is in
millions of dollars. Leave out anything no source gives. Every project needs a source in `src` (name, link) or a
city filing number in `case`. `at` is longitude, latitude.

Last full check: December 29, 2026, starting from IBJ's September 2026 downtown list, then news and city filings.

## Forms on the map: docs/data/project_shapes.json

Made by `shapes.py` from the lot outlines, the published number of floors and the spring 2026 aerial photo. They
are sketches, not designs. `site` is the lot, `build` the blocks (outline, bottom, top, in metres), `clear` the
IndyGIS buildings hidden under a sketch, `stand` the existing buildings that belong to the project. A project with
no published height gets a lot and no form. The arena and STEM lab heights are estimates (`guess` in the list).

## Stations and lines: docs/data/transit.json

`transit.py`. Red and Purple Line platforms and routes come from the city's stop and route layers (OpenData
Transportation, layers 4 and 11). Blue Line platforms (`blue_bars.json`) are measured off IndyGo's February 2026
plan drawings; the airport and Cumberland ends come from IndyGo's 2018 station layer and are marked, not drawn.

## Pictures: docs/img/projects

`pictures.py` adds one to each project: a photo where `pictures.json` lists one, otherwise the city's spring 2026
aerial of the site. Only list photos that are freely licensed or that we have permission to show, and credit them.
Run it after changing the project list, since it writes the `img` part of each line.

## Lots and property values: docs/data/lots.pmtiles, docs/data/value_areas.json

`scraper/parcels.py`, by hand, every month or two. Outlines and assessed values come from the city, sale prices
from the sales forms Indiana publishes (STATS Indiana). On each lot: `r` and `q` are assessed value and land value
per square foot of ground, in tenths of a dollar; `p` and `d` are the last sale and its month; `x` marks property
that isn't taxed. No names of owners, buyers or sellers are requested, read or stored.

## What the zoning allows

`docs/lib/zoning.js` runs the Build page's own math (`docs/lot-yield.js`) for the lot picked on the 3D map.
