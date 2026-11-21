"""Native selector screenshots, isolated emulator and scratch cursor presets."""
from pathlib import Path
import sys,json,struct
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'reports/text-audit-2026-11-21'));from emulator import *
sys.path.insert(0,str(R/'mega-drive/tools'));from build import encode
rom=bytearray((R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes());at=len(rom)
driver=call(0x7df0,0x394c6)+bytes.fromhex('60fe')
seed=bytes.fromhex('4eb900009c0041f9')+struct.pack('>I',at+34)+bytes.fromhex('43f900ff9000303c')+struct.pack('>H',len(driver)-1)+bytes.fromhex('12d851c8fffc4ef900ff9000')
rom.extend(seed+driver);rom[0xa436:0xa43c]=bytes.fromhex('4eb9')+struct.pack('>I',at)
# QA-only: retain requested cursor even when taking the normal first-entry path.
rom[0x2b19e:0x2b1a0]=bytes.fromhex('6016');rom[0x2d58a:0x2d58c]=bytes.fromhex('6012')
rom[0x1a4:0x1a8]=struct.pack('>I',len(rom)-1)
p=O/'diagnostic.gen';p.write_bytes(rom)
e=Emulator(p)
route=[[1900,1910,3],[3000,3010,3],[4100,4110,8],[5100,5110,8],[5500,5510,8],[6400,6410,8],[7200,7210,8]]+[[t,t+10,8] for t in range(8100,15001,600)]
e.run(12000,route);base=e.state();(O/'cold.state').write_bytes(base)
out=[]
def rd(s,a,n):
    z=bytearray(s[16+(a&65535):16+(a&65535)+n+(n&1)]);z[::2],z[1::2]=z[1::2],z[::2];return bytes(z[:n])
def run(name,code,extra=(),frames=300,state=None,inputs=()):
    s=bytearray(state or base)
    if state is None:
        wr_md(s,0xff9000,call(0x9c00)+code+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000)
    for a,b in extra:wr_md(s,a,b)
    e.load(s);e.run(frames,inputs);e.shot(O/(name+'.png'))
    s=e.state();(O/(name+'.state')).write_bytes(s);out.append(name)
    return s
province=int.from_bytes(rd(base,0xff1a90,4),'big')
print('province',hex(province),flush=True)
for context,entry,cursor in [('province',0x2b12a,0xff27a8),('merchant',0x2d556,0xff27d8)]:
    for i in range(16):
        x=(4+8*((i%8)//4)) if context=='province' else (3+9*((i%8)//4))
        s=run(f'{context}-{i:02}',call(entry,0xff9400,0),[(0xff9400,encode('Выберите войска')+b'\0'),(cursor,struct.pack('>HHH',(i//8)<<8,x,18+2*(i%4)))])
        pc=struct.unpack_from('<I',s,144468)[0]
        assert 0x100<=pc<len(rom),(context,i,hex(pc))
    print(context,'captured',flush=True)
for mode,count in [('gift',10),('sell',11),('buy',12)]:
    for i in range(count):
        run(f'{mode}-{i:02}',call(0x7df0,0xff9400)+call(0xe314,mode=='buy',0,0,0,int.from_bytes(rd(base,0xff1a8c,4),'big'))+call(0xe430,13,12,count,1),
            [(0xff9400,encode('Выберите товар')+b'\0'),(0xff202e,struct.pack('>HH',3+9*(i//4),18+2*(i%4)))])
    print(mode,'captured',flush=True)
for i in range(4):
    run(f'merchant-name-{i}',call(0x7df0,0xff9400)+call(0xea0a,i,0),[(0xff9400,encode('Какой купец?          ')+b'\0')])
for i in range(3):run(f'policy-{i}',call(0x7df0,0xff9400)+call(0xeaee,3,i),[(0xff9400,encode('Что важнее?           ')+b'\0')])
run('economy',call(0x7df0,0xff9400)+call(0xeaee,2,0),[(0xff9400,encode('Что важнее?           ')+b'\0')])
e.close();(O/'captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print('Captured',len(out),flush=True)
