from pathlib import Path
import sys,json,struct
O=Path(__file__).resolve().parent;R=O.parents[1];sys.path.insert(0,str(O));from emulator import *
e=Emulator(O/'smd-diagnostic.gen');base=(O/'smd-cold.state').read_bytes();rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes();out=[]
for n,(off,t,meaning,ref) in enumerate([(0x39ede,'Fur','Мех',0x4a522),(0x3bc1c,'shy','застенчивый / застенчивая',0x4c2fe),(0x3d6ee,'Ord','Ордо',0x369c6)]):
 assert rom[off:off+len(t)]==t.encode();assert rom[ref:ref+4]==struct.pack('>I',off)
 s=bytearray(base);wr_md(s,0xff9000,call(0x9c00)+call(0x7df0,off)+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000);e.load(s);e.run(150)
 path='smd/untranslated-'+t+'.png';e.shot(O/path)
 out.append(dict(id=f'SMD-U{n+1:03}',platform='SMD',file='ROM',offset=f'{off:06X}',source_offset=f'{off:06X}',kind='untranslated',original=t,text=t,flags=['не переведено'],columns=len(t),lines=1,ptr=off,screens=[path],coverage='native_speech_probe',reference=f'{ref:06X}',suggestion=meaning))
s=bytearray(base);wr_md(s,0xff9000,call(0x9c00)+call(0x369c4)+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000);e.load(s);e.run(500);e.shot(O/'smd/ordo-native.png');e.close()
(O/'residual-smd-confirmed.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('Confirmed 3 untranslated SMD strings; current references and native rendering')
