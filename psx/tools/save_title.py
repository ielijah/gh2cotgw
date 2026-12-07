"""Write the memory-card browser title with the BIOS's own Shift-JIS Cyrillic."""
import hashlib
import struct
from analyze import BASE
from mips import Code

SEASONS=('весна','лето','осень','зима')


def bios_text(text):
    # The PS1 memory card screen expects double-byte Shift-JIS. Digits,
    # punctuation and spaces use their actual fullwidth JIS counterparts.
    full=''.join('　' if c==' ' else chr(ord(c)+0xfee0) if '!'<=c<='~' else c for c in text)
    raw=full.encode('cp932')
    if len(raw)!=2*len(text):
        raise ValueError(f'Unsupported BIOS title character in {text}')
    return raw


def install(exe,original):
    start,end=0x4b4b4,0x4b8b0
    if hashlib.sha256(original[0x4b5c8:0x4b714]).hexdigest()!='e5b55d5ac2f6dfe16b36146c7c84e8d20d2883ff14acc16913ae7523655aefca':
        raise ValueError('Unexpected memory-card header routine')
    template='Чингисхан II 0/0, 0000, '
    slots=[i for i,c in enumerate(template) if c=='0']
    art=b''.join(bios_text(template+season).ljust(64,b'\0') for season in SEASONS)
    if len(art)!=256:
        raise ValueError('Memory-card caption longer than 32 characters')
    # Reuse the old inline title assembly. The icon palette, three animation
    # frames, SC flags, save directory identifier and data remain native.
    table=end-len(art)
    c=Code();op=c.put
    op('addiu','sp','sp',-248)
    for reg,off in [('ra',244),('s4',240),('s3',236),('s2',232),('s1',228),('s0',224)]:
        op('sw',reg,off,'sp')
    c.load('s3',0x8012ff88)
    c.load('t0',0x02134353)
    op('sw','t0',0,'s3')
    c.load('t7',0x80172b58)
    op('lbu','t1',1,'t7')
    c.load('t0',BASE+table)
    op('andi','t1','t1',3)
    op('sll','t1','t1',6)
    op('addu','t0','t0','t1')
    op('addiu','t1','s3',4)
    op('addiu','t2','s3',68)
    c.mark('copy')
    op('lw','t3',0,'t0');op('addiu','t0','t0',4)
    op('sw','t3',0,'t1');op('addiu','t1','t1',4)
    op('bne','t1','t2','copy');op('nop')
    # Native slot is zero-based, with seven save files per card.
    op('andi','a0','a0',65535);op('li','t0',7)
    op('divu','a0','t0');op('mfhi','t1')
    op('addiu','t1','t1',0x50);op('sb','t1',5+2*slots[0],'s3')
    op('lbu','t1',0,'t7');op('li','t0',10)
    op('addiu','t1','t1',0x50);op('sb','t1',5+2*slots[1],'s3')
    op('lhu','t1',0x3a,'t7');op('nop')
    for index in reversed(slots[2:]):
        op('divu','t1','t0');op('mfhi','t2');op('mflo','t1')
        op('addiu','t2','t2',0x4f);op('sb','t2',5+2*index,'s3')
    op('j',end);op('nop')
    code=c.finish()
    if start+len(code)>table:
        raise ValueError('BIOS title encoder overlaps its templates')
    exe[start:end]=code.ljust(table-start,b'\0')+art
    return start+len(code),table
