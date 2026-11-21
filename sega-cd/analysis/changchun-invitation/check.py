"""Render the exact event question call on a cold boot of the current disc."""
from pathlib import Path
import sys,json,struct
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(R/'analysis/cd-music'));import qa
sys.path.insert(0,str(R/'tools'));from capture import wr
from text_encoding import encode
qa.O=O;m=qa.m
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1');main=im[f['lba']*2048:][:f['size']]
e=next(e for e in m['text_compositor']['relocated_texts'] if e['file']=='SMAIN.PRG;1' and e['offset']=='27C02')
expected='Позовём Чанчуня узнать\nсекрет долголетия?'
assert e['ru']==expected and list(map(len,expected.splitlines()))==[22,18]
ptr=struct.unpack_from('>I',main,0x147a6)[0]
assert ptr==0xc000+e['storage_offset']
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
assert main[e['storage_offset']:e['storage_offset']+e['storage_length']]==encode(expected,pairs)+b'\0'
if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(m['iso_sha256'])
def run(tag,source,code=None,inputs=()):
    path=O/(source+'.state')
    if code:
        s=bytearray(path.read_bytes());wr(s,0x7da00,code);struct.pack_into('<I',s,1016136,0x7da00)
        path=O/(tag+'-driver.state');path.write_bytes(s)
    qa.run(tag,path,300,inputs)
run('background','cold',qa.call(0x12e7a,0)+qa.call(0x14ea4)+qa.waitloop)
# Run the event's actual PEA/JSR pair, without replacing its text argument.
assert main[0x147a4:0x147a6]==bytes.fromhex('4879')
assert main[0x147aa:0x147b0]==bytes.fromhex('4eb900017436')
run('question','background',main[0x147a4:0x147b0]+bytes.fromhex('588f23c00007d900')+qa.waitloop)
for tag,inputs,result in [('yes',[(30,42,8)],1),('no',[(30,42,7),(130,142,8)],0)]:
    run(tag,'question',inputs=inputs)
    actual=int.from_bytes(qa.rd((O/(tag+'.state')).read_bytes(),0x7d900,4),'big')
    assert actual==result,(tag,actual)
assert (O/'yes.png').read_bytes()==(O/'no.png').read_bytes()
(O/'report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],text=expected,line_columns=[22,18],native_event_reference='SMAIN.PRG;1:147A6',question='question.png',answers={'yes':1,'no':0},background_restored_identically=True),ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS: exact event question, two lines (22/18), yes/no and identical background restoration')
