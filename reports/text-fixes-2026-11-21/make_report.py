from pathlib import Path
import json,hashlib,html,shutil,zipfile,re
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;A=R/'reports/text-audit-2026-11-21'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
baseline=read(A/'audit-data.json');md=read(R/'mega-drive/build/applied.json');cd=read(R/'sega-cd/build/manifest.json')
original={f['id']:f for f in baseline['findings']}
if (O/'original-findings.json').exists():original={f['id']:f for f in read(O/'original-findings.json')}
else:dump(O/'original-findings.json',list(original.values()))
old={e['id']:e for e in baseline['catalog']}
descriptions={
'F01':('Память: текст и пустой список','Вопрос и число разделены на две строки. Ошибочное значение FFFF больше не принимается за число записей: ложные строки −1 и 0 исчезли. При пустом списке: «Нет записей / Нужно 119 блоков». Число рассчитывается по свободной памяти.', ['cd-memory.png']),
'F02':('Оставшиеся английские слова SMD','Fur → Мех; shy → застенчивый; Ord → Ордо. Для длинных переводов перенесены строки и исправлены ссылки. Реплика о сыне проверена в составленном виде, настройка ордо — штатным обработчиком.', ['smd-fur.png','smd-shy-composed.png','smd-ordo.png']),
'F03':('Графические надписи SMD','Семь надписей заменены русскими по образцу CD: Лесть, Образ, Любовь, Дары, Совет, Уйти, лет. Старые подписи японских раскладок приведены к CD: Ру и две пустые плашки. Русская клавиатура и её 70 клавиш сохранены.', ['smd-keyboard.png']),
'F04':('Скобки в SMD','Скобки убраны из всех 70 отмеченных полей: 67 подписей интерфейса и 3 фрагментов повествования. В рассказе о курултае поставлены запятые; «Хорошо, запишу...» заменяет ремарку в скобках. Все 70 полей сняты через игровой вывод текста.', ['smd-SMD-0017.png','smd-SMD-0290.png']),
'F05':('Реплика в ордо CD','Теперь: «Темучин, / полюблю ли я вас?» Имя отделено запятой, вопрос занимает вторую строку. Проверены короткое и длинное имена.', ['cd-love-short.png','cd-love-long.png']),
'F06':('Пробелы в названиях','В обеих версиях — «Вн. Монголия», чтобы сохранить пробел и уложиться в штатное поле. В SMD «песч.буря» заменено полным «песчаная буря».', ['cd-inner-mongolia.png','smd-inner-mongolia.png','smd-sandstorm.png']),
'F07':('Повтор свойств детей в карточках CD','Повтор удалён из 30 биографий. В 8 сохранён остальной текст; в 22 нижнее описание стало пустым. Верхний блок свойств детей сохранён. Для пустых описаний добавлен отдельный проход без печати тела. Все 84 карточки повторно сняты после холодного входа в справочник.', ['cd-wife-001.png','cd-wife-004.png'])}
resolved=[]
for fid,(title,body,images) in descriptions.items():
 before=[]
 for i,src in enumerate(original[fid]['images']):
  dst=f'before-{fid}-{i:02}.png';shutil.copy2(A/src,O/dst);before.append(dst)
 resolved.append(dict(id=fid,title=title,platform=original[fid]['platform'],status='Исправлено',body=body,before=before,after=images))
images=[]
for platform,p,key in [('CD','sega-cd/build/genchou-hishi-ru-experimental.iso','iso_sha256'),('SMD','mega-drive/build/genghis2-ru-experimental.gen','rom_sha256')]:
 digest=hashlib.sha256((R/p).read_bytes()).hexdigest();manifest=cd if platform=='CD' else read(R/'mega-drive/build/manifest.json');assert manifest[key]==digest
 images.append(dict(platform=platform,path=p,sha256=digest))
