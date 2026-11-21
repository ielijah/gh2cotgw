"""Cold game route plus native speech rendering, using an isolated diagnostic ROM."""
from pathlib import Path
import sys,struct,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emulator import *
O=Path(__file__).resolve().parent;R=O.parents[1];D=O/'smd';D.mkdir(exist_ok=True)
rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes()
route=[[1900,1910,3],[3000,3010,3],[4100,4110,8],[5100,5110,8],[5500,5510,8],[6400,6410,8],[7200,7210,8]]+[[t,t+10,8] for t in range(8100,15001,600)]
e=Emulator(R/'mega-drive/build/genghis2-ru-experimental.gen')
times={1800:'intro',4000:'new-game',4500:'scenario',5300:'players',6800:'country',7800:'options',11500:'orders',12100:'prompt',13200:'commands',15200:'economy'}
e.run(15300,route,{n:D/(name+'.png') for n,name in times.items()});e.close()
r=bytearray(rom);at=len(r)
driver=call(0x7df0,0x394c6)+bytes.fromhex('60fe')
seed=bytes.fromhex('4eb900009c0041f9')+struct.pack('>I',at+34)+bytes.fromhex('43f900ff9000303c')+struct.pack('>H',len(driver)-1)+bytes.fromhex('12d851c8fffc4ef900ff9000')
assert len(seed)==34
r.extend(seed+driver);r[0xa436:0xa43c]=bytes.fromhex('4eb9')+struct.pack('>I',at);r[0x1a4:0x1a8]=struct.pack('>I',len(r)-1)
p=O/'smd-diagnostic.gen';p.write_bytes(r)
e=Emulator(p);e.run(12000,route);base=e.state();pc=0xff9000+len(driver)-2;needle=struct.pack('<I',pc);hits=[i for i in range(len(base)) if base.startswith(needle,i)]
assert len(hits)==1,(hex(pc),hits)
pcpos=hits[0];(O/'smd-cold.state').write_bytes(base);e.shot(D/'native-probe.png');print('SMD native PC state offset',pcpos,flush=True)
cat=json.loads((O/'catalog.json').read_text('utf8'));seen={};out=[]
for entry in cat:
 if entry['platform']!='SMD' or entry['kind']=='field' or not entry['text'].strip() or '%' in entry['text']:continue
 text=entry['text'];key=text
 if key in seen:out.append(dict(field_id=entry['id'],image=seen[key],method='native_speech_probe'));continue
 s=bytearray(base);code=call(0x9c00)+call(0x7df0,entry['ptr'])+bytes.fromhex('60fe');wr_md(s,0xff9000,code);struct.pack_into('<I',s,pcpos,0xff9000);e.load(s);e.run(100)
 path=D/(entry['id']+'.png');e.shot(path);seen[key]='smd/'+path.name
 out.append(dict(field_id=entry['id'],image=seen[key],method='native_speech_probe'))
 if len(seen)%100==0:print('SMD text',len(seen),flush=True);(O/'smd-text-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
e.close();(O/'smd-text-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('SMD unique native text captures',len(seen),flush=True)
