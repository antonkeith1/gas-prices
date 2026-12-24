# Sends a big file to the next program in order, fetching 10 pieces at a time
import subprocess,sys,concurrent.futures as cf,collections,time
URL='https://osm-pds.s3.amazonaws.com/2026/planet-261214.osm.pbf'; SIZE=96463946993; P=32_000_000
def get(i):
    a=i*P; b=min(SIZE,a+P)-1
    for t in range(12):
        r=subprocess.run(['curl','-sf','-m','120','-r',f'{a}-{b}',URL],capture_output=True)
        if r.returncode==0 and len(r.stdout)==b-a+1: return r.stdout
        time.sleep(min(20,2**t))
    raise SystemExit(f'piece {i} failed')
n=(SIZE+P-1)//P; t0=time.time(); q=collections.deque(); nxt=0
with cf.ThreadPoolExecutor(10) as ex:
    for i in range(n):
        while nxt<n and len(q)<14: q.append(ex.submit(get,nxt)); nxt+=1
        sys.stdout.buffer.write(q.popleft().result())
        if i%100==0: print(f'{i}/{n} {time.time()-t0:.0f}s',file=sys.stderr,flush=True)
