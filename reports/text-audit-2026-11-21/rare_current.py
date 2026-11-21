from pathlib import Path
import sys,json,struct
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(O));from emulator import *
p=R/'sega-cd/analysis/rare-graphics-audit/native.py'
src=p.read_text('utf8').split("assert (R/'analysis/turn-deployment/cold-hash.txt')")[0]
src=src.replace('O=Path(__file__).resolve().parent;R=O.parents[1]',f'O=Path({str(O/"graphics/cd")!r});R=Path({str(R/"sega-cd")!r})')
g={'__file__':str(p),'__name__':'__main__'};exec(compile(src,str(p),'exec'),g)
raw=g['raw'];encode=g['encode'];pairs=g['pairs']
D=O/'rare';D.mkdir(exist_ok=True);e=Emulator(R/'sega-cd/build/playable-dub/game.cue');base=(O/'ui/text-details/background.state').read_bytes();out=[]
def speech(tag,b):
 s=bytearray(base);wr_cd(s,0x7d800,b+b'\0');wr_cd(s,0x7da00,call(0x130aa,0x7d800)+WAIT);struct.pack_into('<I',s,1016136,0x7da00);e.load(s);e.run(300);e.shot(D/(tag+'.png'));out.append(dict(image='rare/'+tag+'.png',title=tag,method='native_composed_probe'))
for off,tag in [(0x27c2a,'changchun-rumour'),(0x27c02,'changchun-invitation'),(0x27ae8,'changchun-question'),(0x27ace,'changchun-insist'),(0x27b12,'changchun-medicine'),(0x27b2c,'changchun-immortality'),(0x27b58,'changchun-honesty'),(0x27b74,'changchun-apology'),(0x27b98,'changchun-strength'),(0x27834,'old-age'),(0x27a88,'rich-harvest'),(0x2abde,'unformatted-memory'),(0x2ad58,'insufficient-memory')]:speech(tag,raw(off))
name=encode('Темучин',pairs);wife=encode('Бортэ',pairs)
speech('birth',name+raw(0x270a4)+raw(0x277fc)+raw(0x277f4)+raw(0x277ee)+wife+raw(0x277e0))
speech('wife-death',raw(0x2793e)+wife+raw(0x277c0));speech('successor',name+raw(0x278aa));speech('rebellion',encode('Монголия',pairs)+raw(0x29840))
for off,tag in [(0x27988,'epidemic'),(0x2798e,'drought'),(0x27994,'typhoon'),(0x2799a,'cold'),(0x279a0,'sandstorm')]:speech(tag,raw(0x27a02)+raw(off)+raw(0x279f0))
e.close();(O/'rare-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('Rare native screens',len(out))
