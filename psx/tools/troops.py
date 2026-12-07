"""Use the published Sega CD campaign names and its separate tactical legend."""
import struct
import sys

from analyze import BASE, SEGA, c_string
from references import address_index
from letters import jump
from mips import Code

sys.path.append(str(SEGA/'tools'))
from recruitment_text import NAMES, PROMPTS, MERCHANT_PROMPTS, CARD_LABELS

GOODS = (0x27134, 0x2712e, 0x27126, 0x2711c, 0x27112, 0x27108,
         0x270fe, 0x270f2, 0x270ea, 0x270e2, 0x270da, 0x270d2)


def original_offsets(exe):
    return {struct.unpack_from('<I',exe,table+i*4)[0]-BASE
            for table,count in ((0xae85c,12),(0xaec18,12),(0xaec48,16),(0xaec88,16),(0xbbb9c,16))
            for i in range(count)}


def expand_report_buffers(exe, original):
    # Each builder concatenates a name or resource, a 16-bit quantity and a
    # translated action at sp+16. Move its saved registers above the text.
    for begin,end,size,first_save in ((0x224f0,0x22584,0x38,0x28),
                                       (0x22620,0x2269c,0x40,0x38),
                                       (0x3bba8,0x3c050,0x50,0x30),
                                       (0x3c05c,0x3c218,0x40,0x30),
                                       (0x3d304,0x3d5e0,0x58,0x38)):
        if struct.unpack_from('<I',original,begin)[0] != 0x27bd0000 | (-size & 65535):
            raise ValueError(f'Unexpected resource report frame at {begin:#x}')
        saves,loads = set(),set()
        for at in range(begin,end+1,4):
            w,=struct.unpack_from('<I',original,at)
            if w>>21 & 31 != 29:
                continue
            op,reg,imm=w>>26,w>>16 & 31,w & 65535
            if at==begin:
                delta=-64
            elif w==0x27bd0000|size:
                delta=64
            elif op in (35,43) and imm>=first_save:
                (saves if op==43 else loads).add((reg,imm))
                delta=64
            else:
                continue
            struct.pack_into('<H',exe,at,(imm+delta)&65535)
        if not saves or saves!=loads or (31,max(i for _,i in saves)) not in saves:
            raise ValueError(f'Unpaired resource report registers at {begin:#x}')


