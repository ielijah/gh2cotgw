"""Execute the production 68000 latch/pacing helpers, checking stack and registers."""
from pathlib import Path
import json,struct
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'));v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes();d=m['text_compositor']['tactical_input'];a=0xc000+d['state']
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000);u.mem_map(0,0x100000)
for name,base in [('SMAIN.PRG;1',0xc000),('HEX.PRG;1',0x66000)]:
 f=next(x for x in v['files'] if x['path']==name);u.mem_write(base,im[f['lba']*2048:f['lba']*2048+f['size']])
held=0;waits=0;uploads=0
def word(addr):return int.from_bytes(u.mem_read(addr,2),'big')
def hook(uc,pc,size,data):
 global waits,uploads
 if pc not in (0x10060,0xc0f4,0x719dc):return
 sp=uc.reg_read(UC_M68K_REG_A7)
 if pc==0xc0f4:
  assert int.from_bytes(uc.mem_read(sp+4,4),'big')==14
  n=int.from_bytes(uc.mem_read(sp+8,4),'big');waits+=n
  uc.mem_write(0x7380,struct.pack('>H',(word(0x7380)+n)&65535))
 if pc==0x719dc:uploads+=1
 uc.reg_write(UC_M68K_REG_D0,held if pc==0x10060 else 0)
 uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
u.hook_add(UC_HOOK_CODE,hook)
def call(key,sp_delta=4):
 u.reg_write(UC_M68K_REG_SR,0x2000);u.reg_write(UC_M68K_REG_A7,0x90000)
 u.mem_write(0x90000,struct.pack('>I',0x81000)+b'ARGGUARD');u.mem_write(0x8ff00,b'STACKGUARD')
 u.emu_start(0xc000+d[key],0x81000,count=10000)
 assert u.reg_read(UC_M68K_REG_PC)==0x81000,key
 assert u.reg_read(UC_M68K_REG_A7)==0x90000+sp_delta,key
 assert bytes(u.mem_read(0x90004,8))==b'ARGGUARD'
 assert bytes(u.mem_read(0x8ff00,10))==b'STACKGUARD'
def frame(mask):
 u.mem_write(0x738a,bytes([mask]));u.reg_write(UC_M68K_REG_D0,0x12345678);u.reg_write(UC_M68K_REG_D1,0xabcdef01)
 call('frame');assert u.reg_read(UC_M68K_REG_D0)==0x12345678 and u.reg_read(UC_M68K_REG_D1)==0xabcdef01
cases=0
for button in (16,32):
 for direction in range(16):
  for delay in (0,1,4,8,30):
   u.mem_write(a,b'\1\0\0\0');frame(button|direction)
   for _ in range(delay):frame(direction)
   held=direction;call('poll');assert u.reg_read(UC_M68K_REG_D0)==button
   call('poll');assert u.reg_read(UC_M68K_REG_D0)==direction
   cases+=1
u.mem_write(a,b'\0\0\0\0');frame(32);assert bytes(u.mem_read(a+1,1))==b'\0'
u.mem_write(a,b'\1\0\0\0');u.mem_write(0x738c,b'\x20');frame(0);held=0;call('poll')
assert u.reg_read(UC_M68K_REG_D0)==32;u.mem_write(0x738c,b'\0')
# A held confirm used to enter this screen must not confirm a second time.
u.mem_write(a,b'\1\0\x20\0');frame(32);held=32;call('poll');assert u.reg_read(UC_M68K_REG_D0)==0
frame(0);frame(32);held=0;call('poll');assert u.reg_read(UC_M68K_REG_D0)==32
for active in (0,1):
 u.mem_write(a,bytes([active]));waits=0;call('pose_wait',-4);assert waits==(0 if active else 2)
for start in (0,65532):
 for elapsed in (0,2,9):
  for index in range(8):
   u.mem_write(a+4,struct.pack('>H',start));u.mem_write(0x7380,struct.pack('>H',(start+elapsed)&65535))
   u.reg_write(UC_M68K_REG_D6,index);waits=0;call('step_wait',-4);assert waits==max(0,index+1-elapsed)
for dy,expected in ((0,4),(1,8),(65535,8)):
 u.reg_write(UC_M68K_REG_D4,dy);u.reg_write(UC_M68K_REG_A2,0x80000);u.mem_write(0x80000,b'\5')
 call('steps');assert u.reg_read(UC_M68K_REG_D2)==expected and u.reg_read(UC_M68K_REG_D0)&65535==(5+dy)&65535
u.mem_write(a,b'\1');u.mem_write(a+6,b'\xff');uploads=0
for direction in (0,0,0,1,1,3,3):
 u.reg_write(UC_M68K_REG_D3,direction);call('direction')
assert uploads==3
u.mem_write(a,b'\0')
for _ in range(2):call('direction')
assert uploads==5
print(f'PASS: {cases} button/direction/delay cases; inactive and held-button guards; stack balance; 48 pacing/wrap cases; SMD 4/8 interpolation steps')
