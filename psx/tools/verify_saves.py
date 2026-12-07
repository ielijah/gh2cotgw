"""Check BIOS captions, historical-name lookup and a real Japanese save round trip."""
import argparse
import ctypes
import hashlib
import json
import re
import struct
import sys
import unicodedata
from pathlib import Path

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_LITTLE_ENDIAN, UC_MODE_MIPS32
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_RA, UC_MIPS_REG_SP, UC_MIPS_REG_V0
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE, c_string, read_json
from disc import BUILD, EXE, PSX, inventory, load_disc, payload
from legacy_saves import BLOCKS, SOURCE_BASE
from playtest import Session
from save_title import SEASONS
from verify_play import BOOT, card_title

SAVE=[(12,'triangle'),(105,'circle'),(325,'circle'),(560,'circle'),(800,'circle'),(1020,'circle')]
LOAD=BOOT[:5]+[(2400,'down'),(2470,'circle'),(2850,'circle'),(3300,'circle'),(3700,'circle'),(4150,'circle')]
SENTINEL=0x801e0000


def clean(raw):
    return raw.replace(b'\x1bK',b'').replace(b'\x1bH',b'')


def code_checks(exe,names,lookup):
    m=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
    m.mem_map(0,0x200000);m.mem_write(BASE&0x1fffff,exe[:0xc2600])
    def call(entry,stop,args):
        for reg,value in [(UC_MIPS_REG_SP,0x801ff000),(UC_MIPS_REG_RA,SENTINEL),*args]:
            m.reg_write(reg,value)
        m.emu_start(BASE+entry,stop,count=90000)
    headers=0
    for scenario,year in enumerate((1184,1180,1206,1271,1185)):
        for season,word in enumerate(SEASONS):
            m.mem_write(0x172b58,bytes([scenario,season]))
            m.mem_write(0x172b92,struct.pack('<H',year))
            for slot in range(14):
                call(0x4b4b4,BASE+0x4b8b0,[(UC_MIPS_REG_A0,slot)])
                header=bytes(m.mem_read(0x12ff88,68))
                title=unicodedata.normalize('NFKC',header[4:].rstrip(b'\0').decode('cp932'))
                expected=f'Чингисхан II {slot%7+1}/{scenario+1}, {year}, {word}'
                if header[:4]!=bytes.fromhex('53431302') or title!=expected:
                    raise ValueError(f'Bad BIOS header {title!r}, expected {expected!r}')
                headers+=1
    # Match the entire field. Decoys include names sharing a valid prefix,
    # non-historical names, previously translated names and incomplete escapes.
    samples=[(source,expected) for name,expected in names.items()
             for source in (name,b'\x1bK'+name+b'\x1bH') if len(source)<18]
    decoys=[b'CUSTOM',b'\x1b?',bytes.fromhex('f0cef0cff0d0fc6d')]
    for raw in names:
        decoys.extend(x for x in (raw[:-1],raw+b'X') if x and x not in names and len(x)<18)
    samples.extend((s,None) for s in set(decoys))
    for raw,expected in samples:
        m.mem_write(0x1d0000,raw+b'\0')
        call(lookup,SENTINEL,[(UC_MIPS_REG_A0,0x801d0000),(UC_MIPS_REG_A1,len(raw)+1)])
        value=m.reg_read(UC_MIPS_REG_V0)
        if expected is None:
            if value!=0x801d0000:raise ValueError(f'Unexpected name match {raw.hex()}')
        elif c_string(exe,value-BASE)!=expected:
            raise ValueError(f'Incorrect name match {raw.hex()}')
    return headers,len(samples)


def test(args):
    cue=args.cue.resolve()
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    original=args.original or next(p for p in PSX.glob('*/*.cue') if BUILD not in p.parents)
    source,_=load_disc(original);ja=payload(source,*inventory(source)[EXE]);del source
    fname=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    track=(cue.parent/fname).read_bytes();sha=hashlib.sha1(track).hexdigest()
    exe=payload(track,*inventory(track)[EXE]);del track
    manifest=read_json(cue.parent/'manifest.json')
    names={clean(c_string(ja,o)):c_string(exe,o) for r in manifest['records']
           if SOURCE_BASE<=(o:=int(r['offset'],16))<SOURCE_BASE+65536}
    headers,lookups=code_checks(exe,names,int(manifest['legacy_saves']['lookup'],16))
    def session(disc,folder):return Session(disc,out/folder,args.core,args.system)
    s=session(original,'source')
    try:
        s.advance(5300,BOOT)
        s.advance(1330,SAVE)
        card=s.card();source_title=card_title(card)
        (s.out/'game.mcr').write_bytes(card)
    finally:s.close()
    s=session(cue,'translated')
    try:
        s.insert_card(card)
        s.advance(5200,LOAD,{3180:'slots.png',5120:'campaign.png'})
        if s.card()!=card:raise ValueError('Loading changed the original card')
        # In a blank test card this two-block save is allocated contiguously.
        # The retail save body begins at 0x2232, immediately after its header.
        matched=preserved=0
        captured=[]
        for start,stride,n,cap in BLOCKS:
            for i in range(n):
                address=start+i*stride
                offset=0x2232+address-0x170000
                old=card[offset:offset+cap]
                plain=clean(old.partition(b'\0')[0])
                new=names.get(plain)
                expected=(new+b'\0'+old[len(new)+1:]) if new is not None else old
                actual=ctypes.string_at(s.ram+address,cap)
                if actual!=expected:raise ValueError(f'Unexpected loaded name at {address:#x}')
                if new is None:preserved+=1
                else:matched+=1
                captured.append((address,actual))
        if not matched or not preserved:raise ValueError('Expected both historical and unrecognised fields')
        s.advance(1610,SAVE+[(1240,'circle')],{t:f'save-{t}.png' for t in (78,250,475,710,940,1160,1580)})
        saved=s.card()
        if card_title(saved)!='Чингисхан II 1/1, 1184, весна':
            raise ValueError('The converted campaign was not saved')
        (s.out/'game.mcr').write_bytes(saved)
    finally:s.close()
    s=session(cue,'roundtrip')
    try:
        s.insert_card(saved);s.advance(5200,LOAD,{5120:'campaign.png'})
        for address,expected in captured:
            if ctypes.string_at(s.ram+address,len(expected))!=expected:
                raise ValueError(f'Name changed after a second load at {address:#x}')
    finally:s.close()
    return dict(track1_sha1=sha,bios_titles=headers,lookup_cases=lookups,historical_spellings=len(names),
                converted_name_fields=matched,untouched_name_fields=preserved,roundtrip_fields=len(captured),
                original_card_title=source_title,converted_card_title=card_title(saved),
                original_card_unchanged_on_load=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    p.add_argument('--original',type=Path);p.add_argument('--core',type=Path);p.add_argument('--system',type=Path)
    p.add_argument('--output',type=Path,default=BUILD/'qa/saves')
    a=p.parse_args();report=test(a)
    (a.output/'save-check.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n','utf8')
    print(json.dumps(report,ensure_ascii=False))
