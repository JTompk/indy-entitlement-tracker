# Major projects and transit on the 3D page

## The project list: docs/data/projects.json

Edited by hand, one project per line. Change the text, commit, and the page follows. Update `checked` when you
go through the list. `stage` is one of `planned`, `approved`, `construction`, `stalled`, `done`. `cost` is in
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

## Lots: docs/data/lots.pmtiles

`scraper/parcels.py`, from the city's parcel outlines. No owner names.
