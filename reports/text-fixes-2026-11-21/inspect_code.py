from pathlib import Path
import sys,json,struct
from capstone import *
R=Path(__file__).resolve().parents[2]
cs=Cs(CS_ARCH_M68K,CS_MODE_BIG_ENDIAN|CS_MODE_M68K_000)
pl=sys.argv[1]
if pl in ('cd','init'):
 v=json.loads((R/'sega-cd/analysis/disc-inventory.json').read_text('utf8'));im=(R/'sega-cd/disc'/v['image']).read_bytes();f=next(f for f in v['files'] if f['path']==('INIT.PRG;1' if pl=='init' else 'SMAIN.PRG;1'));b=im[f['lba']*2048:][:f['size']];load=0x66000 if pl=='init' else 0xc000
else:b=(R/'mega-drive/rom/original.gen').read_bytes();load=0
if sys.argv[2]=='bsr':
 target=int(sys.argv[3],16)
 for p in range(0,len(b)-4,2):
  if b[p]!=0x61:continue
  disp=int.from_bytes(b[p+2:p+4],'big',signed=True) if b[p+1]==0 else int.from_bytes(b[p+1:p+2],'big',signed=True)
  if p+load+2+disp==target:
   for i in cs.disasm(b[p-12:p+26],p+load-12):print(hex(i.address),i.mnemonic,i.op_str)
elif sys.argv[2]=='refs':
 target=int(sys.argv[3],16)
 for i in range(0,len(b)-3,2):
  if int.from_bytes(b[i:i+4],'big')==target: print(hex(i),hex(i+load))
elif sys.argv[2]=='str':
 for p in range(int(sys.argv[3],16),int(sys.argv[4],16),4):
  a=int.from_bytes(b[p-load:p-load+4],'big');print(hex(p),hex(a),repr(b[a-load:a-load+100].split(b'\0')[0]))
else:
 start,end=int(sys.argv[2],16),int(sys.argv[3],16)
 for i in cs.disasm(b[start-load:end-load],start):print(f'{i.address:06X}',i.bytes.hex(),i.mnemonic,i.op_str)
