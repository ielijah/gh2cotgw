"""Recognise original retail names when opening or previewing a Japanese save."""
import os
import struct
from analyze import BASE, c_string
from letters import jump
from mips import Code

SOURCE_BASE=0x8a000
BLOCKS=((0x170000,52,109,16),(0x171cd8,32,33,18),
        (0x1720f8,52,8,16),(0x172298,48,5,16),
        (0x17239c,52,8,16),(0x17253c,48,5,16),(0x172640,22,33,16))


def make_dictionary(original,exe,records):
    keys={}
    for rec in records:
        offset=int(rec['offset'],16)
        if not SOURCE_BASE<=offset<SOURCE_BASE+65536:continue
        source=c_string(original,offset).replace(b'\x1bK',b'').replace(b'\x1bH',b'')
        if not source or len(source)>15:
            raise ValueError(f'Unexpected historical name at {offset:#x}')
        if source in keys and c_string(exe,keys[source])!=c_string(exe,offset):
            raise ValueError(f'Ambiguous saved name at {offset:#x}')
        keys[source]=offset
    groups=[[] for _ in range(256)]
    for name in sorted(keys):groups[name[0]].append(name)
    first_key,last_key=min(name[0] for name in keys),max(name[0] for name in keys)
    data=bytearray(2*(last_key-first_key+1))
    for first in range(first_key,last_key+1):
        group=groups[first]
        if not group:continue
        struct.pack_into('<H',data,(first-first_key)*2,len(data))
        previous=bytes([first])
        for name in group:
            common=len(os.path.commonprefix((previous,name)))
            tail=name[common:]
            data.extend(bytes([common<<4|len(tail)])+tail+struct.pack('<H',keys[name]-SOURCE_BASE))
            previous=name
        data.append(0)
    return bytes(data),len(keys),first_key,last_key


def lookup_code(dictionary,first_key,last_key):
    # Return a pointer, never write to the source name. Normalise only the
    # native halfwidth-font controls, then compare the entire spelling.
    c=Code();p=c.put
    p('addiu','sp','sp',-40);p('addu','v0','a0','zero')
    p('addu','t0','a0','zero');p('addu','t1','sp','zero')
    p('addu','t2','a0','a1')
    c.mark('normalise')
    p('beq','t0','t2','done');p('nop')
    p('lbu','t3',0,'t0');p('addiu','t0','t0',1)
    p('beq','t3','zero','search');p('li','t4',27)
    p('bne','t3','t4','append');p('nop')
    p('beq','t0','t2','done');p('nop')
    p('lbu','t4',0,'t0');p('li','t5',ord('K'));p('beq','t4','t5','style');p('li','t5',ord('H'))
    p('bne','t4','t5','done');p('nop')
    c.mark('style');p('beq','zero','zero','normalise');p('addiu','t0','t0',1)
    c.mark('append')
    p('sb','t3',0,'t1');p('beq','zero','zero','normalise');p('addiu','t1','t1',1)
    c.mark('search')
    p('beq','t1','sp','done');p('sb','zero',0,'t1');p('lbu','t1',0,'sp')
    c.load('t0',BASE+dictionary)
    p('addiu','t2','t1',-first_key);p('sltiu','t3','t2',last_key-first_key+1)
    p('beq','t3','zero','done');p('sll','t2','t2',1)
    p('addu','t2','t0','t2')
    p('lhu','t2',0,'t2');p('sb','t1',20,'sp');p('beq','t2','zero','done');p('nop')
    p('addu','t0','t0','t2');p('addiu','t1','sp',20)
    c.mark('entry')
    p('lbu','t2',0,'t0');p('addiu','t0','t0',1);p('beq','t2','zero','done');p('srl','t3','t2',4)
    p('addu','t3','t1','t3');p('andi','t2','t2',15)
    c.mark('suffix')
    p('beq','t2','zero','compare');p('nop');p('lbu','t4',0,'t0');p('addiu','t0','t0',1)
    p('sb','t4',0,'t3');p('addiu','t3','t3',1)
    p('beq','zero','zero','suffix');p('addiu','t2','t2',-1)
    c.mark('compare')
    p('sb','zero',0,'t3');p('addu','t4','sp','zero');p('addu','t5','t1','zero')
    c.mark('byte')
    p('lbu','t6',0,'t4');p('lbu','t7',0,'t5');p('addiu','t4','t4',1)
    p('bne','t6','t7','next');p('addiu','t5','t5',1);p('bne','t6','zero','byte');p('nop')
    p('lbu','t2',0,'t0');p('lbu','t3',1,'t0');c.load('v0',BASE+SOURCE_BASE)
    p('sll','t3','t3',8);p('addu','v0','v0','t2');p('addu','v0','v0','t3')
    p('beq','zero','zero','done');p('nop')
    c.mark('next');p('beq','zero','zero','entry');p('addiu','t0','t0',2)
    c.mark('done');p('jr','ra');p('addiu','sp','sp',40)
    return c.finish()


