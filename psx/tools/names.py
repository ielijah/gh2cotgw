"""Romanise the native PS1 random-name result with the Sega CD culture dictionaries."""
import struct
import sys
from analyze import BASE,SEGA
from letters import ALPHABET,TRAILS,jump
from mips import Code
sys.path.append(str(SEGA/'tools'))
from generated_names_data import mappings,required_pairs

CHARS=ALPHABET+' -'


def prepare(letters):
    for pair in sorted(set(required_pairs())|{ch+' ' for ch in CHARS}):
        letters.encode(pair)


def install(exe,bank,letters,font_info,keyboard):
    base=lambda data,label,align=4:BASE+bank.reserve(data,label,alignment=align)
    tokens=bytearray()
    masks=[0]+sorted({mask for _,mask,_ in mappings()})
    mask_addr=base(struct.pack(f'<{len(masks)}I',*masks),'Name culture masks')
    for raw,mask,ru in mappings():
        value=bytes(CHARS.index(c) for c in ru)
        tokens.extend(bytes((masks.index(mask),len(raw),len(value)))+raw+value)
    token_addr=base(tokens+b'\0','Name transliteration dictionary')
    # Uppercase and lowercase rows have long empty prefixes. Store the
    # occupied interval of each row while preserving every saved pair code.
    matrix=bytearray(4*len(CHARS))
    for i,a in enumerate(CHARS):
        row=[int.from_bytes((a+b).encode('ascii'),'big') if (a+b).isascii() else letters.pairs.get(a+b,0) for b in CHARS]
        used=[j for j,v in enumerate(row) if v]
        if used:
            first,last=used[0],used[-1]+1
            struct.pack_into('<BBH',matrix,4*i,first,last-first,len(matrix))
            matrix.extend(struct.pack(f'<{last-first}H',*row[first:last]))
    matrix_addr=base(matrix,'Generated letter-pair index')
    single_codes=[0xfc00|TRAILS[ALPHABET.index(c)] if c in ALPHABET else int.from_bytes((c+' ').encode(),'big') for c in CHARS]
    single_addr=base(struct.pack('<68H',*single_codes),'Single-letter name codes')
    from_native=base(bytes(CHARS.index(c.lower()) if c.lower() in CHARS else 66 for c in letters.tiles),'Decoded name glyphs')
    code=Code()
    op=code.put
    def move(to,fr):op('addu',to,fr,'zero')
    def go(label):
        op('beq','zero','zero',label);op('nop')
    def ifeq(a,b,label):
        op('beq',a,b,label);op('nop')
    def ifne(a,b,label):
        op('bne',a,b,label);op('nop')
    op('addiu','sp','sp',-104)
    op('sw','ra',96,'sp')
    for i in range(8):op('sw','s'+str(i),64+4*i,'sp')
    move('s0','a0');move('s1','a0')
    op('andi','a1','a1',7);op('li','s6',14)
    op('li','t0',15);ifne('a2','t0','country')
    op('addiu','a1','a1',8);go('mask')
    code.mark('country')
    op('li','t0',32);ifne('a2','t0','mask')
    op('addiu','a1','a1',16);op('li','s6',16)
    code.mark('mask')
    op('li','t0',1);op('sllv','s2','a1','t0')
    op('li','s3',0);op('addiu','s4','sp',16)
    code.load('s5',token_addr);code.load('s7',BASE+int(font_info['table'],16))
    code.mark('read')
    op('sltiu','t0','s3',31);ifeq('t0','zero','finish')
    op('lbu','t0',0,'s1');op('li','t1',27);ifeq('t0','zero','finish')
    ifne('t0','t1','wide')
    op('addiu','s1','s1',2);go('read')
    code.mark('wide')
    op('li','t1',0xfc);ifne('t0','t1','edited_pair')
    op('lbu','t1',1,'s1');op('addiu','s1','s1',2)
    op('sltiu','t2','t1',128);op('addiu','t1','t1',-65);op('addu','t1','t1','t2')
    code.load('t2',from_native);op('addu','t1','t1','t2');op('lbu','t1',0,'t1')
    op('addu','t2','s4','s3');op('sb','t1',0,'t2');op('addiu','s3','s3',1);go('read')
    code.mark('edited_pair')
    op('sltiu','t1','t0',128);ifne('t1','zero','scan')
    op('lbu','t1',1,'s1');op('sll','a0','t0',8);op('or','a0','a0','t1')
    op('jal',int(keyboard['decoder'],16));op('nop');op('li','t1',65535)
    ifeq('v0','t1','static')
    op('srl','t0','v0',8);op('andi','t1','v0',255);code.load('t2',from_native)
    op('addu','t0','t0','t2');op('addu','t1','t1','t2')
    op('lbu','t0',0,'t0');op('lbu','t1',0,'t1');op('addu','t2','s4','s3')
    op('sb','t0',0,'t2');op('sb','t1',1,'t2');op('addiu','s3','s3',2);op('addiu','s1','s1',2);go('read')
    code.mark('static')
    op('lbu','t0',0,'s1');op('nop')
    op('sltiu','t1','t0',240);ifne('t1','zero','scan')
    op('lbu','t1',1,'s1');op('sll','t0','t0',8);op('or','t0','t0','t1')
    code.load('t1',max(letters.pairs.values())+1);op('sltu','t1','t0','t1');ifeq('t1','zero','unknown')
    op('andi','t0','t0',4095);op('sll','t0','t0',1);op('addu','t0','t0','s7')
    code.load('t2',from_native);op('addu','t3','s4','s3')
    for i in range(2):
        op('lbu','t1',i,'t0');op('nop');op('addu','t1','t2','t1');op('lbu','t1',0,'t1')
        op('nop');op('sb','t1',i,'t3')
    op('addiu','s3','s3',2);op('addiu','s1','s1',2);go('read')
    code.mark('scan');move('t0','s5');code.load('t9',mask_addr)
    code.mark('entry')
    op('lbu','t1',0,'t0');op('nop');ifeq('t1','zero','unknown')
    op('sll','t1','t1',2);op('addu','t1','t1','t9');op('lw','t1',0,'t1');op('nop')
    op('and','t2','t1','s2');ifeq('t2','zero','next')
    op('lbu','t6',1,'t0');op('addiu','t4','t0',3);move('t5','s1')
    code.mark('compare')
    op('lbu','t7',0,'t4');op('lbu','t8',0,'t5');op('addiu','t4','t4',1);ifne('t7','t8','next')
    op('addiu','t5','t5',1);op('addiu','t6','t6',-1);ifne('t6','zero','compare')
    move('s1','t5');op('lbu','t6',2,'t0');op('addu','t5','s4','s3')
    code.mark('append')
    ifeq('t6','zero','read');op('sltiu','t8','s3',32);ifeq('t8','zero','finish')
    op('lbu','t7',0,'t4');op('addiu','t4','t4',1);op('sb','t7',0,'t5')
    op('addiu','t5','t5',1);op('addiu','s3','s3',1);op('addiu','t6','t6',-1);go('append')
    code.mark('next')
    op('lbu','t1',1,'t0');op('lbu','t2',2,'t0');op('addiu','t0','t0',3)
    op('addu','t0','t0','t1');op('addu','t0','t0','t2');go('entry')
    code.mark('unknown')
    op('lbu','t0',0,'s1');op('addiu','s1','s1',1)
    op('sltiu','t1','t0',128);ifne('t1','zero','read')
    op('sltiu','t1','t0',160);ifne('t1','zero','skip')
    op('sltiu','t1','t0',224);ifne('t1','zero','read')
    code.mark('skip');op('addiu','s1','s1',1);go('read')
    code.mark('finish')
    ifeq('s3','zero','empty')
    op('addu','t0','s4','s3');op('lbu','t0',-1,'t0');op('li','t1',66);ifne('t0','t1','capital')
    op('addiu','s3','s3',-1);go('finish')
    code.mark('capital')
    op('lbu','t0',0,'s4');op('li','t1',65);ifne('t0','t1','ordinary')
    op('li','t0',64);go('setcap')
    code.mark('ordinary')
    op('sltiu','t1','t0',64);ifeq('t1','zero','encode')
    op('sltiu','t1','t0',32);ifne('t1','zero','encode')
    op('addiu','t0','t0',-32)
    code.mark('setcap');op('sb','t0',0,'s4')
    code.mark('encode')
    move('t0','s0');move('t1','s4')
    code.load('t7',matrix_addr);code.load('t8',single_addr)
    code.mark('pair')
    ifeq('s3','zero','done');ifeq('s6','zero','done')
    op('lbu','t2',0,'t1');op('li','t4',1);ifeq('s3','t4','single')
    op('lbu','t3',1,'t1');op('sll','t4','t2',2);op('addu','t5','t7','t4')
    op('lbu','t4',0,'t5');op('lbu','t6',1,'t5');op('subu','t3','t3','t4')
    op('sltu','t6','t3','t6');op('beq','t6','zero','single');op('sll','t3','t3',1)
    op('lhu','t4',2,'t5');op('addu','t3','t3','t7');op('addu','t4','t4','t3')
    op('lhu','t4',0,'t4');op('nop');ifeq('t4','zero','single')
    op('addiu','t1','t1',1);op('addiu','s3','s3',-1);go('emit')
    code.mark('single')
    op('sll','t4','t2',1);op('addu','t4','t4','t8');op('lhu','t4',0,'t4');op('nop')
    code.mark('emit')
    op('srl','t5','t4',8);op('sb','t5',0,'t0');op('sb','t4',1,'t0')
    op('addiu','t1','t1',1);op('addiu','t0','t0',2);op('addiu','s3','s3',-1);op('addiu','s6','s6',-2);go('pair')
    code.mark('empty');move('t0','s0')
    code.mark('done');op('sb','zero',0,'t0');move('v0','s0')
    for i in range(8):op('lw','s'+str(i),64+4*i,'sp')
    op('lw','ra',96,'sp');op('nop')
    op('jr','ra');op('addiu','sp','sp',104)
    converter=bank.reserve(code.finish(),'Japanese name transliterator',alignment=4)
    if exe[0x202f4:0x202fc]!=bytes.fromhex('0800e00300000000'):
        raise ValueError('Unexpected PS1 name-language hook')
    struct.pack_into('<I',exe,0x202f4,jump(2,converter))
    # The two specialised generators originally checked Japanese spelling.
    # Run their final uniqueness test on the Russian spelling stored in saves.
    c=Code();p=c.put
    p('addu','a0','s0','zero');p('addu','a1','s2','zero')
    p('jal',converter);p('li','a2',15)
    p('jal',0x1fda4);p('addu','a0','s0','zero');p('beq','v0','zero','retry');p('nop')
    p('j',0x20698);p('nop');c.mark('retry');p('j',0x20618);p('nop')
    female=bank.reserve(c.finish(),'Unique generated female name',alignment=4)
    struct.pack_into('<II',exe,0x20678,jump(2,female),0)
    c=Code();p=c.put
    p('addiu','sp','sp',-32)
    for i in range(5):
        p('lbu','t0',i,'s0');p('nop');p('sb','t0',16+i,'sp')
    p('jal',0x1c96c);p('addu','a0','s1','zero')
    p('andi','a1','v0',255);p('addu','a0','s0','zero');p('jal',converter);p('li','a2',41)
    p('jal',0x1fda4);p('addu','a0','s0','zero');p('beq','v0','zero','prefix');p('nop')
    p('j',0x20a08);p('addiu','sp','sp',32)
    c.mark('prefix')
    for i in range(5):
        p('lbu','t0',16+i,'sp');p('nop');p('sb','t0',i,'s0')
    p('j',0x20980);p('addiu','sp','sp',32)
    family=bank.reserve(c.finish(),'Unique generated family name',alignment=4)
    struct.pack_into('<II',exe,0x209dc,jump(2,family),0)
    # Preserve both original country-name arguments across the native generator.
    c=Code();p=c.put
    p('addiu','sp','sp',-40);p('sw','a0',24,'sp');p('sw','a1',28,'sp')
    p('sw','ra',16,'sp');p('j',0x20cb4);p('nop')
    begin=bank.reserve(c.finish(),'Country generation entry',alignment=4)
    struct.pack_into('<II',exe,0x20cac,jump(2,begin),0)
    c=Code();p=c.put
    p('lw','a0',24,'sp');p('lw','a1',28,'sp');c.load('t0',0x80172b58)
    p('lbu','t1',0,'t0');p('li','t0',1);p('beq','t1','zero','mongol');p('nop')
    p('bne','t1','t0','convert');p('nop');p('beq','zero','zero','convert');p('li','a1',3)
    c.mark('mongol');p('li','a1',0);c.mark('convert')
    p('jal',converter);p('li','a2',32);p('lw','ra',16,'sp');p('addiu','sp','sp',40);p('jr','ra');p('nop')
    end=bank.reserve(c.finish(),'Country generation exit',alignment=4)
    struct.pack_into('<II',exe,0x20d14,jump(2,end),0)
    return dict(converter=hex(converter),tokens=len(mappings()),matrix=hex(matrix_addr-BASE))
