"""Compare native attack animations before/after, in Genesis Plus GX."""
from pathlib import Path
import json, os, struct, subprocess, sys

r = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(r/'tools'))
from attack_speed import patches
o = r/'analysis/attack-speed'
o.mkdir(exist_ok=True)
manifest = json.loads((r/'build/manifest.json').read_text('utf8'))
v = json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
im = (r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
base = (r/'analysis/input-timing/tactical-auto.state').read_bytes()

def write(s, a, b):
    if len(b) % 2:
        b += b'\0'
    z = bytearray(b)
    z[::2], z[1::2] = b[1::2], b[::2]
    s[229614+a:229614+a+len(z)] = z

def read(s, a, n):
    b = s[229614+a:229614+a+n]
    z = bytearray(b)
    z[::2], z[1::2] = b[1::2], b[::2]
    return bytes(z)

def run(tag, entry, args, patched, capture=False):
    s = bytearray(base)
    for name, a in [('SMAIN.PRG;1', 0xc000), ('HEX.PRG;1', 0x66000)]:
        f = next(x for x in v['files'] if x['path'] == name)
        size = manifest['harem_success'].get('resized_files', {}).get(name, f['size'])
        write(s, a, im[f['lba']*2048:f['lba']*2048+size])
    if not patched:
        for _, off, before, _ in patches(manifest['text_compositor']['attack_speed']):
            write(s, 0x66000+off, bytes.fromhex(before))
    # Use two existing opposing troops, brought into view of one another.
    write(s, 0x657c8, bytes([9, 7]))
    write(s, 0x65800, bytes([11, 7]))
    script = ''.join('2f3c'+f'{x:08x}' for x in reversed(args))
    script += '4eb9'+f'{entry:08x}'+'4fef'+f'{4*len(args):04x}'
    script += '13fc00010007d10060fe'
    write(s, 0x7d000, bytes.fromhex(script))
    write(s, 0x7d100, b'\0\0')
    struct.pack_into('<I', s, 1016136, 0x7d000)
    state = o/(tag+'.state')
    state.write_bytes(s)
    env = os.environ.copy()
    env.update(STATE_IN=str(state), STATE_OUT=str(o/(tag+'-end.state')),
               CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}',
               TRACE_FIELDS=json.dumps({'done': [229614+0x7d100, 2], 'pc': [1016136, 4]}),
               TRACE_OUT=str(o/(tag+'.json')))
    subprocess.run([sys.executable, str(r/'tools/emulate.py'), str(r/'build/playable-dub/game.cue'),
                    '1600', '[]'], env=env, check=True, stdout=subprocess.DEVNULL)
    trace = json.loads((o/(tag+'.json')).read_text('utf8'))
    elapsed = next((i+1 for i, x in enumerate(trace) if x['done'] != '0000'), None)
    assert elapsed, (tag, 'animation did not return', trace[-1])
    end = (o/(tag+'-end.state')).read_bytes()
    # The injected caller balances its own arguments; callee-saved registers
    # and the native stack must survive each complete animation unchanged.
    for reg in (*range(2, 8), *range(10, 16)):
        off = 1016072+reg*4
        assert end[off:off+4] == s[off:off+4], (tag, 'register', reg)
    (o/(tag+'-end.png')).write_bytes((r/'analysis/screen-latest.png').read_bytes())
    if capture:
        env.update(TRACE_FIELDS='{}', TRACE_OUT=str(o/(tag+'-sample.json')),
                   STATE_OUT=str(o/(tag+'-sample.state')))
        subprocess.run([sys.executable, str(r/'tools/emulate.py'), str(r/'build/playable-dub/game.cue'),
                        str(max(1, elapsed//2)), '[]'], env=env, check=True, stdout=subprocess.DEVNULL)
        (o/(tag+'-sample.png')).write_bytes((r/'analysis/screen-latest.png').read_bytes())
    return elapsed, read(end, 0x657c4, 112)

cases = [
    ('melee', 0x76698, [0x657c4, 0x657fc, 0]),
    ('charge', 0x76698, [0x657c4, 0x657fc, 1]),
    ('ranged-type3', 0x791a0, [0x657c4, 0x657fc]),
    ('ranged-type8', 0x793c6, [0x657c4, 0x657fc]),
    ('ranged-other', 0x79596, [0x657c4, 0x657fc]),
]
results = []
for name, entry, args in cases:
    before, old_troops = run(name+'-before', entry, args, False)
    after, new_troops = run(name+'-after', entry, args, True, True)
    assert new_troops == old_troops, (name, 'troop state changed')
    # Full calls also include fixed graphics upload/restore overhead.
    assert after < before*0.56, (name, before, after)
    results.append(dict(animation=name, routine=hex(entry), before_frames=before,
                        after_frames=after, speedup=round(before/after, 3), troop_state_equal=True))
    print('PASS', results[-1], flush=True)
report = dict(iso_sha256=manifest['iso_sha256'], cases=results,
              scope='Prepared native tactical animation calls on an initialized battle; not a complete campaign replay.')
(o/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', 'utf8')
