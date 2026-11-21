from pathlib import Path
import sys,json,struct,numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'reports/text-audit-2026-11-21'));from emulator import *
sys.path.insert(0,str(R/'mega-drive/tools'));from build import encode
e=Emulator(O/'diagnostic.gen');base=(O/'cold.state').read_bytes();rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes()
m=json.loads((R/'mega-drive/build/manifest.json').read_text('utf8'));d=m['terminology'];checks=[]
def rd(s,a,n):
 z=bytearray(s[16+(a&65535):16+(a&65535)+n+(n&1)]);z[::2],z[1::2]=z[1::2],z[::2];return bytes(z[:n])
def fresh(name,code,extra=()):
 s=bytearray(base)
 for a,b in extra:wr_md(s,a,b)
 wr_md(s,0xff9000,call(0x9c00)+code+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000)
 e.load(s);e.run(350);e.shot(O/(name+'.png'));return e.state()
for context in ['province','merchant']:
 source=(O/(context+'-12.state')).read_bytes()
 e.load(source);e.run(280,[(30,40,5),(120,130,5)])
 e.shot(O/(context+'-changed-14.png'));changed=e.image().copy();s=e.state()
 e.load((O/(context+'-14.state')).read_bytes());e.run(1)
 assert np.array_equal(changed[72:120,56:248],e.image()[72:120,56:248]),context
 e.load(s);e.run(250,[(30,40,0)]);s=e.state()
 pc=struct.unpack_from('<I',s,144468)[0]
 assert 0xff9000<=pc<0xff9100,(context,'cancel return',hex(pc))
 assert rd(s,0xff0a3a,0x38)==rd(base,0xff0a3a,0x38),(context,'province data changed on cancel')
 checks.append(context+': long to short redraw; B returns; no province changes')
for tag in ['buy-03','sell-03','gift-03']:
 e.load((O/(tag+'.state')).read_bytes());e.run(200,[(30,40,0)]);s=e.state();pc=struct.unpack_from('<I',s,144468)[0]
 assert 0xff9000<=pc<0xff9100,(tag,hex(pc))
 checks.append(tag+': B returns')
for i in range(3):fresh(f'policy-{i}',call(0x7b74,7,9,22)+call(0x7cca,0xff9400)+call(0xeaee,0,i),[(0xff9400,encode('Что важнее?')+b'\0')])
fresh('economy',call(0x7b74,7,9,22)+call(0x7cca,0xff9400)+call(0xeaee,1,0),[(0xff9400,encode('Что важнее?')+b'\0')])
for i in range(16):
 p=int.from_bytes(rom[d['names']+4*i:d['names']+4*i+4],'big')
 price=int.from_bytes(rom[0x2bfc0:0x2bfc4],'big');prefix=int.from_bytes(rom[0x4c776:0x4c77a],'big');suffix=int.from_bytes(rom[0x2da92:0x2da96],'big')
 fresh(f'price-{i:02}',call(0x6c22,p)+call(0x6c3a,price)+call(0x6c50,1200)+call(0x6c3a,0x3c060)+call(0x7df0,0xff2ce8))
 q=int.from_bytes(rom[d['objects']+4*i:d['objects']+4*i+4],'big')
 fresh(f'quantity-{i:02}',call(0x6c22,prefix)+call(0x6c3a,q)+call(0x6c3a,suffix)+call(0x7df0,0xff2ce8))
e.close();(O/'interaction-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8');print('\n'.join(checks))
