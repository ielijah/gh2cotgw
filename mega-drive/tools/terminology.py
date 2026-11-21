"""CD unit names and inflected selectors in fixed two-line SMD speech frames.

Short information-table names remain in batch-battle.json. Long goods labels
are relocated through relocations.json. No gameplay tables or unit IDs change.
"""
NAMES = [
    'Лёгкая пехота', 'Тяжёлая пехота', 'Копейщики', 'Артиллеристы',
    'Короткие луки', 'Длинные луки', 'Арбалетчики', 'Боевые слоны',
    'Катапульты', 'Кочевники', 'Конные копейщики', 'Монгольская конница',
    'Лёгкие конные лучники', 'Мамлюки', 'Рыцари', 'Самураи',
]
OBJECTS = [
    'Лёгкую пехоту', 'Тяжёлую пехоту', 'Копейщиков', 'Артиллеристов',
    'Лучников с короткими луками', 'Лучников с длинными луками',
    'Арбалетчиков', 'Боевых слонов', 'Катапульты', 'Кочевников',
    'Конных копейщиков', 'Монгольскую конницу', 'Лёгких конных лучников',
    'Мамлюков', 'Рыцарей', 'Самураев',
]
PROMPTS = ['Набирать\n'+s for s in OBJECTS]
PROMPTS[4:6] = ['Набирать лучников\nс короткими луками', 'Набирать лучников\nс длинными луками']
MERCHANT_PROMPTS = [s.replace('Набирать', 'Нанимать', 1) for s in PROMPTS]
COLUMNS=22
DRAW=0x137400
PROVINCE_ENTRY=0x137500
PROVINCE_DRAW=0x137540
MERCHANT_ENTRY=0x137600
MERCHANT_DRAW=0x137640
GOODS_ENTRY=0x137700
GOODS_DRAW=0x137740

def apply(rom,src,encode,Code):
    cursor=0x136000
    records=[]
    def put_text(s):
        nonlocal cursor
        raw=encode(s)+b'\0';p=cursor;cursor+=len(raw)+(len(raw)&1)
        assert cursor<=DRAW
        rom[p:p+len(raw)]=raw
        records.append(dict(offset=f'{p:06X}',ru=s))
        return p
    def table(strings):
        nonlocal cursor
        pointers=[put_text(s) for s in strings]
        p=cursor;raw=b''.join(a.to_bytes(4,'big') for a in pointers);cursor+=len(raw)
        rom[p:p+len(raw)]=raw
        return p
    names=table(NAMES)
    objects=table([s[0].lower()+s[1:] for s in OBJECTS])
    province=table(PROMPTS)
    merchant=table(MERCHANT_PROMPTS)
    # The native goods selector visits IDs from fur through arms, in this order.
    goods=[]
    for ref in range(0x4a228,0x4a258,4):
        p=int.from_bytes(rom[ref:ref+4],'big')
        raw=rom[p:rom.index(0,p)]
        goods.append(bytes(raw))
    goods_tables=[]
    for question in ['Что подарить?', 'Что будете продавать?', 'Что будете покупать?']:
        pointers=[]
        for raw in goods:
            p=cursor;phrase=encode(question+'\n')+raw+b'\0';cursor+=len(phrase)+(len(phrase)&1)
            rom[p:p+len(phrase)]=phrase;pointers.append(p)
        p=cursor;raw=b''.join(a.to_bytes(4,'big') for a in pointers);cursor+=len(raw)
        rom[p:p+len(raw)]=raw;goods_tables.append(p)
    goods_table=cursor;rom[cursor:cursor+12]=b''.join(p.to_bytes(4,'big') for p in goods_tables);cursor+=12
    assert cursor<=DRAW,hex(cursor)
    def save(c,limit):
        raw=c.finish();assert c.base+len(raw)<=limit
        rom[c.base:c.base+len(raw)]=raw
    def patch(at,old,new):
        old=bytes.fromhex(old);new=bytes.fromhex(new)
        assert len(old)==len(new) and src[at:at+len(old)]==old,hex(at)
        rom[at:at+len(new)]=new
    # A0 is the text; the existing speech position belongs to the active advisor.
    # Use the native frame and text printers directly, bypassing the English
    # sentence-balancing routine that would insert a second, unwanted newline.
    c=Code(DRAW);c.emit('2f0a2448')
    c.emit('487800167000103900ff2a352f00487800074eb900007b744fef000c')
    c.emit('4878005f487800404eb900005b2a508f2f0a4eb900007cca588f245f4e75')
    save(c,PROVINCE_ENTRY)
    selectors=[
        (0x2b12a,PROVINCE_ENTRY,PROVINCE_DRAW,0x2b132,0x2b278,0x2b2c8,3,province,-22,-20,0x2b4fa,-60),
        (0x2d556,MERCHANT_ENTRY,MERCHANT_DRAW,0x2d55e,0x2d65c,0x2d6ac,2,merchant,-6,-4,0x2d8da,-44),
        (0xe430,GOODS_ENTRY,GOODS_DRAW,0xe438,0xe4da,0xe52e,4,goods_table,-6,-4,0xe740,-44),
    ]
    for entry,start,draw,resume,hook,dest,reg,bank,local,old_local,restore,old_restore in selectors:
        # Give the cache a private stack slot; no new global RAM or save data.
        c=Code(start);c.emit('4e56'+f'{local&65535:04x}'+'48e73f3c3d7cffff'+f'{local&65535:04x}');c.jump(resume)
        save(c,draw)
        patch(entry,'4e56'+f'{old_local&65535:04x}'+'48e73f3c','4ef9'+f'{start:08x}'+'4e71')
        patch(restore,f'{old_restore&65535:04x}',f'{(old_restore-2)&65535:04x}')
        c=Code(draw);c.emit('48e7c0c07000100'+str(reg))
        c.emit('0c40'+('000c' if reg==4 else '0010'));c.branch('64','done')
        c.emit('b06e'+f'{local&65535:04x}');c.branch('67','done')
        c.emit('3d40'+f'{local&65535:04x}'+'e588207c'+f'{bank:08x}')
        if reg==4:
            c.emit('720032050441000ae58920701800')  # D5 = goods count 10, 11, 12
        c.emit('207008004eb9'+f'{DRAW:08x}')
        c.label('done');c.emit('4cdf03034fef'+('0004' if reg==4 else '0010'));c.jump(dest)
        save(c,draw+0xc0)
        patch(hook,'4878000f'+('4e95' if reg==4 else '4eb9'),'4ef9'+f'{draw:08x}')
    # Full nominative names are only used in roomy recruitment confirmations.
    # Keep the shared narrow legion/card table at 04A552 for its other callers.
    for ref,bank in [(0x2bfb0,names),(0x2da86,objects)]:patch(ref,'0004a552',f'{bank:08x}')
    return dict(names=names,objects=objects,province=province,merchant=merchant,goods=goods_table,
                columns=COLUMNS,records=records)
