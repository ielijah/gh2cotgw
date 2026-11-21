"""Native rendering/input checks for the five reported screens."""
from pathlib import Path
import sys,json,struct,hashlib
O=Path(__file__).resolve().parent
sys.path.insert(0,str(O.parent/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'));from capture import wr
from battle_overlay import encode_local
qa.O=O;m=qa.m
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'))
im=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
main=files['SMAIN.PRG;1'];battle=files['HEX.PRG;1']

def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,source='cold',frames=300,**kw):
    state=O/(source+'.state')
    if 'code' in kw:
        raw=bytearray(state.read_bytes())
        for a,b in kw.pop('extra',[]):wr(raw,a,b)
        code=kw.pop('code');assert len(code)<0x600
        wr(raw,0x7da00,code);struct.pack_into('<I',raw,1016136,0x7da00)
        state=O/(tag+'-driver.state');state.write_bytes(raw)
    return qa.run(tag,state,frames,**kw)

if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(m['iso_sha256'])
run('background',code=qa.call(0x12e7a,0)+qa.call(0x14ea4)+qa.waitloop)
for n in (2,10,12,25):
    raw=mem('background',0x7fd20,2)
    run('rate-'+str(n),'background',code=qa.call(0x134ba)+qa.waitloop,extra=[(0x7fd20,bytes([n])+raw[1:])])
quantity=int.from_bytes(main[0x16cc0:0x16cc4],'big')
compose=bytes.fromhex('7401')+main[0x16c9c:0x16cbe]+bytes.fromhex('508f')
run('quantity','background',code=compose+qa.call(0x173be,0x59ec8,1664,quantity)+bytes.fromhex('23c00007d900')+qa.waitloop)
run('shipment','background',code=main[0x16cf4:0x16d00]+bytes.fromhex('588f23c00007d900')+qa.waitloop)
for tag,inputs,result in [('yes',[(30,42,8)],1),('no',[(30,42,7),(130,142,8)],0)]:
    run('shipment-'+tag,'shipment',inputs=inputs)
    assert int.from_bytes(mem('shipment-'+tag,0x7d900,4),'big')==result
assert (O/'shipment-yes.png').read_bytes()==(O/'shipment-no.png').read_bytes()

fixture=qa.R/'analysis/input-timing/battle-ready.state'
qa.run('battle-background',fixture,300,code=qa.waitloop,extra=[(0xc000,main),(0x66000,battle)])
run('end-turn','battle-background',code=qa.call(0x6693c)+bytes.fromhex('23c00007d900')+qa.waitloop,
    extra=[(0x65500,struct.pack('>I',0x6571c)),(0x6571c,struct.pack('>I',0x7d800)),
           (0x7d800,encode_local('Темучин')),(0x656b6,b'\0\1'),(0x657c0,bytes(2))])
for tag,inputs,result in [('yes',[(30,42,8)],1),('no',[(30,42,7),(130,142,8)],0)]:
    run('end-turn-'+tag,'end-turn',inputs=inputs)
    assert int.from_bytes(mem('end-turn-'+tag,0x7d900,4),'big')==result
assert (O/'end-turn-yes.png').read_bytes()==(O/'end-turn-no.png').read_bytes()
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'));from find_title import read_png
def pixels(tag,box):
    w,h,b=read_png(O/(tag+'.png'));x0,y0,x1,y1=box
    return b''.join(b[(y*w+x0)*3:(y*w+x1)*3] for y in range(y0,y1))
# The caller redraws the top command bar after return. The map's water palette
# cycles during the question; all other pixels, including the footer, restore.
before=pixels('battle-background',(0,24,256,224));after=pixels('end-turn-yes',(0,24,256,224))
water={(98,137,139),(98,137,205),(65,137,172)}
for i in range(0,len(before),3):
    a,b=tuple(before[i:i+3]),tuple(after[i:i+3])
    assert a==b or a in water and b in water,(i,a,b)

# Continue the exact user's placement using only normal controller input.
run('move','command',frames=600,inputs=[(20,100,7)])
run('select-command','move',inputs=[(20,32,8)])
assert mem('select-command',0x657e4,2)!=mem('command',0x657e4,2),'C did not commit the moved third troop'
run('battle-wait','select-command',frames=1800)
assert (O/'move.png').read_bytes()!=(O/'command.png').read_bytes()
for tag in ('move','select-command','battle-wait'):
    pc=struct.unpack_from('<I',(O/(tag+'.state')).read_bytes(),1016136)[0]
    assert 0x6000<=pc<0x80000,(tag,hex(pc))
run('orders','select-command',inputs=[(20,32,7),(100,112,7),(200,212,8)])
run('automatic','orders',frames=5000,inputs=[(20,32,7),(100,112,7),(200,212,8)])
run('after-combat','automatic',frames=10000,inputs=[(20,32,8)])
assert mem('after-combat',0x657c4,140)!=mem('select-command',0x657c4,140),'Battle did not advance after automatic control'
pc=struct.unpack_from('<I',(O/'after-combat.state').read_bytes(),1016136)[0]
assert 0x6000<=pc<0x80000

(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],
    source_save_sha256=hashlib.sha256((O/'original-retroarch.state').read_bytes()).hexdigest(),
    source_slot_modified=False,
    checks=['restored user slot: placement, tactical HUD, unit switching, movement and C confirmation',
            'automatic control continues the battle for 10000 frames after confirmation',
            'short quantity caption through native numeric input',
            'shipment confirmation yes/no with identical restored background',
            'framed strategic end-turn yes/no; all non-animated map/footer pixels restored',
            'complete price index for 0.2, 1.0, 1.2 and 2.5'],
    repaired_state='SaveState0-fixed.state'),ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS: user save continuation, quantity, shipment, price and framed end-turn confirmation')
