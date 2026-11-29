"""Store battle prompts, name wrappers and mouse targeting with HEX.

The 44th sector is empty on the source disc. It ends at $7C000 in
sub-CPU RAM, before the work area at $7C0FC.
Single-letter text codes are independent of the movable paired dictionary.
"""
import struct
from single_letters import ALPHABET, code
from mouse_menu import EVENT, sub_program
from mouse_movement import quick_attack

FILE = 'HEX.PRG;1'
START, LIMIT, LOAD = 0x15516, 0x16000, 0x66000
PROMPTS = ('13C0A', '14304', '13AD2')
HELPERS = ('tail_table', 'trim', 'draw_name', 'printf_name', 'tactical_name')


def encode_local(text):
    return b''.join(code(c) if c in ALPHABET else c.encode('ascii') for c in text) + b'\0'


def prepare(compositor):
    cursor = START
    d = compositor['campaign_text']
    helpers = {}
    for key in HELPERS:
        region = next(r for r in compositor['storage'] if r['offset'] == d[key])
        length = d['helper_sizes'][key]
        assert length <= region['length'] and length % 2 == 0
        helpers[key] = dict(offset=cursor, source=d[key], length=length)
        cursor += length
    records = []
    for off in PROMPTS:
        entry = next(e for e in compositor['relocated_texts'] if e['file'] == FILE and e['offset'] == off)
        raw = encode_local(entry['ru'])
        entry.update(overlay_storage_offset=f'{cursor:X}', overlay_encoding='single_letters', overlay_storage_length=len(raw))
        records.append(dict(offset=cursor, length=len(raw), source_offset=off))
        cursor += (len(raw)+1) & ~1
    mouse_attack = {}
    for name, raw in quick_attack(EVENT).items():
        mouse_attack[name] = LOAD+cursor
        cursor += len(raw)
    mouse_attack['battle'] = LOAD+cursor
    cursor += len(sub_program(mouse_attack)[2])
    assert cursor <= LIMIT, (hex(cursor), hex(LIMIT))
    d['battle_overlay'] = {key: row['offset'] for key, row in helpers.items()}
    return dict(file=FILE, start=START, size=cursor, limit=LIMIT, sectors=44, mouse_attack=mouse_attack,
                helpers=helpers, prompts=records)


def helper_bytes(image, files, row, report):
    base = files['SMAIN.PRG;1']['lba']*2048
    raw = bytes(image[base+row['source']:base+row['source']+row['length']])
    # Only the wrappers' trim call and trim's table pointer are movable.
    for key in ('trim', 'tail_table'):
        old = struct.pack('>I', 0xc000+report['helpers'][key]['source'])
        new = struct.pack('>I', LOAD+report['helpers'][key]['offset'])
        assert raw.count(old) <= 1
        raw = raw.replace(old, new)
    return raw


def apply(image, source, files, compositor, report):
    base = files[FILE]['lba']*2048
    assert files[FILE]['size'] == START
    assert not any(source[base+START:base+LIMIT])
    assert not any(image[base+START:base+LIMIT])
    for row in report['helpers'].values():
        raw = helper_bytes(image, files, row, report)
        image[base+row['offset']:base+row['offset']+len(raw)] = raw
    for entry in compositor['relocated_texts']:
        if entry['file'] == FILE and 'overlay_storage_offset' in entry:
            off = int(entry['overlay_storage_offset'], 16)
            raw = encode_local(entry['ru'])
            image[base+off:base+off+len(raw)] = raw
    for name, raw in mouse_code(report).items():
        off = report['mouse_attack'][name]-LOAD
        image[base+off:base+off+len(raw)] = raw


def mouse_code(report):
    return {**quick_attack(EVENT), 'battle':sub_program(report['mouse_attack'])[2]}


def verify(source, image, files, compositor, report):
    base = files[FILE]['lba']*2048
    assert report['file'] == FILE and report['start'] == files[FILE]['size'] == START
    assert report['size'] <= report['limit'] == LIMIT
    assert (report['size']+2047)//2048 == report['sectors'] == 44
    assert not any(source[base+START:base+LIMIT])
    cursor = START
    for key in HELPERS:
        row = report['helpers'][key]
        assert row['offset'] == cursor and row['source'] == compositor['campaign_text'][key]
        assert row['length'] == compositor['campaign_text']['helper_sizes'][key] and row['length'] % 2 == 0
        raw = helper_bytes(image, files, row, report)
        assert image[base+cursor:base+cursor+len(raw)] == raw
        cursor += len(raw)
    for row, off in zip(report['prompts'], PROMPTS):
        entry = next(e for e in compositor['relocated_texts'] if e['file'] == FILE and e['offset'] == off)
        raw = encode_local(entry['ru'])
        assert row == dict(offset=cursor, length=len(raw), source_offset=off)
        assert int(entry['overlay_storage_offset'], 16) == cursor
        assert image[base+cursor:base+cursor+len(raw)] == raw
        cursor += (len(raw)+1) & ~1
    for name, raw in mouse_code(report).items():
        assert LOAD+cursor == report['mouse_attack'][name]
        assert image[base+cursor:base+cursor+len(raw)] == raw
        cursor += len(raw)
    assert cursor == report['size']
    assert not any(image[base+cursor:base+LIMIT])
    return base+START, cursor-START
