from pathlib import Path
import json, re, sys
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r/'tools'))
from scenario_names import valid_offset
norm=lambda s:re.sub(r'\x1b[KH]','',s)
md=json.loads((r/'translation/mega-drive-reference.json').read_text('utf8'))['people']
preferred=json.loads((r/'translation/royal-name-map.json').read_text('utf8'))
for ja,v in json.loads((r/'translation/remaining-name-map.json').read_text('utf8')).items():preferred.setdefault(ja,v[0])
for filename in ('bulk-name-map','kanji-name-map'):
 for ja,key in json.loads((r/f'translation/{filename}.json').read_text('utf8')).items():
  if key in md:preferred.setdefault(ja,md[key])
rows=[]
for filename in ('interface','gameplay-dialogue'):
 for e in json.loads((r/f'translation/{filename}.json').read_text('utf8')):
  if e['file']=='SMAIN.PRG;1' and valid_offset(int(e['offset'],16)):
   rows.append(dict(e,source_file=filename))
for e in rows:
 full=preferred.get(norm(e['ja']))
 if full and len(e['ru'])<len(full)<=14:
  print(e['offset'],repr(norm(e['ja'])),e['ru'],'->',full,e.get('md_key'))
long=[dict(offset=e['offset'],ru=e['ru'],columns=(len(e['ru'])+1)//2*2) for e in rows if len(e['ru'])>10]
print('Fixed-record entries',len(rows),'already longer than old plate',len(long),'unique',len({e['ru'] for e in long}))
(r/'analysis/expanded-name-audit.json').write_text(json.dumps({'existing_long_names':long},ensure_ascii=False,indent=2)+'\n','utf8')
