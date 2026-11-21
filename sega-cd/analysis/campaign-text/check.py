"""Six reported campaign screens through native renderers on the built CUE."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'));from text_encoding import encode
qa.O=Path(__file__).resolve().parent;O=qa.O
m=qa.m;d=m['text_compositor']['campaign_text'];A=lambda k:0xc000+d[k]
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'));im=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
ptr=lambda file,off:int.from_bytes(files[file][off:off+4],'big')
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
name=encode('Темучин',pairs)+b'\0'
def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,source='cold',frames=300,**kw):return qa.run(tag,O/(source+'.state'),frames,**kw)
if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(m['iso_sha256'])
closed=qa.call(0x12e7a,0)+qa.call(0x14ea4)
globals=[(0x7fd44,struct.pack('>I',0x7f1c8)),(0x7fd48,struct.pack('>I',0x7eb14))]
run('order',code=closed+qa.call(0x1a6f2,0x7d800,ptr('SMAIN.PRG;1',0xa944))+qa.waitloop,extra=[(0x7d800,name)]+globals)
run('expedition',code=closed+bytes.fromhex('7400247c00011ade4ef9000259c4'),
    extra=globals+[(0x25a46,bytes.fromhex('4ef90007d200')),(0x7d200,qa.call(0x130aa,0x59ec8)+qa.waitloop)])
run('target',code=closed+qa.call(0x130aa,0x3462a)+qa.waitloop,extra=globals)
run('supply-intro',code=closed+qa.call(0x2d40c,0,1,1200)+bytes.fromhex('23c00007d900')+qa.waitloop,extra=globals)
run('supply','supply-intro',400,inputs=[[30,42,8]])
run('quantity','supply',400,inputs=[[30,42,8]])
run('quantity-1200','quantity',600,inputs=[[30,42,4],[100,112,7],[170,182,4],[240,252,4],[400,412,8]])
assert int.from_bytes(mem('quantity-1200',0x7d900,4),'big')==1200
run('quantity-cancel','quantity',400,inputs=[[30,42,0]])
assert int.from_bytes(mem('quantity-cancel',0x7d900,4),'big')==0xffff
assert (O/'quantity-1200.png').read_bytes()==(O/'quantity-cancel.png').read_bytes()
# The tactical battle has a separate native name prefix and deployment question.
battle=qa.R/'analysis/input-timing/battle-ready.state'
extra=[(0xc000,files['SMAIN.PRG;1']),(0x66000,files['HEX.PRG;1']),
       (0x65d3e,b'\0\0'),(0x657be,b'\0\0'),(0x6571c,struct.pack('>I',0x7d800)),(0x7d800,name)]
text=ptr('HEX.PRG;1',0xf1ca)
code=qa.call(0x66f8c)+qa.call(0x71b10)+qa.call(0x10af8,text)+qa.call(0x724f4)+bytes.fromhex('23c00007d900')+qa.call(0x66fd6)+qa.waitloop
qa.run('deployment',battle,300,code=code,extra=extra)
for tag,inputs,expected in [('yes',[[30,42,8]],1),('no',[[30,42,7],[130,142,8]],0)]:
    run('deployment-'+tag,'deployment',300,inputs=inputs)
    assert int.from_bytes(mem('deployment-'+tag,0x7d900,4),'big')==expected
(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],screens=['order','expedition','target','supply','quantity','deployment'],
    checks=['native name copy and tactical prefix','native expedition composer','native full-supply calculation and quantity selector',
            'quantity 1200 entered with real Up/Right/C buttons','B cancels with identical restored background',
            'tactical deployment Yes/No returns 1/0'],food_frame=d['food_frame']),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
