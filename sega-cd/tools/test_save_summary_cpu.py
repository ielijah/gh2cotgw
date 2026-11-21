from pathlib import Path
import json,struct,sys
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from text_encoding import encode
from single_letters import code,ALPHABET
r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'))
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1')
im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,im[f['lba']*2048:][:f['size']]);u.reg_write(UC_M68K_REG_SR,0x2700)
d=m['text_compositor']['save_summary'];pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
rev={v:k for k,v in pairs.items()};rev.update({code(c):c for c in ALPHABET})
def decode(a):
 b=bytes(u.mem_read(a,100)).split(b'\0')[0];out='';i=0
 while i<len(b):
  if b[i]>=0xf0:out+=rev[b[i:i+2]];i+=2
  else:out+=chr(b[i]);i+=1
 return out
regs=[UC_M68K_REG_D2,UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_D5,UC_M68K_REG_D6,UC_M68K_REG_D7,UC_M68K_REG_A2,UC_M68K_REG_A3,UC_M68K_REG_A4,UC_M68K_REG_A5,UC_M68K_REG_A6]
def call(pc,args,end=0x81000):
 keep={reg:u.reg_read(reg) for reg in regs}
 stack=struct.pack('>'+str(len(args)+1)+'I',end,*args)+b'ARGGUARD'
 u.mem_write(0x90000,stack);u.reg_write(UC_M68K_REG_A7,0x90000)
 u.emu_start(pc,end,count=200000)
 assert u.reg_read(UC_M68K_REG_PC)==end,hex(u.reg_read(UC_M68K_REG_PC))
 assert u.reg_read(UC_M68K_REG_A7)==0x90004
 assert all(u.reg_read(reg)==value for reg,value in keep.items())
 assert bytes(u.mem_read(0x90000,len(stack)))==stack
from save_summary import SEASONS
count=0
for year in (1184,1229,9999):
 for season in range(4):
  for ruler in ('Темучин','Ваньянь Фусин'):
   name=encode(ruler,pairs)+b'\0'
   u.mem_write(0x7fd1e,bytes([0,season]));u.mem_write(0x7fd56,struct.pack('>H',year));u.mem_write(0x7fd48,struct.pack('>I',0x7eb14))
   u.mem_write(0x7e002,name)
   u.mem_write(0x634ac,bytes([0,0])+struct.pack('>H',year)+bytes([season])+name+bytes(38-5-len(name)))
   for fn,args in ((0x31ed8,[0x80000]),(0x307b2,[0x80000]),(0x3097e,[0x80000,0])):
    u.mem_write(0x7fffc,b'LEFT'+bytes([0xa5])*44+b'RIGHT')
    call(fn,args)
    assert decode(0x80003)==f'{year} г., {SEASONS[season]}\n'+ruler+(' ' if len(ruler)%2 else ''),decode(0x80003)
    assert bytes(u.mem_read(0x7fffc,4))==b'LEFT' and bytes(u.mem_read(0x8002c,5))==b'RIGHT'
    count+=1
# Exercise both native list seams, both pages, failed BRAM reads and exact args.
events=[];success=1;empty=False;unavailable=False
live=bytes(u.mem_read(0x7e000,0x1d60))
def hook(uc,pc,size,data):
 if pc not in (0xc0f4,0x11034,0x1047c,0x10af8):return
 if pc in (0x1047c,0x10af8) and not unavailable:return
 sp=uc.reg_read(UC_M68K_REG_A7)
 arg=lambda i:int.from_bytes(uc.mem_read(sp+4+i*4,4),'big')
 if pc==0xc0f4:
  assert arg(0)==0x2b and arg(2)==0x8c000
  assert arg(1)==int.from_bytes(u.mem_read(0x598a6+slot*4,4),'big')
  u.mem_write(0x8dd56,struct.pack('>H',1184));u.mem_write(0x8dd1f,bytes([season]))
  result=success
 elif pc in (0x1047c,0x10af8):
  if pc==0x1047c:assert (arg(0),arg(1))==(17+(slot>=9),8+2*(slot%9))
  else:assert decode(arg(0))=='Отсутствует'
  events.append(pc);result=0
 else:
  if unavailable:assert (decode(arg(0)),arg(1))==('%d',slot+1)
  elif empty:assert (decode(arg(0)).rstrip(),arg(1))==('%1d пусто',slot+1)
  elif success: assert (decode(arg(0)),arg(1),decode(arg(2)),arg(3))==('%d %s %4d',slot+1,SEASONS[season],1184)
  else:assert (decode(arg(0)),arg(1))==('%d ----',slot+1)
  events.append(pc);result=0
 for reg in (UC_M68K_REG_D1,UC_M68K_REG_A0,UC_M68K_REG_A1):uc.reg_write(reg,0x12345678)
 uc.reg_write(UC_M68K_REG_D0,result);uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
u.hook_add(UC_HOOK_CODE,hook)
for slot in range(15):
 for season in range(4):
  for success in (0,1):
   for start,end in ((0x31916,0x31928),(0x319e6,0x31a20)):
    u.reg_write(UC_M68K_REG_D2,slot);u.reg_write(UC_M68K_REG_A7,0x90000)
    keep={reg:u.reg_read(reg) for reg in regs};events.clear()
    u.emu_start(start,end,count=10000)
    assert u.reg_read(UC_M68K_REG_PC)==end and u.reg_read(UC_M68K_REG_A7)==0x90000
    assert events==[0x11034] and all(u.reg_read(reg)==value for reg,value in keep.items())
    assert bytes(u.mem_read(0x7e000,0x1d60))==live
    count+=1
empty=True
for slot in range(15):
 u.reg_write(UC_M68K_REG_D2,slot);u.reg_write(UC_M68K_REG_A2,0x11034);u.reg_write(UC_M68K_REG_A7,0x90000);events.clear()
 u.emu_start(0x31968,0x31928,count=10000)
 assert u.reg_read(UC_M68K_REG_PC)==0x31928 and u.reg_read(UC_M68K_REG_A7)==0x90000
 assert events==[0x11034]
 count+=1
unavailable=True
for slot in range(15):
 u.reg_write(UC_M68K_REG_D2,slot);u.reg_write(UC_M68K_REG_D3,slot%9);u.reg_write(UC_M68K_REG_A2,0x11034);u.reg_write(UC_M68K_REG_A7,0x90000);events.clear()
 u.emu_start(0x3198c,0x3199c,count=10000)
 assert events==[0x11034,0x1047c,0x10af8] and u.reg_read(UC_M68K_REG_A7)==0x90000
 assert len(f'{slot+1} Отсутствует')<=d['list_columns']
 for season in SEASONS:assert len(f'{slot+1} {season} 9999')<=d['list_columns']
 count+=1
u.mem_write(0x5c6b2,struct.pack('>H',0x400))
call(0x106e2,[d['glyph_first'],d['glyph_last']])
used=set()
for row in range(9):
 for pair in range(6):
  first=int.from_bytes(u.mem_read(0x5a11e,2),'big');tiles=set(range(first,first+4))
  assert not tiles&used and min(tiles)>=0x400+60*2 and max(tiles)<0x400+176*2
  used|=tiles;call(0x107aa,[4])
assert len(used)==216
print(f'PASS: {count} native save-caption/list cases; three formatters, all seasons, both lists/pages, empty/unavailable slots, BRAM failures, widths, buffers/registers/stack and unchanged live game')