def install(exe,original,bank,records,save_area):
    data,n,first_key,last_key=make_dictionary(original,exe,records)
    store=lambda data,name:bank.reserve(data,name,alignment=4)
    table=store(data,'Original Japanese save names')
    lookup=store(lookup_code(table,first_key,last_key),'Look up original historical name')
    block_data=b''.join(struct.pack('<IBBBB',start|0x80000000,stride,count,cap,0) for start,stride,count,cap in BLOCKS)
    # Keep the save-field descriptors and menu stub in space freed by the
    # compact memory-card title routine. The retail header and icon follow it.
    blocks,limit=save_area
    block_data+=bytes(8)
    if blocks+len(block_data)>limit or any(exe[blocks:blocks+len(block_data)]):
        raise ValueError('Save-field descriptors overlap the BIOS title')
    exe[blocks:blocks+len(block_data)]=block_data
    c=Code();p=c.put
    p('addiu','sp','sp',-48)
    regs=['s0','s1','s2','s3','s4','ra']
    for i,r in enumerate(regs):p('sw',r,24+4*i,'sp')
    p('jal',0x4c4e4);p('nop');p('sw','v0',16,'sp')
    c.load('s0',BASE+blocks)
    c.mark('block')
    p('lw','s1',0,'s0');p('lbu','s2',4,'s0');p('beq','s1','zero','done');p('lbu','s3',5,'s0')
    p('lbu','s4',6,'s0');p('addiu','s0','s0',8)
    c.mark('name')
    p('addu','a0','s1','zero');p('jal',lookup);p('addu','a1','s4','zero')
    p('beq','v0','s1','next');p('addu','t0','v0','zero')
    p('addu','t1','v0','s4')
    c.mark('measure')
    p('beq','t0','t1','next');p('nop')
    p('lbu','t2',0,'t0');p('addiu','t0','t0',1);p('bne','t2','zero','measure');p('addu','t3','s1','zero')
    c.mark('copy')
    p('lbu','t2',0,'v0');p('addiu','v0','v0',1);p('sb','t2',0,'t3')
    p('bne','t2','zero','copy');p('addiu','t3','t3',1)
    c.mark('next')
    p('addiu','s3','s3',-1);p('bne','s3','zero','name');p('addu','s1','s1','s2')
    p('beq','zero','zero','block');p('nop')
    c.mark('done');p('lw','v0',16,'sp')
    for i,r in enumerate(regs):p('lw',r,24+4*i,'sp')
    p('addiu','sp','sp',48);p('jr','ra');p('nop')
    restored=store(c.finish(),'Localize recognised names after native load')
    c=Code();p=c.put
    p('addiu','sp','sp',-40)
    for i,r in enumerate(('a0','a1','a2','a3','ra')):p('sw',r,16+4*i,'sp')
    p('lw','a0',60,'sp');p('jal',lookup);p('li','a1',16)
    p('sw','v0',60,'sp')
    for i,r in enumerate(('a0','a1','a2','a3','ra')):p('lw',r,16+4*i,'sp')
    p('j',0x18c94);p('addiu','sp','sp',40)
    preview=blocks+len(block_data)
    stub=c.finish()
    if preview+len(stub)>limit or any(exe[preview:preview+len(stub)]):
        raise ValueError('Save-menu preview overlaps the BIOS title')
    exe[preview:preview+len(stub)]=stub
    for at,old,new in [(0x4be28,0x4c4e4,restored),(0x4c23c,0x18c94,preview)]:
        if struct.unpack_from('<I',original,at)[0]!=jump(3,old):
            raise ValueError(f'Unexpected save-load call at {at:#x}')
        struct.pack_into('<I',exe,at,jump(3,new))
    return dict(names=n,dictionary_bytes=len(data),lookup=hex(lookup),fields=sum(x[2] for x in BLOCKS))
