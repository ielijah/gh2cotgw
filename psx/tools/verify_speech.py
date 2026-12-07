"""Check portrait line breaks and the fit of translated vertical menu options."""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32
from unicorn.mips_const import UC_MIPS_REG_A0,UC_MIPS_REG_A1,UC_MIPS_REG_A2,UC_MIPS_REG_A3,UC_MIPS_REG_RA,UC_MIPS_REG_SP,UC_MIPS_REG_V0,UC_MIPS_REG_V1
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE,c_string,read_json
from disc import BUILD, EXE, inventory, payload
from letters import Letters, TRAILS, jump


def decode(raw,letters):
    pairs={v:k for k,v in letters.pairs.items()}
    chars=list(letters.tiles)
    out=[];n=0
    while n<len(raw):
        b=raw[n];n+=1
        if b==27:
            stop=n+1+(2 if raw[n]==61 else int(raw[n] in b'BCEMR'))
            out.append(raw[n-1:stop].decode('ascii'));n=stop
        elif b==252:
            out.append(chars[TRAILS.index(raw[n])]);n+=1
        elif b<128:
            out.append(chr(b))
        else:
            code=b*256+raw[n];n+=1
            out.append(pairs[code] if code in pairs else code.to_bytes(2,'big').decode('cp932'))
    return ''.join(out)


def check_choice_widths(exe, letters, manifest):
    def word(offset):
        return struct.unpack_from('<I', exe, offset)[0]

    def string(offset):
        return decode(c_string(exe, offset), letters)

    def table(offset, count):
        return [string(word(offset+4*i)-BASE) for i in range(count)]

    destinations = {int(row['offset'], 16): int(row['destination'], 16) for row in manifest['texts']}
    # The family menu formats a live name and a byte-sized age. Keep spaces
    # in the main menu labels: they occupy real cells in the selection bar.
    choices = {
        0x2d774: string(destinations[0x16cc]).splitlines(),
        0x31680: [string(destinations[0x1e24]).rstrip() % ('М'*15, 255)],
        0x3977c: table(0xaffe4, 4), 0x39bd8: table(0xb0028, 4),
        0x3a0dc: table(0xb006c, 3), 0x42ab8: table(0xb0378, 3),
        0x6faf8: table(0xbc13c, 5), 0x6fe14: table(0xbc150, 5),
        0x70a7c: table(0xbc24c, 3),
    }
    for call, labels in choices.items():
        width = word(call-4)
        if word(call) != jump(3, 0x18f14) or width >> 16 != 0x2406:
            raise ValueError(f'Unexpected vertical menu at {call:#x}')
        for label in labels:
            if len(label) > (width & 0xffff):
                raise ValueError(f'Menu {call:#x} clips {label!r}')
    return len(choices)


def check(cue):
    manifest=read_json(cue.parent/'manifest.json')
    fname=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    track=(cue.parent/fname).read_bytes();exe=payload(track,*inventory(track)[EXE])
    letters=Letters(exe);letters.pairs=dict(manifest['glyph_pairs'])
    machine=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
    machine.mem_map(0,0x200000);machine.mem_write(BASE&0x1fffff,exe[:0xc2600])
    entry=BASE+int(manifest['portrait_dialogue']['line_reader'],16)
    ram=0x1d0000;out=ram+4096;stop=0x801e0000
    controls=re.compile(r'\x1b(?:=[\s\S]{2}|[BCEMR][\s\S]|[\s\S])')
    names=['Константин','Али Мелик','Ваньянь Фусин','Вада Ёсимори']
    probes=[r['text'] for r in manifest['texts']]
    # This report precedes the long-titled provisions editor, so it has the
    # full 23 cells. The narrow numeric-entry path splits the final word.
    if struct.unpack_from('<I',exe,0x3f4d8)[0] != jump(3,0x1bd70):
        raise ValueError('The expedition supply report is using the narrow balloon')
    suffix=decode(c_string(exe,0x3148),letters)
    supply='Для полного снабжения\n2000'+suffix
    probes.append(supply)
    for strings in manifest['composed_phrases'].values():probes.extend(strings)
    probes.extend(['Цена в золоте: 9999.\nКупить?','Цена в золоте: 9999.\nПродать?'])
    probes.extend([name+',\nТалантливый человек.\nВзять на службу?' for name in names])
    probes.extend(['Разведчик '+name+' вернулся. Он сообщает о приближении войска противника.' for name in names])
    probes.extend(['Соберите войско для легиона №2 и назначьте командира.','АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ',
                   'В стране: \x1bC1песчаная буря\x1bCF!','Сначала\n\nЗатем','Две строки:\n','\nСколько нанять\nотрядов?'])
    count=0;worst=0;pages=0
    for text in dict.fromkeys(probes):
        text=re.sub(r'%[-+ #0]*\d*(?:\.\d+)?[sdixXuc%]',lambda m:names[2] if m[0][-1]=='s' else '%' if m[0][-1]=='%' else '1284',text)
        raw=letters.encode(text)+b'\0'
        if len(letters.pairs)>len(manifest['glyph_pairs']): # Composite samples may need new glyphs; use the game's single letters.
            letters.pairs=dict(manifest['glyph_pairs'])
            raw=b''.join(bytes([252,TRAILS[list(letters.tiles).index(ch)]]) if ch in letters.tiles and ord(ch)>127 else ch.encode('ascii') for ch in text)+b'\0'
        machine.mem_write(ram,raw)
        for width in (13,20,23,24):
            src=0x80000000+ram;pending=0;lines=[]
            for n in range(96):
                for reg,v in [(UC_MIPS_REG_A0,src),(UC_MIPS_REG_A1,pending),(UC_MIPS_REG_A2,0x80000000+out),
                              (UC_MIPS_REG_A3,width),(UC_MIPS_REG_RA,stop),(UC_MIPS_REG_SP,0x801ff000)]:
                    machine.reg_write(reg,v)
                machine.emu_start(entry,stop,count=20000)
                rawline=bytes(machine.mem_read(out,120)).partition(b'\0')[0]
                line=controls.sub('',decode(rawline,letters));lines.append(line)
                if len(line)>width:raise ValueError((text,width,line))
                if not machine.reg_read(UC_MIPS_REG_A3):break
                src=machine.reg_read(UC_MIPS_REG_V0);pending=machine.reg_read(UC_MIPS_REG_V1)
            else:raise ValueError(f'Pagination did not terminate for {text!r}')
            if ''.join(''.join(lines).split())!=''.join(controls.sub('',text).split()):
                raise ValueError(f'Lost letters at width {width}: {text!r} -> {lines!r}')
            if text==supply and width==23 and lines!=['Для полного снабжения','2000 продовольствия']:
                raise ValueError(f'Split expedition supply report: {lines!r}')
            count+=1;pages+=len(lines)>2;worst=max(worst,len(lines))
    return dict(track1_sha1=hashlib.sha1(track).hexdigest(),layouts=count,more_than_one_page=pages,
                maximum_lines=worst,widths=[13,20,23,24],vertical_menus=check_choice_widths(exe,letters,manifest))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    parser.add_argument('--output',type=Path,default=BUILD/'qa/speech-check.json')
    args=parser.parse_args();report=check(args.cue)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n','utf8');print(report)
