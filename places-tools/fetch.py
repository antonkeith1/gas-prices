# Downloads the Overture Maps files for Colorado into ./co (about 240 MB). Needs: pip install pyarrow pandas shapely
import pyarrow.dataset as ds,pyarrow.compute as pc,pyarrow.parquet as pq,pyarrow.fs as fs,time,os
from concurrent.futures import ThreadPoolExecutor
import urllib.request
prox=os.environ.get('HTTPS_PROXY','')
from urllib.parse import urlparse
u=urlparse(prox)
po={'scheme':u.scheme or 'http','host':u.hostname,'port':u.port}
if u.username: po.update(username=u.username,password=u.password)
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',proxy_options=po if prox else None,**({'tls_ca_file_path':os.environ['SSL_CERT_FILE']} if os.environ.get('SSL_CERT_FILE') else {}))
R="overturemaps-us-west-2/release/2026-12-16.0"
f=ds.field
box=(pc.field('bbox','xmin')<-102.04)&(pc.field('bbox','xmax')>-109.06)&(pc.field('bbox','ymin')<41.01)&(pc.field('bbox','ymax')>36.99)
def g(a):
    th,ty,named=a;t=time.time()
    try:
        d=ds.dataset(f"{R}/theme={th}/type={ty}/",filesystem=s3,format='parquet')
        keep={'place':None,'segment':['names','class','geometry'],'division':['names','subtype','class','geometry']}.get(ty,['names','subtype','class','geometry'])
        tb=d.to_table(columns=keep,filter=box&pc.field('names','primary').is_valid() if named else box)
        pq.write_table(tb,f'co/{ty}.parquet');print(ty,tb.num_rows,round(time.time()-t),flush=True)
    except Exception as e: print(ty,'ERR',str(e)[:500],flush=True)
os.makedirs('co',exist_ok=True)
todo=[('divisions','division',1),('places','place',0),('base','land_use',1),('base','infrastructure',1),('base','land',1),('base','water',1),('transportation','segment',1),('buildings','building',1)]
with ThreadPoolExecutor(3) as ex: list(ex.map(g,todo))
