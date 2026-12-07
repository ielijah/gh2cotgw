"""Independently apply the released BPS and verify both tracks and all modified sectors."""
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disc import BUILD, SECTOR, load_disc, set_checksums


def check():
    source,audio=load_disc()
    out=BUILD/'ru'
    cue=(out/'Genchou-Hishi-RU.cue').read_text('ascii')
    first,second=re.findall(r'^FILE "([^"]+)" BINARY',cue,re.M)
    target=(out/first).read_bytes()
    patch=(out/'Genchou-Hishi-RU.bps').read_bytes()
    if patch[:4]!=b'BPS1' or tuple(zlib.crc32(x) for x in (source,target,patch[:-4]))!=struct.unpack('<III',patch[-12:]):
        raise ValueError('BPS signature or CRC mismatch')
    pos=4
    def number():
        nonlocal pos
        total=0; shift=1
        while True:
            c=patch[pos];pos+=1
            total+=(c&127)*shift
            if c&128:
                return total
            shift*=128
            total+=shift
    if number()!=len(source) or number()!=len(target):
        raise ValueError('Wrong track length')
    metadata=number();pos+=metadata
    rebuilt=bytearray()
    while pos<len(patch)-12:
        cmd=number()
        count=(cmd>>2)+1
        if cmd&3==0:
            rebuilt.extend(source[len(rebuilt):len(rebuilt)+count])
        elif cmd&3==1:
            rebuilt.extend(patch[pos:pos+count]);pos+=count
        else:
            raise ValueError('Unexpected BPS operation in this release')
    if rebuilt!=target or (out/second).read_bytes()!=audio.read_bytes():
        raise ValueError('Track reproduction failed')
    manifest=json.loads((out/'manifest.json').read_text('utf8'))
    changed=[i//SECTOR for i in range(0,len(source),SECTOR) if source[i:i+SECTOR]!=target[i:i+SECTOR]]
    if changed!=manifest['changed_sectors']:
        raise ValueError('Changed sectors differ from manifest')
    for num in changed:
        sector=target[num*SECTOR:(num+1)*SECTOR]
        copy=bytearray(sector);set_checksums(copy)
        if copy!=sector:
            raise ValueError(f'Bad checksum in sector {num}')
    report=dict(source_sha1=hashlib.sha1(source).hexdigest(),target_sha1=hashlib.sha1(target).hexdigest(),
                audio_sha1=hashlib.sha1(audio.read_bytes()).hexdigest(),bps_crc32=f'{zlib.crc32(patch[:-4]):08x}',
                changed_sectors_verified=len(changed),bps_exact_match=True)
    if report['target_sha1']!=manifest['track1_sha1']:
        raise ValueError('Final SHA-1 mismatch')
    print(json.dumps(report,indent=2))
    return report


if __name__=='__main__':
    check()
