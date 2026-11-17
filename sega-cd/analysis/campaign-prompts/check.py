"""Render revised campaign questions through their production native UI calls."""
from pathlib import Path
import sys,json,struct
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
sys.path.insert(0,str(qa.R/'tools'))
from find_title import read_png
from emulate import png
qa.O=Path(__file__).resolve().parent;O=qa.O
m=qa.m;iv=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'));im=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
payload={f['path']:im[f['lba']*2048:][:f['size']] for f in iv['files']}
ptr=lambda file,off:int.from_bytes(payload[file][off:off+4],'big')
cold=O/'cold.state'
qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
(O/'cold-hash.txt').write_text(m['iso_sha256'])
for tag,off in [('other-battles',0x10b8),('legion-battles',0x10d6)]:
 # Same speech draw and yes/no entry as INIT 670B6/670D4.
 qa.run(tag,cold,300,code=qa.call(0x130aa,ptr('INIT.PRG;1',off))+qa.call(0x11a92)+qa.waitloop)
qa.run('gold',cold,300,code=qa.call(0x2d362,0,1,500)+qa.waitloop)
qa.run('provisions',cold,300,code=qa.call(0x2d40c,0,1,2000)+qa.waitloop)
province=int.from_bytes(qa.rd(cold.read_bytes(),0x7fd48,4),'big')
qa.run('ok',cold,300,code=qa.call(0x2d498,province)+qa.waitloop)
fn=ptr('SMAIN.PRG;1',0x21b24);assert fn==0x17436
qa.run('march',cold,300,code=qa.call(fn,ptr('SMAIN.PRG;1',0x21b1e))+qa.waitloop)
def pixels(tag):
 w,h,b=read_png(O/(tag+'.png'));return np.frombuffer(b,np.uint8).reshape(h,w,3)
views=['other-battles','legion-battles','ok','gold','provisions','march']
sheet=np.concatenate([np.concatenate([pixels(t) for t in views[i:i+3]],axis=1) for i in (0,3)],axis=0)
png(O/'review.png',768,448,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],screens=views,scope='Cold production CUE; native campaign supply and commander dialogs; startup draw/yes-no calls use relocated INIT pointers; march uses its exact patched call target'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: six revised prompt screenshots')
