"""Wrap composed campaign dialogue in the two-line PlayStation portrait window."""
import struct

from analyze import BASE
from letters import jump
from mips import Code


def token_reader(pair_table):
    # a0 and a1 are the input pointer and a queued half-glyph. Return packed
    # bytes in v0 (first byte low), their count in v1, and cell width in a2.
    c=Code();p=c.put
    p('beq','a1','zero','read');p('addu','v0','a1','zero')
    p('addu','a1','zero','zero');p('beq','zero','zero','single');p('nop')
    c.mark('read')
    p('lbu','v0',0,'a0');p('li','v1',1)
    p('beq','v0','zero','return');p('li','a2',1)
    p('addiu','a0','a0',1);p('li','t0',27);p('beq','v0','t0','escape');p('sltiu','t0','v0',128)
    p('bne','t0','zero','return');p('sltiu','t0','v0',160)
    p('bne','t0','zero','wide');p('sltiu','t0','v0',224)
    p('beq','t0','zero','upper');p('addiu','t0','v0',-222)
    p('sltiu','t0','t0',2);p('jr','ra');p('subu','a2','a2','t0')
    c.mark('upper')
    p('sltiu','t0','v0',253);p('beq','t0','zero','return');p('nop')
    c.mark('wide')
    p('lbu','t1',0,'a0');p('addiu','a0','a0',1)
    p('addiu','t0','v0',-240);p('sltiu','t2','t0',10)
    p('beq','t2','zero','normal_wide');p('sll','t0','t0',8)
    p('addu','t0','t0','t1');p('sll','t0','t0',1)
    c.load('t2',BASE+pair_table);p('addu','t0','t0','t2')
    p('lbu','t2',0,'t0');p('lbu','t3',1,'t0');p('li','t4',66)
    p('beq','t2','t4','left_space');p('nop')
    p('bne','t3','t4','normal_wide');p('nop')
    # The original font stores a space inside some two-letter glyphs. Make
    # that word boundary available to the line breaker, keeping the other glyph.
    p('li','a1',32);p('beq','zero','zero','encode_letter');p('addu','t3','t2','zero')
    c.mark('left_space')
    p('sltiu','t2','t3',63);p('addiu','a1','t3',65);p('subu','a1','a1','t2')
    p('sll','a1','a1',8);p('ori','a1','a1',252);p('jr','ra');p('li','v0',32)
    c.mark('encode_letter')
    p('sltiu','t2','t3',63);p('addiu','v0','t3',65);p('subu','v0','v0','t2')
    p('sll','v0','v0',8);p('ori','v0','v0',252)
    c.mark('single')
    p('sltiu','t0','v0',256);p('li','v1',2);p('subu','v1','v1','t0');p('jr','ra');p('li','a2',1)
    c.mark('normal_wide')
    p('li','a2',2);p('li','t0',252);p('bne','v0','t0','combine');p('li','v1',2)
    p('li','a2',1)
    c.mark('combine')
    p('sll','t1','t1',8);p('jr','ra');p('or','v0','v0','t1')
    c.mark('escape')
    p('lbu','t1',0,'a0');p('addiu','a0','a0',1);p('li','v1',2)
    p('sll','t2','t1',8);p('or','v0','v0','t2');p('li','a2',0)
    p('li','t0',61);p('beq','t0','t1','four');p('nop')
    for ch in 'BCEMR':
        p('li','t0',ord(ch));p('beq','t0','t1','three');p('nop')
    p('jr','ra');p('nop')
    c.mark('four')
    p('lbu','t0',1,'a0');p('addiu','v1','v1',1);p('sll','t0','t0',24);p('or','v0','v0','t0')
    c.mark('three')
    p('lbu','t0',0,'a0');p('addiu','a0','a0',1);p('sll','t0','t0',16);p('or','v0','v0','t0')
    p('addiu','v1','v1',1);p('li','t0',4);p('bne','t0','v1','return');p('nop');p('addiu','a0','a0',1)
    c.mark('return');p('jr','ra');p('nop')
    return c.finish()


