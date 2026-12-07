"""Exercise actual 68000 recruitment drawing, including its native stack seam."""
from pathlib import Path
import json,struct,sys
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from text_encoding import encode
from recruitment_text import NAMES,PROMPTS,PADDED,MERCHANT_PADDED

r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'))
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1')
image=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
d=m['text_compositor']['recruitment_text'];pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,image[f['lba']*2048:][:f['size']]);u.reg_write(UC_M68K_REG_SR,0x2700)
state=0xc000+d['state'];events=[]
def cstr(a):return bytes(u.mem_read(a,128)).split(b'\0')[0]
def hook(uc,pc,size,data):
    counts={0x106e2:2,0x10562:1,0x1047c:2,0x12e9a:1}
    if pc not in counts:return
    sp=uc.reg_read(UC_M68K_REG_A7)
    args=struct.unpack('>'+str(counts[pc])+'I',uc.mem_read(sp+4,4*counts[pc]))
    events.append((pc,cstr(args[0]) if pc==0x12e9a else args))
    # Exercise caller-save clobbering at every native call.
    for reg in (UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_A0,UC_M68K_REG_A1):uc.reg_write(reg,0x12345678)
    uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
u.hook_add(UC_HOOK_CODE,hook)
regs=[UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_D2,UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_D5,UC_M68K_REG_D6,UC_M68K_REG_D7,UC_M68K_REG_A0,UC_M68K_REG_A1,UC_M68K_REG_A2,UC_M68K_REG_A3,UC_M68K_REG_A4,UC_M68K_REG_A5,UC_M68K_REG_A6]
u.mem_write(state,b'\xff\xff')
cases=0
for context,unit in [(context,unit) for context in ('province','merchant') for unit in list(range(16))+[12,14,5,8,4,0,255]]:
    for repeated in (False,True):
        events.clear();old=int.from_bytes(u.mem_read(state,2),'big')
        keep={reg:0x20000+i*0x111 for i,reg in enumerate(regs)}
        keep[UC_M68K_REG_D3 if context=='province' else UC_M68K_REG_D2]=0xabc00000|unit
        for reg,value in keep.items():u.reg_write(reg,value)
        stack=b'ARG0ARG1ARG2STACKGUARD';u.mem_write(0x90000,stack);u.mem_write(0x8f800,b'LOWGUARD');u.reg_write(UC_M68K_REG_A7,0x90000)
        start,stop=(0x248d8,0x24932) if context=='province' else (0x26d9e,0x26df8)
        u.emu_start(start,stop,count=10000)
        assert u.reg_read(UC_M68K_REG_PC)==stop and u.reg_read(UC_M68K_REG_A7)==0x9000c
        assert all(u.reg_read(reg)==value for reg,value in keep.items())
        assert bytes(u.mem_read(0x90000,len(stack)))==stack and bytes(u.mem_read(0x8f800,8))==b'LOWGUARD'
        if unit<16 and old!=unit:
            texts=PADDED if context=='province' else MERCHANT_PADDED
            assert events==[(0x106e2,(60,103)),(0x10562,(8,)),(0x1047c,(8,10)),(0x12e9a,encode(texts[unit],pairs))],events
            assert int.from_bytes(u.mem_read(state,2),'big')==unit
        else:assert not events
        cases+=1
for record in d['records']:
    i=record['id'];assert record['ru']==PROMPTS[i] and record['name']==NAMES[i]
    assert cstr(0xc000+record['name_offset'])==encode(NAMES[i],pairs)
    # Run the info card up to its native printf, using the actual selected unit.
    u.reg_write(UC_M68K_REG_D2,i); u.reg_write(UC_M68K_REG_A7,0x90000)
    u.emu_start(0x287e8,0x28846,count=1000)
    sp=u.reg_read(UC_M68K_REG_A7)
    fmt,name,morale,mobility=struct.unpack('>4I',u.mem_read(sp,16))
    assert cstr(name)==encode(NAMES[i],pairs)
    assert cstr(fmt)==b'%-22s\n'+encode('Боевой дух'.ljust(14),pairs)+b'%3d\n'+encode('Подвижность'.ljust(14),pairs)+b'%3d'
    assert (morale&255,mobility&255)==tuple(u.mem_read(0x590da+8*i+1,2))
# Replay the replaced native LINK/MOVEM entry, checking stack size and cache reset.
u.reg_write(UC_M68K_REG_A7,0x90000);u.reg_write(UC_M68K_REG_A6,0x91111)
u.mem_write(state,b'\0\x0c');u.emu_start(0x24794,0x2479c,count=1000)
assert bytes(u.mem_read(state,2))==b'\xff\xff'
assert u.reg_read(UC_M68K_REG_A7)==0x8ffc0 and u.reg_read(UC_M68K_REG_A6)==0x8fffc
assert int.from_bytes(u.mem_read(0x8fffc,4),'big')==0x91111
u.reg_write(UC_M68K_REG_A7,0x90000);u.reg_write(UC_M68K_REG_A6,0x91111)
u.mem_write(state,b'\0\x0c');u.emu_start(0x26ca2,0x26caa,count=1000)
assert bytes(u.mem_read(state,2))==b'\xff\xff'
assert u.reg_read(UC_M68K_REG_A7)==0x8ffd0 and u.reg_read(UC_M68K_REG_A6)==0x8fffc
print(f'PASS: {cases} recruitment draw/cache/invalid-ID cases; 16 full names; native entry, registers and stack')
