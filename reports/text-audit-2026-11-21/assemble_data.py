from pathlib import Path
import json,re,collections,sys,hashlib
O=Path(__file__).resolve().parent;R=O.parents[1]
def read(p):return json.loads((O/p).read_text('utf8'))
cat=read('catalog.json');cards=read('cards.json');m=json.loads((R/'sega-cd/build/manifest.json').read_text('utf8'));by={e['id']:e for e in cat}
for fn in ['cd-text-captures.json','smd-text-captures.json','smd-field-captures.json']:
 for r in read(fn):
  e=by[r['field_id']];e['screens']=list(dict.fromkeys(e['screens']+[r['image']]));e['coverage']=r['method']
namebyoff={int(e['offset'],16):e['text'] for e in cat if e['platform']=='CD' and e['file']=='INIT.PRG;1' and e['kind']=='person_name'}
for c in cards:
 e=by[c['field_id']];e['screens']=[c['image']];e['coverage']='native_catalogue_card';c['text']=e['text']
 c['name']=m['catalog_index']['wives']['names'][c['index']] if c['group']=='women' else namebyoff.get(m['catalog_index']['record_start']+m['catalog_index']['order'][c['index']]*20,'Карточка '+str(c['index']+1)) if c['group']=='men' else 'Ребёнок '+str(c['index']+1)
extra=[]
def add(t,file,off,kind,screens=(),coverage='bytes',note=''):
 row=dict(id=f'CD-X{len(extra)+1:03}',platform='CD',file=file,offset=f'{off:X}',source_offset=f'{off:X}',kind=kind,original='',text=t,flags=[],columns=max(map(len,t.split('\n')),default=0),lines=len(t.split('\n')),ptr=(0xc000 if file=='SMAIN.PRG;1' else 0x66000)+off,screens=list(screens),coverage=coverage,note=note)
 extra.append(row);return row
wives=m['catalog_index']['wives']['order']
for i,e in enumerate(m['women_traits']['records']):add(e['text'],'INIT.PRG;1',e['offset'],'women_trait',[f'cards/women-{wives.index(i):03}.png'],'native_catalogue_card')
for e in m['text_compositor']['recruitment_text']['records']:
 add(e['ru'],'SMAIN.PRG;1',e['offset'],'recruitment_composition',note='Форма набора в провинции; проверена штатная процедура и все 16 названий.')
 add(e['merchant_ru'],'SMAIN.PRG;1',e['offset'],'merchant_composition',[f'ui/recruitment/unit-{e["id"]:02}.png'],'native_fixture','Составная реплика; адрес общего шаблона, слово «Нанимать» подставляется обработчиком торговца.')
 add(e['name'],'SMAIN.PRG;1',e['name_offset'],'unit_name')
for bank in m['text_compositor']['chronicle_tables']['banks']:
 for i,t in enumerate(bank['ru']):add(t,'SMAIN.PRG;1',bank['offset']+i*bank['stride'],'chronicle_bank')
e=m['text_compositor']['battle_text'];add(e['ru'],'SMAIN.PRG;1',e['text'],'battle_composition')
e=m['text_compositor']['start_prompt'];add(e['ru'],'SMAIN.PRG;1',e['offset'],'interface')
e=m['text_compositor']['harem_options'];add(e['option'],'SMAIN.PRG;1',e['text'],'interface',['ui/settings/cards-on.png'],'native_fixture')
cat+=extra+read('residual-smd-confirmed.json')
same={e['text'].strip():e for e in cat if e['screens']}
for e in cat:
 if not e['screens'] and e['text'].strip() in same:
  e['screens']=same[e['text'].strip()]['screens'][:1];e['coverage']='native_shared_text_probe'
 # Do not confuse field padding or printf placeholders with missing spaces.
 t=re.sub(r'%[-+0-9]*[ds]','0',e['text']);t=re.sub(r'\x1b[CB][0-9A-F]|\x1b[A-Z]','',t)
 flags=['не переведено'] if e['kind']=='untranslated' else []
 if '(' in t or ')' in t:flags.append('скобки')
 if re.search(r'\S {2,}\S',t):flags.append('двойной пробел')
 if re.search(r' +[,!?;:]',t):flags.append('пробел перед знаком')
 if re.search(r'[А-Яа-яЁё]\.[А-Яа-яЁё]',t):flags.append('нет пробела после точки')
 if re.search(r'[А-Яа-яЁё][A-Za-z]|[A-Za-z][А-Яа-яЁё]',t):flags.append('смешение алфавитов')
 e['flags']=flags
 e['note']=e.get('note','')
 if not e['screens']:e['note']+=' '+('Подстановка имён/чисел: нужен составной экран.' if '%' in e['text'] else 'Отдельный экран для этого поля не снят.')
