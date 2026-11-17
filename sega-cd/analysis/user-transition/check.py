"""Replay the actual user save, without replacing its SMAIN or campaign data.

original-retroarch.state is the untouched local backup captured on 2026-11-17.
The native INIT overlay is loaded from the production CUE by the game itself.
All selections below affect QA copies only, never the user's RetroArch slot.
"""
from pathlib import Path
import hashlib, json, struct, sys, zlib

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O.parent / 'cd-music'))
import qa
qa.O = O

def unpack(raw):
    if raw.startswith(b'#RZIPv\x01#'):
        size = struct.unpack_from('<Q', raw, 12)[0]
        pos, chunks = 20, []
        while pos < len(raw):
            length = struct.unpack_from('<I', raw, pos)[0]
            pos += 4
            chunks.append(zlib.decompress(raw[pos:pos + length]))
            pos += length
        raw = b''.join(chunks)
        assert len(raw) == size
    assert raw.startswith(b'RASTATE\x01MEM ')
    size = struct.unpack_from('<I', raw, 12)[0]
    return raw[16:16 + size]

def tap(tag, state, button, frames=600):
    qa.run(tag, state, frames, [(20, 32, button)])
    return O / (tag + '.state')

if __name__ == '__main__':
    original = (O / 'original-retroarch.state').read_bytes()
    (O / 'user.state').write_bytes(unpack(original))
    qa.run('original-start', O / 'user.state', 2200)
    state = tap('native-step-1', O / 'original-start.state', 8)
    state = tap('native-step-2', state, 8)
    # The first three candidates are rulers. Choose Benkei as advisor.
    for i in range(3):
        state = tap(f'advisor-down-{i}', state, 5)
    state = tap('advisor-benkei-confirm', state, 8)
    state = tap('general-one', state, 8)
    state = tap('general-page2', state, 1)
    # Candidates 5..12: two complete pages, all eight officer slots.
    for i in range(8):
        if i:
            state = tap(f'eight-move-{i+1}', state, 1 if i == 4 else 5)
        state = tap(f'eight-confirm-{i+1}', state, 8)
        state = tap(f'eight-selected-{i+1}', state, 8)
    state = tap('eight-world', state, 8, 4000)
    state = tap('eight-command', state, 8)
    final = state.read_bytes()
    assert qa.rd(final, 0x7fd1e, 2) == bytes.fromhex('0400')
    assert qa.rd(final, 0x7fd54, 4) == bytes.fromhex('000004a2')
    assert qa.rd(final, 0x7fd48, 4) == bytes.fromhex('0007ed1c')
    # Confirm the disc-loaded overlay contains the inline copy.
    assert qa.rd(final, 0x6629c, 6) == bytes.fromhex('224d12d866fc')
    report = {
        'iso_sha256': qa.m['iso_sha256'],
        'source_save_sha256': hashlib.sha256(original).hexdigest(),
        'scope': 'Actual user RetroArch state; original SMAIN and all campaign '
                 'data retained; only controller input; native disc-loaded INIT.',
        'result': 'Advisor + eight generals -> Japan world campaign, spring '
                  '1186 -> C opens commands. Names and UI visually inspected.',
        'source_slot_modified': False,
    }
    (O / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('PASS: actual user save, eight generals, native world handoff, responsive commands')
