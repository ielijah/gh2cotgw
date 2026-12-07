"""Adapt compiled string arrays and fixed-size string copies for longer Russian text."""
import struct
from analyze import BASE, c_string
from letters import jump


def install(exe, original, bank, letters):
    changes=[]
    def record(off,ru,dest):
        changes.append(dict(offset=hex(off),destination=hex(dest),text=ru))
    def write(where,words):
        struct.pack_into('<'+'I'*len(words),exe,where,*words)
    def address(hi_at,lo_at,register,dest):
        a=BASE+dest
        write(hi_at,[0x3c000000 | register<<16 | (a+0x8000)>>16])
        write(lo_at,[0x24000000|register<<21|register<<16|a&0xffff])
    # The music switch used to copy exactly four bytes ("BGM" and NUL)
    # into a stack temporary. Both the menu and the switch now share a label.
    if struct.unpack_from('<I',original,0xe78)[0]!=BASE+0xc1300:
        raise ValueError('Unexpected BGM menu pointer')
    music=struct.unpack_from('<I',exe,0xe78)[0]-BASE
    if c_string(exe,music)!=letters.encode('Музыка'):
        raise ValueError('Missing music menu label')
    if original[0x4415c:0x44164]!=bytes.fromhex('0300c3880000c398') or original[0x4417c:0x44180]!=bytes.fromhex('1000a527'):
        raise ValueError('Unexpected BGM option setup')
    address(0x44150,0x44158,6,music)
    write(0x4415c,[jump(2,0x44170),0x00c02821])
    write(0x4417c,[0])
    record(0xc1cf0,'Музыка',music)
    # The grain-purchase event originally copied its caption as four bytes
    # plus a halfword. Copy the full label before appending amount and verb.
    if original[0x3c168:0x3c170] != bytes.fromhex('0000c38c0400c484'):
        raise ValueError('Unexpected grain purchase caption')
    grain = 'Продовольствие: '
    dest = bank.reserve(letters.encode(grain)+b'\0','Grain purchase caption')
    address(0x3c160,0x3c164,5,dest)
    write(0x3c168,[0x27b00010,0x30f1ffff,jump(3,0x73dd8),0x02002021,
                   0,0x02002021,0])
    record(0xc1ba8,grain,dest)
    # The commander changes while the battle HUD remains on screen. Clear
    # the whole name field up to the turn counter after any shorter name.
    if original[0xc211c:0xc2122]!=b'%-10s\0':
        raise ValueError('Unexpected battle commander field')
    exe[0xc211c:0xc2122]=b'%-16s\0'
    # The footer originally held one line. The cursor moves to column two,
    # but subsequent newlines retain a margin left by the preceding menu.
    # Give the second line the same origin and clear both lines together.
    if struct.unpack_from('<I',original,0x56094)[0]!=0x00803821 or struct.unpack_from('<I',original,0x5609c)[0]!=jump(3,0x17f88):
        raise ValueError('Unexpected battle footer')
    from mips import Code
    footer=Code()
    footer.put('addiu','sp','sp',-24);footer.put('sw','ra',20,'sp')
    footer.put('jal',0x17f88);footer.put('nop')
    footer.put('lw','ra',20,'sp');footer.put('li','a0',2)
    footer.put('j',0x180c0);footer.put('addiu','sp','sp',24)
    footer_offset=bank.reserve(footer.finish(),'Battle footer line origin',alignment=4)
    write(0x56094,[0x24070020]);write(0x5609c,[jump(3,footer_offset)])
    towns=('Хираидзуми','Кисо','Фукухара','Камакура')
    seasons=('весна','лето','осень','зима')
    for start,old_stride,expected,items,stride,refs,scale in [
        (0xaf184,5,('平泉','木曾','福原','鎌倉'),towns,16,[(0x2e488,0x2e48c,2)],0x2e480),
        (0xaf198,3,('春','夏','秋','冬'),seasons,8,[(0x2e3ec,0x2e400,6),(0x2e494,0x2e498,6)],0x2e4b0)
    ]:
        blob=bytearray()
        for i,ru in enumerate(items):
            off=start+old_stride*i
            if c_string(original,off).decode('cp932')!=expected[i]:
                raise ValueError(f'Unexpected chronicle literal at {off:#x}')
            enc=letters.encode(ru)+b'\0'
            if len(enc)>stride:
                raise ValueError(f'Chronicle literal too wide: {ru}')
            blob.extend(enc.ljust(stride,b'\0'))
        dest=bank.reserve(blob,'Chronicle names or seasons',alignment=4)
        for i,ru in enumerate(items):
            record(start+old_stride*i,ru,dest+stride*i)
        for hi,lo,reg in refs:
            address(hi,lo,reg,dest)
        # City index: v1=v0*16. Season index: v0=v1*8.
        src,dst,shift=(2,3,4) if stride==16 else (3,2,3)
        write(scale,[src<<16|dst<<11|shift<<6,0])
    # Four small inlined memcpy operations originally copied precisely two kanji
    # and a terminator. The game has room for a variable-length country name.
    for i,where in enumerate([0x6e850,0x6e87c,0x6e8a8,0x6e8d0]):
        source=0xc2248+i*8
        dest=bank.reserve(letters.encode(towns[i])+b'\0','Japanese capital')
        if struct.unpack_from('<I',original,where+8)[0] != 0x88c30003:
            raise ValueError('Unexpected Japanese capital copy')
        address(where,where+4,6,dest)
        # a2=source, a1=destination, byte copy through the trailing NUL.
        write(where+8,[0x24e59008,0x90c30000,0x24c60001,0xa0a30000,0x1460fffc,0x24a50001])
        record(source,towns[i],dest)
    # The yearly transition similarly copied exactly three original bytes.
    dest=bank.reserve(letters.encode('К весне ')+b'\0','Year transition')
    address(0x6f0bc,0x6f0c0,7,dest)
    write(0x6f0c8,[0x90e40000,0x24e70001,0xa0c40000,0x1480fffc,0x24c60001,0,0])
    record(0xc2270,'К весне ',dest)
    return changes
