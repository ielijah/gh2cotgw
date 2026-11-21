"""Native campaign composers and name normalization with source/stack guards."""
from pathlib import Path
import json,struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
from single_letters import ALPHABET,code
from text_encoding import encode
r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['campaign_text']
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'));im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()};rev={v:k for k,v in pairs.items()}
rev.update({code(c):c for c in ALPHABET})
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,files['SMAIN.PRG;1']);u.mem_write(0x66000,files['HEX.PRG;1']);u.reg_write(UC_M68K_REG_SR,0x2700)
def read(a,n):return bytes(u.mem_read(a,n))
def word(a):return int.from_bytes(read(a,4),'big')
def cstr(a):return read(a,256).split(b'\0')[0]
def decode(raw):
    out='';i=0
    while i<len(raw):
        if raw[i]>=0xf0:out+=rev[raw[i:i+2]];i+=2
        else:out+=chr(raw[i]);i+=1
    return out
captured=[];quantity=[]
def hook(uc,pc,size,data):
    sp=u.reg_read(UC_M68K_REG_A7)
    def ret(value=0):
        u.reg_write(UC_M68K_REG_D0,value);u.reg_write(UC_M68K_REG_A7,sp+4);u.reg_write(UC_M68K_REG_PC,word(sp))
    if pc in (0x10af8,0x130aa):captured.append(decode(cstr(word(sp+4))));ret()
    elif pc in (0x1a75c,0x12e7a):ret()
    elif pc==0xc000+d['food_selector']:
        quantity.append((word(sp+4),word(sp+8),decode(cstr(word(sp+12))).rstrip()));ret(word(sp+8))
u.hook_add(UC_HOOK_CODE,hook)
def call(pc,*args):
    stack=struct.pack('>'+str(len(args)+1)+'I',0x81000,*args)+b'ARGGUARD'
    u.mem_write(0x90000,stack);u.mem_write(0x8fe00,b'LOCALGUARD');u.reg_write(UC_M68K_REG_A7,0x90000)
    regs=[UC_M68K_REG_D2+i for i in range(6)]+[UC_M68K_REG_A2+i for i in range(5)]
    keep={x:u.reg_read(x) for x in regs};u.emu_start(pc,0x81000,count=500000)
    assert u.reg_read(UC_M68K_REG_PC)==0x81000 and u.reg_read(UC_M68K_REG_A7)==0x90004
    assert read(0x90000,len(stack))==stack and read(0x8fe00,10)==b'LOCALGUARD'
    assert all(u.reg_read(x)==v for x,v in keep.items())
    return u.reg_read(UC_M68K_REG_D0)
cases=[(encode('Темучин',pairs),'Темучин'),(encode('Ваньянь Фусин',pairs),'Ваньянь Фусин'),(b'John Smith  ','John Smith'),(b'','')]
cases += [(value,pair[0]) for pair,value in pairs.items() if pair[1]==' ' and pair[0] in ALPHABET]
cases += [(code(c),c) for c in ALPHABET]
for raw,expected in cases:
    raw+=b'\0SOURCEGUARD';u.mem_write(0x80000,raw)
    call(0xc000+d['copy_name'],0x80000);assert decode(cstr(0x59ec8))==expected
    for key,args in [('draw_name',(0x80000,)),('printf_name',(0x79af0,0x80000))]:
        captured.clear();call(0xc000+d[key],*args);assert captured==[expected],(key,expected,captured)
        captured.clear();call(0x66000+d['battle_overlay'][key],*args);assert captured==[expected],('overlay',key,expected,captured)
    assert read(0x80000,len(raw))==raw
u.mem_write(0x80000,encode('Темучин',pairs)+b'\0')
call(0x1a63a,0x80000);assert decode(cstr(0x59ec8))=='Темучин, '
# 679A4 has both a direct name and a country-record path. The latter used
# the untrimmed %s at 66682 and left the odd-length name's padded half-cell.
u.mem_write(0x80100,bytes(26))
u.mem_write(0x7f1de,struct.pack('>I',0x80000))
for direct,flag,arg in ((1,0,0x80000),(0,0,0x80100),(1,1,0x80100)):
    u.mem_write(0x656b6,struct.pack('>H',direct));u.mem_write(0x657c1,bytes([flag]))
    captured.clear();call(0x679a4,arg)
    assert ''.join(captured)=='Темучин,',(direct,flag,captured)
for n in (1,9,99,1200,9999,65535):
    captured.clear();quantity.clear();call(0x2d40c,0,1,n)
    text='\n'.join(x.rstrip() for x in captured[0].splitlines())
    assert text==f'Для полного снабжения\n{n} продовольствия.',repr(text)
    assert max(map(len,text.splitlines()))<=22
    assert quantity==[(0,n,'Продовольствие')]
# Run the production three-command composition block to its shared display.
for selection in range(3):
    u.reg_write(UC_M68K_REG_D2,selection);u.reg_write(UC_M68K_REG_A2,0x11ade)
    u.reg_write(UC_M68K_REG_A7,0x90000);u.mem_write(0x90000,b'STACKEND')
    u.emu_start(0x259c4,0x25a46,count=100000)
    assert u.reg_read(UC_M68K_REG_PC)==0x25a46 and u.reg_read(UC_M68K_REG_A7)==0x90000
    assert read(0x90000,8)==b'STACKEND'
    text='\n'.join(x.rstrip() for x in decode(cstr(0x59ec8)).splitlines())
    if selection==0:assert text=='Выполнить поход\nза границу?',repr(text)
    else:assert text.startswith('За границу: ') and text.endswith('Выполнить?'),repr(text)
print(f'PASS: {len(cases)} name cases across copy/draw/printf, native comma, six supply values, food selector arguments and all three expedition menu branches; source, stack and registers preserved')
