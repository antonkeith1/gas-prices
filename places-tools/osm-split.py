# addresses.tsv from pick.cpp into raw/address/<cell>/osm.parquet
import pandas as pd,numpy as np,os,csv,pyarrow as pa,pyarrow.parquet as pq
d=pd.read_csv('addresses.tsv',sep='\t',names=['lat','lon','number','street','city','postcode','state'],dtype=dict(lat='f4',lon='f4'),na_filter=False,quoting=csv.QUOTE_NONE,on_bad_lines='skip',converters=None,engine='c',keep_default_na=False)
print(len(d))
c=(np.floor(d.lat/2).astype(int)*2)*1000+np.floor(d.lon/2).astype(int)*2
for k,g in d.groupby(c):
    lat=round((k+400)/1000); lon=k-lat*1000; o=f'raw/address/{lat}_{lon}'; os.makedirs(o,exist_ok=True)
    t=pa.table(dict(number=g.number.astype(str),street=g.street,postcode=g.postcode.astype(str),postal_city=g.city,address_levels=pa.array([[{'value':s},{'value':''}] for s in g.state.astype(str)]),lat=g.lat,lon=g.lon))
    pq.write_table(t,o+'/osm.parquet',compression='zstd')
