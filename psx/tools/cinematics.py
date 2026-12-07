"""Install the localized MDEC frames in their existing STR video sectors."""
import struct
import zlib
from pathlib import Path

ASSET=Path(__file__).resolve().parents[1]/'translation/movie-captions.bin'
MAGIC=bytes.fromhex('60010180')
MOVIES=('STR/OP_MOVIE.STR','STR/ED_MOVIE.STR','STR/PSLOGO.STR')


def install(original,frames):
    out=bytearray(original)
    remaining=set(frames)
    for off in range(0,len(out),2048):
        if out[off:off+4]!=MAGIC:
            continue
        chunk,total,number=struct.unpack_from('<HHI',out,off+4)
        if number not in frames:
            continue
        frame=frames[number]
        if len(frame)>2016*total or out[off+16:off+20]!=struct.pack('<HH',320,240):
            raise ValueError(f'Invalid localized frame {number}')
        struct.pack_into('<I',out,off+12,len(frame))
        out[off+20:off+28]=frame[:8]
        piece=frame[chunk*2016:(chunk+1)*2016]
        out[off+32:off+32+len(piece)]=piece
        if chunk+1==total:
            remaining.remove(number)
    if remaining:
        raise ValueError(f'Missing movie frames {remaining}')
    return out


def read_captions():
    raw=zlib.decompress(ASSET.read_bytes())
    result={}
    offset=0
    while offset<len(raw):
        movie,number,size=struct.unpack_from('<BHI',raw,offset)
        offset+=7
        key=MOVIES[movie]
        result.setdefault(key,{})[number]=raw[offset:offset+size]
        offset+=size
    if offset!=len(raw):
        raise ValueError('Truncated caption data')
    return result
