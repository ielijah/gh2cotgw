"""Cross-platform correspondence of fixed scenario and character name fields."""
import struct
from analyze import BASE, c_string

# Sega record offsets and widths, PS1 offsets and widths, number of records.
SCENARIO_BLOCKS = [
    (0x2b1f6,26,0x8a09c,52,100),(0x2d1f6,26,0x8d160,52,100),
    (0x2f1f6,26,0x90224,52,100),(0x3149a,26,0x93830,52,100),(0x3373e,26,0x96e3c,52,100),
    (0x2cca0,22,0x8cc24,22,12),(0x2eca0,22,0x8fce8,22,14),(0x30f44,22,0x932f4,22,34),
    (0x331d2,22,0x968ea,22,30),(0x3548c,22,0x99f0c,22,30),
    (0x2c3bc,28,0x8bd74,32,33),(0x2e3bc,28,0x8ee38,32,33),(0x303bc,28,0x91efc,32,33),
    (0x32660,28,0x95508,32,33),(0x34904,28,0x98b14,32,33),
    (0x49d0a,16,0xad548,16,33),(0x49f1a,16,0xad758,16,33),(0x4a12a,16,0xad968,16,33),
]
HOUSEHOLDS = [(0x2c758,0x8c194,4),(0x2e758,0x8f258,4),(0x30758,0x9231c,6),
              (0x329fc,0x95928,6),(0x34ca0,0x98f34,6)]


def name_fields(original, programs, rows):
    entries = {(r['file'],int(r['offset'],16)):r for _,r in rows}
    blocks = list(SCENARIO_BLOCKS)
    for cd,ps,n in HOUSEHOLDS:
        for i in range(n):
            blocks.extend(((cd+338*i,26,ps+676*i,52,8), (cd+338*i+208,22,ps+676*i+416,48,5)))
    blocks = [('SMAIN.PRG;1',*block) for block in blocks]
    blocks.append(('INIT.PRG;1',0x15232,20,0xbc280,20,342))
    for file,cd,cd_stride,ps,ps_stride,n in blocks:
        for i in range(n):
            src, dst = cd+i*cd_stride, ps+i*ps_stride
            raw = c_string(original,dst)
            if not raw:
                continue
            if len(raw)>16:
                raise ValueError(f"Bad PS1 record at {dst:#x}")
            ja = raw.decode('cp932')
            source = entries.get((file,src))
            confirmed = source and source['ja']==ja
            yield dst,18 if ps_stride == 32 else 16,ja,source['ru'] if confirmed else None, (file,src)
    # The PS1 wife and child records store names through pointers.
    for cd,ps,n in [(0x16cea,0xbdd38,27),(0x16dc2,0xbde14,84)]:
        for i in range(n):
            src = struct.unpack_from('>I',programs['INIT.PRG;1'],cd+i*4)[0]-0x66000
            dst = struct.unpack_from('<I',original,ps+i*4)[0]-BASE
            ja = c_string(original,dst).decode('cp932')
            source = entries.get(('INIT.PRG;1',src))
            yield dst,0,ja,source['ru'] if source and source['ja']==ja else None, ('INIT.PRG;1',src)
