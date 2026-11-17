from pathlib import Path
import wave
import numpy as np
O=Path(__file__).resolve().parent
for p in list(O.glob('fm-*.wav'))+list((O.parents[1]/'dub').glob('track[89]*.wav')):
 if p.stem=='track80':continue
 with wave.open(str(p)) as w:
  x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2).mean(axis=1)
 x=x[:len(x)//4*4].reshape(-1,4).mean(axis=1);n=4096
 s=np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x,n)[::2205]*np.hanning(n),axis=1))
 peaks=(s[:,1:-1]>s[:,:-2])&(s[:,1:-1]>s[:,2:])
 i,j=np.where(peaks);j+=1
 logs=np.log(np.maximum(s,1));a=logs[i,j-1];b=logs[i,j];c=logs[i,j+1]
 delta=.5*(a-c)/np.minimum(a-2*b+c,-1e-6);f=(j+delta)*11025/n
 valid=(f>180)&(f<2400);i=i[valid];j=j[valid];f=f[valid]
 note=(69+12*np.log2(f/440))%12
 strength=(s[i,j]**.65)*(f/440)**.4
 y=np.zeros((len(s),12))
 for k in range(12):
  d=np.abs((note-k+6)%12-6)
  np.add.at(y[:,k],i,strength*np.maximum(0,1-d/.6))
 y-=y.mean(axis=1,keepdims=True);y/=np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-9)
 np.save(O/('peak-'+p.stem+'.npy'),y)
 print(p.stem,flush=True)
