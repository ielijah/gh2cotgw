from pathlib import Path
import sys,json,struct
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(O));from emulator import *
sys.path.insert(0,str(R/'mega-drive/tools'));from build import encode
rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes();base=(O/'smd-cold.state').read_bytes();e=Emulator(O/'smd-diagnostic.gen')
cat=json.loads((O/'catalog.json').read_text('utf8'));out=[];seen={}
for row in cat:
 if row['platform']!='SMD' or row['kind']!='field' or not row['text'].strip():continue
 raw=encode(row['text']);assert rom[row['ptr']:row['ptr']+len(raw)]==raw
 if raw not in seen:
  s=bytearray(base);wr_md(s,0xff9400,raw+b'\0');wr_md(s,0xff9000,call(0x9c00)+call(0x7df0,0xff9400)+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000)
  e.load(s);e.run(100);path='smd/'+row['id']+'.png';e.shot(O/path);seen[raw]=path
 out.append(dict(field_id=row['id'],image=seen[raw],method='native_fixed_field_probe'))
e.close();(O/'smd-field-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('Fields',len(out),'unique',len(seen))