checks=[dict(name=n,status='Пройдено') for n in ['CD: проверка образа, указателей, шрифтов, размещения и обоих комплектов CUE','SMD: IPS, контрольная сумма, переводы, указатели, графика и клавиатура','BRAM: ошибка FFFF, 0/1/5/10 записей и 9 вариантов нехватки места','Все 84 обработчика карточек жён, включая 22 пустых описания','Все 453 исходных биографии, сохранность истории и лимиты строк','Составление реплик: имена, цены, номера легионов и тактическая панель','342 случая подписей сохранений, чтение BRAM и границы памяти']]
visual=read(O/'card-header-check.json')
assert visual['identical']==84 and visual['unchanged_cards']==54 and visual['changed_bodies']==30
checks.append(dict(name='Сравнение снимков: все 84 заголовка сохранены; ровно 30 описаний изменены; остальные 54 карточки совпали полностью',status='Пройдено'))
data=dict(date='21 ноября 2026',findings=resolved,observations=[dict(id='F08',status='Не является ошибкой',body='Три японские подписи CD не загружаются штатным справочником. Они остаются справочными ресурсами, без изменения ROM.')],excluded=['F09'],images=images,checks=checks,captures=read(O/'captures.json'))
dump(O/'resolutions.json',data)
def esc(t):return html.escape(str(t),quote=True)
def picture(p,label):return f'<figure><a href="{esc(p)}"><img loading="lazy" src="{esc(p)}" alt="{esc(label)}"></a><figcaption>{esc(label)}</figcaption></figure>'
parts=[]
for f in resolved:
 before=''.join(picture(p,'До исправления') for p in f['before'][:3]);after=''.join(picture(p,'После исправления') for p in f['after'])
 extra=''
 if f['id']=='F03':
  captions=read(R/'mega-drive/translation/graphics.json')
  extra='<h3>Ресурсы до / после</h3><p class="muted">Пиксели из образов; условная палитра, без реконструкции текста.</p><div class="assets">'+''.join('<div><b>'+esc(captions[f'{n:02X}'] or 'Пустая плашка')+'</b>'+picture(f'smd-graphic-{n:02x}-before.png','До')+picture(f'smd-graphic-{n:02x}-after.png','После')+'</div>' for n in [0xdc,0xdd,0xde,0xdf,0xe0,0xe1,0xf0,4,5,6])+'</div>'
 parts.append(f'<article id="{f["id"]}"><div class="meta">{f["id"]} · {f["platform"]} · Исправлено</div><h2>{esc(f["title"])}</h2><p>{esc(f["body"])}</p><details><summary>Показать прежний вид</summary><div class="gallery">{before}</div></details><div class="gallery">{after}</div>{extra}</article>')
fields=[]
for fid in original['F04']['fields']:
 before=old[fid];e=next(e for e in md if e.get('source_offset',e['offset'])==before['source_offset'])
 assert '(' not in e['ru'] and ')' not in e['ru']
 fields.append(dict(id=fid,before=before['text'],after=e['ru'],image=f'smd-{fid}.png'))
dump(O/'parentheses-edits.json',fields)
fieldhtml=''.join('<div class="tile"><b>'+esc(x['id'])+'</b><p>'+esc(x['before'])+' → '+esc(x['after'])+'</p>'+picture(x['image'],'Вывод исправленного поля')+'</div>' for x in fields)
wives=cd['catalog_index']['wives'];names=wives['names']
wifehtml=''.join('<div class="tile"><b>'+esc(names[i])+'</b>'+picture(f'cd-wife-{i:03}.png',names[i])+'</div>' for i in range(84))
css='''*{box-sizing:border-box}body{margin:0;background:#f3f1e9;color:#202c30;font:16px/1.55 "Segoe UI",Arial,sans-serif}main{max-width:1240px;margin:auto;padding:32px 24px 64px}h1{font-size:38px;line-height:1.15;margin:12px 0}h2{font-size:24px;line-height:1.3}h3{font-size:18px}header{border-bottom:2px solid #176853;padding-bottom:24px}.eyebrow,.meta{font-size:13px;color:#176853;font-weight:700}.lead{font-size:19px}.note{background:#e7eee5;border-left:4px solid #176853;padding:15px 20px;margin:20px 0}nav{display:flex;gap:10px;flex-wrap:wrap;margin:20px 0}a{color:#176853}nav a{background:white;padding:7px 14px;border-radius:5px}article,.panel{background:#fffefa;border:1px solid #d7ddd4;border-radius:9px;padding:22px;margin:20px 0}figure{margin:0}figcaption{font-size:13px;color:#5c6969;margin:5px 0 15px}img{image-rendering:pixelated;width:384px;max-width:100%;height:auto;border:1px solid #b9c6bd;background:#151a16}.gallery{display:flex;gap:20px;flex-wrap:wrap;margin:16px 0}.gallery figure{max-width:100%}.assets{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:20px}.assets img{width:auto;max-width:100%}.assets figure{margin-top:9px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px}.tile{border:1px solid #d7ddd4;padding:14px;border-radius:5px}.tile img{width:256px}.muted,small{color:#5c6969}summary{font-weight:600;cursor:pointer;padding:9px 0}code{overflow-wrap:anywhere;font-size:12px}li{margin:7px 0}.hashes{display:grid;gap:12px}.hashes div{background:#eee;padding:12px}@media(max-width:700px){main{padding:20px 14px}h1{font-size:28px}article,.panel{padding:15px}}@media print{body{background:white}nav{display:none}article{break-inside:avoid}img{width:256px}}'''
page='<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Исправления F01–F07 · CD и SMD</title><style>'+css+'</style></head><body><main><header><div class="eyebrow">21 НОЯБРЯ 2026 · CD И SMD</div><h1>Замечания исправлены</h1><p class="lead">F01–F07 закрыты. Ниже — изменения и снимки пересобранных версий.</p><div class="note"><b>F09 исключено из замечаний по вашему указанию.</b><br>F08 — неиспользуемые подписи CD; остаётся справочным наблюдением.</div><p class="muted">Кадры получены в эмуляторе. Полные карточки и штатные окна проверены отдельно от изолированных текстовых полей. Снимки не означают полного прохождения всех редких событий.</p></header><nav>'+''.join(f'<a href="#{f["id"]}">{f["id"]}</a>' for f in resolved)+'<a href="#all-wives">84 карточки</a><a href="#all-labels">70 полей SMD</a><a href="#checks">Проверки</a></nav>'+''.join(parts)
page+='<section class="panel" id="all-wives"><h2>Все 84 карточки жён</h2><p>Справочник открыт с холодного запуска новой CD-сборки; карточки вызваны штатными процедурами из этого состояния.</p><details><summary>Открыть галерею</summary><div class="grid">'+wifehtml+'</div></details></section>'
page+='<section class="panel" id="all-labels"><h2>Все 70 полей SMD без скобок</h2><p>Это изолированный вывод поля игровым механизмом. Он подтверждает перевод и буквы, но не все сочетания подстановок в исходных окнах.</p><details><summary>Открыть галерею</summary><div class="grid">'+fieldhtml+'</div></details></section>'
page+='<section class="panel" id="checks"><h2>Проверки окончательных сборок</h2><ul>'+''.join('<li>'+esc(c['name'])+' — пройдено</li>' for c in checks)+'</ul><div class="gallery">'+picture('cd-cold-route.png','Обычный запуск: карта')+picture('cd-catalog-route.png','Обычный запуск: справочник')+'</div><p>Оба CD-комплекта пересобраны; музыка сохранена без изменений. Пользовательские сохранения не менялись.</p><h3>Образы, к которым относятся новые снимки</h3><div class="hashes">'+''.join('<div><b>'+i['platform']+'</b><br><code>'+esc(i['path'])+'<br>SHA-256: '+i['sha256']+'</code></div>' for i in images)+'</div></section><footer><p>F08: 気丈, 利発, 見識 — неиспользуемые графические ресурсы справочника CD. Проверенный штатный загрузчик обрабатывает индексы 0–4; эти подписи имеют индексы 5–7. Изменений не требуется.</p></footer></main></body></html>'
(O/'report.html').write_text(page,'utf8')
# Retain the complete earlier inventory as a clearly labelled baseline.
baseline['observations']=[original['F08']];baseline['excluded_findings']=['F09'];baseline['resolutions']='../text-fixes-2026-11-21/report.html'
baseline['findings']=[]
for f in resolved:
 e=dict(original[f['id']]);e['status']='Исправлено — см. новый отчёт до/после';e['body']='При первоначальной проверке: '+e['body'];e['proposal']=f['body'];e['resolution_link']='../text-fixes-2026-11-21/report.html#'+f['id'];baseline['findings'].append(e)