def line_reader(token):
    # Consume exactly one screen line. A candidate break must restore both
    # source coordinates because a word can start in a packed space/letter.
    c=Code();p=c.put
    p('addiu','sp','sp',-64)
    regs=['s0','s1','s2','s3','s4','s5','s6','s7','ra']
    for i,r in enumerate(regs):p('sw',r,28+4*i,'sp')
    p('addu','s2','a2','zero');p('addu','s3','a3','zero');p('addu','s4','a2','zero')
    p('addu','s5','zero','zero');p('addu','s6','zero','zero')
    c.mark('scan')
    p('addu','s0','a0','zero');p('jal',token);p('addu','s1','a1','zero')
    p('beq','v0','zero','end');p('li','t0',10);p('beq','v0','t0','end');p('li','t0',32)
    p('bne','v0','t0','fits');p('addu','t1','s5','a2')
    p('addu','s6','s2','zero');p('sw','a0',16,'sp');p('sw','a1',20,'sp')
    c.mark('fits')
    p('sltu','t2','s3','t1');p('bne','t2','zero','overflow');p('subu','t2','s2','s4')
    p('sltiu','t2','t2',108);p('beq','t2','zero','overflow');p('addu','s5','t1','zero')
    c.mark('copy')
    p('sb','v0',0,'s2');p('addiu','v1','v1',-1);p('srl','v0','v0',8)
    p('bne','v1','zero','copy');p('addiu','s2','s2',1)
    p('beq','zero','zero','scan');p('nop')
    c.mark('overflow')
    p('beq','s6','zero','hard');p('nop')
    p('lw','a0',16,'sp');p('lw','a1',20,'sp');p('addu','s2','s6','zero')
    p('beq','zero','zero','end');p('nop')
    c.mark('hard')
    p('addu','a0','s0','zero');p('addu','a1','s1','zero')
    c.mark('end')
    p('sb','zero',0,'s2');p('addu','a2','s2','zero')
    p('lbu','t0',0,'a0');p('addu','v0','a0','zero');p('or','a3','t0','a1')
    p('addu','v1','a1','zero')
    for i,r in enumerate(regs):p('lw',r,28+4*i,'sp')
    p('addiu','sp','sp',64);p('jr','ra');p('nop')
    return c.finish()


