# Puts Boulder County's own address points in raw/, in the same form as the other address files. python3 boulder-county.py <raw folder>
import collections, json, math, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import pyarrow as pa, pyarrow.parquet as pq
URL = 'https://maps.bouldercounty.org/arcgis/rest/services/PARCELS/ADDRESS_POINTS/MapServer/0/query'
FIELDS = 'STREET_NUMBER,STREET_NUMBER_SUFFIX,COMPLETE_STREET_NAME,POSTAL_CITY,POSTAL_ZIP,CITY,ZIPCODE,LATITUDE,LONGITUDE,STATUS,OFFICIAL_STATUS'
def ask(**q):
    for wait in (2, 5, 15, 0):
        try:
            d = json.load(urllib.request.urlopen(URL, urllib.parse.urlencode(dict(f='json', **q)).encode(), timeout=90))
            if 'error' not in d: return d
        except OSError:
            if not wait: raise
        time.sleep(wait)
    raise RuntimeError(d['error'])
def main():
    ids = sorted(ask(where='1=1', returnIdsOnly='true')['objectIds'])
    parts = [ids[i:i + 1000] for i in range(0, len(ids), 1000)]
    with ThreadPoolExecutor(3) as pool:
        got = [f for d in pool.map(lambda p: ask(objectIds=','.join(map(str, p)), outFields=FIELDS, returnGeometry='true', outSR=4326), parts) for f in d['features']]
    print('asked for', len(ids), 'got', len(got), collections.Counter((f['attributes']['STATUS'], f['attributes']['OFFICIAL_STATUS']) for f in got).most_common(12))
    cells = collections.defaultdict(list)
    for f in got:
        a, g = f['attributes'], f.get('geometry') or {}
        if not a['STREET_NUMBER'] or not a['COMPLETE_STREET_NAME'] or not isinstance(g.get('x'), (int, float)): continue
        if a['STATUS'] == 'RETIRED' or a['OFFICIAL_STATUS'] == 'DEACTIVE': continue
        city = (a['POSTAL_CITY'] or a['CITY'] or '').strip().replace('UNINCORPORATED', '')  # the builder takes the closest town then
        cells[f"{math.floor(g['y'] / 2) * 2}_{math.floor(g['x'] / 2) * 2}"].append(dict(number=str(a['STREET_NUMBER']).strip(), street=a['COMPLETE_STREET_NAME'].strip(), postcode=str(a['POSTAL_ZIP'] or a['ZIPCODE'] or '').strip(), postal_city=city, address_levels=[dict(value='CO'), dict(value=city)], lat=g['y'], lon=g['x']))
    for c, rows in cells.items():
        pq.write_table(pa.Table.from_pylist(rows), f'{sys.argv[1]}/address/{c}/boulder-county.parquet'); print(c, len(rows))
main()
