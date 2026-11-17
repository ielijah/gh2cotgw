"""Exercise production dispatch, fallback, CD ownership and foreground servicing."""
from pathlib import Path
import json,struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cd_music import MATCHES
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
R=Path(__file__).resolve().parents[1]
m=json.loads((R/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['cd_music']
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'));im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000);u.mem_map(0,0x100000)
f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1');u.mem_write(0xc000,im[f['lba']*2048:f['lba']*2048+f['size']])
A=0xc000+d['state'];calls=[]
def get(a,n=2):return int.from_bytes(u.mem_read(a,n),'big')
def put(a,v,n=2):u.mem_write(a,v.to_bytes(n,'big'))
def ret():
 sp=u.reg_read(UC_M68K_REG_A7);pc=get(sp,4);u.reg_write(UC_M68K_REG_A7,sp+4);u.reg_write(UC_M68K_REG_PC,pc)
def hook(uc,pc,size,data):
 sp=u.reg_read(UC_M68K_REG_A7)
 if bytes(u.mem_read(pc,2))==bytes.fromhex('4e77'):
  # Unicorn's M68000 backend does not implement RTR; consume its native frame.
  sr=get(sp);dest=get(sp+2,4);u.reg_write(UC_M68K_REG_SR,sr);u.reg_write(UC_M68K_REG_A7,sp+6);u.reg_write(UC_M68K_REG_PC,dest)
 elif pc==0xc0f4:calls.append(('fm',get(sp+4,4),get(sp+8,4)));ret()
 elif pc==0x152b4:
  calls.append(('fallback',u.reg_read(UC_M68K_REG_D2)&255));u.reg_write(UC_M68K_REG_D2,get(sp,4));u.reg_write(UC_M68K_REG_A7,sp+4);ret()
 elif pc==0xc000+d['native_cd_stop']:calls.append(('stop',));ret()
 elif pc==0xc000+d['native_cd_play']:calls.append(('play',get(sp+4,4),get(sp+8,4)));ret()
 elif pc==0x16384:calls.append(('volume',get(sp+4,4)));ret()
 elif pc==0x16284:calls.append(('resume',get(sp+4,4)));ret()
 elif pc==0x15fac:u.reg_write(UC_M68K_REG_D0,0x81000);ret()
u.hook_add(UC_HOOK_CODE,hook)
def call(pc,*args):
 u.reg_write(UC_M68K_REG_SR,0x2000);u.reg_write(UC_M68K_REG_A7,0x90000)
 u.mem_write(0x90000,struct.pack('>'+'I'*(len(args)+1),0x82000,*args))
 u.reg_write(UC_M68K_REG_D2,0x12345678);u.emu_start(pc,0x82000,count=3000)
 assert u.reg_read(UC_M68K_REG_PC)==0x82000,hex(u.reg_read(UC_M68K_REG_PC))
 assert u.reg_read(UC_M68K_REG_A7)==0x90004
 assert u.reg_read(UC_M68K_REG_D2)==0x12345678
cases=0
for old in (0,81,82):
 for n in range(256):
  u.mem_write(A,bytes(16));put(A,old);calls.clear();call(0x152ae,n)
  if n>=29:assert not calls and get(A)==old
  elif n in MATCHES:
   assert get(A)==MATCHES[n] and get(0x5d82e,1)==n
   if old==MATCHES[n]:assert not calls
   else:
    assert ('fm',19,0) in calls and ('play',MATCHES[n],1) in calls
    assert not any(c[0]=='fallback' for c in calls)
  else:
   assert calls[-1]==('fallback',n) and get(A)==0
  cases+=1
for target in (0x15256,0x15266,0x1617a,0x16246):
 u.mem_write(A,bytes(16));put(A,81);put(A+8,0x10251900,4);calls.clear();call(target,7,0)
 assert get(A)==0 and get(A+8,4)==0;cases+=1
for mode,track,position,guard,expected in [
 (0x100,81,0,0,[]),(0x800,81,0x10251900,0,[]),
 (0x100,255,0x10251900,0,[]),(0x101,1,0x10251900,0,[]),
 (0x8000,81,0x10251900,0,[]),(0x500,1,0x10251900,0,[('resume',0x10251900)]),
 (0x100,82,0x10251900,0,[('stop',),('volume',768),('play',81,1)]),
 (0x500,1,0,0,[('stop',),('volume',768),('play',81,1)]),
 (0x500,1,0,1,[])]:
 u.mem_write(A,bytes(16));put(A,81);put(A+2,guard);put(A+8,position,4);put(0x7380,100)
 u.mem_write(0x81000,bytes(16));put(0x81000,mode);put(0x81007,track,1);put(0x81008,0x10260004,4)
 calls.clear();call(0xc000+d['service']);assert calls==expected,(mode,calls)
 if mode==0x100 and track==81:assert get(A+8,4)==0x10260000
 cases+=1
# Exercise the real dispatcher epilogue, including all saved registers and SR.
saved=[UC_M68K_REG_D2,UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_D5,UC_M68K_REG_D6,UC_M68K_REG_D7,
       UC_M68K_REG_A2,UC_M68K_REG_A3,UC_M68K_REG_A4,UC_M68K_REG_A5]
for sr in (0x2000,0x201f,0x2504):
 u.mem_write(A,bytes(16));put(A,81);put(0x81000,0x100);put(0x81007,81,1);put(0x7380,200)
 u.reg_write(UC_M68K_REG_SR,sr);u.reg_write(UC_M68K_REG_A6,0x8fffa);u.reg_write(UC_M68K_REG_A7,0x8ffd2)
 for i,reg in enumerate(saved):put(0x8ffd2+i*4,0x12340000+i,4)
 put(0x8fffa,0x8f000,4);put(0x8fffe,sr);put(0x90000,0x82000,4)
 for reg in [UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_A0,UC_M68K_REG_A1]:u.reg_write(reg,0x12345)
 u.emu_start(0xc122,0x82000,count=3000)
 assert u.reg_read(UC_M68K_REG_PC)==0x82000 and u.reg_read(UC_M68K_REG_A7)==0x90004
 assert u.reg_read(UC_M68K_REG_SR)==sr and u.reg_read(UC_M68K_REG_A6)==0x8f000
 for i,reg in enumerate(saved):assert u.reg_read(reg)==0x12340000+i
 for reg in [UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_A0,UC_M68K_REG_A1]:assert u.reg_read(reg)==0x12345
 cases+=1
print(f'PASS: {cases} CD routing/fallback/ownership/seek/resume/loop/register cases')
