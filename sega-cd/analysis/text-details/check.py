"""Five reported screens through production 68000 composers and renderers."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'));from text_encoding import encode
from single_letters import code as single
from capture import wr
qa.O=Path(__file__).resolve().parent;O=qa.O;m=qa.m
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'))
image=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:image[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
main=files['SMAIN.PRG;1'];pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
def packed(s):return encode(s,pairs)+b'\0'
def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,source='cold',frames=300,**kw):
    state=O/(source+'.state')
    if 'code' in kw:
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
# These are the actual composition instructions, with their native pointers.
love=bytes.fromhex('267c0007d800')+main[0x23612:0x2361c]+main[0x2361c:0x23622]+main[0x235fc:0x23604]
run('love',source='background',code=love+qa.call(0x130aa,0x59ec8)+qa.waitloop,extra=[(0x7d800,packed('Темучин'))])
name=bytes.fromhex('267c0007d800')+main[0x11d4c:0x11d6c]
run('name',source='background',code=name+qa.call(0x130aa,0x59ec8)+qa.waitloop,
    extra=[(0x7d800,b''.join(single(c) for c in 'Ябеда')+b'\0')])
for n in (1,5):
    legion=bytes.fromhex('4e56fffe3d7c')+struct.pack('>H',n)+bytes.fromhex('fffe')+main[0x211f4:0x21222]+bytes.fromhex('4e5e')
    run('legion-'+str(n),source='background',code=legion+qa.waitloop)
price=bytes.fromhex('247c0007d800287c0000feae383c0127')+main[0x1a6da:0x1a704]+bytes.fromhex('4fef001423c00007d900')
run('price',source='background',code=price+qa.waitloop)
for tag,inputs,result in [('yes',[[30,42,8]],1),('no',[[30,42,7],[130,142,8]],0)]:
    run('price-'+tag,'price',inputs=inputs)
    assert int.from_bytes(mem('price-'+tag,0x7d900,4),'big')==result
assert (O/'price-yes.png').read_bytes()==(O/'price-no.png').read_bytes()
# A real initialized tactical battle; refresh the resident code and names.
battle=qa.R/'analysis/input-timing/tactical-auto.state'
raw=battle.read_bytes();turn=qa.rd(raw,0x65d3e,2)[1];which=qa.rd(raw,0x657be,2)[turn]//5
army=0x6571c+which*80
extra=[(0xc000,main),(0x66000,files['HEX.PRG;1']),
       (army,struct.pack('>I',0x7d800)),(0x7d800,packed('Темучин'))]
qa.run('hud-short',battle,180,code=qa.call(0x7092e)+qa.waitloop,extra=extra)
run('hud-long','hud-short',180,code=qa.call(0x7092e)+qa.waitloop,extra=[(0x7d800,packed('Ваньянь Фусин'))])
run('hud-return','hud-long',180,code=qa.call(0x7092e)+qa.waitloop,extra=[(0x7d800,packed('Темучин'))])
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
from find_title import read_png
def pixels(tag,box):
    w,h,b=read_png(O/(tag+'.png'));x0,y0,x1,y1=box
    return b''.join(b[(y*w+x0)*3:(y*w+x1)*3] for y in range(y0,y1))
for tag in ('hud-long','hud-return'):
    assert pixels(tag,(112,8,248,24))==pixels('hud-short',(112,8,248,24)),tag
assert pixels('hud-return',(16,8,112,24))==pixels('hud-short',(16,8,112,24))
# Command buttons can hide the overflowing name on the background plane.
# Remove their foreground area as when the menu closes: no duplicated "Те".
run('hud-menu-hidden','hud-return',180,code=qa.call(0x12058,14,1,12,2)+qa.waitloop)
assert not any(pixels('hud-menu-hidden',(112,8,208,24)))
(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],checks=[
    'native romance and editable-name composition','price yes/no returns 1/0 with same restored background',
    'legion numbers 1 and 5 with numero glyph','long-to-short tactical name restores original text',
    'tactical command buttons remain pixel-identical for short and long names',
    'hiding command buttons reveals an empty background without duplicated name glyphs']),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: all five screens, dynamic legion number, price yes/no, tactical name replacement and unchanged command buttons')
