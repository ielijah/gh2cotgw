"""Package the read-only findings with the extracted original pixels."""
from pathlib import Path
import sys,json,struct,html,hashlib
import numpy as np
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(R/'tools'));from koei_decode import decode
from emulate import png
sys.path.insert(0,str(R.parent/'mega-drive/tools'));from find_title import read_png
m=json.loads((R/'build/manifest.json').read_text('utf8'));inv=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes();assert hashlib.sha256(im).hexdigest()==m['iso_sha256']
f=next(f for f in inv['files'] if f['path']=='GH2GRP.DAT;1');g=im[f['lba']*2048:][:f['size']]
labels=[('気丈','Стойкость',0x3093ba),('利発','Сообразительность',0x30944e),('見識','Кругозор',0x3094e8)]
palette=np.full((16,3),65,dtype=np.uint8);palette[14]=238;palette[15]=0
strips=[]
for i,(ja,ru,offset) in enumerate(labels):
    assert struct.unpack_from('>I',g,0x30971c+i*4)[0]+0x273000==offset
    b,_=decode(g[offset:]);a=np.frombuffer(b,np.uint8);p=np.stack((a>>4,a&15),1).reshape(2,4,8,8).transpose(0,2,1,3).reshape(16,32)
    strips.append(palette[p].repeat(6,0).repeat(6,1))
gap=np.full((96,24,3),240,np.uint8);sheet=np.concatenate([strips[0],gap,strips[1],gap,strips[2]],1)
png(O/'untranslated-captions.png',sheet.shape[1],sheet.shape[0],sheet.tobytes())

