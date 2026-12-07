"""Run the actual new-game and biography 68000 code against the built disc."""
import json
import struct
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from catalog_index import CHILD_COUNT, CHILD_NAMES
from scenario_families import DATA, YEARS, age_at, body
from text_encoding import encode

root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'build/manifest.json').read_text('utf8'))
disc=(root/'build/genchou-hishi-ru-experimental.iso').read_bytes()
inventory=json.loads((root/'analysis/disc-inventory.json').read_text('utf8'))
files={f['path']:disc[f['lba']*2048:][:f['size']] for f in inventory['files']}
main=files['SMAIN.PRG;1'];init=files['INIT.PRG;1'];court=manifest['scenario_courts']
pairs={k:bytes.fromhex(v) for k,v in manifest['paired_glyphs'].items()}
child=manifest['text_compositor']['children_limit']
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.reg_write(UC_M68K_REG_SR,0x2700)
u.mem_write(0xc000,main);u.mem_write(0x66000,init)
end=0x82000;stack=0x92000
def reg(r):return u.reg_read(r)
def mem(a,n):return bytes(u.mem_read(a,n))
def uint(a):return int.from_bytes(mem(a,4),'big')
def ret(value=0):
    sp=reg(UC_M68K_REG_A7)
    u.reg_write(UC_M68K_REG_D0,value);u.reg_write(UC_M68K_REG_PC,uint(sp));u.reg_write(UC_M68K_REG_A7,sp+4)
def call(pc,*args):
    frame=struct.pack('>'+str(len(args)+1)+'I',end,*args)
    u.mem_write(stack,frame);u.reg_write(UC_M68K_REG_A7,stack)
    try:u.emu_start(pc,end,count=1000000)
    except Exception as exc:raise AssertionError((hex(pc),hex(reg(UC_M68K_REG_PC)))) from exc
    assert reg(UC_M68K_REG_PC)==end and reg(UC_M68K_REG_A7)==stack+4,(hex(pc),hex(reg(UC_M68K_REG_PC)))
    assert mem(stack,len(frame))==frame
    return reg(UC_M68K_REG_D0)
def cstring(p):
    return mem(p,192).split(b'\0',1)[0]

native_map=[];screens=[];previews=[]
def hook(uc,pc,size,data):
    if pc==0x1bd14:ret(native_map.pop(0))
    elif pc==0x6688e:previews.append(uint(reg(UC_M68K_REG_A7)+4));ret()
    elif pc==0x11a92:ret(1)
    elif pc in (0x130aa,0x12e7a,0x106e2,0x1047c):ret()
    elif pc==0x10af8:screens.append(cstring(uint(reg(UC_M68K_REG_A7)+4)));ret()
u.hook_add(UC_HOOK_CODE,hook)
province_count=country_count=0
for sc,countries in enumerate(court['countries']):
    camp=uint(0x7b186+sc*4);wp=uint(0x7b19a+sc*4)
    u.mem_write(0x7e000,mem(camp,0x1564));u.mem_write(0x7f808,mem(wp,0x2d6));u.mem_write(0x7fd1e,bytes([sc]))
    call(0xc000+child['reset'])
    tiles=[mem(0x7eb14+52*i+4,1)[0] for i in range(14 if sc<2 else 33)]
    for p,owner in enumerate(tiles):
        native_map.append(p);assert call(0x6693c)==owner,(sc,p,owner)
    native_map.append(255);assert call(0x6693c)==255
    first=tiles[0];second=next(i for i,owner in enumerate(tiles) if owner!=first)
    native_map.extend([0,0,second]);previews.clear()
    assert call(0x66a42,0x83000,2)==1 and not native_map
    assert mem(0x83000,2)==bytes([first,tiles[second]])
    assert previews==[0x7f1c8+28*first,0x7f1c8+28*tiles[second]]
    call(court['assign'])
    slots=14 if sc<2 else 33
    bound={i:mem(0x7f808+22*i+15,1)[0] for i in range(slots) if mem(0x7f808+22*i+15,1)[0]!=255}
    assert bound=={slot:cid for slot,cid,_ in court['wives'][sc]},(sc,bound)
    for slot,cid,name in court['wives'][sc]:
        if name: assert cstring(0x7f808+22*slot)==encode(name,pairs)
    for ordinal,cid in enumerate(countries):
        player=ordinal%2
        pools=[0xc000+child['pool0'],0xc000+child['pool1']]
        other=mem(pools[1-player],352)
        call(0x66c10,cid,player)
        assert mem(pools[1-player],352)==other
        expected=[]
        ids=init[0x15064+6*sc:0x1506a+6*sc]
        if cid in ids:
            template=uint(0x7b10e+24*sc+4*ids.index(cid))
            for i in range(5):
                record=mem(template+208+22*i,22)
                if not record[19]&128:expected.append(record)
        for g in DATA['groups']:
            if sc+1 not in g['scenarios'] or cid!=g['country']:continue
            for p in g['people']:
                if 'armyOfficer' in p:
                    officer=mem(0x7f564+338*player,26);src=0x7e002+26*p['armyOfficer']
                    assert officer[16]==cid and officer[22]&3==3 and not officer[23]&128
                    assert officer[:15]==mem(src,15) and mem(src+23,1)[0]&128
                    continue
                if p['role']=='ж':continue
                female=p['role']=='д'
                face=next(q['face'] for q in court['profiles'] if q['scenarios']==g['scenarios'] and q['country']==cid and q['name']==p['name'] and q['role']==p['role'])
                expected.append(encode(p['name'],pairs).ljust(16,b'\0')+bytes([age_at(p['born'],YEARS[sc]),34,34,34 if female else 2])+struct.pack('>H',face))
        got=[r for i in range(16) if not (r:=mem(pools[player]+i*22,22))[19]&128]
        assert got==expected,(sc+1,cid,got,expected)
        assert mem(0x7f634+338*player,110)==mem(pools[player],110)
    province_count+=len(tiles);country_count+=len(countries)