def install(exe, original, bank, letters, rows):
    expand_report_buffers(exe,original)
    source = {(r['file'], int(r['offset'], 16)): r['ru'] for _, r in rows}
    goods = [source['SMAIN.PRG;1', off].strip() for off in GOODS]
    compact = [source['HEX.PRG;1', 0x13ab2-10*i] for i in range(16)]
    tables = [(0xae85c, goods), (0xaec18, goods), (0xaec48, NAMES),
              (0xaec88, [s.split('\n')[1] for s in PROMPTS]), (0xbbb9c, compact)]
    refs = address_index(original)
    entries, spans = [], []
    for table, terms in tables:
        for index, term in enumerate(terms):
            slot = table+4*index
            old = struct.unpack_from('<I', original, slot)[0]-BASE
            if [(r.mode,r.offset) for r in refs[old]] != [('pointer',slot)]:
                raise ValueError(f'Shared retail label at {old:#x}')
            end = old+len(c_string(original,old))+1
            aligned = (end+3)&~3
            if any(original[end:aligned]) or any(i in refs for i in range(old+1,aligned)):
                raise ValueError(f'Interior reference in label at {old:#x}')
            spans.append((old,aligned))
            entries.append((slot, old, term))
    free = []
    for start,end in sorted(spans):
        if free and free[-1][1] == start:
            free[-1][1] = end
        else:
            free.append([start,end])
    cache = {}
    def store(text):
        if text in cache:
            return cache[text]
        data = letters.encode(text)+b'\0'
        span = next((s for s in free if s[1]-s[0]>=len(data)),None)
        if span:
            offset = span[0]
            exe[offset:offset+len(data)] = data
            span[0] += len(data)
        else:
            offset = bank.reserve(data,'Campaign terminology')
        cache[text] = offset
        return offset
    records = []
    for slot, old, term in entries:
        dest = store(term)
        struct.pack_into('<I',exe,slot,BASE+dest)
        records.append(dict(offset=hex(old),destination=hex(dest),text=term))
    def patch(off, old, value):
        if struct.unpack_from('<I',original,off)[0] != old:
            raise ValueError(f'Unexpected troop instruction at {off:#x}')
        struct.pack_into('<I',exe,off,value)
    def load_pair(upper,lower,off):
        address = BASE+off
        struct.pack_into('<H',exe,upper,(address+0x8000)>>16)
        struct.pack_into('<H',exe,lower,address&65535)
    # Both goods menus now use the same twelve Russian names. The old
    # merchant pointer table can hold the expanded window sizes.
    if [(r.upper,r.offset) for r in refs[0xae85c]] != [(0x24e98,0x24e9c)] or exe[0xae85c:0xae88c] != exe[0xaec18:0xaec48]:
        raise ValueError('Unexpected merchant goods table')
    load_pair(0x24e98,0x24e9c,0xaec18)
    load_pair(0x24ea8,0x24eb4,store('%-20s'))
    # In the relief menu the retail question repeated the resource in a
    # narrow speech balloon, then titled the editor simply "quantity".
    # Pass the selected resource to the editor and keep the question short.
    if struct.unpack_from('<I',original,0x34cf8)[0]!=0x3c04800d or struct.unpack_from('<I',original,0x34d48)[0]!=jump(3,0x1f8bc):
        raise ValueError('Unexpected relief quantity prompt')
    code = Code()
    p = code.put
    p('andi','t0','s2',255)
    p('sltiu','t1','t0',2)
    p('sll','t0','t0',2)
    p('beq','t1','zero','resource')
    p('addu','t1','t0','s4')
    p('addu','t1','t0','s5')
    code.mark('resource')
    p('lw','a2',0,'t1')
    code.load('a0',BASE+0x34d30)
    p('lhu','a1',0,'s3')
    p('jal',0x1f8bc)
    p('nop')
    p('j',0x34d50)
    p('nop')
    body = code.finish()
    question = letters.encode('Сколько дать\nнароду?')+b'\0'
    if len(body)!=0x38 or len(question)>0x20:
        raise ValueError('Relief prompt exceeds the original string builder')
    exe[0x34cf8:0x34d50] = body+question.ljust(0x20,b'\0')
    # The recruitment and merchant verbs only differ on the first row.
    # Select the bow-specific wording before printing both rows together.
    for start,call,prompts in ((0x32cbc,0x32ce4,PROMPTS),(0x36134,0x3615c,MERCHANT_PROMPTS)):
        default, bow = [store(prompts[i].split('\n')[0].ljust(22)+'\n%-22s') for i in (0,4)]
        code = Code()
        p = code.put
        p('addiu','t0','s1',-4)
        p('sltiu','t0','t0',2)
        p('beq','t0','zero','print')
        p('nop')
        code.load('a0',BASE+bow)
        code.mark('print')
        p('j',0x18c58)
        p('nop')
        dest = bank.reserve(code.finish(),'Recruitment caption',alignment=4)
        patch(call,jump(3,0x18c58),jump(3,dest))
        load_pair(call-4, call+4, default)
        patch(start+8,0x2405000c,0x2405000a)
    # Movement and discharge use a noun heading and the nominative unit name.
    patch(0x3e644,0x2442e488,0x2442e448)
    load_pair(0x3e634,0x3e638,store('%-22s'))
    # Keep the right border on column 31 and the bottom above the unit grid.
    # Reserve two name rows, with room for both sprites after a wrapped word.
    patch(0x38668,0x2405000e,0x2405000d)
    patch(0x38674,0x2407000d,0x24070010)
    patch(0x3866c,0x24060006,0x24060007)
    patch(0x384e0,0x24040015,0x2404000e)
    patch(0x384e4,0x2404000f,0x2404000e)
    patch(0x384ec,0x24050009,0x24050008)
    fmt = '%-16s\n%-9s\n'+'\n'.join(s.strip().ljust(13)+'%3d' for s in CARD_LABELS)
    load_pair(0x38500,0x38514,store(fmt))
    wrapped = [(i,name.rsplit(' ',1)) for i,name in enumerate(NAMES) if len(name)>16]
    if [i for i,_ in wrapped] != [11,12] or original[0x25d4:0x25e4] != b'%-8s\n%3d\n%3d'.ljust(16,b'\0'):
        raise ValueError('Unexpected unit card headings or format slot')
    for i,parts in wrapped:
        if len(parts)!=2 or len(parts[0])>16 or len(parts[1])>9:
            raise ValueError(f'Unit name does not fit its card: {NAMES[i]}')
        struct.pack_into('<2I',exe,0x25d4+8*(i-11),*(BASE+store(part) for part in parts))
    code = Code()
    p = code.put
    p('sw','t0',16,'sp')  # fifth printf argument, mobility
    code.load('a2',BASE+0xc11c8)  # empty second row for one-line names
    p('addiu','t1','s1',-4*11)
    p('sltiu','t2','t1',8)
    p('beq','t2','zero','print')
    p('sll','t1','t1',1)
    code.load('t2',BASE+0x25d4)
    p('addu','t1','t1','t2')
    p('lw','a1',0,'t1')
    p('lw','a2',4,'t1')
    code.mark('print')
    p('j',0x18c94)
    p('nop')
    patch(0x38508,0x92060001,0x92080002)
    patch(0x3850c,0x92070002,0x92070001)
    patch(0x38510,jump(3,0x18c94),jump(3,bank.reserve(code.finish(),'Unit card line breaks',alignment=4)))
    patch(0x385a0,jump(3,0x1d558),0)  # two original short stat badges
    for i in range(16):
        off = 0xaff10+4*i
        if original[off:off+4] != bytes((45+i,15,7,255)):
            raise ValueError('Unexpected unit sprite descriptor')
        exe[off+1:off+3] = bytes((24,10))
    patch(0x385a8,0x24040015,0x2404001c)
    patch(0x385ac,0x24050007,0x2405000a)
    patch(0x38528,0x24050007,0x24050012)
    for index,off in enumerate((0x385cc,0x385e0,0x385f4,0x38608)):
        patch(off+4,0x24050007+2*index,0x24050012+2*index)
    for off,target,extra in ((0x38670,0x1d71c,True),(0x386ec,0x1d7c8,False)):
        code = Code()
        p = code.put
        p('addiu','sp','sp',-24)
        p('sw','ra',20,'sp')
        p('jal',target)
        p('nop')
        p('li','a0',23)
        p('li','a1',17)
        p('li','a2',8)
        p('li','a3',10)
        if extra:
            p('lbu','t0',0xd4,'gp')
            p('nop')
            p('sw','t0',16,'sp')
        p('jal',0x46df4 if extra else 0x476c0)
        p('nop')
        p('lw','ra',20,'sp')
        p('addiu','sp','sp',24)
        p('jr','ra')
        p('nop')
        patch(off,jump(3,target),jump(3,bank.reserve(code.finish(),'Unit grade panel',alignment=4)))
    # Fifteen name cells also fit generated names. Place the four single
    # grades before the unchanged health and age columns and give a legend.
    load_pair(0x37cd0,0x37cd4,store('%-15s'))
    patch(0x37ce8,0x2404000e,0x24040013)
    load_pair(0x37d70,0x37d88,store('%s%s%s%s%2d/%-2d%3d'))
    if original[0xafe28:0xafe35] != bytes.fromhex('fa0203fb0e03a91703dd1c03ff'):
        raise ValueError('Unexpected roster header')
    exe[0xafe2b:0xafe35] = original[0xafe2e:0xafe35]+b'\0'*3
    code = Code()
    p = code.put
    p('addiu','sp','sp',-24)
    p('sw','ra',20,'sp')
    p('jal',0x1d5d8)
    p('nop')
    for x,y,text in ((19,3,'ПВЛО'),(4,23,'П Политика   В Война'),(4,25,'Л Лидерство  О Обаяние')):
        p('li','a0',x)
        p('jal',0x17f88)
        p('li','a1',y)
        code.load('a0',BASE+store(text))
        p('jal',0x18c94)
        p('nop')
    p('lw','ra',20,'sp')
    p('addiu','sp','sp',24)
    p('jr','ra')
    p('nop')
    patch(0x37c40,jump(3,0x1d5d8),jump(3,bank.reserve(code.finish(),'Roster headings',alignment=4)))
    return records,dict(names=NAMES,recruitment=PROMPTS,mercenaries=MERCHANT_PROMPTS,
                        tactical=compact,goods=goods)
