"""Campaign wording, unpadded name addresses, and full food quantity label."""
import struct
from text_encoding import encode_stream
from single_letters import ALPHABET, code

TEXTS=[dict(ru='Выполнить поход\nза границу?')]

def allocate(reserve,put,pairs,Code):
    out={'helper_sizes':{}}
    def save(key,c):
        raw=c.finish();p=reserve(len(raw),'campaign_'+key);put(p,raw);out[key]=p
        out['helper_sizes'][key]=len(raw)
        return 0xc000+p
    def call(c,fn):c.emit('4eb9'+f'{fn:08x}')
    # Convert only a final padded Cyrillic pair to the existing one-column
    # letter code. Internal spaces and the source character record stay intact.
    table=b''.join(value+code(pair[0]) for pair,value in pairs.items()
                   if pair[1]==' ' and pair[0] in ALPHABET)+bytes(4)
    p=reserve(len(table),'campaign_name_tail_table');put(p,table);out['tail_table']=p
    out['helper_sizes']['tail_table']=len(table)
    c=Code();c.emit('48e7c0e02248') # preserve D0/D1/A0/A1/A2; A0 = mutable copy
    c.label('scan');c.emit('4a19');c.branch('66','scan');c.emit('5389')
    c.label('spaces');c.emit('b3c8');c.branch('63','done')
    c.emit('0c290020ffff');c.branch('66','pair');c.emit('4221');c.branch('60','spaces')
    c.label('pair');c.emit('200990880c8000000002');c.branch('65','done')
    c.emit('70001029fffee1481029ffff45f9'+f'{0xc000+p:08x}')
    c.label('lookup');c.emit('321a');c.branch('67','done');c.emit('b041');c.branch('67','replace')
    c.emit('548a');c.branch('60','lookup')
    c.label('replace');c.emit('102a00011340ffff10121340fffe')
    c.label('done');c.emit('4cdf07034e75');trim=save('trim',c)
    c=Code();c.emit('2f2f0004');call(c,0x11ac6);c.emit('588f41f900059ec8');call(c,trim);c.emit('4e75')
    save('copy_name',c)
    for key,arg in (('draw_name',8),('printf_name',12)):
        c=Code();c.emit('4e56ffc0206e'+f'{arg:04x}'+'43eeffc0')
        c.label('copy');c.emit('12d8');c.branch('66','copy')
        c.emit('41eeffc0');call(c,trim)
        c.emit('486effc0');call(c,0x10af8);c.emit('588f4e5e4e75');save(key,c)
    # The tactical header has ten cells before its command buttons. Native
    # %-10s is a minimum width, so longer names wrap its VRAM glyph pool.
    # Truncate by display cells, preserving both paired and editable FC codes.
    c=Code();c.emit('4e56ffe048e72020246e000c2f0a');call(c,0xff58)
    c.emit('588f0c40000a');c.branch('63','full')
    c.emit('204a43eeffe07400')
    c.label('scan');c.emit('7000101072010c000080');c.branch('65','width')
    c.emit('72020c0000fc');c.branch('66','width');c.emit('7201')
    c.label('width');c.emit('d4410c420008');c.branch('62','suffix')
    c.emit('12d80c000080');c.branch('65','scan');c.emit('12d8');c.branch('60','scan')
    c.label('suffix');c.emit('12fc002e12fc002e421145eeffe0')
    c.label('full');c.emit('2f0a2f2e0008');call(c,0x11034)
    c.emit('508f4cdf04044e5e4e75');save('tactical_name',c)
    raw=encode_stream(TEXTS[0]['ru'],pairs)+b'\0';p=reserve(len(raw),'campaign_expedition_question');put(p,raw)
    c=Code();c.emit('4a02');c.branch('66','other')
    c.emit('2f3c'+f'{0xc000+p:08x}');call(c,0x11ac6);c.branch('60','done')
    c.label('other');c.emit('2f17');call(c,0x11ade)
    c.label('done');c.emit('508f4ef900025a46');save('expedition',c)
    out['food_selector']=reserve(246,'campaign_food_selector')
    out['food_frame']=[14,7,16,8]
    return out

def patches(d):
    jsr=lambda k:'4eb9'+f'{0x66000+d["battle_overlay"][k] if k in d.get("battle_overlay",{}) else 0xc000+d[k]:08x}'
    return [('SMAIN.PRG;1',0xe700,'4eb900011ac6',jsr('copy_name')),
            ('SMAIN.PRG;1',0xe642,'4eb900011ac6',jsr('copy_name')),
            ('SMAIN.PRG;1',0x235ee,'4eb900011ac6',jsr('copy_name')),
            ('SMAIN.PRG;1',0x23614,'4eb900011ac6',jsr('copy_name')),
            ('HEX.PRG;1',0xa9e8,'4eb900011034',jsr('tactical_name')),
            ('HEX.PRG;1',0xbb06,'4eb900010af8',jsr('draw_name')),
            ('HEX.PRG;1',0x19c6,'4eb900011034',jsr('printf_name')),
            ('HEX.PRG;1',0x694,'4eb900011034',jsr('printf_name')),
            # The end-turn question needs the framed dialogue, not the
            # one-line map footer at row 26. Restore that frame on both answers.
            ('HEX.PRG;1',0x93e,'4eb900067128','4eb900066f8c'),
            ('HEX.PRG;1',0x962,'4eb900067128','4eb900066fd6'),
            ('SMAIN.PRG;1',0x199ec,'4e92588f6054','4ef9'+f'{0xc000+d["expedition"]:08x}'),
            # These price strings already contain their complete question.
            ('SMAIN.PRG;1',0x1a6fe,'4eb900017460','4eb900017436'),
            ('SMAIN.PRG;1',0x1aabe,'4eb900017460','4eb900017436'),
            ('SMAIN.PRG;1',0x16cfa,'4eb900017460','4eb900017436'),
            ('SMAIN.PRG;1',0x21474,'4eb9000172c8',jsr('food_selector'))]

def apply(image,source,files,d):
    base=files['SMAIN.PRG;1']['lba']*2048
    selector=bytearray(source[base+0xb2c8:base+0xb3be])
    # Same native input and restoration, using the game's 16x8 descriptor.
    for pos,old,new in ((0x3e,'7c16','7c0e'),(0x42,'7c18','7c0e'),
                        (0x48,'7a08','7a04'),(0x4c,'7a0a','7a04'),
                        (0x68,'7017','700f'),(0x6c,'7019','700f')):
        assert selector[pos:pos+2]==bytes.fromhex(old),(pos,selector[pos:pos+2].hex())
        selector[pos:pos+2]=bytes.fromhex(new)
    image[base+d['food_selector']:base+d['food_selector']+len(selector)]=selector
    for file,off,before,after in patches(d):
        a=files[file]['lba']*2048+off;old=bytes.fromhex(before);new=bytes.fromhex(after)
        assert len(old)==len(new) and source[a:a+len(old)]==old,(file,hex(off))
        image[a:a+len(new)]=new
