"""Full, inflected recruitment prompts in the native two-line speech window."""
import struct
from text_encoding import encode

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
PROMPTS[4] = 'Набирать лучников\nс короткими луками'
PROMPTS[5] = 'Набирать лучников\nс длинными луками'
COLUMNS = 22
PADDED = ['\n'.join(line.ljust(COLUMNS) for line in text.split('\n')) for text in PROMPTS]
MERCHANT_PROMPTS = [t.replace('Набирать', 'Нанимать', 1) for t in PROMPTS]
MERCHANT_PADDED = ['\n'.join(line.ljust(COLUMNS) for line in text.split('\n')) for text in MERCHANT_PROMPTS]
TEXTS = [dict(ru=t,max_columns=COLUMNS,max_lines=2) for t in PADDED+MERCHANT_PADDED+NAMES]
CARD_LABELS = [label.ljust(14) for label in ('Боевой дух', 'Подвижность')]
TEXTS.extend(dict(ru=label) for label in CARD_LABELS)


def allocate(reserve,put,pairs,Code):
    records=[]
    for i,(name,text,padded) in enumerate(zip(NAMES,PROMPTS,PADDED)):
        assert len(padded.split('\n'))==2 and all(len(x)==COLUMNS for x in padded.split('\n'))
        raw=encode(padded,pairs)+b'\0'
        p=reserve(len(raw),'recruitment_prompt');put(p,raw)
        name_raw=encode(name,pairs)+b'\0'
        # The prompt already owns whole 32-byte glyph cells. Use its spare tail
        # for the immutable name whenever the complete, aligned string fits.
        end=(len(raw)+1)&~1
        capacity=(len(raw)+31)//32*32
        n=p+end if end+len(name_raw)<=capacity else reserve(len(name_raw),'recruitment_name')
        put(n,name_raw)
        records.append(dict(id=i,name=name,ru=text,padded=padded,offset=p,length=len(raw),name_offset=n,name_length=len(name_raw)))
    for record,text,padded in zip(records,MERCHANT_PROMPTS,MERCHANT_PADDED):
        record.update(merchant_ru=text,merchant_padded=padded)
    table=reserve(64,'recruitment_table')
    put(table,struct.pack('>16I',*(0xc000+r['offset'] for r in records)))
    names=reserve(64,'recruitment_names')
    put(names,struct.pack('>16I',*(0xc000+r['name_offset'] for r in records)))
    raw = b'%-22s\n' + b'\n'.join(encode(label,pairs)+b'%3d' for label in CARD_LABELS) + b'\0'
    card_format = reserve(len(raw),'unit_card_format'); put(card_format,raw)
    state=reserve(2,'recruitment_last_unit')
    def save(c,kind):
        raw=c.finish();p=reserve(len(raw),kind);put(p,raw);return p,len(raw)
    # A fresh selector invocation must redraw, including after cancel/back.
    c=Code();c.emit('33fcffff'+f'{0xc000+state:08x}'+'4e56ffec48e73f3c4ef90002479c')
    entry,entry_size=save(c,'recruitment_entry')
    c=Code();c.emit('33fcffff'+f'{0xc000+state:08x}'+'4e56fffc48e73f3c4ef900026caa')
    merchant_entry,merchant_entry_size=save(c,'merchant_entry')
    # The native selector has already pushed three graphic-call arguments.
    # Replace only its short-label drawing block; preserve the selection and
    # cursor logic. Redraw on a changed ID, not every input-poll iteration.
    def draw_code(register,bank,destination,kind,merchant=False):
        c=Code();c.emit('48e7c0c07000100'+str(register)+'0c400010');c.branch('64','done')
        c.emit('b079'+f'{0xc000+state:08x}');c.branch('67','done')
        c.emit('33c0'+f'{0xc000+state:08x}')
        c.emit('487800674878003c4eb9000106e2508f')  # speech glyphs 60..103
        c.emit('487800084eb900010562588f')          # newline left margin
        c.emit('4878000a487800084eb90001047c508f')  # inside frame at (8,10)
        c.emit('7000100'+str(register)+'e588207c'+f'{0xc000+bank:08x}')
        if merchant:
            # Both verbs occupy eight columns. Copy the common full prompt
            # into a private buffer, changing just its first eight bytes.
            # This also preserves the first-line "лучников" in the bow types.
            prefix=encode('Нанимать',pairs);assert len(prefix)==8
            c.emit('207008004fefffd0224f')
            c.label('copy');c.emit('12d8');c.branch('66','copy')
            c.emit('2ebc'+prefix[:4].hex()+'2f7c'+prefix[4:].hex()+'0004')
            c.emit('2f0f4eb900012e9a588f4fef0030')
        else:c.emit('2f3008004eb900012e9a588f')
        c.label('done');c.emit('4cdf03034fef000c4ef9'+f'{destination:08x}')
        return save(c,kind)
    draw,draw_size=draw_code(3,table,0x24932,'recruitment_draw')
    merchant_draw,merchant_draw_size=draw_code(2,table,0x26df8,'merchant_draw',True)
    return dict(records=records,table=table,names=names,state=state,card_format=card_format,
                entry=entry,entry_size=entry_size,draw=draw,draw_size=draw_size,
                merchant_entry=merchant_entry,merchant_entry_size=merchant_entry_size,
                merchant_draw=merchant_draw,merchant_draw_size=merchant_draw_size,columns=COLUMNS)


def patches(d):
    return [
            # Native 28x10 panel at x=2. The right-hand grade column stays at x=25.
            ('SMAIN.PRG;1',0x1c7cc,'4878000d','48780000'),
            ('SMAIN.PRG;1',0x1c7d4,'4878000e','48780002'),
            ('SMAIN.PRG;1',0x1c808,'48780015','48780003'),
            ('SMAIN.PRG;1',0x1c816,'4878000f','48780003'),
            ('SMAIN.PRG;1',0x1c838,'00057b24',f'{0xc000+d["names"]:08x}'),
            ('SMAIN.PRG;1',0x1c842,'00034be8',f'{0xc000+d["card_format"]:08x}'),
            # The two old compact stat badges would overwrite the new text.
            ('SMAIN.PRG;1',0x1c8c6,'48790005919a','600e4e714e71'),
            ('SMAIN.PRG;1',0x1c8d6,'4fef0024','4fef001c'),
            ('SMAIN.PRG;1',0x18794,'4e56ffec48e73f3c','4ef9'+f'{0xc000+d["entry"]:08x}'+'4e71'),
            ('SMAIN.PRG;1',0x188d8,'4878000f4eb9','4ef9'+f'{0xc000+d["draw"]:08x}'),
            ('SMAIN.PRG;1',0x19608,'00057b24',f'{0xc000+d["names"]:08x}'),
            ('SMAIN.PRG;1',0x1aca2,'4e56fffc48e73f3c','4ef9'+f'{0xc000+d["merchant_entry"]:08x}'+'4e71'),
            ('SMAIN.PRG;1',0x1ad9e,'4878000f4eb9','4ef9'+f'{0xc000+d["merchant_draw"]:08x}'),
            ('SMAIN.PRG;1',0x1b1d6,'00057b24',f'{0xc000+d["names"]:08x}')]


def apply(image,source,files,d):
    for f,off,old,new in patches(d):
        p=files[f]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(f,hex(off))
        image[p:p+len(n)]=n
