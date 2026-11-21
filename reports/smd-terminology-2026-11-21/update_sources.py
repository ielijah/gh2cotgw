"""Apply CD terminology to the SMD translation sources, retaining native IDs."""
from pathlib import Path
import json, shutil
R=Path(__file__).resolve().parents[2]
T=R/'mega-drive/translation'; O=Path(__file__).resolve().parent
b=(R/'mega-drive/rom/original.gen').read_bytes()
paths=[T/'reviewed.json',T/'batch-battle.json',T/'relocations.json',T/'batch-state.json']
for p in paths:
    backup=O/('before-'+p.name)
    if not backup.exists(): shutil.copyfile(p,backup)
review,battle,reloc,state=[json.loads((O/('before-'+p.name)).read_text('utf8')) for p in paths]
changes=[]
def replace(source,ru,force_relocate=False):
    hits=[];pos=0
    while (pos:=b.find(source.encode()+b'\0',pos))>=0:
        if (0x3947a<=pos<0x3dabc or 0x4a000<=pos<0x4a500 or 0x4b700<=pos<0x4ce00) and not 32<=b[pos-1]<=126: hits.append(pos)
        pos+=len(source)+1
    assert hits,source
    container=next(d for d in [review,battle,state] if source in d)
    old=container.pop(source)
    if len(ru)<=len(source) and not force_relocate: container[source]=ru
    else:
        for address in hits:
            refs=[];pos=0
            while (pos:=b.find(address.to_bytes(4,'big'),pos))>=0:
                if pos%2==0:refs.append(f'{pos:06X}')
                pos+=4
            assert refs,(source,hex(address))
            target=0x134000+64*sum(int(x['target'],16)>=0x134000 for x in reloc)
            reloc.append(dict(source_offset=f'{address:06X}',source=source,ru=ru,target=f'{target:06X}',references=refs))
    changes.append(dict(source=source,before=old,after=ru,source_offsets=[f'{p:06X}' for p in hits]))
goods=['Вооружение','Продовольствие','Пряности','Ткани','Стекло','Фарфор','Изделия из дерева','Лекарства','Драгоценные металлы','Драгоценности','Шёлк','Меха']
en=['Arms','Food','Spice','Textiles','Glass','Ceramics','Woodwork','Medicine','Jewelry','Gems','Silk','Fur']
for source,ru in zip(en,goods):replace('('+source+')',ru,True)
for source,ru in zip(en,['Оружие','Провиант','Пряности','Ткани','Стекло','Фарфор','Дерево','Лек-ва','Золото','Самоцветы','Шёлк','Меха']):replace(source,ru,True)
for source,ru in zip(['Venetian','Islamic','Chinese','Uighur'],['Венеция','Ислам','Китай','Уйгуры']):
    replace(source,ru)
    replace('('+source+')'+(' ' if source in ('Islamic','Chinese') else '  ' if source=='Uighur' else ''),ru)
for source,ru in [('(Economy) ','Экономика'),('(Economic)','Казна'),('(Military)','Война'),('(Domestic)','Хоз-во')]:replace(source,ru)
units=['Light Inf','Heavy Inf','Pikemen','Artillery','Shortbow','Longbow','Crossbow','Elephants','Catapult','Nomads','Lancers','Mongols','Archers','Mamelukes','Knights','Samurai']
compact=['Лёг пех','Тяж пех','Пики','Пушки','Кр лук','Дл лук','Арбалеты','Слоны','Катапул','Кочевые','Уланы','Монголы','Лучники','Мамлюки','Рыцари','Самураи']
for source,ru in zip(units,compact):
    replace(source,ru)
    replace('('+source+')',ru)
    if len(source)<9:replace(source.ljust(9),ru)
replace('Hire how many ','Сколько нанять ',True)
replace(' units?','?',True)
replace(': 1 unit costs ',': цена юнита ',True)
for p,d in zip(paths,[review,battle,reloc,state]):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
(O/'changes.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n','utf8')
print('Updated',len(changes),'source strings')
