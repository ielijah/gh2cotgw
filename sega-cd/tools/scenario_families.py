"""Dated households for new campaigns and their entries in the native catalogue."""
import json
import struct
import textwrap
import zlib
from collections import defaultdict
from pathlib import Path

from catalog_index import CHILD_COUNT, CHILD_NAMES, GROUPS
from text_compositor import Code

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT/'translation/scenario-families.json').read_text('utf8'))
YEARS = (1184, 1180, 1206, 1271, 1185)
INIT = 0x66000
MAIN = 0xc000

# Actual disc slot numbers of attested spouses whose identities already match.
# Other women remain provincial candidates unless a historical family entry
# replaces that slot. Merely residing in the capital no longer creates a marriage.
NATIVE_WIVES = [
    {0:[0]},
    {0:[0],17:[8],32:[4]},
    {0:[0,1,2,3],9:[12],24:[27],26:[29]},
    {0:[2],9:[5],23:[16],24:[17],26:[20],30:[19],31:[9],32:[14]},
    {0:[19],9:[4],27:[18]},
]


def people():
    return [p for group in DATA['groups'] for p in group['people']]


def body(person):
    # The biography painter starts at column two. It has ten lines available.
    lines=textwrap.wrap(person['bio'],26,break_long_words=False,break_on_hyphens=False)
    assert len(lines)<=10 and max(map(len,lines))<=26, person
    return '\n'.join(lines)


def catalogue_texts():
    for p in people():
        yield p['name']
        yield body(p)


class BiographyDictionary:
    """Borrow identical byte strings from the original Russian biography bank.

    A literal run is length + bytes. A reference is length-4 with bit 7 set
    and a 16-bit position in the read-only dictionary. Zero ends the card.
    All indexes address bytes, including unaligned native Cyrillic pairs.
    """
    def __init__(self, data):
        self.data=data
        self.index=defaultdict(list)
        for pos in range(len(data)-3):
            self.index[data[pos:pos+4]].append(pos)

    def pack(self,raw):
        assert len(raw)<192
        out=bytearray([0xfe]);literal=bytearray();pos=0
        while pos<len(raw):
            length=0;offset=0
            for start in self.index.get(raw[pos:pos+4],()):
                n=4
                while n<131 and pos+n<len(raw) and start+n<len(self.data) and raw[pos+n]==self.data[start+n]:
                    n+=1
                if n>length:length,offset=n,start
            if length or len(literal)==127:
                if literal:out.extend(bytes([len(literal)])+literal);literal.clear()
            if length:
                out.extend(bytes([128+length-4])+word(offset));pos+=length
            else:
                literal.append(raw[pos]);pos+=1
        if literal:out.extend(bytes([len(literal)])+literal)
        return bytes(out)+b'\0'


def card_renderer(dictionary):
    c=Code()
    c.emit('207000000c1000fe');c.branch('66','print')
    c.emit('52884fefff40224f') # skip marker; private 192-byte output on this frame
    c.label('run');c.emit('74001418');c.branch('67','end')
    c.emit('08020007');c.branch('66','reference')
    c.label('literal');c.emit('12d85342');c.branch('66','literal');c.branch('60','run')
    c.label('reference');c.emit('0242007f584270001018e1481018')
    c.emit('247c'+long(dictionary).hex()+'d5c0')
    c.label('copy');c.emit('12da5342');c.branch('66','copy');c.branch('60','run')
    c.label('end');c.emit('4211204f')
    c.label('print');c.emit('2f084e934ef900068ea4')
    return c.finish()


def age_at(birth,year):
    if birth=='adult':return 18
    return year-int(birth.removeprefix('by').rstrip('~'))


def word(n):
    return struct.pack('>H',n)


def long(n):
    return struct.pack('>I',n)

