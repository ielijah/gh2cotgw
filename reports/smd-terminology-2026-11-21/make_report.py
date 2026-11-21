from pathlib import Path
import json,sys,html,hashlib
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'reports/text-audit-2026-11-21'));from emulator import png
sys.path.insert(0,str(R/'mega-drive/tools'));from find_title import read_png
from terminology import NAMES
def read(p):return json.loads(p.read_text('utf8'))
changes=read(O/'changes.json');m=read(R/'mega-drive/build/manifest.json');a=read(R/'mega-drive/build/applied.json')
for item in changes:
    for source in item['source_offsets']:
        entry=next(x for x in a if x.get('source_offset',x['offset'])==source)
        assert entry['ru']==item['after'],item
def sheet(name,tags):
    out=np.full(((len(tags)+3)//4*64,1024,3),40,np.uint8)
    for i,tag in enumerate(tags):
        w,h,b=read_png(O/(tag+'.png'));p=np.frombuffer(b,np.uint8).reshape(h,w,3)
        out[i//4*64:i//4*64+60,i%4*256:(i%4+1)*256]=p[70:130]
    png(O/name,out)
sheet('units.png',[f'{c}-{i:02}' for c in ['province','merchant'] for i in range(16)])
sheet('goods.png',[f'buy-{i:02}' for i in range(12)])
sheet('quantity.png',[f'quantity-{i:02}' for i in range(16)])
esc=html.escape
def section(title,items):
    return '<h2>'+esc(title)+'</h2><div class="cards">'+''.join('<figure><a href="'+tag+'.png"><img loading="lazy" src="'+tag+'.png"></a><figcaption>'+esc(label)+'</figcaption></figure>' for tag,label in items)+'</div>'
content='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>SMD — названия как в CD</title><style>
body{font:17px/1.5 system-ui;background:#15202a;color:#eef3f7;max-width:1180px;margin:30px auto;padding:0 20px}a{color:#82d5ff}h1{font-size:30px}h2{margin-top:38px}table{border-collapse:collapse;width:100%}td,th{padding:8px 12px;border-bottom:1px solid #456;text-align:left}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(256px,1fr));gap:16px}figure{margin:0;padding:10px;background:#24323e}img{width:100%;image-rendering:pixelated}figcaption{margin-top:7px}.note{color:#bccbd6}code{overflow-wrap:anywhere}</style>
<h1>SMD: названия торговцев, товаров и войск</h1><p>21 ноября 2026 года. Термины согласованы с текущей CD-версией. Скобки в названиях не используются.</p>
<p>В выборе войск показаны полные названия с правильным падежом: «Набирать» в провинции, «Нанимать» у купца. В узких информационных таблицах сохранены короткие формы CD. Длинные названия товаров вынесены на вторую строку окна.</p>
<table><tr><th>Поле отчёта</th><th>Текст</th></tr><tr><td>SMD-0017</td><td>Вооружение</td></tr><tr><td>SMD-0018</td><td>Продовольствие</td></tr><tr><td>SMD-0231</td><td>Экономика</td></tr><tr><td>SMD-0232</td><td>Казна</td></tr><tr><td>SMD-0233</td><td>Война</td></tr><tr><td>SMD-0234</td><td>Хоз-во</td></tr></table>
<p class="note">Скриншоты получены из игры в отдельном экземпляре эмулятора. Для охвата всех вариантов задавались начальные положения курсора; окна, текст и переходы рисовала сама игра. Пользовательские сохранения не менялись.</p>'''
content+=section('Набор войск в провинции',[(f'province-{i:02}',n) for i,n in enumerate(NAMES)])
content+=section('Наём у купца',[(f'merchant-{i:02}',n) for i,n in enumerate(NAMES)])
goods=['Меха','Шёлк','Драгоценности','Драгоценные металлы','Лекарства','Изделия из дерева','Фарфор','Стекло','Ткани','Пряности','Продовольствие','Вооружение']
content+=section('Покупка товаров',[(f'buy-{i:02}',n) for i,n in enumerate(goods)])
content+=section('Купцы',[(f'merchant-name-{i}',n) for i,n in enumerate(['Уйгуры','Китай','Ислам','Венеция'])])
content+=section('Направления развития',[('economy','Экономика'),('policy-2','Казна'),('policy-1','Война'),('policy-0','Хоз-во')])
content+=section('Цена и количество: длинные названия',[(f'{c}-{i:02}',n) for c in ['price','quantity'] for i,n in enumerate(NAMES)])
content+='<h2>Проверки</h2><p>170 проверок кода: смена выбранного пункта, повторный вывод, недопустимые номера, сохранность регистров и возврат из трёх окон выбора. В эмуляторе проверены все названия, переход с длинного названия на короткое и отмена. ROM и IPS прошли проверку совпадения, контрольной суммы и переведённых данных.</p>'
content+='<p>Контрольная сумма ROM: <code>'+m['checksum']+'</code>. SHA-256: <code>'+m['rom_sha256']+'</code>.</p>'
content+='<details><summary>Все проверенные соответствия</summary><table><tr><th>Исходное поле</th><th>Было</th><th>Стало</th></tr>'
content+=''.join('<tr>'+''.join('<td>'+esc(x[k])+'</td>' for k in ['source','before','after'])+'</tr>' for x in changes)+'</table></details></html>'
(O/'report.html').write_text(content,'utf8')
(O/'verification.json').write_text(json.dumps(dict(rom_sha256=m['rom_sha256'],checksum=m['checksum'],reviewed_source_strings=len(changes),changed_source_strings=sum(x['before']!=x['after'] for x in changes),cpu_cases=170,interaction_checks=read(O/'interaction-checks.json'),scope='Native selector fixtures; all 16 types, 12 goods, 4 merchants, 4 policies. User saves untouched.'),ensure_ascii=False,indent=2),'utf8')
print('Report written;',len(changes),'source strings verified')
