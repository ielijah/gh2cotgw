"""Compare native portrait CD reads with the production map cache, with audio."""
from pathlib import Path
import json,struct,sys,wave
import numpy as np
O=Path(__file__).resolve().parent
sys.path.insert(0,str(O.parent/'cd-music'))
import qa
from capture import wr
qa.O=O

def gaps(path):
    with wave.open(str(path)) as w:
        rate=w.getframerate()
        x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels())
    silent=np.max(np.abs(x.astype(np.int32)),axis=1)<3
    changes=np.diff(np.r_[False,silent,False].astype(np.int8))
    return [dict(start=round(a/rate,4),duration=round((b-a)/rate,4))
            for a,b in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)) if b-a>rate*.05]

cold=O/'cold.state'
if not cold.exists() or (O/'cold-hash.txt').read_text()!=qa.m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
s=cold.read_bytes();province=int.from_bytes(qa.rd(s,0x7fd48,4),'big')
qa.run('warmed',cold,1800,code=qa.call(0x1667c,province)+qa.waitloop,trace=True)
warmed=O/'warmed.state';s=warmed.read_bytes()
assert qa.rd(s,0x66000,4)==b'PORT'
count=int.from_bytes(qa.rd(s,0x66004,2),'big');assert 0<count<=96
inv=json.loads((qa.R/'analysis/disc-inventory.json').read_text())
iso=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
f=next(f for f in inv['files'] if f['path']=='GH2GRP.DAT;1');graphics=iso[f['lba']*2048:][:f['size']]
indices=[]
for slot in range(count):
    index=int.from_bytes(qa.rd(s,0x66010+2*slot,2),'big');indices.append(index)
    off=0x235*2048+index*1024
    assert qa.rd(s,0x66200+slot*960,960)==graphics[off:off+960],(slot,index)

report={}
for tag,code,extra in [
    ('control',qa.waitloop,()),
    ('native-read',qa.call(0xc0f4,14,180)+qa.call(0x127bc)+qa.call(0x1348a,2,0x7e002)+qa.waitloop,
     [(0x1555c,bytes.fromhex('48e73000262f000c'))]),
    ('cached-third',qa.call(0xc0f4,14,180)+qa.call(0x127bc)+qa.call(0x1348a,2,0x7e002)+qa.waitloop,()),
    ('cached-generated',qa.call(0xc0f4,14,180)+qa.call(0x127bc)+qa.call(0x1348a,2,0x7e036)+qa.waitloop,()),
    ('all-cached',b''.join(qa.call(0x1555c,i)+qa.call(0xc0f4,14,5) for i in indices)+qa.waitloop,()),
]:
    qa.run(tag,warmed,1200,code=code,extra=extra,trace=True)
    report[tag]=gaps(O/(tag+'.wav'))
    if tag!='native-read':assert not report[tag],(tag,report[tag])
assert any(x['duration']>.8 for x in report['native-read'])
# Portrait output must remain pixel-identical with and without the cache.
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
from find_title import read_png
assert read_png(O/'native-read.png')==read_png(O/'cached-third.png')
# Use real world-campaign records with the fresh executable to cover all
# cultures, including generated Japanese and European faces.
world=(qa.R/'analysis/user-transition/eight-command.state').read_bytes()
province=int.from_bytes(qa.rd(world,0x7fd48,4),'big')
qa.run('world-warmed',cold,2400,code=qa.call(0x1667c,province)+qa.waitloop,
       extra=[(0x7e000,qa.rd(world,0x7e000,0x2000))])
world_state=O/'world-warmed.state';s=world_state.read_bytes()
world_count=int.from_bytes(qa.rd(s,0x66004,2),'big');assert 31<world_count<=96
world_indices=[]
for slot in range(world_count):
    index=int.from_bytes(qa.rd(s,0x66010+2*slot,2),'big');world_indices.append(index)
    off=0x235*2048+index*1024
    assert qa.rd(s,0x66200+slot*960,960)==graphics[off:off+960]
qa.run('world-all-cached',world_state,1200,
       code=b''.join(qa.call(0x1555c,i)+qa.call(0xc0f4,14,5) for i in world_indices)+qa.waitloop)
report['world-all-cached']=gaps(O/'world-all-cached.wav');assert not report['world-all-cached']
# This actual Genpei officer (slot 66, generated face C2F0) was the first
# record beyond the old scan. Show him through the game's map dialogue panel.
japan=(qa.R/'analysis/qa-japan-release.state').read_bytes()
officer=0x7e002+66*26
assert qa.rd(japan,officer+24,2)==bytes.fromhex('c2f0')
children=qa.m['text_compositor']['children_limit']
portrait=qa.m['text_compositor']['portrait_cache']
qa.run('japan-warmed',cold,3000,extra=[(0x7e000,qa.rd(japan,0x7e000,0x2000)),(0x66000,bytes(8))],
       code=qa.call(0x15256)+qa.call(0xc000+children['reset'])+qa.call(0xc000+portrait['warm'])+
            qa.call(0x152ae,1)+qa.waitloop)
show=qa.call(0xc0f4,14,120)+qa.call(0x127bc)+qa.call(0x1348a,2,officer)+qa.waitloop
for tag,extra in [('japan-officer-native',[(0x1555c,bytes.fromhex('48e73000262f000c'))]),
                  ('japan-officer-cached',[])]:
    qa.run(tag,O/'japan-warmed.state',720,code=show,extra=extra)
    report[tag]=gaps(O/(tag+'.wav'))
assert any(gap['duration']>.8 for gap in report['japan-officer-native'])
assert not report['japan-officer-cached']
assert read_png(O/'japan-officer-native.png')==read_png(O/'japan-officer-cached.png')
# Reload INIT through its native disc loader, then return to map music. Place
# the QA driver in an unused-for-this-probe text slot outside the overlay bank.
d=qa.m['text_compositor']['portrait_cache'];flag=0xc000+d['state']+4
driver=0xc000+qa.m['text_compositor']['recruitment_text']['records'][0]['offset']
code=qa.call(0x15f2c)+bytes.fromhex('23f900066000')+flag.to_bytes(4,'big')
code+=qa.call(0x1667c,province)+qa.waitloop
assert len(code)<=64
state=bytearray(s);wr(state,driver,code);struct.pack_into('<I',state,1016136,driver)
(O/'reload-prepared.state').write_bytes(state)
qa.run('reload-map',O/'reload-prepared.state',2400)
reloaded=(O/'reload-map.state').read_bytes()
assert qa.rd(reloaded,flag,4)!=b'PORT' and qa.rd(reloaded,0x66000,4)==b'PORT'
assert int.from_bytes(qa.rd(reloaded,0x66004,2),'big')==world_count
assert qa.rd(reloaded,0x59f50,2)==b'\xff\xff'
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],portraits=count,
    indices=indices,world_portraits=world_count,overlay_reload_repopulates_cache=True,
    audio_silences_over_50ms=report,portrait_pixels_identical=True,
    scope='Production CUE, cold map, actual third portrait draws; baseline restores only the native portrait loader in a QA state.'),indent=2)+'\n')
print('PASS: byte-exact preloaded portraits, identical third portrait, no CD silences in cached playback',report)
