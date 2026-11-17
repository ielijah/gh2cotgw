"""Render all 16 native recruitment selections and the composed army questions."""
from pathlib import Path
import sys,json,struct
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'))
import qa
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
sys.path.insert(0,str(qa.R/'tools'))
from find_title import read_png
from emulate import png
qa.O=Path(__file__).resolve().parent
O=qa.O
assert (O/'cold-hash.txt').read_text()==qa.m['iso_sha256']
cold=O/'cold.state'
s=cold.read_bytes();prompt=int.from_bytes(qa.rd(s,0x58db6,4),'big')
report={}
for unit in range(16):
    # Test fixture: retain the preset cursor when the native selector opens.
    # Only the test Save State is modified; all menu rendering stays native.
    x=4+8*((unit%8)//4);y=18+2*(unit%4)
    extra=[(0x24808,bytes.fromhex('6016')),(0x59bc4,struct.pack('>HHH',unit//8<<8,x,y))]
    report[str(unit)]=qa.run(f'unit-{unit:02}',cold,600,code=qa.call(0x24794,prompt,0)+qa.waitloop,extra=extra)
    state=(O/f'unit-{unit:02}.state').read_bytes()
    assert int.from_bytes(qa.rd(state,0xc000+qa.m['text_compositor']['recruitment_text']['state'],2),'big')==unit
# Native cursor movement must clear a previous, much longer caption completely.
qa.run('changed-to-14',O/'unit-12.state',300,inputs=[[30,40,5],[100,110,5]])
box=(56,72,248,120)
def pixels(tag):
    w,h,b=read_png(O/(tag+'.png'));return np.frombuffer(b,np.uint8).reshape(h,w,3)
assert np.array_equal(pixels('changed-to-14')[72:120,56:248],pixels('unit-14')[72:120,56:248])
qa.run('cancelled',O/'unit-00.state',300,inputs=[[30,40,0]])
records=qa.m['text_compositor']['relocated_texts']
def address(off):return 0xc000+next(e['storage_offset'] for e in records if e['file']=='SMAIN.PRG;1' and e['offset']==off)
for off,tag in [('28798','add-question'),('28786','dismiss-question')]:
    code=qa.call(0x11ac6,address('28814'))+qa.call(0x11ade,address(off))+qa.call(0x11ade,address('2880E'))+qa.call(0x1a74a,0x59ec8)+qa.waitloop
    qa.run(tag,cold,300,code=code)
qa.run('workers-no-period',cold,300,code=qa.call(0x21df6,1)+qa.waitloop)
# Follow the real recruitment path into the price/quantity prompt.
qa.run('price-light',cold,1200,code=qa.call(0x25524)+qa.waitloop,inputs=[[700,710,8]])
name=0xc000+qa.m['text_compositor']['recruitment_text']['records'][12]['name_offset']
code=qa.call(0x11ac6,name)+qa.call(0x11ade,address('2876E'))+qa.call(0x11af4,500)+qa.call(0x11ade,address('28766'))+qa.call(0x1a74a,0x59ec8)+qa.waitloop
qa.run('price-full-name',cold,300,code=code)
sheet=np.full((64*4,256*4,3),48,np.uint8)
for i in range(16):
    x=(i%4)*256;y=(i//4)*64
    sheet[y:y+58,x:x+256]=pixels(f'unit-{i:02}')[70:128]
png(O/'all-units.png',1024,256,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],checks=report,changed_caption_identical=True,scope='Native selector for all 16 IDs; test states preset its cursor; native composed questions and price path'),indent=2)+'\n')
print('PASS: all 16 selections, long-to-short replacement, composed questions and price screenshots')
