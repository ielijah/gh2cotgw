"""Render all 453 catalogue cards through their actual current game functions."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emulator import *
O=Path(__file__).resolve().parent;R=O.parents[1];D=O/'cards';D.mkdir(exist_ok=True)
v=json.loads((R/'sega-cd/analysis/disc-inventory.json').read_text('utf8'));im=(R/'sega-cd/build/genchou-hishi-ru-experimental.iso').read_bytes();f=next(f for f in v['files'] if f['path']=='INIT.PRG;1');init=im[f['lba']*2048:][:f['size']]
cat=json.loads((O/'catalog.json').read_text('utf8'));by_ptr={r['ptr']:r for r in cat if r['platform']=='CD' and r['kind']=='biography'}
e=Emulator(R/'sega-cd/build/playable-dub/game.cue');base=(O/'cd-catalog.state').read_bytes();out=[]
for group,count,func,table in [('men',342,0x68eae,0x16fba),('children',27,0x68fb4,0x17662),('women',84,0x690d2,0x17512)]:
 for i in range(count):
  s=bytearray(base);code=call(func,i,0,0,0)+WAIT
  wr_cd(s,0x7da00,code);struct.pack_into('<I',s,1016136,0x7da00);e.load(s);e.run(420)
  path=D/f'{group}-{i:03}.png';e.shot(path)
  ptr=int.from_bytes(init[table+i*4:table+i*4+4],'big');entry=by_ptr.get(ptr)
  out.append(dict(group=group,index=i,image='cards/'+path.name,bio_ptr=ptr,field_id=entry['id'] if entry else None,method='native_catalogue_card'))
  if i%30==0:print(group,i,flush=True);(O/'cards.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
e.close();(O/'cards.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('Captured',len(out),'matched',sum(bool(x['field_id']) for x in out),flush=True)
