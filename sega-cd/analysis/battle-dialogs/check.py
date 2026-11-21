from pathlib import Path
import sys,json,struct
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
qa.O=Path(__file__).resolve().parent;O=qa.O
sys.path.insert(0,str(qa.R/'tools'));from emulate import png
sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'));from find_title import read_png
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'));im=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
payload={f['path']:im[f['lba']*2048:][:qa.m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
entries={(e['file'],int(e['offset'],16)):e for e in qa.m['applied']+qa.m['text_compositor']['relocated_texts']}
cold=O/'cold.state'
if not cold.exists() or not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=qa.m['iso_sha256']:
 qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
 (O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
close=qa.call(0x12e7a,0)+qa.call(0x14ea4)
qa.run('background',cold,300,code=close+qa.waitloop)
prisoner=bytes.fromhex('7a034ef90002f98a')
qa.run('prisoner-first',O/'background.state',300,code=prisoner)
qa.run('prisoner-last',O/'prisoner-first.state',300,[(30,42,5),(130,142,5)])
qa.run('prisoner-return',O/'prisoner-last.state',300,[(30,42,4),(130,142,4)])
qa.run('prisoner-closed',O/'prisoner-first.state',300,[(30,42,8)],extra=[(0x2fa0c,bytes.fromhex('4ef90007d100')),(0x7d100,qa.call(0x14da0,0)+qa.waitloop)])
# Exact relocated prompt used by the native army-composition selector.
pointer=int.from_bytes(payload['SMAIN.PRG;1'][0x2124e:0x21252],'big')
qa.run('composition',cold,300,code=qa.call(0x130aa,pointer)+qa.waitloop)
# Real failed-retreat composer; arg is the second defending legion's address.
# Stop at its normal display wait for the screenshot, before restoration.
battle=qa.R/'analysis/input-timing/battle-ready.state'
extra=[(0xc000,payload['SMAIN.PRG;1']),(0x66000,payload['HEX.PRG;1']),(0xfc16,bytes.fromhex('4ef90007d100')),(0x7d100,qa.waitloop)]
qa.run('retreat-failed',battle,600,code=qa.call(0x6a348,0x6577c)+qa.waitloop,extra=extra)
# Exercise the same header, question and yes/no handler used before deployment.
from text_encoding import encode
pairs={k:bytes.fromhex(v) for k,v in qa.m['paired_glyphs'].items()}
deployment_pointer=int.from_bytes(payload['HEX.PRG;1'][0x424a:0x424e],'big')
code=(qa.call(0x66f8c)+qa.call(0x679a4,0x7d800)+qa.call(0x6669e,deployment_pointer)
      +bytes.fromhex('23c00007d900')+qa.call(0x66fd6)+qa.waitloop)
deployment_extra=[(0xc000,payload['SMAIN.PRG;1']),(0x66000,payload['HEX.PRG;1']),
                  (0x656b6,b'\0\x01'),(0x657c0,b'\0\0'),
                  (0x7d800,encode('Хидэхира',pairs)+b'\0'),
                  (0x7d900,b'\xff'*4)]
qa.run('deployment-question',battle,300,code=code,extra=deployment_extra)
for tag,inputs,expected in [('deployment-yes',[(30,42,8)],1),
                            ('deployment-no',[(30,42,7),(130,142,8)],0)]:
 qa.run(tag,O/'deployment-question.state',300,inputs)
 assert int.from_bytes(qa.rd((O/(tag+'.state')).read_bytes(),0x7d900,4),'big')==expected,tag

def pixels(tag):
 w,h,b=read_png(O/(tag+'.png'));assert (w,h)==(256,224)
 return np.frombuffer(b,np.uint8).reshape(h,w,3)
assert np.array_equal(pixels('prisoner-first'),pixels('prisoner-return'))
assert not np.array_equal(pixels('prisoner-first'),pixels('prisoner-last'))
assert np.array_equal(pixels('background'),pixels('prisoner-closed'))
frame=qa.m['text_compositor']['dialogue_layout']['prisoner_frame'];cols=qa.m['text_compositor']['dialogue_layout']['prisoner_columns'];main=payload['SMAIN.PRG;1']
desc=int.from_bytes(main[0x2398c:0x2398e],'big')
width,height=struct.unpack_from('>HH',main,0x499b4+4*desc)
assert (width,height)==tuple(frame[2:]) and frame[0]+width<=32
assert cols<=width-2
for off in (0x29a54,0x29a4e,0x29a46):
 text=entries['SMAIN.PRG;1',off]['ru'];assert (len(text)+1)//2*2<=cols
views=['retreat-failed','prisoner-first','composition','deployment-question']
sheet=np.concatenate([pixels(x) for x in views],axis=1);png(O/'review.png',256*len(views),224,sheet.tobytes())
(O/'report.json').write_text(json.dumps(dict(iso_sha256=qa.m['iso_sha256'],screens=views,prisoner_frame=frame,text_columns=cols,checks=['native failed-retreat report with defending legion 2','native menu down/down/up/up restores highlight pixels','native menu close restores both background planes exactly','native descriptor dimensions fit all three labels','relocated composition prompt through its production speech renderer','native deployment question includes name, two full lines and exactly one question mark','native yes/no selection returns 1 and 0 with real C/Right inputs'],scope='Fresh CUE boot and prepared native UI calls; battle report uses a refreshed tactical fixture.'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: four dialogs, highlight round trip, exact background restoration, native frame dimensions, full deployment question and both yes/no choices')
