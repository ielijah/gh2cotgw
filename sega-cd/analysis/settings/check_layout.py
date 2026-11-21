"""Save-list palette coverage and portrait-button surround on the built CUE."""
from pathlib import Path
import json,struct,sys
import numpy as np
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'analysis/cd-music'));import qa
sys.path.insert(0,str(R.parent/'mega-drive/tools'))
sys.path.insert(0,str(R/'tools'))
from find_title import read_png
from emulate import png
from koei_decode import decode
from harem_options import portrait_icon

F=Path(__file__).resolve().parent/'final'
assert (F/'cold-hash.txt').read_text()==qa.m['iso_sha256'], 'Run check.py on this build first'
qa.O=F/'layout';O=qa.O;O.mkdir(exist_ok=True)
def run(tag,state,frames=200,**kw):
 return qa.run(tag,state,frames,cart_size='128k',**kw)
def pixels(path):
 w,h,b=read_png(path);return np.frombuffer(b,np.uint8).reshape(h,w,3)
def tile_pixels(raw):
 return np.array([[(raw[(y//8*4+x//8)*32+y%8*4+x%8//2]>>(4 if x%2==0 else 0))&15 for x in range(32)] for y in range(16)])

# The native heart button supplies the reference frame and inset palette.
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
source=(R/'disc'/v['image']).read_bytes();f=next(f for f in v['files'] if f['path']=='GH2GRP.DAT;1')
bank=source[f['lba']*2048:][:f['size']]
pointer=struct.unpack_from('>I',bank,0x939c+0x60*4)[0]
native=tile_pixels(decode(bank[pointer-0xb2800:])[0]);custom=tile_pixels(portrait_icon())
surround=np.ones((16,32),dtype=bool);surround[3:13,8:25]=False
assert np.array_equal(native[surround],custom[surround])
run('menu-last',F/'menu.state',650,inputs=[[30+i*65,33+i*65,5] for i in range(7)])
run('menu-last-cancel',O/'menu-last.state',inputs=[[30,40,0]])
assert np.array_equal(pixels(O/'menu-last-cancel.png')[168:184,200:232],pixels(F/'menu-cancel.png')[168:184,200:232])

def check_glyphs(state):
 words=np.frombuffer(qa.rd(state,0x7d900,14*9*4),'>u2')&0x7ff
 used=words[words!=0]
 assert len(set(used.tolist()))==len(used),'Cyclic glyph allocation overwrote an earlier row'
 base=int.from_bytes(qa.rd(state,0x5c6b2,2),'big')
 assert min(used)>=base+60*2 and max(used)<base+176*2

# Full unavailable labels consume more glyphs than the dates. Check the real
# mixed list as well as the second page's longest two-digit label.
run('unavailable-page-2',F/'saved-list.state',400,inputs=[[30,40,1]])
run('unavailable-slot-15',O/'unavailable-page-2.state',500,
 inputs=[[30+i*70,33+i*70,5] for i in range(5)])
for tag,state in [('mixed',F/'saved-list.state'),('unavailable',O/'unavailable-slot-15.state')]:
 run(tag+'-glyphs',state,100,code=qa.call(0xc0f4,0x1c,0,15,8,14,18,0x7d900)+qa.waitloop)
 check_glyphs((O/(tag+'-glyphs.state')).read_bytes())

# Worst first page: nine full unavailable labels. Exercise the allocator
# boundary and verify every visible portrait/name remains pixel-identical.
run('all-unavailable',F/'save-finished.state',700,
 code=qa.call(0x31a58,15,1,0)+qa.waitloop,
 extra=[(0x598a6,struct.pack('>I',0x7dc00)*15),(0x7dc00,b'QA_MISSING!\0')])
run('all-unavailable-glyphs',O/'all-unavailable.state',100,
 code=qa.call(0xc0f4,0x1c,0,15,8,14,18,0x7d900)+qa.waitloop)
check_glyphs((O/'all-unavailable-glyphs.state').read_bytes())
assert np.array_equal(pixels(O/'all-unavailable.png')[:216,:112],pixels(F/'save-finished.png')[:216,:112])

# Use the real saved BRAM record created by check.py. Alias the fifteen
# filename pointers ONLY in this emulator fixture to exercise both pages
# without requiring a full external cartridge. Production pointers are intact.
saved=(F/'save-finished.state').read_bytes()
fileptr=qa.rd(saved,0x598a6,4)
run('page-1-row-1',F/'save-finished.state',700,
 code=qa.call(0x31a58,15,1,15)+qa.waitloop,extra=[(0x598a6,fileptr*15)])
live=qa.rd(saved,0x7e000,0x1d5c)
checks=[]
for page,count in ((1,9),(2,6)):
 if page==2:
  run('page-2-row-1',O/'page-1-row-9.state',400,inputs=[[30,40,1]])
 for row in range(count):
  tag=f'page-{page}-row-{row+1}'
  if row:run(tag,O/f'page-{page}-row-{row}.state',inputs=[[30,33,5]])
  # Read both tile rows of every visible entry through the native VDP API.
  probe=tag+'-palette'
  run(probe,O/(tag+'.state'),100,
   code=qa.call(0xc0f4,0x1c,0,15,8,14,18,0x7d900)+qa.waitloop)
  state=(O/(probe+'.state')).read_bytes()
  check_glyphs(state)
  words=np.frombuffer(qa.rd(state,0x7d900,14*9*4),'>u2').reshape(9,2,14)
  for n in range(count):
   assert np.all((words[n]>>13&3)==(2 if n==row else 0)),(page,row,n,words[n].tolist())
  if page==2:assert np.all(words[6:]==0x8000),'Stale text below the shorter second page'
  assert qa.rd(state,0x7e000,0x1d5c)==live
  checks.append(dict(page=page,slot=(page-1)*9+row+1,selected_columns=14))
 # Returning the cursor to its initial row must restore every prior pixel.
 run(f'page-{page}-return',O/f'page-{page}-row-{count}.state',400,inputs=[[30,33,5]])
 assert np.array_equal(pixels(O/f'page-{page}-return.png'),pixels(O/f'page-{page}-row-1.png'))

views=[F/'menu.png',O/'menu-last.png',F/'saved-list.png',F/'overwritten-list.png',O/'page-1-row-9.png',O/'page-2-row-6.png',O/'unavailable-page-2.png',O/'unavailable-slot-15.png']
sheet=np.concatenate([np.concatenate([pixels(p) for p in views[i:i+4]],axis=1) for i in range(0,8,4)],axis=0)
png(O/'review.png',1024,448,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],checks=checks,
 icon='Native heart-button surround and dark inset match exactly; selected icon closes cleanly',
 slot_layout='Season first, capitalized, single space before year; unpadded number; 14 green columns',
 scope='Real CUE and saved BRAM record; filename aliases in isolated QA state for all fifteen slots; original files untouched'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: all fifteen complete selected rows, both pages, palette restoration, icon border and close')
