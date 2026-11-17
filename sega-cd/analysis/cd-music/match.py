"""Compare tonal sequences, allowing different arrangements, tempo and lead-ins."""
from pathlib import Path
import wave,json
import numpy as np
O=Path(__file__).resolve().parent
R=O.parents[1]
HOP=2205
def chroma(p):
    cache=O/(p.stem+'.npy')
    if cache.exists():return np.load(cache)
    with wave.open(str(p)) as w:
        assert w.getframerate()==44100 and w.getsampwidth()==2
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels()).mean(axis=1)
    # Average before downsampling; retain fundamentals and lower harmonics.
    x=x[:len(x)//4*4].reshape(-1,4).mean(axis=1)
    n=4096; frames=np.lib.stride_tricks.sliding_window_view(x,n)[::HOP]
    f=np.fft.rfftfreq(n,1/11025); valid=(f>65)&(f<3000)
    s=np.abs(np.fft.rfft(frames*np.hanning(n),axis=1))[:,valid]**.6
    # Remove persistent instrumentation/EQ bias from each frequency bin.
    s/=np.maximum(s.mean(axis=0),1)**.4
    midi=69+12*np.log2(f[valid]/440); bins=np.rint(midi).astype(int)%12
    y=np.stack([s[:,bins==k].sum(axis=1) for k in range(12)],axis=1)
    y/=np.maximum(y.mean(axis=0),.01)
    y-=y.mean(axis=1,keepdims=True)
    y/=np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-9)
    np.save(cache,y);return y
def score(a,b):
    # Match several independent 12-second excerpts across the entire CD track.
    scores=[]
    for start in (10,90,170,230):
        aa=a[start:start+60]
        if len(aa)!=60:continue
        mat=aa@b.T; best=(-1,None,None)
        for rate in np.arange(.65,1.651,.025):
            ids=np.rint(np.arange(60)*rate).astype(int)
            offsets=np.arange(len(b)-ids[-1])
            ss=mat[np.arange(60)[:,None],ids[:,None]+offsets].mean(axis=0)
            pos=int(ss.argmax()); val=float(ss[pos])
            if val>best[0]: best=(val,round(pos*.2,1),round(float(rate),3))
        scores.append(best)
    return dict(score=round(float(np.mean([s[0] for s in scores])),4),windows=scores)
cd={n:chroma(R/f'dub/track{n}.wav') for n in range(81,91)}
report={}
for n in range(1,14):
    a=chroma(O/f'fm-{n:02}.wav')
    rankings=[]
    for t,b in cd.items():
        variants=[dict(track=t,transpose=k,**score(a,np.roll(b,k,axis=1))) for k in range(12)]
        rankings.append(max(variants,key=lambda x:x['score']))
    rankings.sort(key=lambda x:-x['score'])
    report[n]=rankings
    print(n,[(r['track'],r['score'],r['transpose']) for r in rankings[:4]],flush=True)
(O/'matching.json').write_text(json.dumps(report,indent=2)+'\n')
