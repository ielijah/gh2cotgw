"""Apply the reviewed audit edits, retaining exact input backups."""
from pathlib import Path
import json,re,shutil
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
def read(p):return json.loads((R/p).read_text('utf8'))
changes=[]
def save(p,data):
 p=Path(p);dest=O/'before'/p;dest.parent.mkdir(parents=True,exist_ok=True)
 if not dest.exists():shutil.copy2(R/p,dest)
 (R/p).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
def change(e,t,p):
 if e['ru']!=t:changes.append(dict(file=p,offset=e.get('offset'),before=e['ru'],after=t));e['ru']=t
# Keep native field limits; removing the delimiters needs no pointer change.
for p in sorted((R/'mega-drive/translation').glob('*.json')):
 if p.name not in ['reviewed.json','inline.json','relocations.json'] and not p.name.startswith('batch-'):continue
 d=json.loads(p.read_text('utf8'));dirty=False
 if isinstance(d,dict):
  for en,t in list(d.items()):
   if not isinstance(t,str):continue
   if '(' in t or ')' in t:
    new=t.replace('(','').replace(')','')
    if t=='Хорошо (что-то записывает)...':new='Хорошо, запишу...'
    changes.append(dict(file=str(p.relative_to(R)),original=en,before=t,after=new));d[en]=new;dirty=True
  if p.name=='reviewed.json':d['Fur']='Мех';dirty=True
  if p.name=='batch-events.json':d['sandstorm']='песч. буря';dirty=True
 else:
  for e in d:
   if '(' in e['ru'] or ')' in e['ru']:change(e,e['ru'].replace('(','').replace(')',''),str(p.relative_to(R)));dirty=True
 if dirty:save(p.relative_to(R),d)
p='mega-drive/translation/geography.json';d=read(p)
for e in d:
 if e['ru']=='Внутр.Монголия':change(e,'Внутр. Монголия',p)
save(p,d)
p='mega-drive/translation/relocations.json';d=read(p)
for off,en,ru,target,ref in [('03BC1C','shy','застенчивый','131200','04C2FE'),('03D6EE','Ord','Ордо','131240','0369C6')]:
 assert not any(e['source_offset']==off for e in d)
 d.append(dict(source_offset=off,source=en,ru=ru,target=target,references=[ref]))
save(p,d)
p='mega-drive/translation/graphics.json';d=read(p)
for k,t in {'DC':'Лесть','DD':'Образ','DE':'Любовь','DF':'Дары','E0':'Совет','E1':'Уйти','F0':'лет'}.items():d[k]=t
save(p,d)
p='sega-cd/translation/gameplay-dialogue.json';d=read(p)
for e in d:
 if e['ru']=='Внутр.Монголия':change(e,'Внутр. Монголия',p)
 if e['file']=='SMAIN.PRG;1' and e['offset']=='29A1A':change(e,',\nполюблю ли я вас?',p)
 if e['file']=='INIT.PRG;1' and 0x12400<=int(e['offset'],16)<=0x14120 and 'Дети' in e['ru']:
  new=re.sub(r'Дети[^.]*\.?','',e['ru']).strip()
  new=re.sub(r' +\n','\n',new)
  if not new:e['traits_only']=True
  change(e,new,p)
save(p,d)
(O/'translation-edits.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2),'utf8')
print('Changed',len(changes),'existing text records')
