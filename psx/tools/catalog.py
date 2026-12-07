"""Adapt the character directory's native two-column list to Cyrillic names."""
import struct
from analyze import BASE
from localize import BIO_TABLE
from letters import jump


def install_layout(exe):
    # Columns start at cells 2 and 17. Each holds fourteen letters plus a gap.
    # Text, cursor, selection restoration and the clear rectangles share them.
    for offset, old, new in [
        (0x71994,56,8),(0x7199c,184,240),
        (0x71ab8,6,1),(0x71ac0,25,30),(0x71bd8,6,1),(0x71be0,25,30),
        (0x723b8,9,2),(0x72478,11,15),
        (0x725bc,9,2),(0x725c4,10,14),
        (0x72680,9,2),(0x72690,10,14),(0x726bc,9,2),(0x726dc,10,14),
        (0x72874,10,14),(0x72968,10,14),(0x72ac0,9,2),(0x72ae0,10,14),
        (0xc25b6,9,2),
        (0x725dc,96,173),(0x725f8,96,173),(0x72a34,96,173),(0x72a50,96,173)
    ]:
        if struct.unpack_from('<H',exe,offset)[0] != old:
            raise ValueError(f"Unexpected catalogue layout at {offset:#x}")
        struct.pack_into('<H',exe,offset,new)
    # The PS1 originally multiplies the column index by eleven (3*4-1).
    # Make the first intermediate four times the index, yielding 4*4-1.
    for offset,reg in [(0x72674,5),(0x726b0,16),(0x72ab4,2)]:
        expected = 4<<21 | reg<<16 | 4<<11 | 0x21
        if struct.unpack_from('<I',exe,offset)[0] != expected:
            raise ValueError(f"Unexpected cursor multiplication at {offset:#x}")
        struct.pack_into('<I',exe,offset,reg<<16 | 4<<11 | 2<<6)


def install_directory(exe, bank, letters, records, biographies):
    groups = ('А-Б','В-Г','Д-З','И-К','Л-М','Н-П','Р-С','Т-У','Ф-Ч','Ш-Я')
    names = {int(r['offset'],16):r['text'] for r in records}
    for i,group in enumerate(groups):
        pos=bank.reserve(letters.encode(group)+b'\0',"Directory letter range")
        struct.pack_into('<I',exe,0xbe734+i*4,BASE+pos)
    if exe[0xc25ec:0xc25f1]!=b'%s\x8d\x73\0':
        raise ValueError("Unexpected directory range format")
    exe[0xc25ec:0xc25f1]=b'%s\0\0\0'
    # A wife can share a name string with another part of the executable,
    # so identify her by the patched pointers before rearranging them.
    by_encoded = {letters.encode(name):name for name in names.values()}
    def pointed(table,i):
        off=struct.unpack_from('<I',exe,table+i*4)[0]-BASE
        return by_encoded[bytes(exe[off:exe.index(0,off)])]
    for count, first, fields, count_at, name_list in [
        (342,0,((0xbc280,20),(BIO_TABLE,4)),0xbe75c,[names[0xbc280+i*20] for i in range(342)]),
        (84,342,((0xbde14,4),(0xbdf64,2),(BIO_TABLE+342*4,4)),0xbe768,[pointed(0xbde14,i) for i in range(84)]),
        (27,426,((0xbdd38,4),(0xbdda4,2),(0xbdddc,2),(BIO_TABLE+426*4,4)),None,[pointed(0xbdd38,i) for i in range(27)])
    ]:
        keys=[name.strip().upper().replace('Ё','Е') for name in name_list]
        order=sorted(range(count),key=lambda i:keys[i])
        if count_at:
            sizes=bytes(sum(group[0]<=key[0]<=group[-1] for key in keys) for group in groups)
            if sum(sizes)!=count:
                raise ValueError('Unindexed Russian catalogue entry')
            exe[count_at:count_at+10]=sizes
        for start,stride in fields:
            before=bytes(exe[start:start+count*stride])
            exe[start:start+count*stride]=b''.join(before[i*stride:(i+1)*stride] for i in order)
        old=biographies[first:first+count]
        for i,k in enumerate(order):
            biographies[first+i]=dict(old[k],source_index=first+k,index=first+i,name=name_list[k])
    # The name plaque was 96 pixels wide. Its picture now extends to 128
    # and its sprite needs the corresponding width in the draw packet.
    code=struct.pack('<4I',0x24020080,0xa6020030,jump(2,0x71b38),0)
    helper=bank.reserve(code,'Catalogue plaque width',alignment=4)
    if struct.unpack_from('<I',exe,0x71aac)[0]!=jump(2,0x71b38):
        raise ValueError('Unexpected catalogue plaque code')
    struct.pack_into('<I',exe,0x71aac,jump(2,helper))
