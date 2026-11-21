"""Isolated production-disc UI, birth, and backup-cartridge BRAM fixtures."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'))
from text_encoding import encode_stream
from children_limit import MAGIC
qa.O=Path(__file__).resolve().parent;O=qa.O
d=qa.m['text_compositor']['children_limit'];A=lambda key:0xc000+d[key]
pairs={k:bytes.fromhex(v) for k,v in qa.m['paired_glyphs'].items()}
def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,source='cold',frames=300,**kw):return qa.run(tag,O/(source+'.state'),frames,**kw)
def family(f=0):
    result=bytearray()
    for i in range(16):
        name=encode_stream('Темучин '+str(i+1+f*16),pairs)
        assert len(name)<=15
        result+=name+bytes(16-len(name))+bytes([6+i%8,0x88,0x99,0x20 if i%2 else 0])+struct.pack('>H',60+i)
    return bytes(result)
children=family();country=0x7f1c8
closed=qa.call(0x12e7a,0)+qa.call(0x14ea4)+qa.call(0x133e6)
if __name__=='__main__':
    if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=qa.m['iso_sha256']:
        qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
        (O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
    run('list-1',code=closed+qa.call(0x27786,country,0)+qa.waitloop,extra=[(A('pool0'),children)])
    prev='list-1'
    for page in (2,3,4):
        taps=[[30+60*i,42+60*i,5] for i in range(5)]+[[360,372,8]]
        run('list-'+str(page),prev,700,inputs=taps);prev='list-'+str(page)
    run('list-back',prev,400,inputs=[[30,42,0]])
    assert mem('list-back',A('pool0'),352)==children
    print('PASS: native family list with all sixteen records; four pages and B cancellation')
    ptrs=struct.pack('>16I',*[A('pool0')+22*i for i in range(16)])
    run('choose-1',code=closed+qa.call(0x23982,16,0x7d920,0)+bytes.fromhex('23c00007d900')+qa.waitloop,
        extra=[(A('pool0'),children),(0x7d920,ptrs)])
    prev='choose-1'
    for page in (2,3,4):
        run('choose-'+str(page),prev,700,inputs=taps);prev='choose-'+str(page)
    run('choose-last',prev,400,inputs=[[30,42,8]])
    assert int.from_bytes(mem('choose-last',0x7d900,4),'big')==15
    # Exercise native pregnancy event and its automatic Russian name generator.
    b=children[:330]+bytes(19)+b'\x80\0\0'
    mother=bytearray(mem('cold',0x7f808,22));mother[15]=0;mother[16]=0xe3;mother[18]=4
    globals=[(0x7fd44,struct.pack('>I',country)),(0x7fd48,struct.pack('>I',0x7eb14))]
    birth=closed+qa.call(0x1e18a,0x7f808)+bytes.fromhex('23fc123456780007d900')+qa.waitloop
    run('birth-question',frames=900,code=birth,extra=[(A('pool0'),b),(0x7f808,bytes(mother)),(0x7d900,bytes(4))]+globals)
    run('birth-sixteenth','birth-question',1200,inputs=[[30,42,7],[90,102,8]])
    born=mem('birth-sixteenth',A('pool0'),352)
    assert mem('birth-sixteenth',0x7d900,4)==bytes.fromhex('12345678')
    assert born[:330]==children[:330] and not born[349]&128 and born[346]==0 and born[330]!=0
    assert mem('birth-sixteenth',A('pool1'),352)==mem('cold',A('pool1'),352)
    run('birth-full','birth-sixteenth',900,code=birth,extra=[(0x7f808,bytes(mother)),(0x7d900,bytes(4))])
    assert mem('birth-full',0x7d900,4)==bytes.fromhex('12345678')
    assert mem('birth-full',A('pool0'),352)==born
    # Actual BRAM file creation, overwrite and reading through native services.
    init=closed+b''.join(qa.call(0xc0f4,x) for x in (0x28,0x2e,0x28,0x29))+qa.call(0x31fc6)+qa.waitloop
    expected=[born,family(1)]
    run('save-empty','birth-sixteenth',600,cart_size='128k',code=init,
        extra=[(A('pool1'),expected[1]),(0x63498,bytes(2))]+globals)
    prev='save-empty'
    for tag in ('save-slot','save-confirm','save-success','save-finished'):
        run(tag,prev,600,cart_size='128k',inputs=[[30,50,8]]);prev=tag
    read=qa.call(0x31642,0,0)+bytes.fromhex('23c00007d900')+qa.call(A('load'),0x7e000,0,0x1d60)+qa.waitloop
    run('readback',prev,400,cart_size='128k',code=read,extra=[(A('pool0'),bytes(352)),(A('pool1'),bytes(352))])
    assert mem('readback',0x7d900,4)==bytes.fromhex('00000001')
    for f in range(2):assert mem('readback',A('pool'+str(f)),352)==expected[f]
    assert mem('readback',0x8dd62,4)==struct.pack('>I',MAGIC)
    # Overwriting uses a temporary loaded preview. Its cancellation/restoration
    # must not substitute the old eleven extra children for the live family.
    expected=[family(1),family(0)]
    run('overwrite-list','readback',700,cart_size='128k',code=closed+qa.call(0x31fc6)+qa.waitloop,
        extra=[(A('pool'+str(f)),expected[f]) for f in range(2)])
    prev='overwrite-list'
    for tag in ('overwrite-slot','overwrite-caption','overwrite-confirm','overwrite-success','overwrite-finished'):
        run(tag,prev,600,cart_size='128k',inputs=[[30,50,8]]);prev=tag
    run('overwrite-readback',prev,400,cart_size='128k',code=read,extra=[(A('pool'+str(f)),bytes(352)) for f in range(2)])
    assert mem('overwrite-readback',0x7d900,4)==bytes.fromhex('00000001')
    for f in range(2):assert mem('overwrite-readback',A('pool'+str(f)),352)==expected[f]
    (O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],children_per_family=16,
        checks=['cold boot','four list pages','B cancellation','C chooses child 16','native birth of child 16',
                'native birth stops at 16','other family unchanged','BRAM file created','both families restored exactly',
                'overwrite preview preserves live family','BRAM overwrite readback restores all 32 children'],
        save_blocks=125,emulator='Genesis Plus GX',backup_cartridge='128k'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('PASS: last child selected; real sixteenth birth; full-family stop; native BRAM save/read restores both families')