by={e['id']:e for e in cat}
def imgs(*ids):return list(dict.fromkeys(p for id in ids for p in by[id]['screens'][:1]))
findings=[
 dict(id='F01',priority='Высокая',platform='CD',title='Удаление записи: две реплики слиплись',status='Подтверждено обычным запуском',body='В ветке нехватки памяти вопрос «Какую запись удалить?» и число требуемых блоков оказываются на одной строке без разделителя: «Удалить?1196блоков нужно». Список при этом показывает −1 и нули; корректность самих значений отдельно не установлена.',proposal='Разделить вопрос и сообщение о месте, добавить пробел перед «блоков»; проверить значения списка на пустой/неформатированной памяти.',images=['screens/cd-route-5800.png'],fields=['CD-0017'],scope='Холодный запуск текущего CUE, без картриджа памяти; кадр 5800 маршрута.'),
 dict(id='F02',priority='Средняя',platform='SMD',title='Остались Fur, shy и Ord',status='Байты, действующие ссылки и штатный вывод',body='Fur находится в таблице товаров, shy — в таблице описаний, Ord — в обработчике настройки Ордо. Ord воспроизведено непосредственно в окне настройки. Наличие строки в действующей таблице не означает, что все её ветки уже пройдены вручную.',proposal='Мех; застенчивый/застенчивая с учётом контекста; Ордо.',images=['smd/ordo-native.png','smd/untranslated-Fur.png','smd/untranslated-shy.png'],fields=['SMD-U001','SMD-U002','SMD-U003'],scope='Прямые ссылки: 04A522 → 039EDE, 04C2FE → 03BC1C, 0369C6 → 03D6EE.'),
 dict(id='F03',priority='Средняя',platform='SMD',title='Японские надписи в графическом банке',status='Подтверждено в ресурсах; доступность в игре не установлена',body='Японские подписи сохраняются в ресурсах DC, DD, DE, DF, E0, E1 и F0. Рядом с ними есть ещё три знака/сокращения 04–06. Их нельзя считать семью подтверждёнными непереведёнными игровыми экранами: вызовы каждого элемента ещё нужно проследить.',proposal='Проверить места вызова; активные подписи перевести. Неиспользуемые остатки отметить отдельно.',images=['graphics/smd/remaining-dc.png','graphics/smd/remaining-dd.png','graphics/smd/remaining-de.png','graphics/smd/remaining-df.png','graphics/smd/remaining-e0.png','graphics/smd/remaining-e1.png','graphics/smd/remaining-f0.png'],fields=[],scope='Выгрузка пикселей по таблице 255 ресурсов из текущего ROM. Палитра условная.'),
 dict(id='F04',priority='Средняя',platform='SMD',title='Скобки и сокращения ещё остались',status='Подтверждено в 70 текстовых полях',body='67 полей интерфейса содержат скобки: товары, политика, сведения, типы войск, скорости. Примеры: «(Правитель)», «(Кол-во)», «(Катапул.)», «(Тяж. пех.)». Ещё три поля содержат скобки в повествовании или ремарке. Это отдельный редакционный случай, а не ошибка рамки.',proposal='Привести интерфейс к ранее выбранному правилу без скобок; при раскрытии сокращений заново проверить составные окна.',images=imgs('SMD-0244','SMD-0297','SMD-0304'),fields=[e['id'] for e in cat if 'скобки' in e['flags']],scope='Снимки примеров — изолированный вывод строк, а не доказательство размеров исходного меню.'),
 dict(id='F05',priority='Средняя',platform='CD',title='«Темучин Вас полюбить?» — неудачная фраза',status='Подтверждено составным экраном',body='Перед вопросом не хватает запятой, а «Вас полюбить?» звучит как буквальный и незаконченный перевод. Японское «あなたのことを愛せるかしら» выражает сомнение, сможет ли персонаж полюбить адресата.',proposal='Например: «Темучин, смогу ли я / вас полюбить?» — с переносом и запятой после имени.',images=['ui/text-details/love.png'],fields=['CD-0337'],scope='Вызван текущий составитель реплики; исходная фраза сохранена в карточке строки.'),
 dict(id='F06',priority='Низкая',platform='CD + SMD',title='Пропущены пробелы после сокращений',status='Подтверждено в строках',body='В обеих версиях есть «Внутр.Монголия», в SMD — «песч.буря». Это остаточные сокращения с пропущенными пробелами; отдельные снимки не проверяют исходное поле карты.',proposal='«Внутр. Монголия»; для бедствия — «Песчаная буря», если после изменения составитель укладывает всю реплику в окно.',images=imgs('CD-2166','SMD-0512'),fields=['CD-2166','SMD-1528','SMD-0512'],scope='Подтверждены текущие байты и внешний вид фрагментов.'),
 dict(id='F07',priority='Низкая',platform='CD',title='В 30 карточках повторяются свойства детей',status='Подтверждено полными карточками',body='Свойства детей уже вынесены под имя, но в 30 женских биографиях повторяются в основном тексте. Например, у Алан это отдельная строка в биографии; у Атула Тири всё описание повторяет верхнюю подпись сокращениями «Полит, Лидер».',proposal='Убрать повтор из биографии или заменить его содержательным описанием. Верхний блок свойств сохранить.',images=['cards/women-001.png','cards/women-004.png'],fields=[c['field_id'] for c in cards if c['group']=='women' and 'Дети' in c['text']],scope='Все 84 женские карточки сняты штатными процедурами текущей CD-версии.'),
 dict(id='F08',priority='Справочно',platform='CD',title='Три японские подписи сохранены, но не загружаются',status='Не является подтверждённой ошибкой экрана',body='気丈, 利発 и 見識 — «Стойкость», «Сообразительность», «Кругозор». Штатный загрузчик справочника обрабатывает индексы 0–4 и пропускает эти индексы 5–7. Это проверено исполнением самой процедуры.',proposal='Не смешивать эти ресурсы с активными непереведёнными репликами. Перевод нужен, если соответствующие пункты снова будут включены.',images=['graphics/cd/unused-5.png','graphics/cd/unused-6.png','graphics/cd/unused-7.png'],fields=[],scope='Текущие пиксели GH2GRP.DAT;1 и проверка INIT.PRG;1.'),
]
observations=[f for f in findings if f['id']=='F08']
findings=[f for f in findings if f['id']!='F08']
resolution=R/'reports/text-fixes-2026-11-21/resolutions.json'
if resolution.exists():
 resolved={f['id']:f for f in json.loads(resolution.read_text('utf8'))['findings']}
 for f in findings:
  if f['id'] in resolved:
   f['status']='Исправлено — см. отчёт до/после';f['proposal']=resolved[f['id']]['body'];f['resolution_link']='../text-fixes-2026-11-21/report.html#'+f['id']
