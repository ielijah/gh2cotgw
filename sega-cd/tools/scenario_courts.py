"""New-game country selection. The selected ID is the owner of the map tile.

The native picker returns a province, and the original campaign only mapped
four or six capitals to indices in a household table. Keep the 33 country
IDs separate from those indices, including during two-player setup.
"""
import struct
from text_compositor import Code
from scenario_families import install as install_families

INIT = 0x66000


def pointer(value):
    return struct.pack('>I', value)


class Bank:
    def __init__(self, image, base, start, end):
        self.image, self.base, self.pos, self.end = image, base, start, end

    def add(self, raw):
        pos = (self.pos + 1) & ~1
        self.pos = pos + len(raw)
        if self.pos > self.end:
            raise ValueError(f'Scenario data exceeds INIT bank by {self.pos-self.end} bytes')
        assert not any(self.image[self.base+pos:self.base+self.pos])
        self.image[self.base+pos:self.base+self.pos] = raw
        return INIT + pos


def empty_house():
    household = bytearray(338)
    for slot in range(8):
        household[26*slot+16] = 255
        household[26*slot+23] = 128
    for slot in range(5):
        household[208+22*slot+19] = 128
    return household


def apply(image, source, files, traits, children, **family_args):
    base = files['INIT.PRG;1']['lba']*2048
    smain = files['SMAIN.PRG;1']['lba']*2048
    bank = Bank(image, base, traits['end'], 0x14f1a)
    changes = []

    def put(offset, old, new):
        before = bytes.fromhex(old)
        assert image[base+offset:base+offset+len(before)] == before, hex(offset)
        assert len(before) == len(new)
        image[base+offset:base+offset+len(new)] = new
        changes.append(dict(offset=offset, before=before.hex(), after=new.hex()))

    def jump(start, expected, addr):
        put(start, expected, bytes.fromhex('4ef9')+pointer(addr))

    # The mouse-aware native map picker already accepts all province numbers.
    # Resolve ownership even if the selected province is a vassal, and keep
    # the original cancel value. There is no shortlist of marked capitals.
    c = Code()
    c.label('pick')
    c.emit('4eb90001bd140280000000ff0c4000ff')
    c.branch('67','done')
    c.emit('c0fc003441f90007eb147200123000040c410021')
    c.branch('64','pick')
    c.emit('2001c0fc001c41f90007f1c84ab00012')
    c.branch('67','pick')
    c.emit('2001')
    c.label('done')
    c.emit('4e75')
    jump(0x93c,'4e56000048e7',bank.add(c.finish()))

    # Expand only the per-player "already chosen" flags. Previews look up the
    # live country on demand rather than reading the old six-pointer stack.
    put(0xa44,'ffb4',bytes.fromhex('ff70'))
    put(0xa58,'ffdc',bytes.fromhex('ff70'))
    put(0xbd4,'ff90',bytes.fromhex('ff4c'))
    c=Code()
    c.emit('204d7020')
    c.label('clear')
    c.emit('4258')
    c.emit('51c8fffc')
    c.emit('4ef900066ab0')
    jump(0xa5a,'0c3900010007',bank.add(c.finish()))
    c=Code()
    c.emit('70001002c0fc001c41f90007f1c8d1c02f084eb90006688e')
    c.emit('205f4244224c4ef900066b42')
    jump(0xb24,'70001002e548',bank.add(c.finish()))

    # Older country numbers stay exactly as stored in the disc. Their native
    # officer lists, children and military reserves pass through unchanged.
    fallback = bank.add(empty_house())
    countries=[]
    for scenario in range(5):
        campaign=struct.unpack_from('>I',source,base+0x15186+4*scenario)[0]-0xc000
        provinces=14 if scenario<2 else 33
        owners=[source[smain+campaign+0xb14+52*p+4] for p in range(provinces)]
        assert all(n<33 and any(source[smain+campaign+0x11c8+28*n+18:smain+campaign+0x11c8+28*n+22]) for n in owners)
        countries.append(sorted(set(owners)))
    family=install_families(bank,image,source,base,smain,traits,children,changes,**family_args)
    c=Code()
    c.emit('4eb9'+pointer(0xc000+children['ensure']).hex())
    # The two native arrays share their index: six country IDs followed by
    # six household pointers per campaign. Unused regional entries are $ff.
    c.emit('700010390007fd1ec0fc000641f90007b064d1c0e54843f90007b10ed3c07205')
    c.label('lookup');c.emit('1018b02e000b');c.branch('67','native')
    c.emit('58895341');c.branch('6a','lookup')
    c.emit('2f3c'+pointer(fallback).hex());c.branch('60','copy')
    c.label('native');c.emit('2f11')
    c.label('copy');c.emit('4eb9'+pointer(0xc000+children['scenario_family']).hex())
    c.emit('4eb9'+pointer(family['augment']).hex()+'4e5e4e75')
    jump(0xc34,'700010390007',bank.add(c.finish()))
    # D2 is the confirmed country ID, whereas vanilla indexed its shortlist.
    c=Code()
    c.emit('7a001a024ef90006722e')
    jump(0x1212,'700010390007',bank.add(c.finish()))
    return dict(countries=countries, patches=changes, end=bank.pos, **family)
