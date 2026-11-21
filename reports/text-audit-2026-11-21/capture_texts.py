"""Render isolated CD fields with the game renderer; not a simulation of event logic."""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emulator import *
O=Path(__file__).resolve().parent;R=O.parents[1];D=O/'cd-text';D.mkdir(exist_ok=True)
v=json.loads((R/'sega-cd/analysis/disc-inventory.json').read_text('utf8'));im=(R/'sega-cd/build/genchou-hishi-ru-experimental.iso').read_bytes();m=json.loads((R/'sega-cd/build/manifest.json').read_text('utf8'))
files={f['path']:im[f['lba']*2048:f['lba']*2048+m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
entries=m['applied']+m['text_compositor']['relocated_texts'];cat=json.loads((O/'catalog.json').read_text('utf8'))
e=Emulator(R/'sega-cd/build/playable-dub/game.cue');base=(O/'ui/text-details/background.state').read_bytes();seen={};out=[]
for i,entry in enumerate(entries):
 text=entry['ru'];kind=entry.get('kind','text');field_id=f'CD-{i:04}'
 if kind=='biography' or '%' in text or not text.strip():continue
 if len(text.split('\n'))>2 or len(text)>80:continue
 if 'storage_offset' in entry:raw=files['SMAIN.PRG;1'][entry['storage_offset']:].split(b'\0')[0]
 else:raw=files[entry['file']][int(entry.get('destination_offset',entry['offset']),16):].split(b'\0')[0]
 if raw in seen:out.append(dict(field_id=field_id,image=seen[raw],method='native_speech_probe'));continue
 s=bytearray(base);wr_cd(s,0x7d800,raw+b'\0');wr_cd(s,0x7da00,call(0x130aa,0x7d800)+WAIT);struct.pack_into('<I',s,1016136,0x7da00)
 e.load(s);e.run(100);p=D/(field_id+'.png');e.shot(p);seen[raw]='cd-text/'+p.name
 out.append(dict(field_id=field_id,image=seen[raw],method='native_speech_probe'))
 if len(seen)%100==0:print('CD text',len(seen),flush=True);(O/'cd-text-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
e.close();(O/'cd-text-captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('CD unique native text captures',len(seen),flush=True)
