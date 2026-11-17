from pathlib import Path
import json,subprocess
r=Path(__file__).resolve().parents[1];o=r/'analysis/qa-bugs'
m=json.loads((r/'build/manifest.json').read_text('utf8'))
qa=json.loads((o/'report.json').read_text('utf8'))
assert qa['iso_sha256']==m['iso_sha256'] and qa['pixel_checks_passed']
old={};new={}
for name in ('interface','gameplay-dialogue','relocated-text'):
 path=f'sega-cd/translation/{name}.json'
 rows=json.loads(subprocess.check_output(['git','show','HEAD:'+path],cwd=r.parent))
 old.update({(e['file'],e['offset']):e for e in rows})
 new.update({(e['file'],e['offset']):e for e in json.loads((r.parent/path).read_text('utf8'))})
changes=[dict(file=f,offset=a,before=old.get((f,a)),after=e) for (f,a),e in new.items() if old.get((f,a))!=e]
(r/'analysis/bug-text-changes.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n','utf8')
items=[
 ('Выход текста за рамки.png','Отдельная строка вопроса после имени; боевое окно расширено до 22 букв внутри.',['deployment']),
 ('Выход текста за рамки2.png','Имя и реплика на отдельных строках; полная фраза перенесена в свободное хранилище.',['battle-reproach']),
 ('Выход текста за рамки3.png','Сведения о княжне и вопрос о браке показаны отдельными страницами.',['marriage-first','marriage-question']),
 ('Выход текста за рамки4.png','Представление персонажа и вопрос о службе разделены на двухстрочные страницы.',['recruit-first','recruit-question']),
 ('Выход текста за рамки5.png','Место, имя и сообщение о смерти показаны без третьей строки за рамкой.',['death-first','death-last']),
 ('Выход текста за рамки6.png','Подтверждение суммы занимает две строки; лишнее «Однако...» убрано.',['price']),
 ('Защитник 2 лишний пробел и текст слипся.png','Один точный пробел перед номером; «Отход к соседям.» на следующей строке.',['retreat']),
 ('Снимок экрана 2026-11-15 190247.png','Поздравление отделено от имени; сообщение о ребёнке и матери на следующей странице.',['birth-greeting','birth-mother']),
 ('Снимок экрана 2026-11-15 190302.png','Убраны остатки предыдущей реплики; оба указателя вопроса исправлены на начало русской пары.',['birth-next-question']),
 ('Снимок экрана 2026-11-15 190344.png','Имя и похвала на двух строках; японская кавычка удалена.',['name-praise']),
 ('Увеличить рамку. Казнить Отпустить Вербовать.png','Рамка 14×8, внутреннее поле и выделение 12 колонок; полные названия действий.',['prisoner-first','prisoner-last','prisoner-return','prisoner-closed']),
]
assert {p.name for p in (r/'bugs').glob('*.png')}=={x[0] for x in items}
for _,_,frames in items:
 assert all((o/(f+'.png')).is_file() for f in frames)
qa['bugs']=[dict(screenshot=a,fix=b,verified_frames=[f+'.png' for f in frames]) for a,b,frames in items]
qa['nameplates']=dict(columns_before=10,columns_after=14,restored_names=['Шиги-Хутуху','Притхвираджа'],changed_records=4,reviewed_translated_scenario_records=492,full_long_names=30,long_name_records=40,frames=['leaders-with-footer.png','nameplates-long.png','nameplates-restored.png'])
qa['checks']=['verify.py','test_text_encoding.py','test_nameplate_cpu.py','test_dialogue_layout_cpu.py','test_chronicle_composition.py','test_event_composition.py','test_battle_text_cpu.py','test_catalog_cards_cpu.py','test_generated_names_cpu.py','test_single_letters_cpu.py','test_menu_buffer.py','test_interface.py','test_map_labels_cpu.py','check-bug-frames.py']
qa['visual_review']='All eleven input screenshots matched to native-renderer fixtures; every resulting scene inspected. Cold start verified. Event triggers and full campaigns not replayed.'
(o/'report.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2)+'\n','utf8')
print('Recorded all',len(items),'screenshots and',len(changes),'changed text entries')