def composite_face(scenario,country,person):
    # Native face type (bits 12..14), appearance set and feature index.
    if scenario==1 or country==0 or (scenario==4 and country in (1,3,31)):culture=0
    elif scenario==2 or country==9:culture=4
    elif country in (3,4,8,10,11):culture=1
    elif country in (12,18,19):culture=3
    elif country in (13,14,15,16,17):culture=7
    elif country in (20,22,23,24,32):culture=6
    else:culture=5
    features=(zlib.crc32(person['bio'].encode('utf8'))%32)<<4
    return 0x8000|(culture<<12)|((5 if person['role']!='с' else 0)<<9)|features


def install(bank,image,source,base,smain,traits,children,changes,encode,catalogue,biography_bank):
    def patch(off,old,new):
        assert image[base+off:base+off+len(old)]==old,(hex(off),old.hex())
        assert len(old)==len(new)
        image[base+off:base+off+len(new)]=new
        changes.append(dict(offset=off,before=old.hex(),after=new.hex()))

    def table(off,stride,count):
        return [bytes(image[base+off+i*stride:base+off+(i+1)*stride]) for i in range(count)]

    dict_base=biography_bank['start']
    dictionary=BiographyDictionary(bytes(image[base+dict_base:base+dict_base+biography_bank['used']]))
    renderer=bank.add(card_renderer(INIT+dict_base))
    patch(0x2e9e,bytes.fromhex('2f3000004e93'),bytes.fromhex('4ef9')+long(renderer))
    named={};bodies={};profiles=[];sons=[];wives=[];families=defaultdict(list)
    for group in DATA['groups']:
        assert all(k in DATA['sources'] for k in group['sources'])
        for p in group['people']:
            name=p['name'];text=body(p)
            name_raw=encode(name)+b'\0'
            assert len(name_raw)<=15,name
            if name not in named:named[name]=bank.add(name_raw)
            if text not in bodies:bodies[text]=bank.add(dictionary.pack(encode(text)))
            # Stock composite portraits. The same face is used in the court and
            # catalogue until a dedicated portrait is supplied for this person.
            face=p.get('face',composite_face(group['scenarios'][0],group['country'],p))
            if 'armyOfficer' in p:
                sc,=group['scenarios']
                cp=int.from_bytes(source[base+0x15182+sc*4:base+0x15186+sc*4],'big')-MAIN
                officer=smain+cp+2+p['armyOfficer']*26
                assert source[officer+16]==255 and not source[officer+23]&128
                face=int.from_bytes(source[officer+24:officer+26],'big')
            profile=dict(name=name,role=p['role'],name_addr=named[name],bio_addr=bodies[text],face=face,
                         scenarios=group['scenarios'],country=group['country'],born=p['born'],army_officer=p.get('armyOfficer'))
            (wives if p['role']=='ж' else sons).append(profile)
            profiles.append(profile)
            for sc in group['scenarios']:
                families[sc-1,group['country']].append(profile)

    # Keep all native indices/data separate. Only this catalogue's four name,
    # face, portrait-type and body lookups are redirected to the expanded arrays.
    def redirect(offsets,native,rows):
        addr=bank.add(b''.join(rows))
        for off in offsets:patch(off,long(INIT+native),long(addr))
        return addr

    child_names=catalogue['child_names']+[p['name'] for p in sons]
    def child_key(i):
        # Compare letter by letter, with Ё immediately after Е.
        return tuple((c.replace('Ё','Е'),c=='Ё') for c in child_names[i].upper())
    child_order=sorted(range(len(child_names)),key=child_key)
    for offsets,off,stride,field in [
        ([0x3070,0x32ac],CHILD_NAMES,4,'name_addr'),([0x3018,0x303c],0x16d56,2,'face'),
        ([0x3002],0x16d8c,2,'portrait_type'),([0x2e8e],0x17662,4,'bio_addr')]:
        rows=table(off,stride,CHILD_COUNT)
        rows.extend((word(int(p['role']=='с')) if field=='portrait_type' else
                    p[field].to_bytes(stride,'big')) for p in sons)
        redirect(offsets,off,[rows[i] for i in child_order])
    assert len(child_names)<255
    patch(0x3c5a,word(CHILD_COUNT),word(len(child_names)))

    old_names=catalogue['wives']['names']
    names=old_names+[p['name'] for p in wives]
    keys=[name.upper().replace('Ё','Е') for name in names]
    order=sorted(range(len(names)),key=lambda i:keys[i])
    counts=[sum(g[0]<=k[0]<=g[-1] for k in keys) for g in GROUPS]
    assert sum(counts)==len(names) and max(counts)<255
    redirect([0x3c7a],0x17780,[bytes(counts)])
    blank=bank.add(b'\0')
    for offsets,off,stride,extra in [
        ([0x317a,0x32b4],0x16dc2,4,[long(p['name_addr']) for p in wives]),
        ([0x30e6],0x16f12,2,[word(p['face']) for p in wives]),
        ([0x2e9a],0x17512,4,[long(p['bio_addr']) for p in wives]),
        ([],traits['table'],4,[long(blank)]*len(wives))]:
        rows=table(off,stride,84)+extra
        addr=redirect(offsets,off,[rows[i] for i in order])
        if off in (0x17512,traits['table']):
            old=bytes.fromhex(traits['code']);needle=long(INIT+off)
            assert old.count(needle)==1
            at=old.index(needle);patch(traits['helper']+at,needle,long(addr))
            traits['code']=old.replace(needle,long(addr)).hex()

    # A compact list for each campaign. Fixed eight-byte child entries allow
    # the runtime to locate any country without a second full pointer matrix.
    child_tables=[];wife_tables=[];wife_manifest=[]
    for sc,year in enumerate(YEARS):
        child_rows=bytearray();wife_rows=bytearray();assigned=[]
        wp=struct.unpack_from('>I',source,base+0x1519a+4*sc)[0]-MAIN
        cp=struct.unpack_from('>I',source,base+0x15186+4*sc)[0]-MAIN
        slots=[source[smain+wp+22*i:smain+wp+22*(i+1)] for i in range(14 if sc<2 else 33)]
        used=set()
        for cid,ids in NATIVE_WIVES[sc].items():
            for slot in ids:
                assert slots[slot][15]==255 and not slots[slot][17]&128
                used.add(slot);wife_rows.extend(bytes([slot,cid])+long(0));assigned.append((slot,cid,None))
        for cid in range(33):
            country=families[sc,cid]
            kids=[p for p in country if p['role']!='ж' and p['army_officer'] is None]
            if kids:
                child_rows.extend(bytes([cid,len(kids)]))
                for p in kids:
                    age=age_at(p['born'],year);assert 0<=age<100,p
                    child_rows.extend(long(p['name_addr'])+bytes([age,0x22 if p['role']=='д' else 2])+word(p['face']))
            for p in (p for p in country if p['role']=='ж'):
                capital=(struct.unpack_from('>I',source,smain+cp+0x11c8+28*cid+18)[0]-0x7eb14)//52
                preferred=[n for n,row in enumerate(slots) if row[15]==255 and not row[17]&128 and row[18]==capital]
                empty=[n for n,row in enumerate(slots) if row[17]&128]
                slot=next(n for n in empty+preferred if n not in used)
                used.add(slot)
                # The native province gets an appropriate cultural template
                # even if there was no princess at its capital in the source.
                attributes=slots[preferred[0]][16] if preferred else (0x80|((p['face']>>12)&7)<<2)
                rec=(encode(p['name'])+b'\0').ljust(15,b'\0')+bytes([cid,attributes,2,0,0])+word(p['face'])
                assert len(rec)==22
                wife_rows.extend(bytes([slot,cid])+long(bank.add(rec)));assigned.append((slot,cid,p['name']))
        child_tables.append(bank.add(child_rows+b'\xff'))
        wife_tables.append(bank.add(wife_rows+b'\xff'))
        wife_manifest.append(assigned)

    child_index=bank.add(b''.join(map(long,child_tables)))
    wife_index=bank.add(b''.join(map(long,wife_tables)))
    c=Code()
    c.emit('48e7fffe700010390007fd1ee548207c'+long(wife_index).hex()+'20700000')
    c.label('wives')
    c.emit('700010180c0000ff');c.branch('67','done')
    c.emit('c0fc001643f90007f808d3c0720012182458') # a1=slot; d1=country; a2=record or zero
    c.emit('200a');c.branch('67','bind')
    c.emit('7015')
    c.label('copy');c.emit('12da51c8fffc');c.branch('60','wives')
    c.label('bind');c.emit('1341000f42290012');c.branch('60','wives')
    c.label('done');c.emit('4cdf7fff76007c004e75')
    assign=bank.add(c.finish())
    patch(0x11f2,bytes.fromhex('42037c001c03'),bytes.fromhex('4eb9')+long(assign))
    patch(0x1252,bytes.fromhex('4202247c'),bytes.fromhex('60000044'))

    c=Code()
    # Previously unassigned historical officers now serve their father's court.
    # Move their original 26-byte records (including face and statistics) to
    # his reserve, then retire the old hireable copy. All three courts start
    # with an empty reserve, so no existing officer is displaced.
    c.emit('48e7fffe')
    for p in profiles:
        if p['army_officer'] is None:continue
        sc,=p['scenarios'];cid=p['country'];label=f'officer_{sc}_{cid}'
        src=0x7e002+26*p['army_officer']
        assert cid not in source[base+0x15064+6*(sc-1):base+0x1506a+6*(sc-1)]
        c.emit('0c3900'+f'{sc-1:02x}'+'0007fd1e');c.branch('66',label)
        c.emit('0c2e00'+f'{cid:02x}'+'000b');c.branch('66',label)
        # The index also identifies the destination independently of the stack.
        c.emit('207c'+long(src).hex()+'227c0007f5644a2e000f');c.branch('67',label+'_dest')
        c.emit('227c0007f6b6')
        c.label(label+'_dest');c.emit('2449701912d851c8fffc')
        c.emit('157c00'+f'{cid:02x}'+'0010422a0011002a00030016022a007f0017')
        c.emit('08f90007'+long(src+23).hex())
        c.label(label)
    # Daughters who were also sitting unassigned in this campaign's marriage
    # pool should not appear as a second, unrelated woman after conquest.
    for sc,cid,slot in ((2,4,9),(4,1,0),(4,25,18),(3,28,31),(5,24,13)):
        label=f'candidate_{sc}_{cid}'
        if any(s==slot for s,_,_ in wife_manifest[sc-1]):continue
        c.emit('0c3900'+f'{sc-1:02x}'+'0007fd1e');c.branch('66',label)
        c.emit('0c2e00'+f'{cid:02x}'+'000b');c.branch('66',label)
        c.emit('08f90007'+long(0x7f808+slot*22+17).hex());c.label(label)
    c.emit('700010390007fd1ee548207c'+long(child_index).hex()+'20700000')
    c.label('find');c.emit('700010180c0000ff');c.branch('67','done')
    c.emit('72001218b02e000b');c.branch('67','found')
    c.emit('c2fc0008d1c1');c.branch('60','find')
    c.label('found');c.emit('247c'+long(MAIN+children['pool0']).hex()+'4a2e000f');c.branch('67','first')
    c.emit('247c'+long(MAIN+children['pool1']).hex())
    c.label('first');c.emit('760f') # bounded scan, skipping live children from the native household
    c.label('slot');c.emit('4a2a0013');c.branch('6a','next')
    c.emit('2258264a') # a1=name; a3=destination, a2 remains at the slot
    c.label('name');c.emit('16d9');c.branch('66','name')
    c.emit('15580010157c00220011157c0022001215580013')
    c.emit('35580014')
    c.label('count');c.emit('5341');c.branch('67','sync')
    c.label('next');c.emit('45ea00165343');c.branch('6a','slot')
    c.label('sync');c.emit('4eb9'+long(MAIN+children['sync']).hex())
    c.label('done');c.emit('4cdf7fff4e75')
    augment=bank.add(c.finish())
    return dict(augment=augment,assign=assign,profiles=profiles,wives=wife_manifest,child_tables=child_tables)
