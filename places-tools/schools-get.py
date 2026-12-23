import json,urllib.request,urllib.parse
B="https://nces.ed.gov/opengis/rest/services/"
L={'public':"K12_School_Locations/EDGE_ADMINDATA_PUBLICSCH_2425/MapServer",'private':"K12_School_Locations/EDGE_GEOCODE_PRIVATESCH_2324/MapServer",'college':"Postsecondary_School_Locations/EDGE_GEOCODE_POSTSECONDARYSCH_2526/MapServer"}
get=lambda u:json.load(urllib.request.urlopen(u,timeout=60))
for spot,box in dict(boulder='-105.4,39.9,-105.1,40.1',renton='-122.4,47.3,-122.0,47.7',lasara='-98.1,26.3,-97.7,26.7').items():
    out=[]
    for k,s in L.items():
        for lay in get(B+s+'?f=json')['layers']:
            q=urllib.parse.urlencode(dict(where='1=1',geometry=box,geometryType='esriGeometryEnvelope',inSR=4326,outSR=4326,outFields='*',returnGeometry='true',f='json'))
            try: r=get(B+s+f"/{lay['id']}/query?"+q)
            except Exception as e: print(k,lay['id'],e);continue
            fs=r.get('features',[]);print(spot,k,lay['id'],lay['name'],len(fs),r.get('exceededTransferLimit'), list(fs[0]['attributes'])[:20] if fs and spot=='boulder' else r.get('error',''))
            for f in fs:
                a=f['attributes'];g=f['geometry'];n=lambda *ks:next((a[x] for x in ks if a.get(x)),'')
                out.append(dict(k=k,name=n('SCH_NAME','NAME'),street=n('LSTREET1','STREET'),city=n('LCITY','CITY'),lat=g['y'],lon=g['x'],status=n('SY_STATUS_TEXT')))
    json.dump(out,open(f'nces-{spot}.json','w'))
    if spot!='renton':
        for o in out: print(' ',o['k'],'|',o['name'],'|',o['street'],o['city'],o['status'])
