# Indy in 3D: how docs/data/indy3d.pmtiles is made

Run once in a while, not weekly. It takes a few hours and about 25 GB of scratch space.

    pip install numpy scipy shapely rasterio pmtiles
    python fields.py                                  # park ball fields, courts and pools
    python foot.py                                    # 519,000 building outlines from IndyGIS
    python ras.py -86.330 39.630 -85.935 39.930       # heights and colors, tile by tile
    python drive.py 0 90000 & python drive.py 1 90000 # outlines + heights -> roofs, tiers, trees
    python hi.py                                      # downtown again at the full 1 ft
    python tower.py                                   # 200-odd big downtown buildings: clean tiers, sloped tops
    python hand.py                                    # the ones modelled by hand (see below)
    python export.py ../../docs/data/towers.json
    python pack.py ../../docs/data/indy3d.pmtiles

| What | Source | Year |
|---|---|---|
| Building outlines | IndyGIS Building Footprints | ongoing |
| Tops of roofs and trees | State of Indiana, 2025 leaf-on surface model (1 ft) | 2025 |
| Bare ground | State of Indiana, 2026 elevation model | 2026 |
| Roof colors | State of Indiana aerial photos | 2026 |

The surface model stops just inside the eastern county line; buildings past it keep a guessed height.

Everything is drawn as plain gray massing. Measured: outline, height, setbacks and sloped tops on
the big downtown buildings, tree position and height. Guessed: about 1 building in 7, where trees
hide the roof or the survey stops (`g` = 1 in the tiles). Outlines standing less than about 6 ft
tall in 2025 are left out as demolished.

Modelled by hand in `hand.py` over the 1 ft survey and the 2026 photo: Salesforce Tower (published
roof and mast heights), OneAmerica, 300 N Meridian, JW Marriott, Lucas Oil Stadium and the Signia
Hilton. The Signia opened after the survey: its height is the published 441 ft, its outline is from
the 2026 photo, and the roof of its lower east slab (126 m) is an estimate. Replace these when a
newer survey comes out.

Tile fields, layer `b`: `h` top, `b` bottom, `e` eave (tenths of a metre), `m` roof form (0 is
flat), `A` ground area in square metres, `n` IndyGIS outline id, `g` guessed. Layer `t`: trees by
height `h`. `towers.json`: per building, parts with outline `r`, bottom `b`, top `h`, and either a
height per corner `z` (tilted) or a smaller top ring `t` (tapered).
