"""Replay yes/no questions through the two HEX selectors and the shared dialog."""
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mouse_movement import PRG_RAM, ROOT, refresh, run, swap


def check(work):
    encounter = work/'encounter.state'
    refresh(ROOT/'analysis/input-timing/move-ready.state', encounter)
    marker = 0x7d900
    waiting = 0xffff
    record_answer = bytes.fromhex('33c00007d90060fe')

    def open_prompt(name, entry, args, resume=None):
        state = bytearray(encounter.read_bytes())

        def write(address, data):
            start = PRG_RAM + address
            state[start:start+len(data)] = swap(data)

        driver = b''.join(bytes.fromhex('2f3c') + struct.pack('>I', arg) for arg in reversed(args))
        driver += bytes.fromhex('4eb9') + struct.pack('>I', entry)
        write(0x7d000, driver + record_answer)
        write(marker, struct.pack('>H', waiting))
        if resume is not None:
            # Stop at the real caller immediately after the answer, before
            # applying the consequences of surrender, peace or deployment.
            write(resume, record_answer)
            state[PRG_RAM+(0x654ed ^ 1)] = 1  # defender answers as a player
        struct.pack_into('<I', state, 1016136, 0x7d000)
        source = work/(name+'-start.state')
        source.write_bytes(state)
        ram = run(work, name, source, frames=1250)
        assert struct.unpack_from('>H', ram, marker)[0] == waiting
        return work/name/'game.state'

    for name, entry, args, resume, yes, no, forward in (
        ('surrender', 0x6da82, (0x6576c, 0x6571c), 0x6dae6, (24,16), (56,16), 7),
        ('peace', 0x6dc76, (0x6576c, 0x6571c), 0x6dcd6, (24,16), (56,16), 7),
        ('deployment', 0x751bc, (), 0x751dc, (120,16), (152,16), 7),
        ('vertical', 0x11850, (24,8,1), None, (200,72), (200,88), 5),
        ('horizontal', 0x11850, (10,12,0), None, (88,104), (120,104), 7),
    ):
        prompt = open_prompt(name, entry, args, resume)
        background = (85,160)

        def event(frame, point, button):
            return (frame, frame+1, *point, button)

        def answer(tag, mouse=(), keys=(), expected=waiting):
            tag = name+'-'+tag
            ram = run(work, tag, prompt, mouse, keys, frames=220)
            actual = struct.unpack_from('>H', ram, marker)[0]
            assert actual == expected, (tag, actual, expected)
            return (work/tag/'screen-latest.png').read_bytes()

        hover = answer('hover', [event(30,no,0)])
        assert hover == answer('pad-focus', keys=[(30,36,forward)])
        assert hover != answer('idle')
        answer('hover-back', [event(30,no,0),event(70,yes,0)], [(120,126,8)], 1)
        answer('click-no', [event(30,no,2)], expected=0)
        answer('click-yes', [event(30,yes,2)], expected=1)
        answer('wheel-on-answer', [event(30,yes,5)], [(100,106,8)], 0)
        answer('wheel-back', [event(30,background,4),event(75,background,2)], expected=0)
        answer('two-detents', [event(30,background,5),event(32,background,5),
                               event(34,background,2)], expected=1)
        answer('cancel', [event(30,background,3)], expected=0)
        print('PASS:', name)


if __name__ == '__main__':
    with TemporaryDirectory(prefix='gh2-battle-answers-') as temp:
        check(Path(temp))
