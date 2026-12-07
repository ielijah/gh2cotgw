"""Install the Russian Sega CD recordings in the PS1 game's interleaved XA banks."""
import struct
import zlib
from pathlib import Path

from disc import SECTOR, set_checksums
from analyze import BASE
from letters import jump
from mips import Code

ASSET=Path(__file__).resolve().parents[1]/'translation/voices-ru.xaz'
LENGTH_TABLE=0x4438
SAMPLES_PER_SECTOR=4032
GROUP_BYTES=2304
# Swap two pairs of physical channels. The two longer Russian recordings
# then fit the existing banks at their recorded tempo.
ROUTE=list(range(79))
for a,b in ((22,32),(25,67)):
    ROUTE[a],ROUTE[b]=ROUTE[b],ROUTE[a]


def install_routing(exe,bank):
    wrapper=Code()
    table=bank.reserve(bytes(ROUTE),'Physical XA channel for each voice')
    wrapper.load('t0',BASE+table)
    wrapper.put('addu','t0','t0','s2')
    wrapper.put('lbu','s2',0,'t0')
    wrapper.put('nop')
    wrapper.put('j',0x80083618-BASE)
    wrapper.put('srl','a2','s2',4)
    dest=bank.reserve(wrapper.finish(),'Map XA channel and format native path',alignment=4)
    if struct.unpack_from('<I',exe,0x4f55c)[0]!=jump(3,0x80083618-BASE):
        raise ValueError('Unexpected XA file-name call')
    struct.pack_into('<I',exe,0x4f55c,jump(3,dest))


def banks(files):
    for bank in range(5):
        lba,size=files[f'VOICE/VOICE{bank:02}.XA']
        sectors,remainder=divmod(size,2048)
        if remainder or sectors%16:
            raise ValueError(f'Unaligned XA bank {bank}')
        yield lba,sectors//16


def read_recordings():
    raw=zlib.decompress(ASSET.read_bytes())
    if raw[:4]!=b'G2V1':
        raise ValueError('Unknown voice-bank format')
    lengths=struct.unpack_from('<78H',raw,4)
    start=4+2*len(lengths)
    result=[]
    for count in lengths:
        if not count:
            raise ValueError('Empty Russian voice')
        end=start+count*GROUP_BYTES
        result.append(raw[start:end])
        start=end
    if start!=len(raw):
        raise ValueError('Wrong size of localized XA audio')
    return result


def install(data,files,original_exe,exe):
    clips=read_recordings()
    result=bytearray(data)
    changed=[]
    report=[]
    for bank,(lba,capacity) in enumerate(banks(files)):
        for channel in range(16):
            slot=bank*16+channel
            if slot>=len(clips):
                continue
            index=ROUTE.index(slot)
            clip=clips[index]
            count=len(clip)//GROUP_BYTES
            old_count=struct.unpack_from('<H',original_exe,LENGTH_TABLE+2*slot)[0]
            if not old_count<=count<=capacity:
                raise ValueError(f'Voice {index+1} exceeds its disc allocation')
            for pos in range(count):
                number=lba+pos*16+channel
                start=number*SECTOR
                old=data[start:start+SECTOR]
                old_header=bytes([1,channel,0xe4 if pos+1==old_count else 0x64,0])
                if pos<old_count:
                    if old[16:20]!=old_header:
                        raise ValueError(f'Unexpected original voice sector {number}')
                elif old[16:20] not in (b'\1\0\0\0',b'\1\0\x80\0'):
                    raise ValueError(f'Occupied interleave slot at {number}')
                sector=bytearray(old)
                set_checksums(sector)
                if sector!=old:
                    raise ValueError(f'Original voice sector {number} failed validation')
                header=bytes([1,channel,0xe4 if pos+1==count else 0x64,0])
                sector[16:24]=header*2
                sector[24:2328]=clip[pos*GROUP_BYTES:(pos+1)*GROUP_BYTES]
                sector[2328:2348]=bytes(20)
                set_checksums(sector)
                if sector!=old:
                    result[start:start+SECTOR]=sector
                    changed.append(number)
            struct.pack_into('<H',exe,LENGTH_TABLE+slot*2,count)
            report.append(dict(voice=index+1,sega_track=index+2,bank=bank,channel=channel,
                               original_sectors=struct.unpack_from('<H',original_exe,LENGTH_TABLE+2*index)[0],
                               original_slot_sectors=old_count,sectors=count))
    return result,changed,sorted(report,key=lambda r:r['voice'])
