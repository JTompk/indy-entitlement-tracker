# The two indexes on the 3D map

- **15-minute index** (`2_fifteen.py`): how close ten daily needs are on foot, for every lot and census block.
- **Development potential** (`5_potential.py`): how much more a lot could hold, and how likely that is, 0 to 100.

The weights are at the top of each script. These are IndyIMBY's own screens. They are not the Proformus Urban Place Score.

## Running them (by hand, once or twice a year; about 30 minutes)

    mkdir work && cd work
    export LOTS=/path/to/parcels/work CITY3D=/path/to/city3d/work      # the folders scraper/parcels.py and scraper/city3d use
    python3 ../scraper/indexes/1_get.py
    python3 ../scraper/indexes/2_fifteen.py
    python3 ../scraper/indexes/3_lots.py
    node ../scraper/indexes/4_capacity.js 0 2 & node ../scraper/indexes/4_capacity.js 1 2; wait
    python3 ../scraper/indexes/5_potential.py
    cp indexes.json $LOTS/ && python3 ../scraper/parcels.py $LOTS

Needs: numpy, scipy, shapely, numba, pmtiles, mapbox_vector_tile, requests, and Node.

## Known limits

- The walk stops at the county line, so scores near it can read low.
- Sidewalks come from the city's Pedestrian Network layer, much of it drawn from 2007 to 2011 photos.
- Child care comes from the city's daycare layer; pharmacies, groceries and OpenStreetMap places vary in how current they are.
- Where zoning sets no height limit, capacity stops at eight floors. Past variances and commitments aren't known.
