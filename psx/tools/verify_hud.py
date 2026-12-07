"""Exercise the retail province header and year formatters for every scenario."""
import argparse
import hashlib
import itertools
import json
import re
import struct
import sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32
from unicorn.mips_const import (UC_MIPS_REG_A0,UC_MIPS_REG_A1,UC_MIPS_REG_A2,UC_MIPS_REG_A3,
                                UC_MIPS_REG_FP,UC_MIPS_REG_RA,UC_MIPS_REG_SP)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE, c_string, read_json
from disc import BUILD, EXE, inventory, payload
from letters import Letters, TRAILS, ALPHABET
from province_hud import COUNTRIES, FIELD_WIDTH
from verify_speech import decode


def verify(cue):
    manifest=read_json(cue.parent/'manifest.json')
    filename=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    track=(cue.parent/filename).read_bytes();exe=payload(track,*inventory(track)[EXE])
    sha=hashlib.sha1(track).hexdigest();del track
    letters=Letters(exe);letters.pairs=dict(manifest['glyph_pairs'])
    machine=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
    machine.mem_map(0,0x200000);machine.mem_write(BASE&0x1fffff,exe[:0xc2600])
    def arg(reg):
        ptr=machine.reg_read(reg)&0x1fffff
        return bytes(machine.mem_read(ptr,128)).partition(b'\0')[0]
    def call(entry,stop,args):
        for reg,value in [(UC_MIPS_REG_SP,0x801ff000),(UC_MIPS_REG_RA,0x801e0000),*args]:
            machine.reg_write(reg,value)
        machine.emu_start(entry,stop,count=100000)
    def target(at):
        return 0x80000000 | ((struct.unpack_from('<I',exe,at)[0]&0x3ffffff)<<2)
    n=0
    for at,stop,reg,mode in [(0x68470,0x18c58,UC_MIPS_REG_A0,'age'),
                             (0x39ff0,0x19fcc,UC_MIPS_REG_A0,'alliance'),
                             (0x3da38,0x73db8,UC_MIPS_REG_A1,'alliance')]:
        for count in range(256):
            machine.mem_write(0xd171c,bytes([count]))
            call(target(at),BASE+stop,[(UC_MIPS_REG_A0,0x801d0800),(UC_MIPS_REG_A1,count),(UC_MIPS_REG_FP,count)])
            expected='лет' if 11<=count%100<=14 else {1:'год',2:'года',3:'года',4:'года'}.get(count%10,'лет')
            expected=('%3d '+expected) if mode=='age' else ' '+expected
            actual=decode(arg(reg),letters)
            if actual!=expected:raise ValueError((at,count,expected,actual))
            n+=1
    records={int(r['offset'],16):r['text'] for r in manifest['records']}
    entry=int(manifest['province_hud']['entry'],16)+BASE
    layouts=shortened=0;widest=0
    provinces=(0xad548,0xad758,0xad968)
    for country_start,province_start in zip(COUNTRIES,(provinces[1],provinces[0],provinces[2],provinces[2],provinces[2])):
        countries=[(BASE+o,records[o]) for o in range(country_start,country_start+33*32,32) if o in records]
        # Include the longest editable field, encoded using one-column keyboard glyphs.
        name='ЯЁэюяЩщъ'
        raw=b''.join(bytes([252,TRAILS[ALPHABET.index(c)]]) for c in name)
        machine.mem_write(0x1d0000,raw+b'\0');countries.append((0x801d0000,name))
        places=[(1+i,o,records[o]) for i in range(33) if (o:=province_start+i*16) in records]
        for (caddr,full),(number,o,place) in itertools.product(countries,places):
            call(entry,BASE+0x18c58,[(UC_MIPS_REG_A1,caddr),(UC_MIPS_REG_A2,number),(UC_MIPS_REG_A3,BASE+o)])
            rendered=decode(arg(UC_MIPS_REG_A1),letters)
            if (arg(UC_MIPS_REG_A0)!=b'%s  %d: %s' or decode(arg(UC_MIPS_REG_A3),letters)!=place
                    or machine.reg_read(UC_MIPS_REG_A2)!=number or not rendered):
                raise ValueError(f'Corrupt province label for {full}, {number}, {place}')
            caption=f'{rendered}  {number}: {place}'
            if len(caption)>FIELD_WIDTH:raise ValueError(caption)
            if len(f'{full}  {number}: {place}')<=FIELD_WIDTH and rendered!=full:
                raise ValueError(f'Unnecessary abbreviation in {caption}')
            layouts+=1;shortened+=rendered!=full;widest=max(widest,len(caption))
    return dict(track1_sha1=sha,province_layouts=layouts,max_cells=widest,shortened_countries=shortened,year_forms=n)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    p.add_argument('--output',type=Path,default=BUILD/'qa/hud-check.json')
    a=p.parse_args();report=verify(a.cue)
    a.output.parent.mkdir(exist_ok=True,parents=True);a.output.write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report)
