from pathlib import Path
import json,struct,sys
R=Path(__file__).resolve().parents[2]; O=R/'reports/text-fixes-2026-11-21';O.mkdir(exist_ok=True)
def read(p):return json.loads((R/p).read_text('utf8'))
a=read('reports/text-audit-2026-11-21/audit-data.json')
for f in a['findings']:
 if f['id'] in ('F04','F07'):
  print(f['id'])
  for e in a['catalog']:
   if e['id'] in f['fields']:print(e['offset'],e['original'] if f['id']=='F04' else '',repr(e['text']))
print('relocation max',max(int(e['target'],16) for e in read('mega-drive/translation/relocations.json')))
from capstone import Cs,CS_ARCH_M68K,CS_MODE_BIG_ENDIAN,CS_MODE_M68K_000
cs=Cs(CS_ARCH_M68K,CS_MODE_BIG_ENDIAN|CS_MODE_M68K_000)
inv=read('sega-cd/analysis/disc-inventory.json');img=(R/'sega-cd/disc'/inv['image']).read_bytes();f=next(f for f in inv['files'] if f['path']=='SMAIN.PRG;1');b=img[f['lba']*2048:][:f['size']]
for target in [0x36d04,0x36cf2]:
 for p in range(0,len(b)-4,2):
  if int.from_bytes(b[p:p+4],'big')==target:
   print('Reference',hex(p),hex(target))
   for i in cs.disasm(b[p-40:p+150],0xc000+p-40):print(hex(i.address),i.mnemonic,i.op_str)
md=(R/'mega-drive/rom/original.gen').read_bytes()
for target in [0x4c2fe,0x4c2ee]:
 for p in range(0,0x39400,2):
  if int.from_bytes(md[p:p+4],'big')==target:
   print('shy reference',hex(p))
   for i in cs.disasm(md[p-20:p+90],p-20):print(hex(i.address),i.mnemonic,i.op_str)
print('MD shy table')
for p in range(0x4c2d0,0x4c320,4):
 ptr=int.from_bytes(md[p:p+4],'big')
 print(hex(p),hex(ptr),repr(md[ptr:ptr+80].split(b'\0')[0]))
