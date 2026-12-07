"""Recreate the PS1 XA voice bank from the project's published Russian Sega CD WAVs."""
import argparse
import hashlib
import json
import math
import struct
import subprocess
import sys
import wave
import zlib
from pathlib import Path

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import SEGA
from disc import BUILD, EXE, inventory, load_disc, payload
from voices import ASSET, LENGTH_TABLE, ROUTE, SAMPLES_PER_SECTOR, banks

RATE=37800
FILTERS=((0,0),(60,0),(115,-52),(98,-55))


def prepare(wav,ffmpeg,capacity):
    with wave.open(str(wav),'rb') as stream:
        if (stream.getframerate(),stream.getnchannels(),stream.getsampwidth())!=(44100,2,2):
            raise ValueError(f'Unexpected CD audio format in {wav}')
        samples=np.frombuffer(stream.readframes(stream.getnframes()),'<i2').reshape(-1,2)
    mono=samples.mean(axis=1)
    windows=mono[:len(mono)//441*441].reshape(-1,441)
    rms=np.sqrt(np.mean(windows*windows,axis=1))
    audible=np.flatnonzero(rms>max(8,rms.max()*.003))
    if not len(audible):
        raise ValueError(f'Silent recording {wav}')
    # Remove the Sega CD pregap and keep an 80 ms guard at both speech boundaries.
    start=max(0,(audible[0]-8)*441);end=min(len(mono),(audible[-1]+9)*441)
    source=np.rint(mono[start:end]).astype('<i2').tobytes()
    limit=capacity*SAMPLES_PER_SECTOR
    cmd=[ffmpeg,'-nostdin','-v','error','-f','s16le','-ar','44100','-ac','1','-i','-',
         '-ar',str(RATE),'-ac','1','-f','s16le','-']
    pcm=np.frombuffer(subprocess.run(cmd,input=source,capture_output=True,check=True).stdout,'<i2')
    if len(pcm)>limit:
        raise ValueError(f'Complete recording {wav.name} cannot fit in {capacity} XA sectors')
    return pcm


def encode(pcm):
    # Choose the predictor and shift per 28-sample unit using the original
    # signal, then noise-shape the quantization using the reconstructed history.
    x=pcm.astype('int64')
    prev=np.r_[0,x[:-1]];older=np.r_[0,0,x[:-2]]
    blocks=x.reshape(-1,28)
    best=np.full(len(blocks),np.inf)
    params=np.zeros(len(blocks),dtype='u1')
    for f,(positive,negative) in enumerate(FILTERS):
        delta=(x-((positive*prev+negative*older+32)>>6)).reshape(-1,28)
        needed=np.maximum(1,np.maximum(delta.max(1)/7,-delta.min(1)/8))
        nominal=np.ceil(np.log2(needed)).astype(int)
        for exponent in (np.maximum(0,nominal-1),np.minimum(12,nominal)):
            exp=np.clip(exponent,0,12)
            step=(1<<exp)[:,None]
            quant=np.clip((delta+(step>>1))//step,-8,7)
            score=np.sum((delta-quant*step)**2,axis=1)
            improve=score<best
            params[improve]=f*16+12-exp[improve];best[improve]=score[improve]
    values=bytearray(len(pcm));prev=older=0
    for block,(par,samples) in enumerate(zip(params.tolist(),blocks.tolist())):
        shift=12-(par&15);half=(1<<shift)//2;positive,negative=FILTERS[par>>4]
        pos=block*28
        for sample in samples:
            predicted=(positive*prev+negative*older+32)>>6
            quant=(sample-predicted+half)>>shift
            if quant>7:quant=7
            if quant< -8:quant=-8
            output=predicted+(quant<<shift)
            older,prev=prev,max(-32768,min(32767,output))
            values[pos]=quant&15;pos+=1
    packed=np.zeros((len(pcm)//224,128),dtype='u1')
    header=params.reshape(-1,8)
    packed[:,0:4]=packed[:,4:8]=header[:,:4]
    packed[:,8:12]=packed[:,12:16]=header[:,4:]
    nibbles=np.frombuffer(values,'u1').reshape(-1,8,28).transpose(0,2,1)
    packed[:,16:]=(nibbles[:,:,0::2]|(nibbles[:,:,1::2]<<4)).reshape(-1,112)
    return packed.tobytes()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',default='ffmpeg')
    args=parser.parse_args()
    data,_=load_disc();files=inventory(data);exe=payload(data,*files[EXE])
    capacities=[n for _,n in banks(files)]
    published={r['file']:r for r in json.loads((SEGA/'dub/tracks.json').read_text('utf8'))}
    chunks=[];clip_counts=[];records=[]
    qa=BUILD/'analysis/voice';qa.mkdir(exist_ok=True,parents=True)
    for i in range(78):
        name=f'track{i+2:02}.wav'
        wav=SEGA/'dub'/name;entry=published[name]
        if not entry['translated'] or hashlib.sha256(wav.read_bytes()).hexdigest()!=entry['sha256']:
            raise ValueError(f'Unexpected Russian master {name}')
        slot=ROUTE[i]
        pcm=prepare(wav,args.ffmpeg,capacities[slot//16])
        old=struct.unpack_from('<H',exe,LENGTH_TABLE+i*2)[0]
        physical=struct.unpack_from('<H',exe,LENGTH_TABLE+slot*2)[0]
        count=max(old,physical,math.ceil(len(pcm)/SAMPLES_PER_SECTOR))
        padded=np.pad(pcm,(0,count*SAMPLES_PER_SECTOR-len(pcm)))
        chunks.append(encode(padded));clip_counts.append(count)
        records.append(dict(sega_track=i+2,source_sha256=entry['sha256'],pcm_samples=len(pcm),
                            original_sectors=old,sectors=count))
        if not (i+1)%16:print(f'Encoded {i+1} tracks',flush=True)
    ASSET.write_bytes(zlib.compress(b'G2V1'+struct.pack('<78H',*clip_counts)+b''.join(chunks),9))
    (qa/'encoded.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),'utf8')
    print(f'{len(chunks)} XA recordings, {ASSET.stat().st_size} bytes.')

if __name__=='__main__':
    main()