print('PASS:',province_count,'province selections;',country_count,'complete households; two players, duplicate rejection, back, spouses and children')

# Check the order the menu reads, along with all linked fields, across pages.
raw_tables=[(CHILD_NAMES,4),(0x16d56,2),(0x16d8c,2),(0x17662,4)]
children=[]
for i,name in enumerate(manifest['catalog_index']['child_names']):
    fields=tuple(int.from_bytes(init[o+i*w:o+(i+1)*w],'big') for o,w in raw_tables)
    children.append((name,fields))
assert len(children)==CHILD_COUNT
for p in court['profiles']:
    if p['role']!='ж':
        children.append((p['name'],(p['name_addr'],p['face'],int(p['role']=='с'),p['bio_addr'])))
alphabet='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
children.sort(key=lambda row:tuple(128+alphabet.index(c) if c in alphabet else ord(c) for c in row[0].upper()))
assert len(children)==int.from_bytes(init[0x3c5a:0x3c5c],'big')
assert uint(0x69070)==uint(0x692ac) and uint(0x69018)==uint(0x6903c)
for index,(name,expected) in enumerate(children):
    actual=tuple(int.from_bytes(mem(uint(0x66000+operand)+index*w,w),'big')
                 for operand,(_,w) in zip((0x3070,0x3018,0x3002,0x2e8e),raw_tables))
    assert actual==expected,(index,name,actual,expected)
print('PASS:',len(children),'children in Russian alphabetical order, with original names, portraits and biographies')

# Exercise the real category/index lookup and printing call, including the
# native Russian cards either side of each added name in the wives' list.
for p in court['profiles']:
    data=next(x for g in DATA['groups'] if g['country']==p['country'] and g['scenarios']==p['scenarios']
              for x in g['people'] if x['role']==p['role'] and x['name']==p['name'])
    is_wife=p['role']=='ж'
    ptr=uint(0x66000+(0x2e9a if is_wife else 0x2e8e))
    count=(84+sum(q['role']=='ж' for q in court['profiles']) if is_wife else int.from_bytes(init[0x3c5a:0x3c5c],'big'))
    ids=[i for i in range(count) if uint(ptr+4*i)==p['bio_addr']]
    assert len(ids)==1
    index=ids[0]
    for operand in ((0x317a,0x32b4) if is_wife else (0x3070,0x32ac)):
        names=uint(0x66000+operand)
        assert cstring(uint(names+4*index))==encode(p['name'],pairs)
    faces=uint(0x66000+(0x30e6 if is_wife else 0x3018))
    assert int.from_bytes(mem(faces+index*2,2),'big')==p['face']
    if not is_wife:
        flags=uint(0x69002)
        assert int.from_bytes(mem(flags+2*index,2),'big')==int(p['role']=='с')
    screens.clear();call(0x68d7c,2 if is_wife else 1,ids[0])
    assert screens==[encode(body(data),pairs)],(p['name'],ids,screens)
print('PASS:',len(court['profiles']),'in-game biography bodies, matching catalogue entries and intact caller stack')
