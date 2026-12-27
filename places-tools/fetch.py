# Downloads what the place lists need from Overture Maps for the whole US, sorted into cells of 2 degrees: raw/<type>/<cell>/<part>.parquet
# python3 fetch.py [types]. About 20 minutes and 8 GB. Needs: pip install pyarrow pandas shapely scipy
import sys,time,json,os
import pyarrow.fs as fs,pyarrow.dataset as ds
from urllib.parse import urlparse
u=urlparse(os.environ.get('HTTPS_PROXY',''))
po={'scheme':u.scheme or 'http','host':u.hostname,'port':u.port}
if u.username: po.update(username=u.username,password=u.password)
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',proxy_options=po if u.hostname else None,**({'tls_ca_file_path':os.environ['SSL_CERT_FILE']} if os.environ.get('SSL_CERT_FILE') else {}))
R="overturemaps-us-west-2/release/2026-12-16.0"
import numpy as np,pyarrow as pa,pyarrow.compute as pc,pyarrow.parquet as pq
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
BOXES=[(-125,24.4,-66.9,49.4),(-180,51,-129.9,71.5),(-160.3,18.9,-154.7,22.3)]
COLS=dict(place=['geometry','names','addresses','taxonomy','confidence','operating_status','sources','brand'],segment=['geometry','names','class'],address=['number','street','postcode','postal_city','address_levels','sources'])
THEME=dict(division='divisions',place='places',segment='transportation',building='buildings',address='addresses')
def groups(ty):
    d=ds.dataset(f"{R}/theme={THEME.get(ty,'base')}/type={ty}/",filesystem=s3,format='parquet')
    def f(p):
        md=pq.ParquetFile(s3.open_input_file(p)).metadata; ix={md.schema.column(i).path:i for i in range(md.num_columns)}; out=[]
        for g in range(md.num_row_groups):
            r=md.row_group(g); st=lambda c:r.column(ix['bbox.'+c]).statistics
            x0,x1,y0,y1=st('xmin').min,st('xmax').max,st('ymin').min,st('ymax').max
            if any(x0<b[2] and x1>b[0] and y0<b[3] and y1>b[1] for b in BOXES): out.append((ty,p,g))
        return out
    with ThreadPoolExecutor(16) as ex: return [x for o in ex.map(f,d.files) for x in o]
def work(a):
    ty,p,g=a; mark=f"raw/done/{ty}-{os.path.basename(p)[:40]}-{g}"
    if os.path.exists(mark): return 0,0
    for attempt in range(4):
        try:
            tb=pq.ParquetFile(s3.open_input_file(p)).read_row_group(g,columns=['bbox',*COLS.get(ty,['geometry','names','class','subtype'])]); break
        except Exception as e:
            if attempt==3: return -1,0
            time.sleep(2**attempt)
    b=tb['bbox'].combine_chunks()
    x0,y0,x1,y1=(b.field(k).to_numpy(zero_copy_only=False) for k in ('xmin','ymin','xmax','ymax'))
    keep=np.zeros(len(x0),bool)
    for B in BOXES: keep|=(x0<B[2])&(x1>B[0])&(y0<B[3])&(y1>B[1])
    if ty=='address': # only sources whose license lets anyone use and share them
        s=tb['sources'].combine_chunks(); first=pa.array(s.offsets.to_numpy()[:-1]-s.offsets.to_numpy()[0]); f=s.flatten()
        lic=pc.fill_null(f.field('license').take(first),'LicenseRef-Proprietary')
        keep&=pc.not_equal(lic,'LicenseRef-Proprietary').to_numpy(zero_copy_only=False)
        tb=tb.drop_columns(['sources','bbox']).append_column('lat',pa.array(((y0+y1)/2).astype('f4'))).append_column('lon',pa.array(((x0+x1)/2).astype('f4')))
    else:
        if ty!='place': keep&=pc.is_valid(pc.struct_field(tb['names'],'primary')).to_numpy(zero_copy_only=False)
        tb=tb.drop_columns(['bbox'])
    cell=lambda y,x:(np.floor(y/2).astype(int)*2)*1000+np.floor(x/2).astype(int)*2
    n=0
    if keep.any():
        sets=[cell(y0,x0)]
        if ty=='segment': sets+=[cell(y0,x1),cell(y1,x0),cell(y1,x1)]
        for c in np.unique(np.concatenate([s[keep] for s in sets])):
            m=keep&np.logical_or.reduce([s==c for s in sets]); t=tb.filter(pa.array(m)); n+=t.num_rows
            lat=round((c+400)/1000) ; lon=c-lat*1000
            d=f"raw/{ty}/{lat}_{lon}"; os.makedirs(d,exist_ok=True); pq.write_table(t,f"{d}/{os.path.basename(p)[5:10]}-{g}.parquet",compression='zstd')
    open(mark,'w').close(); return n,tb.nbytes
if __name__=='__main__':
    os.makedirs('raw/done',exist_ok=True); t=time.time()
    for ty in sys.argv[1:] or ['division','land_use','infrastructure','land','water','place','segment','address','building']:
        gs=groups(ty); n=bad=0
        with ProcessPoolExecutor(7) as ex:
            for i,(k,_) in enumerate(ex.map(work,gs,chunksize=2)): bad+=k<0; n+=max(k,0)
        print(ty,'groups',len(gs),'rows',n,'failed',bad,round(time.time()-t),'s',flush=True)
