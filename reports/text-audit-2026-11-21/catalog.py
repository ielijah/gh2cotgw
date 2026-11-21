"""Catalogue every applied text field and flag editorial/layout review candidates."""
from pathlib import Path
import json,re,hashlib
O=Path(__file__).resolve().parent;R=O.parents[1]
cd=json.loads((R/'sega-cd/build/manifest.json').read_text('utf8'));md=json.loads((R/'mega-drive/build/manifest.json').read_text('utf8'))
data=[]
for pl,es in [('CD',cd['applied']+cd['text_compositor']['relocated_texts']),('SMD',json.loads((R/'mega-drive/build/applied.json').read_text('utf8')))]:
 for i,e in enumerate(es):
  t=e['ru'];clean=re.sub(r'\x1b[CB][0-9A-F]|\x1b[A-Z]','',t)
  flags=[]
  if re.search(r'[\u3040-\u30ff\u3400-\u9fff\uff61-\uff9f]',t):flags.append('японские знаки')
  if re.search(r'[А-Яа-яЁё][A-Za-z]|[A-Za-z][А-Яа-яЁё]',clean):flags.append('смешение алфавитов')
  if re.search(r'[^\n] {2,}[^\n]',clean):flags.append('двойной пробел')
  if re.search(r' +[,!?;:]',clean):flags.append('пробел перед знаком')
  if '(' in clean or ')' in clean:flags.append('скобки')
  if re.search(r'[А-Яа-яЁё]\.[А-Яа-яЁё]',clean):flags.append('нет пробела после точки')
  if e.get('max_columns') and max(map(len,clean.split('\n')),default=0)>e['max_columns']:flags.append('проверить ширину')
  if e.get('max_lines') and len(clean.split('\n'))>e['max_lines']:flags.append('проверить высоту')
  ptr=(0xc000+e['storage_offset']) if 'storage_offset' in e else ((0xc000 if e.get('file')=='SMAIN.PRG;1' else 0x66000)+int(e.get('destination_offset',e['offset']),16)) if pl=='CD' else int(e['offset'],16)
  data.append(dict(id=f'{pl}-{i:04}',platform=pl,file=e.get('file','ROM'),offset=e['offset'],source_offset=e.get('source_offset',e['offset']),kind=e.get('kind','text'),original=e.get('ja',e.get('en','')),text=t,flags=flags,columns=max(map(len,clean.split('\n')),default=0),lines=len(clean.split('\n')),ptr=ptr,native_stream=e.get('native_stream',False),screens=[],coverage='bytes',max_columns=e.get('max_columns'),max_lines=e.get('max_lines')))
(O/'catalog.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
checks=[]
for pl,p,key,m in [('CD','sega-cd/build/genchou-hishi-ru-experimental.iso','iso_sha256',cd),('SMD','mega-drive/build/genghis2-ru-experimental.gen','rom_sha256',md)]:
 digest=hashlib.sha256((R/p).read_bytes()).hexdigest();assert digest==m[key]
 checks.append(dict(platform=pl,path=p,sha256=digest,fields=sum(e['platform']==pl for e in data)))
(O/'images.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
from collections import Counter
print(len(data),'fields;',Counter(f for e in data for f in e['flags']))
print('flagged',sum(bool(e['flags']) for e in data))
