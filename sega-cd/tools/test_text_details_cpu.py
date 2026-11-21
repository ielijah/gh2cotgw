"""Production composition blocks: name spacing, price, legion and tactical HUD."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_campaign_text_cpu import *

def block(start,end):
    u.reg_write(UC_M68K_REG_A7,0x90000)
    u.mem_write(0x8fe00,b'LOCALGUARD')
    u.emu_start(start,end,count=100000)
    assert u.reg_read(UC_M68K_REG_PC)==end
    assert read(0x8fe00,10)==b'LOCALGUARD'

u.mem_write(0x80000,encode('Темучин',pairs)+b'\0SOURCEGUARD')
u.reg_write(UC_M68K_REG_A3,0x80000)
block(0x2f612,0x2f604)
assert decode(cstr(0x59ec8)).rstrip()=='Темучин,\nполюблю ли я вас?'
u.mem_write(0x80000,b''.join(code(c) for c in 'Ябеда')+b'\0')
u.reg_write(UC_M68K_REG_A3,0x80000)
block(0x1dd4c,0x1dd6c)
assert decode(cstr(0x59ec8)).rstrip()=='Имя: Ябеда\nЭто имя подходит?'

for n in (0,1,295,9999,65535):
    for start,end,reg,number in ((0x266da,0x266fc,UC_M68K_REG_A2,UC_M68K_REG_D4),
                               (0x26a96,0x26abc,UC_M68K_REG_A4,UC_M68K_REG_D5)):
        u.reg_write(reg,0x80000);u.reg_write(number,n)
        if start==0x266da:u.reg_write(UC_M68K_REG_A4,0xfeae)
        block(start,end)
        assert decode(cstr(0x80000))==f'{n} золота, ок?'
        assert len(decode(cstr(0x80000)))<=22

for n in range(1,6):
    u.reg_write(UC_M68K_REG_A6,0x8ff00)
    u.mem_write(0x8fefe,struct.pack('>H',n))
    block(0x2d1f4,0x2d21c)
    assert '\n'.join(s.rstrip() for s in decode(cstr(0x59ec8)).splitlines())==f'Сформируйте\nлегион №{n}'

for name in ('Темучин','Ваньянь Фусин','Константин XII','abcdefghijklm','Ёлка'):
    for single in (False,True):
        raw=(b''.join(code(c) if c in ALPHABET else c.encode('ascii') for c in name)
             if single else name.encode('ascii') if name.isascii() else encode(name,pairs))+b'\0SOURCEGUARD'
        u.mem_write(0x80000,raw)
        for helper in (0xc000+d['tactical_name'],0x66000+d['battle_overlay']['tactical_name']):
            captured.clear();call(helper,0x7a25e,0x80000)
            rendered=captured[0]
            assert len(rendered)==10,(name,single,rendered)
            assert rendered.rstrip()==(name if len(name)<=10 else name[:8]+'..'),rendered
            assert read(0x80000,len(raw))==raw
print('PASS: native five-screen text blocks, all five legion numbers, five prices in both paths, paired/single/ASCII tactical names and register/stack/source guards')
