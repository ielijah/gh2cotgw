"""Three reported UI cases through the production renderers and selectors."""
from pathlib import Path
import json,sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'));from text_encoding import encode
qa.O=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
O=qa.O;O.mkdir(parents=True,exist_ok=True);m=qa.m
d=m['text_compositor']['selection_layout'];A=lambda k:0x66000+d[k]
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'))
image=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:image[f['lba']*2048:f['lba']*2048+m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,source='cold',frames=400,**kw):
    state=O/(source+'.state')
    if 'code' in kw:
        # INIT occupies 66000..7D7xx, including the default QA driver address.
        # Keep the driver above its full extent and below live records at 7E000.
        from capture import wr
        raw=bytearray(state.read_bytes())
        for address,data in kw.pop('extra',[]):wr(raw,address,data)
        code=kw.pop('code');assert len(code)<0x600
        wr(raw,0x7da00,code);struct.pack_into('<I',raw,1016136,0x7da00)
        state=O/(tag+'-driver.state');state.write_bytes(raw)
    return qa.run(tag,state,frames,**kw)
if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(m['iso_sha256'])
closed=qa.call(0x12e7a,0)+qa.call(0x14ea4)
run('background',code=closed+qa.waitloop)
# The initial setup review menu retains all five complete original labels.
run('review-background','background',code=qa.call(0x130aa,0x6acf0)+qa.waitloop,
    extra=[(0x66000,files['INIT.PRG;1'])])
# Two overlapping native 8x12 frames give a pixel-exact reference for both
# halves of the wider window, including the last two columns and the border.
for label,x,op in [('left',21,0x14d18),('right',23,0x14d18),('wide',21,A('review_open'))]:
    run('shadow-'+label,'review-background',code=qa.call(op,0,x,7,6)+qa.waitloop)
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
from find_title import read_png
w,h,wide=read_png(O/'shadow-wide.png')
left=read_png(O/'shadow-left.png')[2];right=read_png(O/'shadow-right.png')[2]
for y in range(h):
    start,split,end=y*w*3,(y*w+208)*3,(y+1)*w*3
    assert wide[start:end]==left[start:split]+right[split:end],y
code=qa.call(A('review_open'),0,21,7,6)+qa.call(0x106e2,104,163)+qa.call(0x10562,22)+qa.call(0x1047c,22,8)+qa.call(0x10574,1)
for n in range(5):
    ptr=int.from_bytes(files['INIT.PRG;1'][0x150de+4*n:0x150e2+4*n],'big')
    code+=qa.call(0x11034,0x6acec,ptr)
code+=qa.call(0x1119a,22,8,8,5,1)+bytes.fromhex('23c00007d900')+qa.call(A('review_close'),0)+qa.waitloop
run('review','review-background',code=code)
run('review-scenario','review',inputs=[[30,42,5]])
run('review-return','review-scenario',inputs=[[30,42,4]])
assert (O/'review.png').read_bytes()==(O/'review-return.png').read_bytes()
run('review-confirm','review-scenario',inputs=[[30,42,8]])
assert int.from_bytes(mem('review-confirm',0x7d900,4),'big')==1
for addr,width in ((0x559cc,2),(0x55a38,2),(0x55a54,2),(0x55a04,4),(0x55a2a,2)):
    assert mem('review-confirm',addr,width)==mem('review-background',addr,width)
assert (O/'review-confirm.png').read_bytes()==(O/'review-background.png').read_bytes()
# Real character pointers, full name fields, a tenth entry on the next page.
names=['Хасар','Бельгутэй','Хачиун','Тэмэгэ','Джэлмэ','Чимбэ','Чилаун','Бильгэ-беки','Константин XII','Ваньянь Фусин']
records=[]
for n,name in enumerate(names):
    data=bytearray(mem('background',0x7e002+26*n,26))
    raw=encode(name,pairs)+b'\0';assert len(raw)<=15
    data[:16]=raw+bytes(16-len(raw));records.append((0x7e002+26*n,bytes(data)))
array=struct.pack('>10I',*[a for a,_ in records])
code=qa.call(0x1706a,10,0x7d800)+bytes.fromhex('23c00007d900')+qa.waitloop
run('roster','background',code=code,extra=records+[(0x7d800,array)])
run('roster-long','roster',inputs=[[20+70*n,32+70*n,5] for n in range(8)],frames=800)
run('roster-return','roster-long',inputs=[[20+70*n,32+70*n,4] for n in range(8)],frames=800)
assert (O/'roster.png').read_bytes()==(O/'roster-return.png').read_bytes()
run('roster-next','roster',inputs=[[30,42,1]])
run('roster-last-confirm','roster-next',inputs=[[30,42,8]])
assert int.from_bytes(mem('roster-last-confirm',0x7d900,4),'big')&255==9
run('roster-cancel','roster',inputs=[[30,42,0]])
assert int.from_bytes(mem('roster-cancel',0x7d900,4),'big')&255==255
assert (O/'roster-last-confirm.png').read_bytes()==(O/'background.png').read_bytes()
assert (O/'roster-cancel.png').read_bytes()==(O/'background.png').read_bytes()
for addr,raw in records:assert mem('roster-cancel',addr,len(raw))==raw
# The actual country-record header path, with an odd-length paired name.
name=encode('Темучин',pairs)+b'\0';record=bytes(26)
extra=[(0xc000,files['SMAIN.PRG;1']),(0x66000,files['HEX.PRG;1']),
       (0x656b6,b'\0\0'),(0x657c0,b'\0\0'),(0x7d800,record),
       (0x7d840,name),(0x7f1de,struct.pack('>I',0x7d840))]
ptr=int.from_bytes(files['HEX.PRG;1'][0x424a:0x424e],'big')
code=qa.call(0x66f8c)+qa.call(0x679a4,0x7d800)+qa.call(0x6669e,ptr)+qa.waitloop
qa.run('country-comma',qa.R/'analysis/input-timing/battle-ready.state',400,code=code,extra=extra)
(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],review_frame=d['review_frame'],roster_frame=d['roster_frame'],
    roster_names=names,checks=['review highlight round trip','review restores all descriptor widths and background',
    'roster 14-character name and 10th entry','roster highlight round trip','selection and B cancellation restore exact background',
    'character records preserved','native country header trims paired padding before comma']),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: review menu, full roster, both page sizes, highlight round trips, selection/cancel restoration and country-name comma')
