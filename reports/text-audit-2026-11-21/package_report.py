from pathlib import Path
import json,zipfile,hashlib
O=Path(__file__).resolve().parent;R=O.parents[1];d=json.loads((O/'audit-data.json').read_text('utf8'))
files={'report.html','audit-data.js','audit-data.json','images.json','checks.json','ui-checks.json','additional-ui-checks.json','format-width-differences.json'}
for e in d['catalog']:files.update(e['screens'])
for k in ['ui','cards','graphics']:files.update(e['image'] for e in d[k])
for e in d['findings']:files.update(e['images'])
for e in d.get('observations',[]):files.update(e['images'])
fix=R/'reports/text-fixes-2026-11-21'
files.update('../text-fixes-2026-11-21/'+p.name for p in fix.glob('*.png'))
files.update('../text-fixes-2026-11-21/'+name for name in ('report.html','resolutions.json','parentheses-edits.json','card-header-check.json'))
files.update(e['log'] for e in d['checks']);files.add('logs/compositor-rerun.txt')
files.update(['graphics/cd/graphics.json','graphics/smd/graphics.json','graphics/smd/remaining.json','graphics/cd/decorative-validation.json','report-preview.png'])
readme='''ПРОВЕРКА ТЕКСТОВ GENGHIS KHAN II — 21.11.2026

Распакуйте архив целиком и откройте report.html в браузере.
Интернет не требуется. Включите JavaScript для поиска и галерей.

4890 полей в реестре, у 4734 есть снимок вывода.
453 полные карточки CD, 161 снимок в галерее окон и реплик.
510 общих графических ресурсов двух версий.
Цифры пересекаются: их нельзя складывать как число игровых экранов.

Изолированные снимки строк проверяют буквы, но не все исходные рамки.
У каждого поля указан способ проверки. 156 полей без отдельного снимка.
Все случайные события естественным прохождением не перебраны.

Замечания F01–F07 исправлены. F08 — справочное наблюдение.
F09 исключено из замечаний по указанию пользователя.
Первоначальный реестр и снимки сохранены как состояние ДО исправлений.
Новые сборки и снимки ДО/ПОСЛЕ: ../text-fixes-2026-11-21/report.html.
ROM, ISO, BIOS, музыка и сохранения в этот архив не включены.
'''
(O/'Открыть отчёт.txt').write_text(readme,'utf8');files.add('Открыть отчёт.txt')
for path in files:assert (O/path).is_file(),path
for e in json.loads((fix/'resolutions.json').read_text('utf8'))['images']:
 assert hashlib.sha256((R/e['path']).read_bytes()).hexdigest()==e['sha256']
target=O.with_suffix('.zip')
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for path in sorted(files):z.write(O/path,(O/path).resolve().relative_to(R/'reports').as_posix())
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 assert set(z.namelist())=={(O/p).resolve().relative_to(R/'reports').as_posix() for p in files}
 assert not any(p.lower().endswith(('.state','.iso','.gen','.bin','.wav','.mp3')) for p in z.namelist())
validation=dict(fields=len(d['catalog']),linked_images=len({p for e in d['catalog'] for p in e['screens']}),package_files=len(files),zip_bytes=target.stat().st_size,zip_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),checks=['Every linked file exists','ZIP CRC passes','Both corrected production image hashes match resolutions.json'],scope='Baseline inventory retained; F01-F07 resolved with new screenshots; F08 informational; F09 excluded')
(O/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2),'utf8');print(json.dumps(validation,ensure_ascii=False,indent=2));print(target)
