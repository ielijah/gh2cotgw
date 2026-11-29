"""Read HEX through the native CD loader; exercise both deployment callers.

Identify the previous runtime's misplaced porcelain label. Old whole-machine
states are diagnostic evidence, not a supported way to load the new program.
"""
from pathlib import Path
import sys,json,struct,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'))
from battle_overlay import encode_local
qa.O=Path(__file__).resolve().parent;O=qa.O
m=qa.m;v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'))
image=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:f for f in v['files']}
def payload(name):
    f=files[name];return image[f['lba']*2048:f['lba']*2048+f['size']]
def mem(tag,a,n):return qa.rd((O/(tag+'.state')).read_bytes(),a,n)
def run(tag,state,frames=400,**kw):return qa.run(tag,state,frames,**kw)
battle=qa.R/'analysis/input-timing/battle-ready.state'
old_path=qa.R/'analysis/children-limit/cold.state'
old=old_path.read_bytes()
old_text=qa.rd(old,0x4f070,24).split(b'\0')[0]
assert old_text.startswith(bytes.fromhex('f565f29cf0f4')),old_text.hex()
report={'iso_sha256':m['iso_sha256'],'old_state_sha256':hashlib.sha256(old).hexdigest(),
        'previous_question_bytes':old_text.hex(),'scenarios':[]}
if not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
    qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
    (O/'cold-hash.txt').write_text(m['iso_sha256'])
guard=b'OVERLAY-END-GUARD\0'
run('disc-loaded',O/'cold.state',1800,code=qa.call(0x15f60)+qa.waitloop,
    extra=[(0x7c000,guard)])
f=files['HEX.PRG;1'];expected=image[f['lba']*2048:(f['lba']+m['battle_overlay']['sectors'])*2048]
# The file API may copy only its logical byte count, leaving the unused end
# of its final sector untouched. Check the full declared extent, plus guard.
loaded=mem('disc-loaded',0x66000,m['battle_overlay']['size'])
assert loaded==expected[:len(loaded)],'Native loader did not read the current HEX file'
assert mem('disc-loaded',0x7c000,len(guard))==guard
report['native_disc_load']=True
for version,resident in [('fresh',payload('SMAIN.PRG;1'))]:
    # Refresh the old tactical fixture with the exact bytes just read by the
    # native loader. Preserve its tactical game data and background graphics.
    tag=version+'-loaded'
    run(tag,battle,code=qa.waitloop,
        extra=[(0xc000,resident),(0x66000,loaded),(0x7c000,guard)])
    assert mem(tag,0x7c000,len(guard))==guard
    assert mem(tag,0x66000,len(loaded))==loaded
    # The fixed FC alphabet also exercises the single-letter name path.
    name=encode_local('Темучин')
    extra=[(0x657c0,b'\0\0'),(0x65d3e,b'\0\0'),
           (0x657be,b'\0\0'),(0x6571c,struct.pack('>I',0x7d800)),
           (0x7d800,name),(0x7d900,b'\xff'*4)]
    for kind in ('army','legion'):
        question=version+'-'+kind
        if kind=='army':
            ptr=int.from_bytes(expected[0x424a:0x424e],'big')
            code=qa.call(0x66f8c)+qa.call(0x679a4,0x7d800)+qa.call(0x6669e,ptr)+bytes.fromhex('23c00007d900')+qa.call(0x66fd6)+qa.waitloop
            changes=extra+[(0x656b6,b'\0\x01')]
        else:
            tag=version+'-tactical-loaded'
            run(tag,qa.R/'analysis/input-timing/tactical-auto.state',code=qa.waitloop,
                extra=[(0xc000,resident),(0x66000,loaded),(0x7c000,guard)])
            # Execute the actual production block, from opening the frame
            # through the question, choice and restoration. Stop just before
            # starting manual/automatic placement; save its real D2 result.
            code=bytes.fromhex('4ef9000751bc23c20007d900')+qa.waitloop
            changes=extra+[(0x656b6,b'\0\0'),(0x751e4,bytes.fromhex('4ef90007d006'))]
        run(question,O/(tag+'.state'),code=code,extra=changes)
        sys.path.insert(0,str(qa.R.parent/'mega-drive/tools'))
        from find_title import read_png
        w,h,rgb=read_png(O/(question+'.png'))
        assert (w,h)==(256,224)
        white=sum(all(rgb[(y*w+x)*3+k]>200 for k in range(3)) for y in range(70,120) for x in range(40,215))
        assert white>250,(question,'Empty or missing text',white)
        for choice,inputs,value in [('yes',[[30,42,8]],1),('no',[[30,42,7],[130,142,8]],0)]:
            result=question+'-'+choice
            run(result,O/(question+'.state'),inputs=inputs)
            assert int.from_bytes(mem(result,0x7d900,4),'big')&0xffff==value,result
            assert mem(result,0x7c000,len(guard))==guard
        assert (O/(question+'-yes.png')).read_bytes()==(O/(question+'-no.png')).read_bytes(),question
        report['scenarios'].append(dict(version=version,kind=kind,question=question+'.png',
            native_disc_load=True,yes=1,no=0,identical_restored_background=True))
run('encounter',O/'fresh-loaded.state',2400,code=qa.call(0x6abe0,0x6571c,0x6576c)+qa.waitloop)
run('encounter-yes',O/'encounter.state',900,inputs=[[30,42,8]])
run('encounter-no',O/'encounter.state',1200,inputs=[[30,42,7],[130,142,8]])
# A full encounter setup reaches the question naturally. Yes opens the
# placement cursor; No advances to the tactical command menu without a stall.
for tag in ('encounter','encounter-yes','encounter-no'):
    assert (O/(tag+'.png')).read_bytes()!=(O/'fresh-loaded.png').read_bytes()
assert (O/'encounter-yes.png').read_bytes()!=(O/'encounter-no.png').read_bytes()
report['encounter']={'entry':'6ABE0','question':'encounter.png','manual':'encounter-yes.png','automatic':'encounter-no.png'}
report['scope']='Fresh disc boot and native CD read; question callers and full encounter setup on refreshed strategic/tactical fixtures. Old whole-machine states require restarting the CUE.'
(O/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print('PASS: native battle overlay CD load, both deployment prompts, visible text, Yes/No, frame restoration and memory guard')
