"""Exercise actual native word wrapping and lower-portrait tile bounds."""
from pathlib import Path
import json, struct, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *
from text_encoding import encode
from single_letters import ALPHABET, code

r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'))
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
f=next(x for x in v['files'] if x['path']=='SMAIN.PRG;1')
b=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()[f['lba']*2048:][:f['size']]
d=m['text_compositor']['bottom_nameplate']
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
rev={code(ch):ch for ch in ALPHABET}
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,b);u.reg_write(UC_M68K_REG_SR,0x2700)

def cstr(a):return bytes(u.mem_read(a,64)).split(b'\0')[0]
def decode(s):
 out='';i=0
 while i<len(s):
  if s[i]>=128:out+=rev[s[i:i+2]];i+=2
  else:out+=chr(s[i]);i+=1
 return out
def call(fn,args):
 stack=struct.pack('>'+str(len(args)+1)+'I',0x81000,*args)+b'ARGGUARD'
 u.mem_write(0x90000,stack);u.reg_write(UC_M68K_REG_A7,0x90000)
 u.emu_start(fn,0x81000,count=200000)
 assert u.reg_read(UC_M68K_REG_PC)==0x81000,hex(u.reg_read(UC_M68K_REG_PC))
 assert u.reg_read(UC_M68K_REG_A7)==0x90004
 assert bytes(u.mem_read(0x90000,len(stack)))==stack

for name,expected in [('Ваньянь Фусин',['Ваньянь','Фусин']),('Вильгельм II',['Вильгельм','II']),
                      ('Хубилай-хан',['Хубилай-','хан']),('Притхвираджа',['Притхвирад','жа']),
                      ('Камэяма',['Камэяма','']),('Шиги-Хутуху',['Шиги-','Хутуху'])]:
 # Single-letter and packed-pair source representations must wrap identically.
 for raw in (b''.join(code(ch) if ch in ALPHABET else ch.encode('ascii') for ch in name), encode(name,pairs)):
  u.mem_write(0x80000,raw+b'\0SOURCEGUARD');u.mem_write(0x80200,b'\xa5'*64+b'OUTPUTGUARD')
  call(0xc000+d['format'],[0x80000,0x80200])
  lines=[decode(cstr(0x80200)),decode(cstr(0x80220))]
  assert lines==expected,(name,lines,expected)
  assert bytes(u.mem_read(0x80000,len(raw)+12))==raw+b'\0SOURCEGUARD'
  assert bytes(u.mem_read(0x80240,11))==b'OUTPUTGUARD'
  print('PASS wrap',name,lines)

from scenario_names import valid_offset
count=0
for e in m['applied']:
 if e['file']!='SMAIN.PRG;1' or not valid_offset(int(e['offset'],16)):continue
 raw=encode(e['ru'],pairs);u.mem_write(0x80000,raw+b'\0');u.mem_write(0x80200,b'\xa5'*64)
 call(0xc000+d['format'],[0x80000,0x80200])
 lines=[decode(cstr(0x80200)),decode(cstr(0x80220))]
 assert all(len(x)<=10 for x in lines),(e['ru'],lines)
 assert ''.join(lines).replace(' ','')==e['ru'].replace(' ',''),(e['ru'],lines)
 count+=1
print(f'PASS: {count} translated scenario names retain every non-space character in two ten-column rows')

ops=[];drawn=[];clears=[]
def hook(uc,pc,size,data):
 sp=uc.reg_read(UC_M68K_REG_A7)
 def arg(n):return int.from_bytes(uc.mem_read(sp+4+n*4,4),'big')
 def ret(value=0):
  uc.reg_write(UC_M68K_REG_D0,value);uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
 if pc==0xc0f4:
  cmd=arg(0)
  if cmd in (27,28):
   a=[arg(i) for i in range(7)];ops.append(a)
   if cmd==28:uc.mem_write(arg(6),b'\x12\x34'*20)
  ret()
 elif pc in (0x106e2,0x105ac,0x10600,0x1047c):
  if pc==0x1047c:uc.mem_write(0x59eac,struct.pack('>H',arg(0)))
  ret()
 elif pc==0x10af8:
  value=decode(cstr(arg(0)));drawn.append(value)
  x=int.from_bytes(uc.mem_read(0x59eac,2),'big')
  uc.mem_write(0x59eac,struct.pack('>H',x+len(value)));ret()
 elif pc==0x12058:clears.append([arg(i)&65535 for i in range(4)]);ret()
u.hook_add(UC_HOOK_CODE,hook)
for name in ('Ваньянь Фусин','Камэяма','Вильгельм II'):
 raw=encode(name,pairs);u.mem_write(0x80000,raw+b'\0')
 ops.clear();drawn.clear();clears.clear()
 call(0x13246,[2,0x80000])
 assert all(a[2]==4 and a[3] in (23,25) and a[4:6]==[10,2] for a in ops),ops
 assert len(drawn)==2 and all(len(x)<=10 for x in drawn),drawn
 call(0x131c4,[2])
 assert all(a[0]+a[2]<=14 for a in clears),clears
 assert bytes(u.mem_read(0x5d828,2))==b'\0\0'
 print('PASS lower nameplate',name,drawn)