def install(exe,bank,font):
    reserve=lambda data,name:bank.reserve(data,name,alignment=4)
    token=reserve(token_reader(int(font['table'],16)),'Portrait token reader')
    line=reserve(line_reader(token),'Portrait line breaker')
    c=Code();p=c.put
    p('addiu','sp','sp',-304)
    regs=['s0','s1','s2','s3','s4','s5','s6','ra']
    for i,r in enumerate(regs):p('sw',r,272+4*i,'sp')
    for dst,src in [('s0','a0'),('s1','a1'),('s2','a2'),('s4','t9')]:p('addu',dst,src,'zero')
    p('subu','s5','t8','s0')
    p('jal',0x17544);p('addu','a0','s2','zero')
    p('sltu','t0','s5','v0');p('bne','t0','zero','layout');p('addu','t0','s2','zero')
    p('li','t1',10);p('li','t2',2)
    c.mark('check_lines')
    p('lbu','t3',0,'t0');p('addiu','t0','t0',1)
    p('beq','t3','zero','fast');p('nop');p('bne','t1','t3','check_lines');p('nop')
    p('addiu','t2','t2',-1);p('bne','t2','zero','check_lines');p('nop')
    c.mark('layout')
    p('addu','s3','zero','zero');p('addu','s6','zero','zero')
    c.mark('page')
    p('addiu','a2','sp',24);p('beq','s6','zero','first_line');p('nop')
    p('li','t0',27);p('sb','t0',0,'a2');p('li','t0',67);p('sb','t0',1,'a2')
    p('sb','s6',2,'a2');p('addiu','a2','a2',3)
    c.mark('first_line')
    p('addu','a0','s2','zero');p('addu','a1','s3','zero');p('jal',line);p('addu','a3','s5','zero')
    p('beq','a3','zero','draw');p('nop')
    p('li','t0',10);p('sb','t0',0,'a2');p('addiu','a2','a2',1)
    p('addu','a0','v0','zero');p('addu','a1','v1','zero');p('jal',line);p('addu','a3','s5','zero')
    c.mark('draw')
    p('addu','s2','v0','zero');p('addu','s3','v1','zero');p('sw','a3',16,'sp')
    p('addu','a0','s0','zero');p('addu','a1','s1','zero');p('jalr','s4');p('addiu','a2','sp',24)
    p('lw','t0',16,'sp');p('addiu','t1','sp',24);p('beq','t0','zero','done');p('li','t2',27)
    # The native draw routine resets its foreground after every page. Carry an
    # active colour into subsequent pages for disaster and harvest messages.
    c.mark('colour')
    p('lbu','t0',0,'t1');p('addiu','t1','t1',1);p('beq','t0','zero','wait');p('nop')
    p('bne','t0','t2','colour');p('nop');p('lbu','t0',0,'t1');p('li','t3',67)
    p('bne','t0','t3','colour');p('nop');p('lbu','s6',1,'t1')
    p('beq','zero','zero','colour');p('addiu','t1','t1',2)
    # Use the same skippable reading interval as the original chronicle. A
    # single unit can expire in sixteen frames at the fastest game speed.
    c.mark('wait');p('jal',0x1ba24);p('li','a0',10);p('beq','zero','zero','page');p('nop')
    c.mark('fast')
    p('addu','a0','s0','zero');p('addu','a1','s1','zero');p('jalr','s4');p('addu','a2','s2','zero')
    c.mark('done')
    for i,r in enumerate(regs):p('lw',r,272+4*i,'sp')
    p('addiu','sp','sp',304);p('jr','ra');p('nop')
    pages=reserve(c.finish(),'Two-line portrait dialogue')
    for native,calls in [(0x1bad4,(0x1bca8,0x1bd00,0x1bd84,0x1bdb0,0x2eb28,0x2eb40,0x2eb5c,0x3f5e8,0x42378)),
                         (0x1bb6c,(0x1bd54,0x1bddc))]:
        c=Code();c.load('t9',BASE+native);c.put('j',pages);c.put('li','t8',30)
        entry=reserve(c.finish(),'Portrait renderer entry')
        for where in calls:
            if struct.unpack_from('<I',exe,where)[0]!=jump(3,native):raise ValueError(f'Unexpected dialogue call at {where:#x}')
            struct.pack_into('<I',exe,where,jump(3,entry))
    # The number-entry panel occupies the rightmost ten columns. Wrap its
    # prompt before that edge, including names dynamically supplied by play.
    c=Code();p=c.put
    p('addu','a2','a0','zero');p('lui','a1',0x800d);p('lbu','a1',0x1e71,'a1')
    p('li','a0',7);c.load('t9',BASE+0x1bad4);p('j',pages);p('li','t8',20)
    narrow=reserve(c.finish(),'Portrait alongside number entry')
    # The expedition's provisions editor has a long title and dismisses the
    # balloon before opening. Its preceding supply report uses the full width.
    for where in (0x1f8d0,0x1f924,0x3f3e4):
        if struct.unpack_from('<I',exe,where)[0]!=jump(3,0x1bd70):
            raise ValueError(f'Unexpected numeric prompt at {where:#x}')
        struct.pack_into('<I',exe,where,jump(3,narrow))
    return dict(token_reader=hex(token),line_reader=hex(line),pages=hex(pages),rows=2)
