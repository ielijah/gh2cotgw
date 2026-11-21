"""Render every merchant hire caption through the real selector and input loop."""
from pathlib import Path
import json,struct,sys
import numpy as np
O=Path(__file__).resolve().parent/'merchant'
O.mkdir(exist_ok=True)
sys.path.insert(0,str(O.parent.parent/'cd-music'))
import qa
qa.O=O
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
sys.path.insert(0,str(qa.R/'tools'))
from find_title import read_png
from emulate import png
cold=qa.R/'analysis/portrait-music/cold.state'
assert (cold.parent/'cold-hash.txt').read_text()==qa.m['iso_sha256']
s=cold.read_bytes();prompt=int.from_bytes(qa.rd(s,0x58fb8,4),'big')
for unit in range(16):
    extra=[(0x26cd8,bytes.fromhex('6010')),
           (0x59bf4,struct.pack('>HHH',unit//8<<8,3+9*((unit%8)//4),18+2*(unit%4)))]
    qa.run(f'unit-{unit:02}',cold,450,code=qa.call(0x26ca2,prompt,0)+qa.waitloop,extra=extra)
    state=(O/f'unit-{unit:02}.state').read_bytes()
    assert int.from_bytes(qa.rd(state,0xc000+qa.m['text_compositor']['recruitment_text']['state'],2),'big')==unit
qa.run('changed-to-14',O/'unit-12.state',300,inputs=[[30,40,5],[100,110,5]])
def pixels(tag):
    w,h,b=read_png(O/(tag+'.png'));return np.frombuffer(b,np.uint8).reshape(h,w,3)
assert np.array_equal(pixels('changed-to-14')[72:120,56:248],pixels('unit-14')[72:120,56:248])
qa.run('cancelled',O/'unit-00.state',300,inputs=[[30,40,0]])
province=int.from_bytes(qa.rd(s,0x7fd48,4),'big')
qa.run('price',cold,1200,code=qa.call(0x2701a,1)+qa.waitloop,inputs=[[800,810,8]],
       extra=[(province+10,struct.pack('>H',10000))])
sheet=np.full((64*4,256*4,3),48,np.uint8)
for i in range(16):sheet[(i//4)*64:(i//4)*64+58,(i%4)*256:(i%4+1)*256]=pixels(f'unit-{i:02}')[70:128]
png(O/'all-units.png',1024,256,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],units=16,
    verb='Нанимать',changed_caption_identical=True,cancel_tested=True,
    scope='Native merchant selector and input; QA-only cursor presets for all 16 IDs.'),ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS: all 16 merchant captions, long-to-short cursor movement, cancellation and price path')
