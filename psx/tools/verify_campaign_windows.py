"""Reproduce the two long rulers' names and the setup menu in Beetle PSX."""
import ctypes
import hashlib

from analyze import BASE
from letters import Letters


def check_windows(session, menu):
    letters = Letters(ctypes.string_at(session.ram + (BASE & 0x1fffff), 0xc2600))

    def label(text, left, top, ink):
        _, _, pitch, frame = session.video
        for y in range(16):
            for i, char in enumerate(text):
                for x in range(8):
                    offset = (top+y)*pitch + (left+8*i+x)*4
                    if (frame[offset:offset+3] == ink) != bool(letters.tiles[char][y] & (128 >> x)):
                        raise ValueError(f'Incomplete label {text!r} at pixel {8*i+x}, {y}')

    def outside_plaque(cells):
        width, height, pitch, frame = session.video
        digest = hashlib.sha256()
        for y in range(height):
            line = frame[y*pitch:y*pitch+width*4]
            if 64 <= y < 80:
                line = line[:44*4] + line[(44+8*cells)*4:]
            digest.update(line)
        return digest.digest()

    def record_offset(offset):
        return session.ram + (BASE & 0x1fffff) + offset

    portraits = [('Хубилай-хан', 0x939d0), ('Всеволод III', 0x90b7c)]
    for name, offset in portraits:
        for short in (True, False):
            session.restore(menu)
            addr = record_offset(offset)
            if ctypes.string_at(addr) != letters.encode(name):
                raise ValueError(f'Wrong scenario record for {name}')
            if short:
                # Only this control replay uses a short name. Every other
                # pixel, including the resource and player buttons, must match.
                new = letters.encode('Хан') + b'\0'
                ctypes.memmove(addr, new, len(new))
            if name == 'Хубилай-хан':
                keys = [(12, 'down'), (44, 'down'), (76, 'down'), (190, 'circle')]
                session.advance(426, keys, {425: 'players-control.png' if short else 'players.png'})
            else:
                # Rus is normally computer-controlled. Let the test play its
                # actual third-scenario turn by selecting its country and
                # capital in the first playable slot of this RAM copy.
                slot = record_offset(0xbc0dc+12)
                if ctypes.string_at(slot, 6) != bytes([0,9,17,18,26,27]) or ctypes.string_at(slot+32, 6) != bytes([0,10,19,20,30,31]):
                    raise ValueError('Unexpected world scenario country or capital table')
                ctypes.c_ubyte.from_address(slot).value = 20
                ctypes.c_ubyte.from_address(slot+32).value = 23
                session.advance(650, [(12,'down'), (44,'down'), (190,'circle'), (470,'circle')])
                keys = [(12,'up'), (50,'left'), (90,'down'), (980,'right'), (1260,'right')]
                keys.extend((150+300*i,'circle') for i in range(6))
                session.advance(2155, keys, {2154: 'kyiv-control.png' if short else 'kyiv.png'})
                label('Киевская Русь  24: Русь', 36, 152, bytes([192])*3)
            if short:
                reference = outside_plaque(len(name))
            else:
                label(name, 44, 64, bytes([192])*3)
                if reference != outside_plaque(len(name)):
                    raise ValueError(f'{name} changed pixels outside the name plaque')

    session.restore(menu)
    keys = [(12,'down'), (44,'down'), (76,'down'), (190,'circle')]
    keys.extend((t,'circle') for t in (470,760,1050,1340,1630))
    session.advance(1830, keys)
    session.advance(320, [(30,'cross')])
    session.advance(160, [(20,'down')], {130:'setup-scenario.png'})
    label('Сценарий', 172, 88, bytes([32,248,32]))
    session.advance(350, [(20,'circle')], {325:'setup-return.png'})
    return dict(portraits=[r[0] for r in portraits], province=24, menu_label='Сценарий',
                changed_pixels_outside_plaques=0, rus_playable_in_test=True)
