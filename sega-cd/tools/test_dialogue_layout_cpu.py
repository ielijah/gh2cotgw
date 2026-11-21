"""Run paging, real nameplate geometry and screenshot compositions on 68000."""
from pathlib import Path
import json, struct, sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from text_encoding import encode, encode_stream
from single_letters import code, ALPHABET
r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'))
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:f['lba']*2048+m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
d=m['text_compositor']['dialogue_layout'];pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
rev={v:k for k,v in pairs.items()};rev.update({code(ch):ch for ch in ALPHABET})
entries={(e['file'],int(e['offset'],16)):e for e in m['applied']+m['text_compositor']['relocated_texts']}
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,files['SMAIN.PRG;1']);u.mem_write(0x66000,files['HEX.PRG;1'])
u.reg_write(UC_M68K_REG_SR,0x2700)
def cstr(a):return bytes(u.mem_read(a,512)).split(b'\0')[0]
def decode(raw):
 out='';i=0
 while i<len(raw):
  if raw[i]>=0xf0:out+=rev[raw[i:i+2]];i+=2
  else:out+=chr(raw[i]);i+=1
 return out
def raw(off,file='SMAIN.PRG;1'):
 e=entries[file,off];a=0xc000+e['storage_offset'] if 'storage_offset' in e else (0xc000 if file.startswith('SMAIN') else 0x66000)+off
 if 'overlay_storage_offset' in e:a=0x66000+int(e['overlay_storage_offset'],16)
 return cstr(a)
def call(fn,args):
 stack=struct.pack('>'+str(len(args)+1)+'I',0x81000,*args)+b'ARGGUARD'
 u.mem_write(0x90000,stack);u.mem_write(0x8f800,b'STACKGUARD');u.reg_write(UC_M68K_REG_A7,0x90000)
 u.emu_start(fn,0x81000,count=200000)
 assert u.reg_read(UC_M68K_REG_PC)==0x81000 and u.reg_read(UC_M68K_REG_A7)==0x90004
 assert bytes(u.mem_read(0x90000,len(stack)))==stack
 assert bytes(u.mem_read(0x8f800,10))==b'STACKGUARD'
pages=[];waits=[];ops=[];clears=[];mode='pages'
def hook(uc,pc,size,data):
 sp=uc.reg_read(UC_M68K_REG_A7)
 def arg(n):return int.from_bytes(uc.mem_read(sp+4+4*n,4),'big')
 def ret(value=0):
  uc.reg_write(UC_M68K_REG_D0,value);uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
 if mode=='pages':
  if pc==0xc000+d['speech_native']:
   assert (arg(0),arg(1))==(7,9);pages.append(cstr(arg(2)));ret()
  elif pc==0x12e7a:waits.append(arg(0));ret()
 elif mode=='frames':
  if pc==0xc0f4:
   assert arg(0)==27
   w,h=arg(4),arg(5);p=arg(6)
   ops.append((w,h,bytes(uc.mem_read(p,2*w*h))))
   ret()
 elif mode=='plates':
  if pc==0xc0f4:
   cmd=arg(0)&0xffff
   if cmd in (27,28):
    args=[arg(i)&0xffff for i in range(6)]+[arg(6)];ops.append(args)
    if cmd==28:uc.mem_write(arg(6),b'\x12\x34'*28)
   ret()
  elif pc in (0x106e2,0x105ac,0x10600,0x1047c):
   if pc==0x1047c:uc.mem_write(0x59eac,struct.pack('>H',arg(0)&0xffff))
   ret()
  elif pc==0x10af8:
   value=cstr(arg(0));uc.mem_write(0x59eac,struct.pack('>H',4+len(decode(value))));ret()
  elif pc==0x12058:clears.append((arg(0)&0xffff,arg(2)&0xffff));ret()
u.hook_add(UC_HOOK_CODE,hook)
cases=[]
def add(name,parts):cases.append((name,b''.join(parts)))
long=encode('Ваньянь Фусин',pairs)
add('marriage',[raw(0x29a10),long,raw(0x299fe)])
add('captives-challenge',[long,raw(0x29a2e)])
add('recruit',[raw(0x29cd4),long,raw(0x29cbc)])
for female in (False,True):
 add('birth-'+str(female),[long,raw(0x270a4),raw(0x277fc),raw(0x277f8 if female else 0x277f4),raw(0x277ee),long,raw(0x277e0)])
 add('maternal-death-'+str(female),[long,raw(0x270a4),raw(0x277dc if female else 0x277d8),raw(0x277ce),long,raw(0x277c0)])
add('name-praise',[raw(0x277bc),long,raw(0x277a8)])
for off in (0x120a2,0x120dc):
 assert int.from_bytes(files['SMAIN.PRG;1'][off:off+4],'big')==0x57f7b
 assert decode(cstr(0x57f7b)).startswith('Сами назовёте')
add('death',[b'10:',encode('Кинай',pairs),raw(0x278fe),long,raw(0x278f0)])
for n in (0,1,1071,9999):
 for suffix in (0x2894c,0x289f0):add('price',[raw(0x28954),str(n).encode(),raw(suffix),raw(0x268c0)])