for f in findings:
 for id in f['fields']:
  if id in by:by[id].setdefault('findings',[]).append(f['id'])
groups={'text-details':'Имена, цена и формирование легиона','selection-layout':'Списки и выбор','campaign-text':'Поход и снабжение','campaign-prompts':'Вопросы перед походом','battle-dialogs':'Сражения и пленные','changchun-invitation':'Приглашение Чанчуня','recruitment':'Наём у торговцев','settings':'Настройки и подпись сохранения','children-limit':'Семья и 16 детей','turn-deployment':'Посылка, количество и конец хода'}
ui=[]
for row in read('ui-captures.json')+read('additional-ui-captures.json'):
 if any(s['image']==row['image'] for s in ui):continue
 row['label']=groups.get(row['group'],row['group']);row['scope']='Текущая штатная процедура; подготовленное состояние. Фон может принадлежать другой открытой сцене.'
 if row['group'] in ('battle-dialogs','turn-deployment') and any(s in row['title'] for s in ['battle','end-turn','placement','retreat','prison','hud']):row['scope']+=' Тактическое состояние подготовлено из прежнего сохранения с обновлением кода; старый фон/HUD не используется как доказательство новой ошибки.'
 ui.append(row)
for row in read('rare-captures.json'):
 row.update(platform='CD',group='rare',label='Редкие и системные реплики',scope='Вывод фрагментов штатным механизмом, иногда с подготовленной сборкой. Это конечный кадр реплики, не полное прохождение события.');ui.append(row)
