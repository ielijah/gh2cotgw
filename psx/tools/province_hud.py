"""Lay out the country, province number and place name in the campaign header."""
import struct

from analyze import BASE, c_string
from letters import jump
from mips import Code

# Short forms are used only when both full names cannot fit together.
SHORT_NAMES={
    'Империя монголов':'Монголы', 'Союз половцев':'Половцы',
    'Сёгунат Камакура':'Камакура', 'Свящ Рим империя':'Свящ. Рим',
    'Анжуйская Англия':'Англия', 'Киевская Русь':'Русь',
    'Латин империя':'Лат. имп.', 'Дайвьет и Дали':'Дайвьет',
    'Тевтонский орден':'Тевтоны', 'Золотая Орда':'Орда',
    'Улус Чагатая':'Чагатай', 'Улус Угэдэя':'Угэдэй',
    'Западное Ляо':'Зап. Ляо', 'Фудзивара Осю':'Фудзивара',
    'Минамото Хитати':'М. Хитати', 'Минамото Сэйва':'М. Сэйва',
    'Минамото Сэтцу':'М. Сэтцу', 'Минамото Кисо':'М. Кисо',
    'Тайра Камму':'Тайра', 'Воины Кюсю':'Кюсю', 'Обе Сицилии':'Сицилия',
}
COUNTRIES=(0x8bd74,0x8ee38,0x91efc,0x95508,0x98b14)
FIELD_WIDTH=26


def prepare(exe,bank,letters,records):
    offsets={r['text']:int(r['offset'],16) for r in records
             if any(s<=int(r['offset'],16)<s+33*32 and (int(r['offset'],16)-s)%32==0 for s in COUNTRIES)}
    data=bytearray()
    for name,short in SHORT_NAMES.items():
        off=offsets[name]
        if c_string(exe,off)!=letters.encode(name):
            raise ValueError(f'Unexpected country name at {off:#x}')
        code=letters.encode(short)+b'\0'
        data.extend(struct.pack('<HB',off-0x8a000,len(code)+3)+code)
    return bank.reserve(data+bytes(3),'Short country names for the map')


def install(exe,original,bank,aliases,line_reader):
    # The original printf uses %-13s, which neither separates a 13-character
    # name from the number nor limits the combined line. Measure display
    # cells, including half-width editable names, with the game's own routine.
    if original[0xce8:0xcf3]!=b'%-13s%d:%s\0' or struct.unpack_from('<I',original,0x2490c)[0]!=jump(3,0x18c58):
        raise ValueError('Unexpected province HUD formatter')
    exe[0xce8:0xcf3]=b'%s  %d: %s\0'
    c=Code();p=c.put
    p('addiu','sp','sp',-176)
    regs=['s0','s1','s2','s3','s4','ra']
    for i,r in enumerate(regs):p('sw',r,148+4*i,'sp')
    p('addu','s0','a1','zero');p('addu','s1','a2','zero');p('addu','s2','a3','zero')
    p('jal',0x17544);p('addu','a0','s2','zero')
    p('li','s3',FIELD_WIDTH-6);p('subu','s3','s3','v0')
    p('sltiu','t0','s1',10);p('addu','s3','s3','t0')
    p('jal',0x17544);p('addu','a0','s0','zero')
    p('sltu','t0','s3','v0');p('beq','t0','zero','draw');p('nop')
    c.load('s4',BASE+aliases);c.load('t7',BASE+0x8a000)
    c.mark('candidate')
    p('lbu','t0',0,'s4');p('lbu','t1',1,'s4');p('lbu','t2',2,'s4')
    p('sll','t1','t1',8);p('beq','t2','zero','clip');p('addu','t1','t1','t0')
    p('addu','t0','t1','t7');p('addu','t1','s0','zero')
    c.mark('compare')
    p('lbu','t3',0,'t0');p('lbu','t4',0,'t1');p('addiu','t0','t0',1)
    p('bne','t3','t4','next');p('addiu','t1','t1',1);p('bne','t3','zero','compare');p('nop')
    p('addiu','s0','s4',3)
    p('jal',0x17544);p('addu','a0','s0','zero')
    p('sltu','t0','s3','v0');p('beq','t0','zero','draw');p('nop')
    c.mark('clip')
    p('addu','a0','s0','zero');p('addu','a1','zero','zero');p('addiu','s0','sp',24)
    p('addu','a2','s0','zero');p('jal',line_reader);p('addiu','a3','s3',-1)
    p('li','t0',46);p('sb','t0',0,'a2');p('sb','zero',1,'a2')
    p('beq','zero','zero','draw');p('nop')
    c.mark('next');p('beq','zero','zero','candidate');p('addu','s4','s4','t2')
    c.mark('draw')
    c.load('a0',BASE+0xce8);p('addu','a1','s0','zero');p('addu','a2','s1','zero')
    p('jal',0x18c58);p('addu','a3','s2','zero')
    for i,r in enumerate(regs):p('lw',r,148+4*i,'sp')
    p('addiu','sp','sp',176);p('jr','ra');p('nop')
    dest=bank.reserve(c.finish(),'Fit the province HUD header',alignment=4)
    struct.pack_into('<I',exe,0x2490c,jump(3,dest))
    return dict(cells=FIELD_WIDTH,short_forms=len(SHORT_NAMES),entry=hex(dest))
