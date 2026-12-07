"""Russian name-entry grid, 8-pixel single letters and packed editable names."""
import struct
from analyze import BASE,CODES,COUNT,c_string
from letters import ALPHABET,TRAILS,jump
from mips import Code

# These lead ranges contain no glyph in the game's original 2,064-entry index.
# FA/FB are also outside the static Russian pair dictionary.
LEADS=(0x82,0x84,0x85,0x86,0x87,0x99,0x9d,0x9e,0x9f,0xe1,0xe2,0xe3,0xe4,
       *range(0xe7,0xf0),0xfa,0xfb)


def install(exe,original,bank,letters,font):
    if any(v>>8 in LEADS for v in struct.unpack_from(f'<{COUNT}H',original,CODES)) or any(v>=0xfa00 for v in letters.pairs.values()):
        raise ValueError('Name entry overlaps the installed font')
    reg=lambda data,name:bank.reserve(data,name,alignment=4)
    def hook(pos,fn,linked=False,delay=0):
        struct.pack_into('<II',exe,pos,jump(3 if linked else 2,fn),delay)
    lead_table=BASE+reg(bytes(LEADS),'Name-pair lead codes')
    rev_table=BASE+reg(bytes(LEADS.index(i) if i in LEADS else 255 for i in range(256)),'Name-pair lead index')
    c=Code();p=c.put
    p('srl','t0','a0',8);c.load('t1',rev_table);p('addu','t0','t0','t1')
    p('lbu','t0',0,'t0');p('li','t1',255);p('beq','t0','t1','invalid');p('andi','t1','a0',255)
    p('li','t2',0x7f);p('beq','t1','t2','invalid');p('sltiu','t2','t1',0x80)
    p('addiu','t1','t1',-65);p('addu','t1','t1','t2');p('sltiu','t2','t1',188)
    p('beq','t2','zero','invalid');p('sll','t2','t0',7)
    p('sll','t3','t0',6);p('addu','t2','t2','t3');p('sll','t3','t0',2);p('subu','t2','t2','t3')
    p('addu','t1','t1','t2');p('sltiu','t2','t1',66*66);p('beq','t2','zero','invalid');p('li','t2',66)
    p('divu','t1','t2');p('mflo','t2');p('mfhi','t3');p('sll','v0','t2',8)
    p('jr','ra');p('or','v0','v0','t3')
    c.mark('invalid');p('jr','ra');p('li','v0',65535)
    decode=reg(c.finish(),'Decode a typed letter pair')
    c=Code();p=c.put
    p('addu','t8','ra','zero');p('jal',decode);p('nop')
    p('addu','ra','t8','zero');p('li','t0',65535);p('beq','v0','t0','default');p('srl','t2','v0',8)
    p('j',int(font['renderer'],16)+13*4);p('andi','t3','v0',255)
    c.mark('default');p('j',int(font['renderer'],16));p('nop')
    dispatcher=reg(c.finish(),'Dispatch editable name glyphs')
    struct.pack_into('<I',exe,0x18584,jump(3,dispatcher))
    c=Code();p=c.put
    p('li','t0',0xfc);p('bne','s0','t0','wide');p('addiu','s1','s1',1)
    p('lbu','t0',0,'s1');p('nop');p('sltiu','t1','t0',128);p('addiu','t0','t0',-65)
    p('addu','t0','t0','t1');p('sltiu','t1','t0',len(letters.tiles));p('bne','t1','zero','valid');p('nop')
    p('li','t0',66)
    c.mark('valid');p('sll','t0','t0',4);c.load('a0',BASE+int(font['font'],16))
    p('addu','a0','a0','t0');p('jal',0x18448);p('addu','a1','s4','zero')
    p('j',0x188e4);p('nop')
    c.mark('wide');p('j',0x186f8);p('addu','a1','s4','zero')
    hook(0x186f0,reg(c.finish(),'Draw single Cyrillic keyboard letters'))
    c=Code();p=c.put
    p('li','t3',0xfc);p('beq','v1','t3','one');p('addiu','a0','a0',1)
    p('addiu','a2','a2',1);c.mark('one');p('j',0x175fc);p('nop')
    hook(0x175f4,reg(c.finish(),'Measure single Cyrillic keyboard letters'))
    # Both cases are accessible on the first grid; the fourth page retains
    # numbers and Latin lettering. Preserve the native blank navigation cells.
    alpha='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    keys=alpha.ljust(40)+alpha.lower().ljust(40)+'0123456789'
    for i,ch in enumerate(keys):
        pos=0xaed04+i*4
        cell=bytes([0xfc,TRAILS[ALPHABET.index(ch)]]) if ch in ALPHABET else ch.encode('ascii')
        dest=bank.reserve(cell+b'\0','Name-entry key')
        struct.pack_into('<I',exe,pos,BASE+dest)
    for pos in (0x28b60,0x28b70):
        struct.pack_into('<I',exe,pos,jump(3,0x28338))
    # Resolve a selected grid cell without the Japanese kana/kanji conversion.
    c=Code();p=c.put
    p('li','v0',3);p('beq','s2','v0','latin');p('andi','v1','s3',255)
    p('sll','v1','v1',2);p('addu','v1','v1','s7');p('lw','a0',0,'v1')
    p('j',0x29958);p('nop');c.mark('latin');p('j',0x2988c);p('nop')
    hook(0x297a0,reg(c.finish(),'Select a Russian keyboard key'))
    # Compact adjacent single letters when the user confirms the name.
    c=Code();p=c.put;c.load('t7',lead_table)
    p('addu','v0','a0','zero')
    c.mark('next');p('lbu','t0',0,'a1');p('li','t1',0xfc);p('beq','t0','zero','end');p('nop')
    p('bne','t0','t1','byte');p('nop')
    p('lbu','t2',2,'a1');p('nop');p('bne','t2','t1','literal');p('nop')
    for idx,rt in [(1,'t2'),(3,'t3')]:
        p('lbu',rt,idx,'a1');p('nop');p('sltiu','t4',rt,128);p('addiu',rt,rt,-65);p('addu',rt,rt,'t4')
    p('sll','t4','t2',6);p('sll','t2','t2',1);p('addu','t4','t4','t2');p('addu','t4','t4','t3')
    p('li','t2',188);p('divu','t4','t2');p('mflo','t2');p('mfhi','t3');p('addu','t2','t2','t7')
    p('lbu','t0',0,'t2');p('sltiu','t4','t3',63);p('addiu','t3','t3',65);p('subu','t3','t3','t4')
    p('sb','t0',0,'a0');p('sb','t3',1,'a0');p('addiu','a1','a1',4)
    p('beq','zero','zero','next');p('addiu','a0','a0',2)
    c.mark('literal');p('lbu','t2',1,'a1');p('sb','t0',0,'a0');p('sb','t2',1,'a0')
    p('addiu','a1','a1',2);p('beq','zero','zero','next');p('addiu','a0','a0',2)
    c.mark('byte');p('sb','t0',0,'a0');p('addiu','a1','a1',1);p('beq','zero','zero','next');p('addiu','a0','a0',1)
    c.mark('end');p('jr','ra');p('sb','zero',0,'a0')
    pack=reg(c.finish(),'Pack a confirmed Russian name')
    struct.pack_into('<I',exe,0x29b34,jump(3,pack))
    # Japanese input appended an honorific and switched font modes here.
    hook(0x29a98,0x29ac8)
    return dict(packer=hex(pack),decoder=hex(decode),letters=len(ALPHABET))
