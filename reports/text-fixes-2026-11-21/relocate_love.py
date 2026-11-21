from pathlib import Path
import json,shutil
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
p=R/'sega-cd/translation/gameplay-dialogue.json';d=json.loads(p.read_text('utf8'))
e=next(e for e in d if e['file']=='SMAIN.PRG;1' and e['offset']=='29A1A');d.remove(e)
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
p=R/'sega-cd/translation/relocated-text.json';b=O/'before/sega-cd/translation/relocated-text.json'
if not b.exists():shutil.copy2(p,b)
d=json.loads(p.read_text('utf8'));e.update(native_stream=True,references=[dict(file='SMAIN.PRG;1',offset='2361E',before='00035a1a')]);d.append(e)
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
p=R/'sega-cd/translation/interface.json';b=O/'before/sega-cd/translation/interface.json'
if not b.exists():shutil.copy2(p,b)
d=json.loads(p.read_text('utf8'))
for e in d:
 if e['offset']=='2AD04':e['ru']='Что удалить?\nНужно '
 if e['offset']=='2ACF2':e['ru']=' блоков'
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
