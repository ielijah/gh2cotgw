from pathlib import Path
import numpy as np,json,sys
O=Path(__file__).resolve().parent
prefix=sys.argv[1] if len(sys.argv)>1 else ''
def load(p):
 x=np.load(p)
 if len(sys.argv)>2:
  x-=x.mean(axis=0);x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-9)
 return x
def score(a,b):
    mat=a@b.T; n,m=mat.shape
    pp=np.zeros(m);prev=np.zeros(m);costprev=np.ones(m)
    for i in range(n):
        cost=1-mat[i]
        cur=np.full(m,1e6)
        cur[1:]=prev[:-1]+cost[1:]
        cur[2:]=np.minimum(cur[2:],prev[:-2]+cost[2:])
        if i>0:cur[1:]=np.minimum(cur[1:],pp[:-1]+cost[1:]+costprev[1:])
        pp,prev=prev,cur;costprev=cost
    j=int(prev.argmin())
    return float(1-prev[j]/n),j*.2
report={}
for n in range(1,14):
 a=load(O/(prefix+f'fm-{n:02}.npy'));r=[]
 for t in range(81,91):
  b=load(O/(prefix+f'track{t}.npy'))
  variants=[]
  for k in range(12):
   c=np.roll(b,k,axis=1)
   windows=[score(a[i:i+100],c) for i in (10,100,195)]
   variants.append(dict(track=t,shift=k,score=float(np.mean([v[0] for v in windows])),windows=windows))
  r.append(max(variants,key=lambda x:x['score']))
 r.sort(key=lambda x:-x['score']);report[n]=r
 print(n,[(p['track'],round(p['score'],3),p['shift']) for p in r[:4]],flush=True)
(O/(prefix+('center-' if len(sys.argv)>2 else '')+'dtw.json')).write_text(json.dumps(report,indent=2)+'\n')
