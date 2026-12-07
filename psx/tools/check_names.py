"""Exercise the retail PS-X code path for transliteration on the running core."""
import ctypes as C
import struct
from analyze import BASE
from mips import Code
from letters import jump
from letters import ALPHABET, TRAILS


def verify(lib,state,size,ram,manifest,advance,tiles):
    pairs={v:k for k,v in manifest['glyph_pairs'].items()}
    cases=[('ﾃﾑｼﾞﾝ',0,41,'Тэмудзин'),('武田義経',3,41,'Такэда ёсицунэ'),
           ('李世民',7,41,'Лишиминь'),('ﾗｰｼﾞｬ',4,41,'Раджа'),
           ('瑠璃姫',3,15,'Рури'),('漢王朝',7,32,'Хань династия'),
           ('\x1bKｱﾌﾞﾄﾞ\x1bH',5,41,'Абд')]
    # This title-loading subroutine is inactive in the directory. All test
    # instrumentation is confined to the emulator's temporary memory state.
    hook,runner,buffer=0x7200c,0x16954,0x16a50
    result=[]
    for text,culture,mode,expected in cases:
        if not lib.retro_unserialize(state,size):
            raise RuntimeError('Directory restore failed')
        c=Code();op=c.put
        op('addiu','sp','sp',-24);op('sw','ra',20,'sp')
        c.load('a0',BASE+buffer);op('li','a1',culture)
        op('jal',int(manifest['generated_names']['converter'],16));op('li','a2',mode)
        c.load('t0',BASE+buffer);op('li','t1',0xab);op('sb','t1',48,'t0')
        op('lw','ra',20,'sp');op('addiu','sp','sp',24);op('jr','ra');op('nop')
        for where,blob in [(runner,c.finish()),(hook,struct.pack('<I',jump(3,runner))),
                           (buffer,text.encode('cp932')+bytes(49-len(text.encode('cp932'))))]:
            C.memmove(ram+0xf800+where,blob,len(blob))
        advance()
        blob=C.string_at(ram+0xf800+buffer,49)
        if blob[48]!=0xab:
            raise RuntimeError('Name-conversion test did not execute')
        raw=blob.partition(b'\0')[0]
        parts=[]
        i=0
        while i<len(raw):
            if raw[i]==0xfc:
                parts.append(ALPHABET[TRAILS.index(raw[i+1])]);i+=2
            elif raw[i]<128:
                parts.append(chr(raw[i]));i+=1
            else:
                parts.append(pairs.get(int.from_bytes(raw[i:i+2],'big'),'?'));i+=2
        actual=''.join(parts).rstrip()
        result.append(dict(source=text,culture=culture,mode=mode,expected=expected,actual=actual))
    from keyboard import LEADS
    for text in ('Юлия','Илья-Ёж','ШЩЪЫЬЭЮЯ','Фёдор','Яя','Инок А'):
        if not lib.retro_unserialize(state,size):
            raise RuntimeError('Directory restore failed')
        typed=b''.join(bytes([0xfc,TRAILS[ALPHABET.index(ch)]]) if ch in ALPHABET else ch.encode('ascii') for ch in text)
        c=Code();op=c.put
        op('addiu','sp','sp',-24);op('sw','ra',20,'sp')
        c.load('a0',BASE+buffer);c.load('a1',BASE+buffer+64)
        op('jal',int(manifest['keyboard']['packer'],16));op('nop')
        c.load('a0',BASE+buffer);op('jal',0x18c30);op('nop')
        op('lw','ra',20,'sp');op('addiu','sp','sp',24);op('jr','ra');op('nop')
        for where,blob in [(runner,c.finish()),(hook,struct.pack('<I',jump(3,runner))),
                           (buffer,bytes(64)+typed+b'\0')]:
            C.memmove(ram+0xf800+where,blob,len(blob))
        w,h,pitch,frame=advance()
        raw=C.string_at(ram+0xf800+buffer,32).partition(b'\0')[0]
        # Check both the saved data and all sixteen drawn scan lines.
        i=0;chars=[]
        while i<len(raw):
            if raw[i]==0xfc:
                chars.append(ALPHABET[TRAILS.index(raw[i+1])]);i+=2
            elif raw[i] in LEADS:
                v=LEADS.index(raw[i])*188+TRAILS.index(raw[i+1]);a,b=divmod(v,66)
                chars.extend([ALPHABET[a],ALPHABET[b]]);i+=2
            else:
                chars.append(chr(raw[i]));i+=1
        for y in range(16):
            offset=(104+y)*pitch+28*4
            actual=frame[offset:offset+len(text)*32:4]
            expected=b''.join(bytes(192 if tiles[ch][y]&(128>>x) else 0 for x in range(8)) for ch in text)
            if bytes(192 if x==192 else 0 for x in actual)!=expected:
                raise ValueError(f'Typed name {text} failed palette comparison on line {y}')
        result.append(dict(source='keyboard',expected=text,actual=''.join(chars),encoded=raw.hex()))
    return result
