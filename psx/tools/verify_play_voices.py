"""Identify the dialogue actually heard in Beetle's audio mix against all 78 masters."""
import argparse
import ctypes
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE,SEGA,read_json
from disc import BUILD
from playtest import Session
from verify_play import run as play


def pcm(path,ffmpeg):
    raw=subprocess.run([ffmpeg,'-nostdin','-v','error','-i',str(path),'-ac','1','-ar','8000','-f','s16le','-'],
                       capture_output=True,check=True).stdout
    return np.frombuffer(raw,'<i2').astype(float)


def trim(a):
    e=np.sqrt(np.mean(a[:len(a)//80*80].reshape(-1,80)**2,axis=1))
    indexes=np.flatnonzero(e>max(12,e.max()*.015))
    return a[80*indexes[0]:80*(indexes[-1]+1)]


def score(a,ref):
    if len(ref)>len(a):return 0.,0
    n=1<<int((len(a)+len(ref)).bit_length())
    correlations=np.fft.irfft(np.fft.rfft(a,n)*np.fft.rfft(ref,n).conj(),n)[:len(a)-len(ref)+1]
    sums=np.r_[0,np.cumsum(a*a)]
    correlations/=np.sqrt(np.maximum(1,(sums[len(ref):]-sums[:-len(ref)])*np.sum(ref*ref)))
    i=int(np.argmax(np.abs(correlations)))
    return round(float(correlations[i]),5),round(i/8000,3)


def verify(args):
    cue=args.cue.resolve();out=args.output.resolve()
    file=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    sha=hashlib.sha1((cue.parent/file).read_bytes()).hexdigest()
    check=out/'play-check.json'
    if not check.exists() or read_json(check)['track1_sha1']!=sha:
        report=play(args)
        check.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n','utf8')
    expected={out/'ordo-greeting.wav':5,out/'ordo-answer.wav':62}
    s=Session(cue,out/'route',args.core,args.system)
    try:
        s.restore((out/'campaign.state').read_bytes())
        s.advance(460,[(20,'down'),(85,'down'),(155,'circle')]);scene=s.state()
        for track in (24,27,34,69):
            s.restore(scene)
            # Select another retail dialogue ID for the same event. This
            # changes only the test's event row. Exercise the released route,
            # CD controller, XA decoder and mixer without patching them.
            member=ctypes.c_uint16.from_address(s.ram+(BASE&0x1fffff)+0xad3c0+6)
            if member.value!=5:raise ValueError('Unexpected original greeting table')
            member.value=track
            s.advance(790,[(15,'right'),(65,'down'),(115,'down'),(185,'circle'),(355,'circle'),(570,'circle')])
            s.record=True;s.pcm.clear();s.advance(620,[(8,'circle')]);s.record=False
            name=f'track-{track}.wav';s.save_audio(name);expected[s.out/name]=track
    finally:s.close()
    refs={n:trim(pcm(SEGA/'dub'/f'track{n:02}.wav',args.ffmpeg)) for n in range(2,80)}
    results={}
    for path,track in expected.items():
        a=pcm(path,args.ffmpeg)
        matches=sorted(((score(a,ref),n) for n,ref in refs.items()),key=lambda x:-abs(x[0][0]))
        (best,start),found=matches[0]
        if found!=track or best<.3 or best-abs(matches[1][0][0])<.15:
            raise ValueError(f'Unexpected dialogue in {path.name}: {matches[:2]}')
        results[path.name]=dict(track=found,score=best,start_seconds=start)
    return dict(track1_sha1=sha,compared_masters=len(refs),captures=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    p.add_argument('--output',type=Path,default=BUILD/'qa/play');p.add_argument('--ffmpeg',default='ffmpeg')
    p.add_argument('--core',type=Path);p.add_argument('--system',type=Path)
    a=p.parse_args();report=verify(a)
    (a.output/'playback-check.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report)