dump(A/'audit-data.json',baseline);(A/'audit-data.js').write_text('const AUDIT='+json.dumps(baseline,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+';','utf8')
p=A/'report.html';s=p.read_text('utf8')
s=s.replace('Аудит перевода · 21 ноября 2026 · текущие сборки','Аудит перевода · 21 ноября 2026 · исходная проверка')
s=s.replace('Реестр строк, снимки текущего вывода, графические надписи и список оставшихся проблем. Образы игры в ходе аудита не исправлялись.','Реестр и снимки первоначальной проверки сохранены для сравнения. F01–F07 исправлены в новых сборках; F08 перенесено в справку, F09 исключено из замечаний.')
if 'id="fixes-notice"' not in s:s=s.replace('<div class="metrics"','<div class="note" id="fixes-notice"><b>Замечания проработаны.</b> <a href="../text-fixes-2026-11-21/report.html">Открыть новый отчёт со снимками до/после</a>. Реестр ниже показывает состояние до исправлений.</div><div class="metrics"',1)
s=s.replace('Что осталось поправить','Закрытые замечания')
s=s.replace('Сначала показаны проблемы, которые подтверждены выводом игры; ниже — замечания к ресурсам и редактуре. Скриншот открывается в исходном размере по нажатию.','Все семь рабочих замечаний исправлены. Снимки в этом разделе показывают прежний вид; новый вид — в отчёте до/после.')
s=s.replace('<th>Текущий текст</th>','<th>Текст до исправлений</th>')
s=s.replace('Байты всех полей реестра сверены с текущими сборками','Байты всех полей реестра сверены со сборками первоначальной проверки')
if 'f.resolution_link?' not in s:s=s.replace('<p class="proposal">${esc(f.proposal)}</p>','<p class="proposal">${esc(f.proposal)}</p>${f.resolution_link?`<p><a href="${f.resolution_link}">Посмотреть исправление и новые снимки</a></p>`:\'\'}')
p.write_text(s,'utf8')
paths=set(re.findall(r'(?:src|href)="([^"]+)"',page))
for p in paths:
 if not p.startswith('#'):assert (O/p).is_file(),p
with zipfile.ZipFile(O.with_suffix('.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted([O/'report.html',O/'resolutions.json',O/'parentheses-edits.json',O/'card-header-check.json']+list(O.glob('*.png'))):z.write(p,O.name+'/'+p.name)
with zipfile.ZipFile(O.with_suffix('.zip')) as z:assert z.testzip() is None
print('Report: 7 resolved, F08 informational, F09 excluded; 84 cards, 70 SMD fields; all links exist; ZIP validated')
