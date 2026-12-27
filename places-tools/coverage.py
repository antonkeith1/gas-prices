# How many of the street addresses that businesses give for themselves are in the address lists too, by state. python3 coverage.py <squares folder> [square ...]
import json,sys,glob,collections,random,os
A={c:i for i,c in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_')}
def nums(t):
    out=set();n=i=k=0
    while i<len(t):
        for part in range(3):
            v=s=0
            while True:
                c=A[t[i]];i+=1;v|=(c&31)<<s;s+=5
                if c<32:break
            if part==0:n+=v;out.add(n)
    return out
files=[f'{sys.argv[1]}/{s}.json' for s in sys.argv[2:]] or glob.glob(sys.argv[1]+'/*_*.json')
if len(files)>9000: random.seed(1); files=random.sample(files,9000)
T=collections.defaultdict(lambda:[0,0,0])
for f in files:
    d=json.load(open(f)); H=collections.defaultdict(set)
    for s,t,x in d['houses']: H[s]|=nums(x)
    r=T[d['state'] if len(sys.argv)<3 else os.path.basename(f)]; r[2]+=sum(map(len,H.values()))
    seen={(p[6],p[5]) for p in d['places'] if p[6]>=0 and p[5].isdigit()}
    r[0]+=len(seen); r[1]+=sum(int(n) in H[s] for s,n in seen)
for k,(a,b,c) in sorted(T.items(),key=lambda x:x[1][1]/max(1,x[1][0])): print(f'{k}: {b}/{a} = {100*b/max(1,a):.0f}%  ({c} addresses)')
