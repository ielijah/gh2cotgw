"""Native settings and save/read/overwrite UI QA on the production CUE."""
from pathlib import Path
import sys,json,struct
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
sys.path.insert(0,str(qa.R/'tools'))
from find_title import read_png
from emulate import png
from single_letters import code,ALPHABET
qa.O=Path(__file__).resolve().parent/'final';O=qa.O;O.mkdir(exist_ok=True)
rev={bytes.fromhex(v):k for k,v in qa.m['paired_glyphs'].items()};rev.update({code(c):c for c in ALPHABET})
def decode(b):
 b=b.split(b'\0')[0];out='';i=0
 while i<len(b):
  if b[i]>=0xf0:out+=rev[b[i:i+2]];i+=2
  else:out+=chr(b[i]);i+=1
 return out

def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def text(tag):return decode(mem(tag,0x59ec8,100))
def pixels(tag):
 w,h,b=read_png(O/(tag+'.png'));return np.frombuffer(b,np.uint8).reshape(h,w,3)
def run(tag,source='cold',frames=300,**kw):
 return qa.run(tag,None if source is None else O/(source+'.state'),frames,**kw)
run('cold',None,38000,inputs=json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
(O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
flags=mem('cold',0x7fd58,2)
for tag,fn,mask,title in [('other',0x31dd8,8,'Чужие бои'),('legion',0x31dec,16,'Битвы легионов'),('ordo',0x31e00,32,'Ордо'),('cards',0xc000+qa.m['text_compositor']['harem_options']['handler'],64,'Новые карточки')]:
 for enabled in (False,True):
  bit=not enabled if tag=='cards' else enabled;value=(flags[0]&~mask)|(mask if bit else 0)
  name=tag+('-on' if enabled else '-off')
  run(name,code=qa.call(fn)+qa.waitloop,extra=[(0x7fd58,bytes([value,flags[1]]))])
  assert text(name).split('\n')[0].rstrip()==title+(': Вкл' if enabled else ': Выкл'),text(name)
run('menu',frames=400,code=qa.call(0x32384)+qa.waitloop)
run('menu-cancel','menu',inputs=[[30,40,0]])
run('menu-other','menu',frames=600,inputs=[[30,33,5],[100,103,5],[170,180,8]])
assert text('menu-other').startswith('Чужие бои:'),text('menu-other')
assert np.array_equal(pixels('menu-other')[168:184,200:232],pixels('menu-cancel')[168:184,200:232])
run('menu-reopened','menu-cancel',400,code=qa.call(0x32384)+qa.waitloop)
assert np.array_equal(pixels('menu')[168:184,200:232],pixels('menu-reopened')[168:184,200:232])
for i in range(4):
 run('speed-'+str(i),code=qa.call(0x31e14)+qa.waitloop,extra=[(0x7fd58,bytes([flags[0],(flags[1]&~3)|i]))])
run('speed-short','speed-0',inputs=[[30,33,5]])
assert np.array_equal(pixels('speed-short')[80:112,64:144],pixels('speed-1')[80:112,64:144])
run('speed-question','speed-short',inputs=[[30,40,8]])
run('speed-saved','speed-question',inputs=[[30,40,8]])
assert mem('speed-saved',0x7fd58,2)==bytes([flags[0],(flags[1]&~3)|1])
run('caption',code=qa.call(0x31ed8,0x7d800)+qa.call(0x11ac6,0x7d803)+qa.call(0x130aa,0x59ec8)+qa.waitloop)
caption=text('caption').rstrip().split('\n')
assert len(caption)==2 and caption[0]=='1184 г., Весна' and 0<len(caption[1])<=14,text('caption')
# Only this isolated emulator fixture formats a fresh 128 Kbit backup cart.
# Production ROM and the user's regular save files are never changed here.
code=qa.call(0xc0f4,0x28)+qa.call(0xc0f4,0x2e)+qa.call(0xc0f4,0x28)+qa.call(0xc0f4,0x29)+qa.call(0x31fc6)+qa.waitloop
run('save-empty',frames=700,code=code,extra=[(0x63498,b'\0\0')],cart_size='128k')
prev='save-empty'
for tag in ('save-slot-confirm','save-confirm','save-success','save-finished'):
 run(tag,prev,600,inputs=[[30,50,8]],cart_size='128k');prev=tag
run('saved-list',prev,700,code=qa.call(0x31fc6)+qa.waitloop,cart_size='128k')
run('load-list',prev,700,code=qa.call(0x30b82,0)+qa.waitloop,cart_size='128k')
assert np.array_equal(pixels('save-empty')[80:96,128:196],pixels('load-list')[80:96,128:196])
run('stored-date',prev,700,code=qa.call(0x31fc6)+qa.waitloop,extra=[(0x7fd56,struct.pack('>H',1229)),(0x7fd1e,b'\0\1')],cart_size='128k')
assert np.array_equal(pixels('saved-list')[64:88,112:240],pixels('stored-date')[64:88,112:240])
prev='stored-date'
for tag in ('overwrite-slot-confirm','overwrite-caption','overwrite-confirm','overwrite-success','overwrite-finished'):
 run(tag,prev,600,inputs=[[30,50,8]],cart_size='128k');prev=tag
run('overwritten-list',prev,700,code=qa.call(0x31fc6)+qa.waitloop,cart_size='128k')
code=qa.call(0x31642,0,0)+bytes.fromhex('23c00007d900')+qa.call(0xf75c,0x7a000,0,0x1d60)+qa.waitloop
run('readback',prev,400,code=code,cart_size='128k')
assert mem('readback',0x7d900,4)==b'\0\0\0\1'
assert mem('readback',0x7bd56,2)==struct.pack('>H',1229) and mem('readback',0x7bd1e,2)==b'\0\1'
assert mem('readback',0x7a002,16)==mem('cold',0x7e002,16)
# Compare gameplay bytes, excluding the intended save bookkeeping field.
assert mem('saved-list',0x7e000,0x1d5c)==mem('save-finished',0x7e000,0x1d5c)
assert mem('load-list',0x7e000,0x1d5c)==mem('save-finished',0x7e000,0x1d5c)
views=['menu','other-off','legion-on','ordo-on','cards-on','speed-0','speed-1','speed-2','speed-3','saved-list','caption','overwritten-list']
sheet=np.concatenate([np.concatenate([pixels(t) for t in views[i:i+4]],axis=1) for i in range(0,12,4)],axis=0)
png(O/'review.png',1024,672,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],checks=['8 composed settings and exact word spacing','menu icon removed and restored','4 current speeds, long-to-short replacement and confirmation','save and load slot lists, including writable empty slots','native save, overwrite and BRAM readback','saved date independent of live date','live campaign unchanged by list browsing'],scope='Production CUE in Genesis Plus GX; native UI entry calls injected in isolated states; backup cart created for the test'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: native settings, icon lifecycle, speed selection and BRAM save/read/overwrite screenshots')
