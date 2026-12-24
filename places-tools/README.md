# Place lists

`places/` holds the place names the Gas Fund app searches: one file for every 0.1 degree square of Colorado
(`399_-1053.json` is 39.9 to 40.0 north, 105.3 to 105.2 west) and `index.json`, which gives each square's number of
places and version. A phone downloads only the squares it needs.

## Making them again

Overture publishes new data every month and keeps only the last two releases, so change the date in `fetch.py` (`R`) and
in `build_places.py` (`VERSION`) first.

```
pip install pyarrow pandas shapely
python3 fetch.py                                             # about 1 minute
python3 build_places.py co extra.json ../places              # about 2 minutes
node bundle.mjs ../places "<App files>/areas"                # the Boulder squares that come with the app
node score.mjs "<App files>/place-search.js" ../places       # the test searches
node order-check.mjs "<App files>/place-search.js" ../places  # every list must be closest to furthest
```

- `extra.json`: corrections written by hand for Boulder. `drop` is wrong or closed places, `nicknames` is what people
  call a place, `areas` is parts of town. Entries marked `anywhere` are used in every square.
- `queries.txt`: test searches used while tuning. `queries-fresh.txt` was written afterwards.
- `queries-outside.txt`: sloppy searches for real Boulder places taken from city, federal and business lists, not from this data.
- `schools-get.py` and `schools-check.mjs`: compare any area with the federal school locations (NCES), a source this data doesn't use.
  `PLACE_SEARCH=<place-search.js> node schools-check.mjs <lists> <schools file> <lat> <lon> <squares>`
- Another state: change the box in `fetch.py`, then `PLACES_STATE=Washington,WA python3 build_places.py ...`. `index.json` has to
  list all states' squares. Tried on 12 random towns in 11 states on Dec 23, 2026; only Colorado is published here.

## Sources and license

Overture Maps Foundation, release 2026-12-16: places (CDLA-Permissive-2.0; Foursquare places Apache-2.0; All the Places
CC0-1.0), and streets, parks, buildings and neighborhoods from OpenStreetMap contributors (ODbL 1.0). The lists in `places/`
are available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Overture's address file is not used,
because Colorado's part of it is marked proprietary.
