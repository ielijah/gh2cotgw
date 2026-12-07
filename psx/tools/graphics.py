"""Transfer matching Sega CD button pixels into the PlayStation texture sheets."""
import hashlib
import struct
import sys
from analyze import SEGA, read_json
sys.path.append(str(SEGA/'tools'))
from koei_decode import decode
from catalog_graphics import FIELDS, pixels as caption_pixels

SHEETS = ('GRP/GRP.BIN','GRP/MARKER.BIN')
STRIDE = 128
SWAP = bytes((n>>4) | ((n&15)<<4) for n in range(256))


def raster(raw):
    tiles = len(raw)//64
    return [b''.join(raw[(y//8*tiles+x)*32+y%8*4:(y//8*tiles+x)*32+y%8*4+4]
                     for x in range(tiles)).translate(SWAP) for y in range(16)]


def resources():
    index=read_json(SEGA/'analysis/disc-inventory.json')
    entry=next(f for f in index['files'] if f['path']=='GH2GRP.DAT;1')
    with (SEGA/'disc'/index['image']).open('rb') as stream:
        stream.seek(entry['lba']*2048)
        bank=stream.read(entry['size'])
    for row in read_json(SEGA/'translation/buttons.json')['entries']:
        i=int(row['resource'],16)
        p=struct.unpack_from('>I',bank,0x939c+i*4)[0]-0xb2800
        old,_=decode(bank[p:p+8192])
        new=(SEGA/row['file']).read_bytes()
        if hashlib.sha256(old).hexdigest()!=row['source_cd_sha256'] or hashlib.sha256(new).hexdigest()!=row['sha256']:
            raise ValueError(f'Unexpected Sega CD pixels in button {i}')
        yield row['resource'],row['caption'],raster(old),raster(new)
    for off,size,caption in FIELDS:
        old,_=decode(bank[off:off+size])
        yield hex(off),caption,raster(old),raster(caption_pixels(caption))


def locations(sheet,rows):
    # The PS1 stores the same 4-bit pixels in 256-pixel-wide texture pages.
    # Require all sixteen scanlines, including the original shadow and border.
    y=max(range(16),key=lambda n:len(set(rows[n])))
    needle=rows[y]
    pos=sheet.find(needle)
    while pos>=0:
        start=pos-y*STRIDE
        if start>=0 and all(sheet[start+n*STRIDE:start+n*STRIDE+len(row)]==row for n,row in enumerate(rows)):
            yield start
        pos=sheet.find(needle,pos+1)


def apply_graphics(sheets):
    result={name:bytearray(data) for name,data in sheets.items()}
    report=[]
    taken={name:set() for name in sheets}
    for source,caption,old,new in sorted(resources(),key=lambda r:-len(r[2][0])):
        targets=[]
        for name,data in sheets.items():
            for off in locations(data,old):
                points={off+i*STRIDE+j for i in range(16) for j in range(len(old[i]))}
                if points <= taken[name]:
                    continue
                if points & taken[name]:
                    raise ValueError(f'Partial overlap at {off:#x}')
                taken[name].update(points)
                for i,row in enumerate(new):
                    start=off+i*STRIDE
                    current=result[name][start:start+len(row)]
                    if current!=old[i] and current!=row:
                        raise ValueError(f'Conflicting button {caption} in {name} at {off:#x}')
                    result[name][start:start+len(row)]=row
                targets.append([name,hex(off)])
        report.append(dict(source=source,caption=caption,targets=targets))
    for name,pixels in result.items():
        base=0x18800 if name=='GRP/GRP.BIN' else 0x18600
        # Normal and highlighted sound toggles have different native palettes.
        regular=name=='GRP/GRP.BIN'
        first=0xd840 if regular else 0xd640
        signatures=(('e33bf61e5ecdb59f7a59afae5589ab39c84e267e99407b89d6245fa149cfb193',
                     'f5e7f10ed25b977a2d60f82377f8e2719eff9cb01db8dd48613bc374dd7f5d5b') if regular else
                    ('a54fb7f314339d7eb5b13ac8b0b15655842f675b19bf7225a0aeceb78d0400ca',
                     'fdd0aa0af13a2505b0f2e14e2f46cf48047e710ae6cbaf037b41bc8b3c0497be'))
        for i,caption in enumerate(('Вкл','Выкл')):
            offset=first+16*i
            old=[sheets[name][offset+y*STRIDE:offset+y*STRIDE+16] for y in range(16)]
            if hashlib.sha256(b''.join(old)).hexdigest()!=signatures[i]:
                raise ValueError(f'Unexpected sound switch artwork: {name} {caption}')
            for y,row in enumerate(raster(caption_pixels(caption))[:15]):
                at=offset+y*STRIDE
                if not regular:
                    row=bytes((8 if b>>4==14 else 9)<<4 | (8 if b&15==14 else 9) for b in row)
                pixels[at:at+len(row)]=bytes([(row[0]&0xf0)|(old[y][0]&15)])+row[1:]
            report.append(dict(source='PS1',caption=caption,targets=[[name,hex(offset)]]))
        # The PS1 changed the kanji on the combat-stat sprite. Its geometry,
        # palette and adjacent labels still match the directory's native bank.
        for i,row in enumerate(raster(caption_pixels('Война'))):
            start=base+(80+i)*STRIDE
            pixels[start:start+len(row)]=row
        for y in range(128,160):
            left=base+y*STRIDE+16
            row=bytes(pixels[left:left+48])
            if any(pixels[left+48:left+64]) or len(set(row[14:34]))!=1:
                raise ValueError(f'Unexpected name plaque in {name}')
            pixels[left:left+64]=row[:24]+row[24:25]*16+row[24:]
    return result,report
