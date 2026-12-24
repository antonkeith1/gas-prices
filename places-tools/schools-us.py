# A random sample of school locations across the whole US from the federal list (NCES), which the place lists don't use.
# python3 schools-us.py <how many> <file>
import json,random,sys,urllib.parse,urllib.request
B="https://nces.ed.gov/opengis/rest/services/K12_School_Locations/EDGE_ADMINDATA_PUBLICSCH_2425/MapServer/1/query"
def ask(**q): return json.load(urllib.request.urlopen(B,urllib.parse.urlencode(dict(f='json',**q)).encode(),timeout=90))
ids=ask(where='1=1',returnIdsOnly='true')['objectIds']; random.seed(int(sys.argv[3]) if len(sys.argv)>3 else 24); pick=random.sample(ids,int(sys.argv[1])); out=[]
for i in range(0,len(pick),200):
    for f in ask(objectIds=','.join(map(str,pick[i:i+200])),outFields='*',returnGeometry='true',outSR=4326)['features']:
        a,g=f['attributes'],f['geometry']; out.append(dict(name=a['SCH_NAME'],street=a['LSTREET1'],city=a['LCITY'],state=a['LSTATE'],zip=a.get('LZIP'),lat=g['y'],lon=g['x'],status=a.get('SY_STATUS_TEXT')))
json.dump(out,open(sys.argv[2],'w')); print(len(ids),len(out),out[:2])
