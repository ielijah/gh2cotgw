"""Independently decode every Russian XA channel and compare it with its Sega CD master."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import SEGA
from disc import BUILD, EXE, SECTOR, inventory, load_disc, payload
from encode_voices import prepare
from voices import LENGTH_TABLE, ROUTE, SAMPLES_PER_SECTOR, banks


def verify(cue,ffmpeg):
    original,_=load_disc()
    name=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    result=(cue.parent/name).read_bytes()
    exe=payload(result,*inventory(result)[EXE])
    layouts=list(banks(inventory(original)))
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'selected-channel.str'
        for i,slot in enumerate(ROUTE):
            bank,channel=divmod(slot,16);lba,capacity=layouts[bank]
            sectors=[]
            for pos in range(capacity):
                start=(lba+16*pos+channel)*SECTOR
                sector=result[start:start+SECTOR]
                if sector[18]&4:
                    if sector[16:18]!=bytes([1,channel]) or sector[19]!=0:
                        raise ValueError(f'XA channel or format changed at {start//SECTOR}')
                    sectors.append(sector)
            length=struct.unpack_from('<H',exe,LENGTH_TABLE+2*slot)[0]
            if len(sectors)!=length or [s[18] for s in sectors]!=[0x64]*(length-1)+[0xe4]:
                raise ValueError(f'Incorrect boundaries for voice {i+1}')
            if i==78:
                if any(original[(lba+16*n+channel)*SECTOR:(lba+16*n+channel+1)*SECTOR]!=s for n,s in enumerate(sectors)):
                    raise ValueError('The retained original sound changed')
                continue
            path.write_bytes(b''.join(sectors))
            command=[ffmpeg,'-nostdin','-v','error','-f','psxstr','-i',str(path),'-map','0:a:0',
                     '-f','s16le','-ac','1','-ar','37800','-']
            decoded=np.frombuffer(subprocess.run(command,capture_output=True,check=True).stdout,'<i2')
            if len(decoded)!=length*SAMPLES_PER_SECTOR:
                raise ValueError(f'Truncated XA stream for voice {i+1}')
            reference=prepare(SEGA/'dub'/f'track{i+2:02}.wav',ffmpeg,capacity).astype(float)
            reference=np.pad(reference,(0,len(decoded)-len(reference)))
            noise=decoded.astype(float)-reference
            power=np.sum(reference**2)
            snr=10*np.log10(power/max(1,np.sum(noise**2)))
            correlation=float(np.sum(reference*decoded)/np.sqrt(power*np.sum(decoded.astype(float)**2)))
            if snr<24 or correlation<.997:
                raise ValueError(f'Poor XA match for voice {i+1}: SNR {snr:.2f} dB, correlation {correlation:.6f}')
            records.append(dict(voice=i+1,sega_track=i+2,bank=bank,channel=channel,seconds=round(len(decoded)/37800,3),
                                snr_db=round(float(snr),2),correlation=round(correlation,6)))
    return dict(track1_sha1=hashlib.sha1(result).hexdigest(),checked=len(records),minimum_snr_db=min(r['snr_db'] for r in records),
                minimum_correlation=min(r['correlation'] for r in records),original_sound_retained=True,voices=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',default='ffmpeg')
    parser.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    parser.add_argument('--output',type=Path,default=BUILD/'qa/voice-check.json')
    args=parser.parse_args()
    report=verify(args.cue,args.ffmpeg)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(f"{report['checked']} voices decoded. Minimum SNR {report['minimum_snr_db']} dB.")
