"""Render production SMD option builders before and after each toggle."""
from pathlib import Path
import json,struct,subprocess,sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import encode
from find_title import read_png
from emulate import png

out=ROOT/'analysis/settings';out.mkdir(exist_ok=True)
production=(ROOT/'build/genghis2-ru-experimental.gen').read_bytes()
inputs=[[1900,1910,3],[3000,3010,3],[4100,4110,8],[5100,5110,8],[5500,5510,8],[6400,6410,8],[7200,7210,8]]+[[t,t+10,8] for t in range(8100,10501,600)]
report=[];images=[]
for name,entry,mask,label in [('other-battles',0x3699c,8,'Показ чужих сражений'),('detailed-battles',0x369b0,16,'Показ детальных сражений')]:
    for enabled in (False,True):
        for changed in (False,True):
            tag=name+('-on' if enabled else '-off')+('-changed' if changed else '')
            r=bytearray(production);base=len(r);r.extend(bytes(256))
            flags=0xa5|(mask if enabled else 0)
            c=bytes.fromhex('4eb900009c0013fc')+struct.pack('>HI',flags,0xff1aa0)+bytes.fromhex('4eb9')+struct.pack('>I',entry)+bytes.fromhex('60fe')
            r[base:base+len(c)]=c
            r[0xa436:0xa43c]=bytes.fromhex('4eb9')+struct.pack('>I',base)
            # Keep the actual string concatenation and native wrapping/drawing.
            # In a test-only copy, hold the resulting question or confirmation.
            hold=bytes.fromhex('2f2f00044eb900007df0588f60fe')
            if changed:
                r[0xaea0:0xaea4]=bytes.fromhex('70014e75')
                r[0xdb44:0xdb44+len(hold)]=hold
            else:r[0xaea0:0xaea0+len(hold)]=hold
            r[0x1a4:0x1a8]=struct.pack('>I',len(r)-1)
            fixture=ROOT/f'build/diagnostics/settings-{tag}.gen';fixture.parent.mkdir(exist_ok=True)
            fixture.write_bytes(r)
            subprocess.run([sys.executable,str(ROOT/'tools/emulate.py'),str(fixture),'12000',json.dumps(inputs)],check=True,capture_output=True)
            shot=ROOT/f'analysis/screen-settings-{tag}.png';target=out/(tag+'.png');target.write_bytes(shot.read_bytes())
            memory=bytearray((ROOT/'analysis/memory-2.bin').read_bytes());memory[::2],memory[1::2]=memory[1::2],memory[::2]
            actual=bytes(memory[0x2ce8:0x2d48]).split(b'\0')[0]
            expected=label+': '+('Вкл' if enabled!=changed else 'Выкл')+('' if changed else '. Менять?')
            assert actual.replace(b'\n',b' ')==encode(expected),(tag,actual,expected)
            assert len(actual.split(b'\n'))==2 and max(map(len,actual.split(b'\n')))<=23,(tag,actual)
            assert memory[0x1aa0]==flags^(mask if changed else 0),(tag,memory[0x1aa0])
            images.append(read_png(target))
            report.append(dict(case=tag,text=expected,lines=[len(x) for x in actual.split(b'\n')],flags_before=flags,flags_after=memory[0x1aa0]))
            print('PASS',tag,flush=True)
w,h,_=images[0];sheet=bytearray(2*w*4*h*3)
for i,(_,_,pixels) in enumerate(images):
    x=(i%2)*w;y=(i//2)*h
    for row in range(h):sheet[((y+row)*2*w+x)*3:((y+row)*2*w+x+w)*3]=pixels[row*w*3:(row+1)*w*3]
png(out/'all-states.png',2*w,4*h,sheet)
(out/'report.json').write_text(json.dumps(dict(rom_sha256=hashlib.sha256(production).hexdigest(),checks=report,scope='Native option composition and bit toggles; test-only UI hooks hold question/confirmation for screenshots'),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
