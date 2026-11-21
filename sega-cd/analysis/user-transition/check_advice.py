"""Fresh-build native courtship advice and world-transition epilogue rendering."""
from pathlib import Path
import json, struct, sys

O = Path(__file__).resolve().parent / 'text-followup'
O.mkdir(exist_ok=True)
sys.path.insert(0, str(O.parent.parent / 'cd-music'))
import qa
from capture import wr
qa.O = O
sys.path.insert(0, str(qa.R / 'tools'))
from text_encoding import encode

inventory = json.loads((qa.R / 'analysis/disc-inventory.json').read_text('utf8'))
image = (qa.R / 'build/genchou-hishi-ru-experimental.iso').read_bytes()
files = {f['path']: image[f['lba'] * 2048:][:f['size']] for f in inventory['files']}
pairs = {k: bytes.fromhex(v) for k, v in qa.m['paired_glyphs'].items()}
cold = O / 'cold.state'
if not cold.exists() or not (O / 'cold-hash.txt').exists() or (O / 'cold-hash.txt').read_text() != qa.m['iso_sha256']:
    qa.run('cold', None, 38000, json.loads((qa.R / 'analysis/qa-bugs/cold-route.json').read_text()))
    (O / 'cold-hash.txt').write_text(qa.m['iso_sha256'])

texts = ['Смотрите ей в глаза.', 'Говорите нежно.',
         'Говорите о любви.', 'Будьте настойчивы.']
for i, text in enumerate(texts):
    # Use the native composition tail with the real translated pointers.
    compose = bytes.fromhex('48e73c004ef900024338')
    code = bytes.fromhex(f'7a{i:02x}') + qa.call(0x7d100)
    code += qa.call(0x130aa, 0x59ec8) + qa.waitloop
    qa.run(f'advice-{i}', cold, 300, code=code, extra=[(0x7d100, compose)])
    state = (O / f'advice-{i}.state').read_bytes()
    expected = encode(text, pairs) + encode('\nТак будет лучше.', pairs) + b'\0'
    assert qa.rd(state, 0x59ec8, (len(expected) + 1) // 2 * 2)[:len(expected)] == expected
    assert len(text) <= 22

init = files['INIT.PRG;1']
frame_y = int.from_bytes(init[0x778:0x77a], 'big')
frame_h = int.from_bytes(init[0x770:0x772], 'big')
text_y = int.from_bytes(init[0x7a0:0x7a2], 'big')
assert frame_y < text_y and text_y + 5 * 2 <= frame_y + frame_h - 1
for mode in (0, 1):
    # Stop only after drawing; preserve the real compositor and frame routine.
    extra = [(0x66000, init), (0x650ac, struct.pack('>H', 1186)),
             (0x650cc, encode('Хидэхира' if mode else 'Темучин', pairs) + b'\0'),
             (0x6548c, bytes([mode, 0])),
             (0x66858, bytes.fromhex('4ef90007da80')), (0x7da80, qa.waitloop)]
    state = bytearray(cold.read_bytes())
    for address, raw in extra:
        wr(state, address, raw)
    # Full INIT extends past qa.run's default 0x7d000 injection address.
    wr(state, 0x7da00, qa.call(0x12e7a, 0) + qa.call(0x66758) + qa.waitloop)
    struct.pack_into('<I', state, 1016136, 0x7da00)
    source = O / f'epilogue-{mode}-prepared.state'
    source.write_bytes(state)
    qa.run(f'epilogue-{mode}', source, 300)
    rendered=(O/f'epilogue-{mode}.state').read_bytes()
    prefix=encode('К весне ',pairs)
    assert qa.rd(rendered,0x5e97c,len(prefix))==prefix
    assert int.from_bytes(init[0x7ca:0x7ce],'big')==0x6abf6

(O / 'report.json').write_text(json.dumps({
    'iso_sha256': qa.m['iso_sha256'], 'advice': texts,
    'suffix': 'Так будет лучше.', 'epilogue_text_y': text_y,
    'epilogue_frame_y': frame_y, 'epilogue_frame_height': frame_h,
    'checks': ['four actual native advice compositions match intended strings',
               'all advice lines fit 22 columns', 'five epilogue lines fit within frame'],
    'scope': 'Prepared native rendering after cold boot of the production CUE.'
}, ensure_ascii=False, indent=2) + '\n', 'utf8')
print('PASS: four native advice messages and both five-line epilogues')
