"""BRAM directory error/count boundaries and the real low-space composer."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
from text_encoding import encode
R=Path(__file__).resolve().parents[1]
m=json.loads((R/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['save_summary']
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'));f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1')
b=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()[f['lba']*2048:][:f['size']]
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,b);u.reg_write(UC_M68K_REG_SR,0x2700)
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()};rev={v:k for k,v in pairs.items()}
def word(p):return int.from_bytes(u.mem_read(p,4),'big')
def decode(p):
 raw=bytes(u.mem_read(p,256)).split(b'\0')[0];t='';i=0
 while i<len(raw):
  if raw[i]>=0xf0:t+=rev[raw[i:i+2]];i+=2
  else:t+=chr(raw[i]);i+=1
 return '\n'.join(s.rstrip() for s in t.splitlines())
seen=[];captured=[]
def hook(uc,pc,size,data):
 if pc not in (0xc0f4,0x13068):return
 sp=u.reg_read(UC_M68K_REG_A7)
 if pc==0xc0f4:
  args=[word(sp+4+i*4) for i in range(5)]
  assert args[0]==0x2f and args[-1]==0x8c000
  seen.append(args)
 else:captured.append(decode(word(sp+8)))
 u.reg_write(UC_M68K_REG_D0,1)
 u.reg_write(UC_M68K_REG_A7,sp+4);u.reg_write(UC_M68K_REG_PC,word(sp))
u.hook_add(UC_HOOK_CODE,hook)
def call(pc,*args):
 stack=struct.pack('>'+str(len(args)+1)+'I',0x81000,*args)+b'GUARD'
 u.mem_write(0x90000,stack);u.reg_write(UC_M68K_REG_A7,0x90000)
 regs=[UC_M68K_REG_D2+i for i in range(6)]+[UC_M68K_REG_A2+i for i in range(5)]
 keep={r:u.reg_read(r) for r in regs};u.emu_start(pc,0x81000,count=100000)
 assert u.reg_read(UC_M68K_REG_PC)==0x81000 and u.reg_read(UC_M68K_REG_A7)==0x90004
 assert all(u.reg_read(r)==val for r,val in keep.items())
 assert bytes(u.mem_read(0x90000,len(stack)))==stack
for count in (0xffff,0,1,5,10):
 seen.clear();u.mem_write(0x8bffc,b'LEFT');u.mem_write(0x8c000,b'\0'*2048)
 call(0x30d48,count)
 expected=0 if count==0xffff else count
 assert u.reg_read(UC_M68K_REG_D0)&0xffff==expected
 assert seen[0][3]==expected
 assert bytes(u.mem_read(0x8bffc,4))==b'LEFT'
 assert bytes(u.mem_read(0x8c000+16*expected,1))==b'\xff'
for count in (0,1,5):
 for available in (0,1,118):
  u.reg_write(UC_M68K_REG_D3,count);u.reg_write(UC_M68K_REG_D4,available);captured.clear()
  call(0xc000+d['memory_prompt'])
  expected=('Нет записей' if not count else 'Что удалить?')+f'\nНужно {119-available} блоков'
  assert captured==[expected],captured
  assert all(len(s)<=22 for s in expected.splitlines())
print('PASS: missing BRAM directory, zero/1/5/10 records, nine low-space prompts; exact counts, two-line bounds, stack/register/memory guards')