for lines in range(1,9):add('pages-'+str(lines),[b'\n'.join(code('Я')*22 for _ in range(lines))])
for name,value in cases:
 pages.clear();waits.clear();u.mem_write(0x80000,value+b'\0SOURCEGUARD')
 keep={UC_M68K_REG_D2:123,UC_M68K_REG_D3:456,UC_M68K_REG_A2:0x81100,UC_M68K_REG_A3:0x81200,UC_M68K_REG_A6:0x91300}
 for reg,val in keep.items():u.reg_write(reg,val)
 call(0x12ee0,[7,9,0x80000])
 assert b'\n'.join(pages)==value.rstrip(b'\n'),(name,pages,value)
 assert all(len(p.split(b'\n'))<=2 and all(len(t)<=22 for t in decode(p).split('\n')) for p in pages),(name,[decode(p) for p in pages])
 assert waits==[2]*(len(pages)-1)
 assert all(u.reg_read(reg)==val for reg,val in keep.items())
 assert bytes(u.mem_read(0x80000,len(value)+12))==value+b'\0SOURCEGUARD'
mode='plates'
bg=0xc000+d['backgrounds'];u.mem_write(bg-4,b'LEFT');u.mem_write(bg+168,b'RGHT')
for slot in range(2):
 for n in (1,10,11,12,13,14,15,22):
  ops.clear();clears.clear();u.mem_write(0x5d824,bytes(6));u.mem_write(0x80000,code('Я')*n+b'\0')
  call(0x13246,[slot,0x80000])
  assert len(ops)==2 and all(o[4:6]==[14,2] for o in ops),ops
  assert ops[0][6]==bg+slot*56
  assert all(0<=width<=14 and 4<=x<=18 for x,width in clears),clears
  call(0x131c4,[slot]);assert ops[-1][4:6]==[14,2] and ops[-1][6]==bg+slot*56
  assert clears[-1]==(2,16),'Removal must clear the icon and the whole expanded text plane'
  assert bytes(u.mem_read(bg-4,4))==b'LEFT' and bytes(u.mem_read(bg+168,4))==b'RGHT'
# Battle text is composed separately from portrait bubbles.
for n in range(1,6):
 s=decode(raw(0x13b68,'HEX.PRG;1')+raw(0x13b5c,'HEX.PRG;1')+str(n).encode()+raw(0x13b46,'HEX.PRG;1'))
 assert s.rstrip()==f'Защита {n}\nОтход к соседям.'
for suffix in (0x14304,0x13b30):
 s=decode(long+raw(suffix,'HEX.PRG;1'));assert len(s.splitlines())==(3 if suffix==0x14304 else 2) and max(map(len,s.splitlines()))<=22
assert int.from_bytes(files['HEX.PRG;1'][0xf92:0xf94],'big')-2==22
main=files['SMAIN.PRG;1']
first,last=struct.unpack_from('>HH',main,0x489de)
footer_first=int.from_bytes(main[0xec4c:0xec4e],'big')
footer_last=int.from_bytes(main[0xec48:0xec4a],'big')
assert last<footer_first and footer_last-footer_first+1>=3+14
assert (first,last,footer_first,footer_last)==(26,39,40,57)
print(f'PASS: {len(cases)} actual 68000 speech sequences; 16 ruler/advisor nameplate draw/restore cases; stack/source/buffer guards, full 14-column names and battle composition')
# Expanded native border stack: every existing size plus the 20x20 roster.
mode='frames'
for descriptor in range(14):
 ops.clear();call(0x14aa2,[0,0,descriptor])
 w,h=struct.unpack_from('>HH',main,0x499b4+4*descriptor)
 assert len(ops)==1 and ops[0][:2]==(w,h)
 words=struct.unpack('>'+str(w*h)+'H',ops[0][2])
 assert (words[0],words[w-1],words[-w],words[-1])==(0x8024,0x8026,0x8029,0x802b)
u.mem_write(0x559bc,struct.pack('>H',20));ops.clear();call(0x14aa2,[10,7,2])
assert ops[0][:2]==(20,20) and len(ops[0][2])==800
words=struct.unpack('>400H',ops[0][2])
assert words[0:20]==(0x8024,)+(0x8025,)*18+(0x8026,)
assert words[-20:]==(0x8029,)+(0x802a,)*18+(0x802b,)
for row in range(1,19):assert words[row*20:(row+1)*20]==(0x8027,)+(0x8000,)*18+(0x8028,)
u.mem_write(0x559bc,struct.pack('>H',16));mode='plates'
print('PASS: 14 native frame dimensions and 20x20 roster border; stack and register guards intact')
# The compact speed dialogue opens with the current selection. Other menus
# retain their native zero-index default and the dirty-item sentinel.
for menu in range(32):
 for setting in range(4):
  u.mem_write(0x7fd58,bytes([0x27,0xa0|setting]))
  u.reg_write(UC_M68K_REG_D2,0xdead0000);u.reg_write(UC_M68K_REG_D3,menu)
  for reg,val in ((UC_M68K_REG_D4,8),(UC_M68K_REG_D5,25),(UC_M68K_REG_D6,25),(UC_M68K_REG_D7,8)):u.reg_write(reg,val)
  u.reg_write(UC_M68K_REG_A6,0x92000);u.reg_write(UC_M68K_REG_A7,0x90000)
  u.mem_write(0x91ffe,b'\x04')
  u.emu_start(0x1b8e2,0x1b8ea,count=1000)
  assert u.reg_read(UC_M68K_REG_PC)==0x1b8ea
  assert u.reg_read(UC_M68K_REG_D2)==(setting if menu==25 else 0)
  assert bytes(u.mem_read(0x91ffd,1))==b'\xff' and u.reg_read(UC_M68K_REG_A7)==0x90000
  assert u.reg_read(UC_M68K_REG_D4)==8+2*(setting if menu==25 else 0)
  u.emu_start(0x1b918,0x1b946,count=1000)
  assert u.reg_read(UC_M68K_REG_D2)==(setting if menu==25 else 0)
print('PASS: 128 native menu initial-selection cases; current speed and unchanged defaults elsewhere')
