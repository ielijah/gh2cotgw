"""Read back the unit, trade and resource labels from the Beetle PSX framebuffer."""
import argparse
import ctypes
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE, NARROW, translated_rows
from disc import BUILD
from letters import Letters, jump, native_glyph
from playtest import Session
from verify_play import BOOT


def verify(cue, output):
    manifest = json.loads((cue.parent/'manifest.json').read_text('utf8'))
    terms = manifest['terminology']
    s = Session(cue, output)
    base = s.ram+(BASE & 0x1fffff)
    count = 0
    def label(text,x,y,ink):
        nonlocal count
        _,_,pitch,frame = s.video
        for i,char in enumerate(text):
            tile = letters.tiles[char]
            for row,pattern in enumerate(tile):
                for col in range(8):
                    at = (8+8*y+row)*pitch + (12+8*x+8*i+col)*4
                    if (frame[at:at+3] == bytes([ink])*3) != bool(pattern & (128>>col)):
                        raise ValueError(f'{text!r}, character {i}, pixel {col},{row}')
        count += 1
    def moves(option):
        return [(10+33*i,key) for i,key in enumerate(['right']*(option%2)+['down']*(option//2))]
    def frame_edges(x,y,w,h):
        _,_,pitch,frame=s.video
        x,y=12+8*x,8+8*y
        w,h=8*w,8*h
        for i in range(3):
            for col,row,shade in ((x+i,y+4,(72,128,168)[i]),(x+6,y+i,(72,128,168)[i]),
                                  (x+w-3+i,y+4,(224,168,128)[i]),(x+6,y+h-3+i,(224,168,128)[i])):
                at=row*pitch+col*4
                if frame[at:at+3]!=bytes([shade])*3:
                    raise ValueError(f'Unexpected panel border at {col},{row}')
    def group(option):
        s.restore(home)
        if option==5:
            province=ctypes.c_uint32.from_address(s.ram+0x172b84).value & 0x1fffff
            ctypes.c_ubyte.from_address(s.ram+province+0x2c).value |= 0x10
        s.advance(360,moves(option)+[(170,'circle')])
        return s.state()
    def select(option,name):
        s.advance(530,moves(option)+[(165,'circle'),(335,'circle')],{515:name+'.png'})
    def set_id(off,old,index,reg):
        # Some unit types are restricted to other regions or unavailable for
        # sale this season. Change only the selected ID in the test instance.
        ptr = ctypes.c_uint32.from_address(base+off)
        if ptr.value != old:
            raise ValueError(f'Unexpected selection at {off:#x}')
        ptr.value = 0x34000000 | reg<<16 | index
    try:
        s.advance(2590,BOOT[:6])
        scenario_menu=s.state()
        s.advance(2710,[(t-2590,key) for t,key in BOOT if t>=2590])
        home=s.state()
        letters=Letters(ctypes.string_at(base,0xc2600))
        tactical={int(r['offset'],16):r['ru'] for _,r in translated_rows() if r['file']=='HEX.PRG;1'}
        for i in range(16):
            ptr=ctypes.c_uint32.from_address(base+0xbbb9c+4*i).value
            expected=tactical[0x13ab2-10*i]
            if ctypes.string_at(s.ram+(ptr&0x1fffff))!=letters.encode(expected):
                raise ValueError(f'Tactical label mismatch for {expected!r}')
        army=group(6)
        for i,prompt in enumerate(terms['recruitment']):
            s.restore(army)
            set_id(0x32cc8,0x325100ff,i,17)
            select(1,f'recruit-{i:02}')
            for y,line in zip((10,12),prompt.splitlines()):
                label(line,8,y,0)
        market=group(5)
        for trade,table in ((0,terms['goods']),(4,terms['mercenaries'])):
            s.restore(market)
            s.advance(500,moves(trade)+[(175,'circle'),(354,'circle')])
            merchant=s.state()
            for i,text in enumerate(table):
                s.restore(merchant)
                if trade:
                    set_id(0x36140,0x325100ff,i,17)
                else:
                    set_id(0x24e88,0x321000ff,i,16)
                prefix='hire' if trade else 'goods'
                s.advance(430,[(40,'circle')],{420:f'{prefix}-{i:02}.png'})
                lines=text.splitlines() if trade else ['Продать',text]
                for y,line in zip((10,12),lines):
                    label(line,8,y,0)
        info=group(7)
        for i,name in enumerate(terms['names']):
            s.restore(info)
            set_id(0x384ac,0x309100ff,i,17)
            select(5,f'card-{i:02}')
            first,second=name.rsplit(' ',1) if len(name)>16 else (name,'')
            label(first,14,8,192)
            if second:
                label(second,14,10,192)
            label('Боевой дух',14,12,192)
            label('Подвижность',14,14,192)
            for y,value in zip((12,14),ctypes.string_at(base+0xafe91+8*i,2)):
                digits=str(value)
                label(digits,30-len(digits),y,192)
            frame_edges(13,7,18,10)
        s.advance(220,[(10,'cross')],{210:'card-closed.png'})
        s.restore(info)
        needle=letters.encode('Хасар')+b'\0'
        matches=[m.start() for m in re.finditer(re.escape(needle),ctypes.string_at(s.ram,0x200000))
                 if 0x150000<m.start()<0x172b00]
        if len(matches)!=1:
            raise ValueError('Missing live general record')
        name='Мухаммад Насир'
        raw=letters.encode(name)+b'\0'
        ctypes.memmove(s.ram+matches[0],raw,len(raw))
        select(1,'roster')
        label(name,4,7,192)
        # Each digit of the oldest/health columns must remain inside the frame.
        for ch in 'EBC':
            letters.tiles[ch]=ctypes.string_at(base+NARROW+16*native_glyph(ord(ch)),16)
        label('EBCC12/12 20',19,7,192)
        label('ПВЛО',19,3,192)
        economy=group(1)
        select(4,'quantity-gold')
        label('Золото',23,8,192)
        s.restore(economy)
        # Select grain in the campaign's relief command with the controller.
        select(2,'relief-resources')
        s.advance(550,[(10,'down'),(150,'circle')],{530:'quantity-grain.png'})
        label('Продовольствие',16,9,192)
        label('1-1320',16,11,192)
        label('0000',16,13,192)
        frame_edges(15,8,16,8)
        s.advance(240,[(10,'cross')],{230:'quantity-closed.png'})
        group(3)
        s.advance(155,[(10,'down')],{150:'tribute.png'})
        label('Дань',8,10,0)
        # A long ruler would cross the top border. The same issue can occur
        # on the bottom border with a long adviser; change that record only
        # in the test scenario. Check relocation and restoration on close.
        for scenario,name,row,new_x,new_y in ((3,'Хубилай-хан',7,7,1),(0,'Мухаммад Насир',15,1,27)):
            s.restore(scenario_menu)
            if scenario==0:
                addr=base+0x8d194
                if ctypes.string_at(addr)!=letters.encode('Боорчу'):
                    raise ValueError('Unexpected adviser in the first scenario')
                new=letters.encode(name)+b'\0'
                ctypes.memmove(addr,new,len(new))
                s.advance(2710,[(t-2590,key) for t,key in BOOT if t>=2590])
            else:
                keys=[(12,'down'),(44,'down'),(76,'down'),(190,'circle')]
                keys.extend((t,'circle') for t in (470,760,1050,1340,1630,1920,2210))
                s.advance(2450,keys)
            home=s.state()
            group(7)
            select(5,f'long-name-{scenario}')
            label(name,new_x,new_y,192)
            frame_edges(13,7,18,10)
            label(terms['names'][0],14,8,192)
            s.advance(320,[(10,'cross')],{310:f'long-name-{scenario}-closed.png'})
            label(name,4,row,192)
            if scenario==0:
                group(1)
                select(2,'relief-adviser')
                s.advance(550,[(10,'down'),(150,'circle')],{530:'relief-adviser-open.png'})
                label(name,new_x,new_y,192)
                label('Продовольствие',16,9,192)
                s.advance(240,[(10,'cross')],{230:'relief-adviser-closed.png'})
                label(name,4,row,192)
        s.restore(scenario_menu)
        presses=[(190,'circle')]+[(t,'circle') for t in (470,760,1050,1340,1630,1920,2210)]
        s.advance(2470,presses)
        s.advance(910,[(30,'circle'),(320,'circle'),(610,'circle')],{900:'field.png'})
        battle=s.state()
        # Open the native legion card on the first real formation. Supply
        # each set of four unit IDs to both the label and the sprite renderer.
        for first in range(0,16,4):
            s.restore(battle)
            for off,old,new in ((0x63384,0x3c04800d,0x3c048014),
                                (0x6338c,jump(3,0x18c58),jump(3,0x604f4)),
                                (0x63390,0x2484191c,0x24848558),
                                (0x6063c,0x9242ffff,0x26e20000+first),
                                (0x60688,0x9244ffff,0x26e40000+first)):
                word=ctypes.c_uint32.from_address(base+off)
                if word.value!=old:
                    raise ValueError(f'Unexpected battle viewer at {off:#x}')
                word.value=new
            s.advance(410,[],{400:f'battle-{first:02}.png'})
            for j in range(4):
                label(tactical[0x13ab2-10*(first+j)],4+9*(j%2),10+7*(j//2),192)
    finally:
        s.close()
    return dict(track1_sha1=manifest['track1_sha1'],recruitment=16,mercenaries=16,
                unit_cards=16,market_goods=12,tactical_table_matches=16,tactical_drawn=16,pixel_matched_labels=count)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    parser.add_argument('--output',type=Path,default=BUILD/'qa/terms')
    args=parser.parse_args()
    report=verify(args.cue,args.output)
    (args.output/'check.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report)
