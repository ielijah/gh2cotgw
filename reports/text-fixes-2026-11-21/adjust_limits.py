from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
for p in ['mega-drive/translation/geography.json','sega-cd/translation/gameplay-dialogue.json']:
 d=json.loads((R/p).read_text('utf8'))
 for e in d:
  if e['ru']=='Внутр. Монголия':e['ru']='Вн. Монголия'
 (R/p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
p=R/'mega-drive/translation/batch-events.json';d=json.loads(p.read_text('utf8'));del d['sandstorm'];p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
p=R/'mega-drive/translation/relocations.json';d=json.loads(p.read_text('utf8'))
d.append(dict(source_offset='03B02C',source='sandstorm',ru='песчаная буря',target='131280',references=['04B7B0']))
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
