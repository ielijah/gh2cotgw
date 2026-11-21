"""All wife cards retain traits; empty biographies never enter the native printer."""
from pathlib import Path
import json,struct
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
R=Path(__file__).resolve().parents[1];m=json.loads((R/'build/manifest.json').read_text('utf8'))
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'));im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes();f=next(f for f in v['files'] if f['path']=='INIT.PRG;1')
b=im[f['lba']*2048:][:f['size']];d=m['women_traits']
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0x66000,b);u.reg_write(UC_M68K_REG_SR,0x2700)
events=[]
def word(p):return int.from_bytes(u.mem_read(p,4),'big')
def hook(uc,pc,size,data):
 if pc not in (0x68d7c,0x106e2,0x1047c,0x10af8):return
 sp=u.reg_read(UC_M68K_REG_A7);events.append((pc,word(sp+4),word(sp+8)))
 if pc==0x68d7c:assert (word(sp+4),word(sp+8))==(2,index)
 if pc==0x10af8:assert word(sp+4)==word(0x66000+d['table']+4*index)
 u.reg_write(UC_M68K_REG_A7,sp+4);u.reg_write(UC_M68K_REG_PC,word(sp))
u.hook_add(UC_HOOK_CODE,hook);empty=0
for index in range(84):
 events.clear();u.reg_write(UC_M68K_REG_D2,index);u.reg_write(UC_M68K_REG_A7,0x90000)
 stack=struct.pack('>I',0x81000)+b'GUARD';u.mem_write(0x90000,stack)
 regs=[UC_M68K_REG_D0+i for i in range(8)]+[UC_M68K_REG_A0+i for i in range(7)]
 keep={r:u.reg_read(r) for r in regs}
 u.emu_start(0x66000+d['helper'],0x81000,count=10000)
 bio=word(0x7d512+4*index);present=bool(u.mem_read(bio,1)[0]);empty+=not present
 assert [x[0] for x in events]==([0x68d7c] if present else [])+[0x106e2,0x1047c,0x10af8]
 assert all(u.reg_read(r)==val for r,val in keep.items())
 assert bytes(u.mem_read(0x90000,len(stack)))==stack and u.reg_read(UC_M68K_REG_A7)==0x90004
 assert bytes(u.mem_read(0x59f4c,2))==b'\0\2'
assert empty>0
print(f'PASS: all 84 wives, {empty} trait-only biographies skipped safely; correct trait pointer, glyph pool, margins, stack and registers')
