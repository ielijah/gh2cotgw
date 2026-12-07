"""Install matched Sega CD dialogue, interface strings and scenario records."""
import bisect
import struct
from collections import defaultdict

from analyze import BASE, c_string
from localize import BIO_START, BIO_END
from records import name_fields
from references import address_index, word
from sources import display_text, japanese_at, nearest_variant, source_rows, without_style
from campaign_windows import selector_prompt

LITERAL_RANGES = ((0x948,0x5428),(0x151b8,0x15244),(0xae0b8,0xb0a60),
                  (0xbc11c,0xbc13c),(0xc0aac,0xc25f8))
IMPLICIT = (0x2794,0x4ed8,0x4f08,0xaefe4,0xaf588,0xaf6c4,0xaf740,0xaf7e8,0xaf8d8,
            0xaf944,0xafb70,0xb0208,0xc18ec,0xc19dc)


def redirect(exe, original, off, dest, refs, upper_uses):
    address = BASE + dest
    changes = {}
    for ref in refs:
        if ref.mode == "pointer":
            changes[ref.offset] = address
            continue
        if ref.mode != "absolute":
            return False
        instruction = word(original,ref.offset)
        high = (address + (0 if instruction>>26 == 13 else 0x8000)) >> 16
        upper = word(original,ref.upper)
        if high != upper & 65535:
            # Replace only a dedicated load of the register's high half.
            rs, rt = (instruction>>21)&31, (instruction>>16)&31
            # The gender adjectives use v0 only as a base. Both arms of
            # both conditionals initialise v0 separately before joining.
            gender = off in (0xc1788,0xc178c)
            if (rs != rt and not gender or ref.offset-ref.upper > 16 or upper_uses[ref.upper] != {off}):
                return False
            for pos in range(ref.upper+4,ref.offset,4):
                mid = word(original,pos)
                if mid>>26 not in (2,3) and (mid>>21&31==rs or mid>>16&31==rs):
                    return False
            changes[ref.upper] = upper & 0xffff0000 | high
        changes[ref.offset] = instruction & 0xffff0000 | address & 65535
    for where,value in changes.items():
        struct.pack_into("<I",exe,where,value)
    return True


def install_texts(exe, original, bank, letters, rows, programs, menu_offsets, supplements):
    refs = address_index(original)
    uppers = defaultdict(set)
    for off, uses in refs.items():
        for use in uses:
            if use.mode == "absolute":
                uppers[use.upper].add(off)
    exact, plain = source_rows(rows)
    records, texts, pending = [], [], []
    names = list(name_fields(original,programs,rows))
    fixed, overrides = set(), {}
    for off,capacity,ja,ru,origin in names:
        if not ru:
            if ja.strip():
                raise ValueError(f"Unknown name at {off:#x}: {ja}")
            continue
        if capacity:
            fixed.add(off)
            new = letters.encode(ru) + b"\0"
            if len(new)>capacity:
                raise ValueError(f"Name {ru} requires {len(new)} of {capacity} at {off:#x}")
            old = c_string(original,off)
            if any(original[off+len(old)+1:off+len(new)]):
                raise ValueError(f"Name overlaps unrelated data at {off:#x}")
            end = max(len(old)+1,len(new))
            exe[off:off+end] = new.ljust(end,b"\0")
        else:
            if off in overrides and overrides[off] != ru:
                raise ValueError(f"Ambiguous family name at {off:#x}")
            overrides[off] = ru
        records.append(dict(offset=hex(off),text=ru,source=origin[0],source_offset=hex(origin[1])))
    choices,anchors = {},defaultdict(list)
    for off in sorted(set(refs)|set(supplements)|set(IMPLICIT)):
        if off in fixed or off in menu_offsets or off>=0xc25c4 or not any(a<=off<b for a,b in LITERAL_RANGES):
            continue
        if 0xaf184<=off<0xaf1a4 or off in (0xc2248,0xc2250,0xc2258,0xc2260,0xc2270):
            continue  # Indexed arrays and inline literal copies installed as a unit.
        if 0xc0b2c<=off<=0xc1110 or 0xc153c<=off<=0xc168c:
            continue  # Procedural name components and the native name-entry keyboard.
        ja = c_string(original,off).decode('cp932') if off in supplements else japanese_at(original,off)
        if not ja:
            continue
        candidates = exact.get(ja) or plain.get(without_style(ja))
        if off in supplements:
            expected,ru = supplements[off]
            if expected != ja:
                raise ValueError(f"PS1 text mismatch at {off:#x}")
            choices[off] = (ja,ru,[])
        elif off in overrides:
            choices[off] = (ja,overrides[off],[])
        elif candidates:
            choices[off] = (ja,None,candidates)
            if len(candidates)==1:
                r=candidates[0]
                anchors[r['file']].append((off,int(r['offset'],16)))
    starts = sorted(set(refs)|set(choices)|fixed)
    for off,(ja,ru,candidates) in sorted(choices.items()):
        source = None
        if ru is None:
            source = nearest_variant(off,candidates,anchors)
            ru = source['ru']
        raw = c_string(original,off)
        ru = selector_prompt(off, display_text(ru))
        new = letters.encode(ru)+b'\0'
        end = off+len(raw)+1
        i = bisect.bisect_right(starts,off)
        next_start = starts[i] if i<len(starts) else len(original)
        if next_start < end-1:
            pending.append(dict(offset=hex(off),reason="interior reference",ja=ja,text=ru))
            continue
        if (off<0x15244 or off>=0xc0aac) and off%4==0:
            while end%4 and end<next_start and not original[end]:
                end += 1
        dest = off
        if len(new)>end-off:
            # Select without allocating until every use has been checked.
            low,high = (BIO_START,0x8800) if off<BIO_START else (0x8800,BIO_END)
            if not refs.get(off):
                pending.append(dict(offset=hex(off),reason="implicit record",ja=ja,text=ru))
                continue
            block = next(((max(a,low)+3)&~3 for a,b in bank.regions
                          if ((max(a,low)+3)&~3)+len(new)<=min(b,high)),None)
            if block is None or not redirect(exe,original,off,block,refs[off],uppers):
                pending.append(dict(offset=hex(off),reason="address",ja=ja,text=ru))
                continue
            dest = bank.reserve(new,f"text {off:#x}",region=(low,high),alignment=4)
            if dest != block:
                raise ValueError("Text bank allocation changed")
        else:
            exe[off:end]=new.ljust(end-off,b'\0')
        entry=dict(offset=hex(off),destination=hex(dest),text=ru)
        if source:
            entry.update(source=source['file'],source_offset=source['offset'])
        texts.append(entry)
    return dict(records=records,texts=texts,pending=pending)