native=json.loads((O/'native-report.json').read_text('utf8'))
shotnames=native['screens'];thumb=np.full(((len(shotnames)+3)//4*232,4*264,3),25,np.uint8)
for i,name in enumerate(shotnames):
    w,h,b=read_png(O/(name+'.png'));a=np.frombuffer(b,np.uint8).reshape(h,w,3)
    thumb[i//4*232:i//4*232+h,i%4*264:i%4*264+w]=a
png(O/'native-contact-sheet.png',thumb.shape[1],thumb.shape[0],thumb.tobytes())
findings=dict(iso_sha256=m['iso_sha256'],active_untranslated_dialogue_found=[],
    unused_graphic_labels=[dict(ja=j,meaning_ru=t,file='GH2GRP.DAT;1',offset=f'{o:X}',catalog_index=5+i) for i,(j,t,o) in enumerate(labels)],
    unused_graphic_evidence='Current INIT.PRG guard at 278C and caller loop at 28D0 limit the sort graphics to indices 0..4. Executed indices 0..7; 5..7 never reach the decompressor.',
    decorative_graphics=[dict(file='GH2GRP.DAT;1',sector=0xc9,image='scene-7-detail.png',note_ru='Декоративный иероглиф в интерьере: не подпись меню; точное чтение не подтверждено'),dict(file='GH2GRP.DAT;1',sector=0xb7,image='scene-4-detail.png',note_ru='Орнаментальный знак на фоне: не подтверждён как текст')],
    retained_latin=['START (название кнопки)','KOEI/SEGA (логотипы и авторские обозначения)','A, B, Cfa, Cfb, Cw, Cs, Df, Dw (коды климата)'],
    checks=dict(rare_system_ending_fields=217,native_rendered_message_fixtures=22,common_graphics=255,catalog_translated_graphics=8,catalog_unused_graphics=3,ending_caption_lines=30,ending_variants=5,interior_backgrounds=4,interior_images=9,generated_name_cases=5500,outer_country_generator_cases=120),
    limitations_ru='Редкие сообщения проверены по текущим байтам образа и подготовленными вызовами штатного вывода текста. Это не полное прохождение всех случайных событий. Декоративные знаки не распознаны достоверно. Исходный образ не изменялся.')
(O/'findings.json').write_text(json.dumps(findings,ensure_ascii=False,indent=2)+'\n','utf8')
def img(name,caption):return '<figure><img src="'+name+'"><figcaption>'+html.escape(caption)+'</figcaption></figure>'
parts=['<!doctype html><html lang="ru"><meta charset="utf-8"><title>Проверка перевода CD-версии</title><style>body{font:17px system-ui;max-width:1100px;margin:40px auto;padding:0 24px;background:#f5f4f0;color:#20252b}h1{font-size:30px}h2{font-size:22px;margin-top:38px}p{line-height:1.6}figure{margin:18px 0;padding:18px;background:white;border-radius:10px}img{max-width:100%;image-rendering:pixelated}figcaption{margin-top:10px;color:#555}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #ddd;padding:10px;text-align:left}details{padding:16px;background:white;margin:12px 0;border-radius:10px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}.grid img{width:100%}code{font-size:12px;word-break:break-all}</style><h1>Проверка перевода CD-версии</h1><p>В проверенных редких событиях непереведённых реплик не найдено. Найдены три японские графические подписи, которые сохранены в образе, но пропускаются текущим меню справочника.</p>']
parts.append(img('untranslated-captions.png','Слева направо: 気丈 — стойкость; 利発 — сообразительность; 見識 — кругозор.'))
parts.append('<p>Проверено ограничение загрузчика справочника: используются только первые пять подписей; эти три стоят следом и не загружаются. Вывод проверен исполнением самой процедуры для всех восьми индексов.</p><h2>Декоративные знаки</h2><p>В рисунках интерьеров остаются восточные знаки. Это элементы оформления; точное чтение маленьких стилизованных рисунков не подтверждено.</p><div class="grid">')
parts.append(img('scene-7-detail.png','Иероглиф в настенном украшении комнаты.'))
parts.append(img('scene-4-detail.png','Орнаментальный знак: принадлежность к тексту не подтверждена.'))
parts.append('</div><h2>Латинские обозначения</h2><p>Остались START, фирменные обозначения KOEI/SEGA и коды климата A, B, Cfa, Cfb, Cw, Cs, Df, Dw. Это названия кнопки, брендов и условные коды.</p><h2>Что проверено</h2><p>217 полей редких событий, системных сообщений и концовок сверены с русским переводом непосредственно в текущем образе. 22 сообщения дополнительно выведены штатным механизмом игры: Чанчунь, старость, рождения, смерть супруги, преемник, мятеж, урожай, бедствия и ошибки памяти. Проверены 255 общих графических элементов, 8 переведённых подписей справочника, заставка, титульный экран, 30 строк пяти концовок и их надписи «Конец», 4 фона и 9 рисунков интерьеров.</p><p>Генерация имён проверена на 5500 случаях и 120 вызовах генератора держав. Японских остатков в результатах не найдено.</p><p>'+findings['limitations_ru']+'</p>')
parts.append('<details><summary>Скриншоты 22 редких и системных сообщений</summary><div class="grid">')
for name in shotnames:parts.append(img(name+'.png',name))
parts.append('</div></details><details><summary>Все 255 общих графических элементов</summary>')
for start in range(0,255,64):parts.append(img(f'icons-{start:02x}.png',f'{start:02X}–{min(start+63,254):02X}. Палитра условная, пиксели взяты из текущего образа.'))
parts.append('</details><details><summary>Полный список 217 проверенных текстов</summary><table><tr><th>Источник</th><th>Русский текст</th></tr>')
for e in json.loads((O/'rare-texts.json').read_text('utf8')):parts.append('<tr><td>'+e['file']+' / '+e['offset']+'</td><td>'+html.escape(e['ru']).replace('\n','<br>')+'</td></tr>')
parts.append('</table></details><p>Проверенный образ:<br><code>'+m['iso_sha256']+'</code></p></html>')
(O/'report.html').write_text(''.join(parts),'utf8')
print('Audit report:',O/'report.html')
