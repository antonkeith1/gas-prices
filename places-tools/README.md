# Place and address lists

The Gas Fund app searches lists that are kept on the phone: places, streets and street addresses, one list for every 0.1 degree
square of the US (`399_-1053` is 39.9 to 40.0 north, 105.3 to 105.2 west). A phone downloads only the squares around the person.

The lists are online at `https://gas-fund-places.gasfundapp.workers.dev/` (static files on Cloudflare's free plan, no program and no keys).
Busy squares have a file of their own. The others share one file for each block of 5 by 5 squares. `index.json` says which is which.

## Making them again

Overture publishes new data every month and keeps only the last two releases, so change the date in `fetch.py` (`R`) first, and
the file name in `osm-feed.py`. Needs `pip install pyarrow pandas shapely scipy`, `libosmium2-dev`, 60 GB of disk and 15 GB of memory.

```
python3 fetch.py                                                  # raw/ from Overture, about 20 minutes
g++ -O3 -std=c++17 osm-pick.cpp -o pick -lz -lbz2 -lexpat -lpthread
python3 osm-feed.py | ./pick coords.bin > addresses.tsv           # US addresses out of the OpenStreetMap world file, about 20 minutes
python3 osm-split.py                                              # puts them in raw/
python3 boulder-county.py raw                                     # Boulder County's own addresses
python3 build_places.py raw extra.json squares                    # goes on where it was if it is stopped
python3 pack.py squares online 2026-12-24                         # the files that go online
node bundle.mjs squares online "<App files>/src/place-lists"      # Boulder and the index, which come with the app
python3 towns.py online "<App files>/src/place-lists/towns.json"   # towns and airports by name, which come with the app
node pack-parts.mjs online parts 2026-12-24                       # to move them to the computer that puts them online
```

`Put place lists online.bat` (with `unpack.js`, `wrangler.toml` and the `parts` folder beside it) puts them online.

## Tests

```
node score.mjs <place-search.js> squares [queries-outside.txt]    # test searches around Boulder
node order-check.mjs <place-search.js> squares                    # every list must be closest to furthest
python3 schools-us.py 2000 schools.json                           # random schools from the federal list, which the lists don't use
node anywhere.mjs <place-search.js> squares schools.json          # each looked up by name and by street address
```

- `extra.json`: corrections written by hand for Boulder. `drop` is wrong or closed places, `nicknames` is what people
  call a place, `areas` is parts of town. Entries marked `anywhere` are used in every square.
- `queries.txt`: test searches used while tuning. `queries-fresh.txt` was written afterwards. `queries-outside.txt`: sloppy searches
  for real Boulder places taken from city, federal and business lists.

## Sources

Overture Maps Foundation, release 2026-12-16:

- Places: CDLA-Permissive-2.0, with Foursquare places (Apache-2.0) and All the Places (CC0-1.0).
- Streets, parks, buildings, neighborhoods, towns and airports: OpenStreetMap contributors (ODbL 1.0).
- Street addresses: the National Address Database of the US Department of Transportation (public domain), and address lists of
  counties and cities in California and Florida (public records), San Francisco and Lackawanna County, PA (PDDL-1.0), and Fresno
  County, CA and New Orleans (CC0-1.0). These are used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), shortened
  and regrouped: Boulder County, CO (from the county itself, December 2026); Hillsborough County, FL; Manatee County, FL; Ada County, ID; DeKalb County, GA; Clarke County, GA; Waupaca County, WI.
- Address sources that Overture marks as proprietary are left out, such as the statewide lists of Colorado, Massachusetts,
  Minnesota and Oregon, New York City and Los Angeles County.

OpenStreetMap contributors, world file of 2026-12-14 (ODbL 1.0): street addresses that the lists above don't have.

The lists are available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