for platform,rows in [('CD',{'screens/cd-route-5800.png':'Управление памятью: удаление','screens/cd-start.png':'Выбор сценария','screens/cd-country.png':'Настройка чужих боёв','screens/cd-review.png':'Прибыл посланник','screens/cd-catalog-list.png':'Справочник: список'}),('SMD',{'smd/'+x+'.png':t for x,t in [('intro','Заставка'),('new-game','Начальная последовательность'),('scenario','Сценарий'),('players','Игроки'),('country','Страна'),('options','Начальные настройки'),('orders','Приказ'),('prompt','Диалог'),('commands','Команды'),('economy','Хозяйство')]})]:
 for image,title in rows.items():ui.append(dict(platform=platform,image=image,title=title,group='route',label='Обычный запуск',method='controller_route',scope='Текущий образ, холодный запуск и ввод с контроллера.'))
ui.append(dict(platform='SMD',image='smd/ordo-native.png',title='Ордо',group='settings',label='Настройки SMD',method='native_fixture',scope='Штатный обработчик настройки вызван из диагностического состояния.'))
graphics=[]
for pl in ['cd','smd']:
 for n in range(0,255,64):graphics.append(dict(platform=pl.upper(),image=f'graphics/{pl}/icons-{n:02x}.png',title=f'Общие ресурсы {n:02X}–{min(n+63,254):02X}',scope='Пиксели текущего образа; условная палитра. Это лист ресурсов, не игровой экран.'))
for name,title in [('catalog','Подписи справочника'),('title','Титульная надпись'),('title-start','Приглашение START'),('opening-presents','Заставка: представляет'),('opening-genre','Заставка: жанр'),('opening-producer','Заставка: автор'),('opening-quote','Заставка: текст')]+[(f'ending-{i}',f'Конец: вариант {i+1}') for i in range(5)]:graphics.append(dict(platform='CD',image=f'graphics/cd/{name}.png',title=title,scope='Текущий графический ресурс; условная палитра.'))
for i in range(9):graphics.append(dict(platform='CD',image=f'graphics/cd/scene-{i}.png',title=f'Интерьер {i+1}',scope='Архивная выгрузка; исходный диапазон пересверен с текущим образом.'))
checks=read('checks.json')
for e in checks:
 e['assessment']='Пройдено' if e['returncode']==0 else 'Нужно обновить проверку'
 if e['name'].endswith('test_text_compositor'):e['assessment']='Пройдено при повторе с исправленным путём импорта';e['note']='Повтор: logs/compositor-rerun.txt. Производственный код не менялся.'
 if e['name'].endswith('test_text_encoding'):e['note']='Тест требует прежнюю ширину %2d; текущие четыре подписи слотов намеренно используют %1d. Это не потеря числовой подстановки.'
 if e['name'].endswith('test_dialogue_layout_cpu'):e['note']='Старое ожидание дополнительно приписывает «Хорошо?» к уже полной фразе «золота, ок?». Актуальный test_text_details_cpu и снимок штатного вопроса проходят.'
 if e['name'].endswith('test_late_fields'):e['assessment']='Проверка не завершена';e['note']='Старый изолированный тест завершился обращением к неотображённой памяти. Новая проверка test_campaign_text_cpu и три соответствующих окна проходят; этот старый тест не объявляется успешным.'
methods=collections.Counter(e['coverage'] for e in cat);metrics=dict(fields=len(cat),base_fields=4737,extra_fields=len(extra),by_platform=dict(collections.Counter(e['platform'] for e in cat)),fields_with_images=sum(bool(e['screens']) for e in cat),unique_text_images=len({p for e in cat for p in e['screens']}),cards=len(cards),ui_screens=len(ui),common_graphics=510,flags=dict(collections.Counter(f for e in cat for f in e['flags'])),coverage=dict(methods))
sys.path.insert(0,str(R/'sega-cd/tools'));from generated_names_data import mappings
generator=[dict(source=b.decode('shift_jis',errors='replace'),mask=mask,text=ru) for b,mask,ru in mappings()]
data=dict(date='21 ноября 2026',metrics=metrics,images=read('images.json'),catalog=cat,cards=cards,ui=ui,graphics=graphics,findings=findings,observations=observations,excluded_findings=['F09'],checks=checks,generator=generator,ui_checks=read('ui-checks.json')+read('additional-ui-checks.json'))
(O/'audit-data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8');(O/'audit-data.js').write_text('const AUDIT='+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\/')+';','utf8')
print(json.dumps(metrics,ensure_ascii=False,indent=2));print('Generator mappings',len(generator))
