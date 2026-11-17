"""Long, fixed-tempo melodic alignment; independent check of DTW candidates."""
from pathlib import Path
import numpy as np,json,sys
O=Path(__file__).resolve().parent
wide='--wide' in sys.argv
report={}
for n in ([4,9,10,11,12,13] if wide else range(1,14)):
 a=np.load(O/f'fm-{n:02}.npy')[10:(110 if wide else 160)];rank=[]
 for t in range(81,91):
  b=np.load(O/f'track{t}.npy');best=(-1,0,0,0)
  for k in range(12):
   mat=a@np.roll(b,k,axis=1).T
   for rate in (np.arange(.3,3.501,.025) if wide else np.arange(.6,1.601,.01)):
    ids=np.rint(np.arange(len(a))*rate).astype(int);offs=np.arange(len(b)-ids[-1])
    z=mat[np.arange(len(a))[:,None],ids[:,None]+offs].mean(axis=0);i=int(z.argmax())
    if z[i]>best[0]:best=(float(z[i]),round(i*.2,2),round(float(rate),3),k)
  rank.append((t,best))
 rank.sort(key=lambda x:-x[1][0]);report[n]=rank
 print(n,rank[:3],flush=True)
(O/('wide-tempo.json' if wide else 'linear30.json')).write_text(json.dumps(report,indent=2)+'\n')
