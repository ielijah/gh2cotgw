"""Fit complete Russian season names in the native 32-pixel calendar field."""
import struct
from analyze import BASE
from letters import TRAILS

SEASONS=('Весна','Лето','Осень','Зима')


def add_tiles(tiles):
    # The year takes the first four cells. Fit each season in the remaining
    # four with a two-pixel gap, retaining the native 13-pixel font baseline.
    for season,word in enumerate(SEASONS):
        rows=[0]*16
        advance=6 if len(word)==5 else 7
        for i,ch in enumerate(word):
            for y,scan in enumerate(tiles[ch]):
                for col in range(advance-1):
                    left=col*7/(advance-1)
                    right=(col+1)*7/(advance-1)
                    coverage=sum(max(0,min(right,k+1)-max(left,k)) for k in range(7) if scan&(128>>k))
                    if coverage>=(right-left)*.4:
                        rows[y]|=1<<(31-(2+i*advance+col))
        for part in range(4):
            tiles[chr(0xe000+4*season+part)]=bytes(row>>(24-8*part)&255 for row in rows)


def install(exe,original,bank,letters):
    names=list(letters.tiles)
    raw=bytearray()
    for season in range(4):
        for part in range(4):raw.extend((252,TRAILS[names.index(chr(0xe000+season*4+part))]))
        raw.append(0)
    text=bank.reserve(raw,'Compact full season names')
    table=bank.reserve(struct.pack('<4I',*(BASE+text+9*i for i in range(4))),'Map calendar seasons',alignment=4)
    if struct.unpack_from('<II',original,0x1c304)!=(0x3c03800c,0x2463cc70):
        raise ValueError('Unexpected calendar lookup')
    address=BASE+table
    struct.pack_into('<II',exe,0x1c304,0x3c030000|address>>16,0x34630000|address&65535)
