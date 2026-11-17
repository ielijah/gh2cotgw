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
TEXTS = [dict(ru=t,max_columns=COLUMNS,max_lines=2) for t in PADDED+NAMES]


def allocate(reserve,put,pairs,Code):
    records=[]
    for i,(name,text,padded) in enumerate(zip(NAMES,PROMPTS,PADDED)):
        assert len(padded.split('\n'))==2 and all(len(x)==COLUMNS for x in padded.split('\n'))
        raw=encode(padded,pairs)+b'\0'
        p=reserve(len(raw),'recruitment_prompt');put(p,raw)
        name_raw=encode(name,pairs)+b'\0'
        n=reserve(len(name_raw),'recruitment_name');put(n,name_raw)
        records.append(dict(id=i,name=name,ru=text,padded=padded,offset=p,length=len(raw),name_offset=n,name_length=len(name_raw)))
    table=reserve(64,'recruitment_table')
    put(table,struct.pack('>16I',*(0xc000+r['offset'] for r in records)))
    names=reserve(64,'recruitment_names')
    put(names,struct.pack('>16I',*(0xc000+r['name_offset'] for r in records)))
    state=reserve(2,'recruitment_last_unit')
    def save(c,kind):
        raw=c.finish();p=reserve(len(raw),kind);put(p,raw);return p,len(raw)
    # A fresh selector invocation must redraw, including after cancel/back.
    c=Code();c.emit('33fcffff'+f'{0xc000+state:08x}'+'4e56ffec48e73f3c4ef90002479c')
    entry,entry_size=save(c,'recruitment_entry')
    # The native selector has already pushed three graphic-call arguments.
    # Replace only its short-label drawing block; preserve the selection and
    # cursor logic. Redraw on a changed ID, not every input-poll iteration.
    c=Code();c.emit('48e7c0c0700010030c400010');c.branch('64','done')
    c.emit('b079'+f'{0xc000+state:08x}');c.branch('67','done')
    c.emit('33c0'+f'{0xc000+state:08x}')
    c.emit('487800674878003c4eb9000106e2508f')  # speech glyphs 60..103
    c.emit('487800084eb900010562588f')          # newline left margin
    c.emit('4878000a487800084eb90001047c508f')  # inside frame at (8,10)
    c.emit('70001003e588207c'+f'{0xc000+table:08x}'+'2f3008004eb900012e9a588f')
    c.label('done');c.emit('4cdf03034fef000c4ef900024932')
    draw,draw_size=save(c,'recruitment_draw')
    return dict(records=records,table=table,names=names,state=state,entry=entry,entry_size=entry_size,draw=draw,draw_size=draw_size,columns=COLUMNS)


def patches(d):
    return [('SMAIN.PRG;1',0x18794,'4e56ffec48e73f3c','4ef9'+f'{0xc000+d["entry"]:08x}'+'4e71'),
            ('SMAIN.PRG;1',0x188d8,'4878000f4eb9','4ef9'+f'{0xc000+d["draw"]:08x}'),
            ('SMAIN.PRG;1',0x19608,'00057b24',f'{0xc000+d["names"]:08x}')]


def apply(image,source,files,d):
    for f,off,old,new in patches(d):
        p=files[f]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(f,hex(off))
        image[p:p+len(n)]=n
