"""Exercise the real character selector, its native shade and both exits."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
R = HERE.parents[1]
sys.path.insert(0, str(R.parent / 'mega-drive/tools'))
from find_title import read_png
sys.path.insert(0, str(R / 'analysis/cd-music'))
import qa
from capture import wr
sys.path.insert(0, str(R / 'tools'))
from text_encoding import encode

parser = argparse.ArgumentParser()
parser.add_argument('--before', action='store_true')
args = parser.parse_args()
O = HERE / ('before' if args.before else 'after')
O.mkdir(parents=True, exist_ok=True)
qa.O = O
m = qa.m
d = m['text_compositor']['selection_layout']
pairs = {k: bytes.fromhex(v) for k, v in m['paired_glyphs'].items()}


def run(tag, source='background', frames=400, code=None, extra=(), inputs=()):
    state = O / (source + '.state')
    if code is not None:
        raw = bytearray(state.read_bytes())
        for address, data in extra:
            wr(raw, address, data)
        # INIT uses the usual QA driver address. Use its unused tail instead.
        assert len(code) < 0x600
        wr(raw, 0x7da00, code)
        struct.pack_into('<I', raw, 1016136, 0x7da00)
        state = O / (tag + '-driver.state')
        state.write_bytes(raw)
    return qa.run(tag, state, frames, inputs=inputs)


def mem(tag, address, length):
    return qa.rd((O / (tag + '.state')).read_bytes(), address, length)


def rgb(tag):
    width, height, pixels = read_png(O / (tag + '.png'))
    return np.frombuffer(pixels, dtype=np.uint8).reshape(height, width, 3)


def same(left, right):
    assert np.array_equal(rgb(left), rgb(right)), (left, right)


hash_file = O / 'cold-hash.txt'
if not hash_file.exists() or hash_file.read_text() != m['iso_sha256']:
    route = json.loads((R / 'analysis/qa-bugs/cold-route.json').read_text())
    qa.run('cold', None, 38000, route)
    hash_file.write_text(m['iso_sha256'])
run('background', 'cold', code=qa.call(0x12e7a, 0) + qa.call(0x14ea4) + qa.waitloop)
# The original 16x20 window provides the exact expected darkening style.
run('native-shadow', code=qa.call(0x14d18, 0, 10, 7, 2) + qa.waitloop)

names = ['Хасар', 'Бельгутэй', 'Хачиун', 'Тэмэгэ', 'Джэлмэ', 'Чимбэ',
         'Чилаун', 'Бильгэ-беки', 'Константин XII', 'Ваньянь Фусин']
records = []
for n, name in enumerate(names):
    record = bytearray(mem('background', 0x7e002 + 26*n, 26))
    text = encode(name, pairs) + b'\0'
    assert len(text) <= 15
    record[:16] = text + bytes(16-len(text))
    records.append((0x7e002 + 26*n, bytes(record)))
array = struct.pack('>10I', *(a for a, _ in records))
for count in (7, 10):
    tag = f'roster-{count}'
    code = qa.call(0x1706a, count, 0x7d800) + bytes.fromhex('23c00007d900') + qa.waitloop
    run(tag, code=code, extra=records + [(0x7d800, array)])
    run(tag+'-selected', tag, inputs=[[20+70*n, 32+70*n, 5] for n in range(4)], frames=400)
    if args.before:
        continue
    run(tag+'-return', tag+'-selected', inputs=[[20+70*n, 32+70*n, 4] for n in range(4)])
    same(tag, tag+'-return')
    run(tag+'-confirm', tag+'-selected', inputs=[[30, 42, 8]])
    assert int.from_bytes(mem(tag+'-confirm', 0x7d900, 4), 'big') & 255 == 4
    run(tag+'-cancel', tag, inputs=[[30, 42, 0]])
    assert int.from_bytes(mem(tag+'-cancel', 0x7d900, 4), 'big') & 255 == 255
    for suffix in ('-confirm', '-cancel'):
        same(tag+suffix, 'background')
        for address, data in records:
            assert mem(tag+suffix, address, len(data)) == data

if not args.before:
    run('next-page', 'roster-10', inputs=[[30, 42, 1]])
    run('next-page-confirm', 'next-page', inputs=[[30, 42, 8]])
    assert int.from_bytes(mem('next-page-confirm', 0x7d900, 4), 'big') & 255 == 9
    same('next-page-confirm', 'background')
    run('next-page-return', 'next-page', inputs=[[30, 42, 1]])
    same('next-page-return', 'roster-10')
    run('empty-frame', code=qa.call(0xc000+d['roster_frame_draw']) + qa.waitloop)
    # Pixel-exact comparison with native shading, away from its narrower edge.
    native, expanded, background = rgb('native-shadow'), rgb('empty-frame'), rgb('background')
    assert np.array_equal(native[64:208, 88:200], expanded[64:208, 88:200])
    # All five columns of shadow sprites must actually darken the map.
    for column in range(5):
        x0 = 88 if column == 0 else 80 + column*32
        x1 = min(232, 80 + (column+1)*32)
        assert expanded[64:208, x0:x1].mean() < background[64:208, x0:x1].mean()
    outside = np.ones(background.shape[:2], dtype=bool)
    outside[56:216, 80:240] = False
    assert np.array_equal(expanded[outside], background[outside])

(O/'report.json').write_text(json.dumps(dict(
    iso_sha256=m['iso_sha256'], before=args.before, names=names,
    checks=['cold boot of production CUE', 'real selector with 7 and 10 entries'] + ([] if args.before else [
        'exact native shadow colour', 'shadow covers all five sprite columns',
        'outside window unchanged', 'highlight round trips', 'second page and return',
        'C returns selected index', 'B returns cancellation',
        'both exits restore exact background', 'all character records preserved']),
    screenshots={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in O.glob('*.png')}
), ensure_ascii=False, indent=2)+'\n', encoding='utf8')
print('PASS: ' + ('before captures' if args.before else 'shade, selection, paging and clean exits'))
