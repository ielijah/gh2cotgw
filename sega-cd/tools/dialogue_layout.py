"""Wider nameplates/prisoner choices and two-line pages for portrait speech.

The native speech frame saves only six tile rows. Longer composed messages
must be paged before drawing, so its existing background restore stays valid.
"""
import struct
from single_letters import code
from text_encoding import encode

NAME_COLUMNS = 14
ROSTER_NAMES = ('Вада Ёсихиса', 'Вада ёсихиса')
SHORT_ROSTER_NAME = 'Ёсихиса'
TEXTS = [dict(ru=name) for name in (*ROSTER_NAMES, SHORT_ROSTER_NAME, 'ёсихиса', 'Вада')]


def allocate(reserve, put, Code, pairs):
    short_name = encode(SHORT_ROSTER_NAME, pairs) + b'\0'
    short_address = reserve(len(short_name), 'roster_short_name')
    put(short_address, short_name)
    roster = Code()
    roster.emit('206f0008')  # second printf argument: character name
    for index, name in enumerate(ROSTER_NAMES):
        family, given = name.split()
        family_bytes = encode(family, pairs)
        given_bytes = encode(given[:-1], pairs) + code(given[-1])
        # The native generator can add a separator beside the surname's space.
        patterns = (encode(name, pairs), family_bytes + b' ' + given_bytes,
                    family_bytes + b'  ' + given_bytes)
        for variant, pattern in enumerate(patterns):
            next_pattern = f'name_{index}_{variant}'
            pattern += b'\0'
            offset = 0
            for size, opcode in ((4, '0ca8'), (2, '0c68'), (1, '0c28')):
                while offset + size <= len(pattern):
                    value = pattern[offset:offset+size].hex().zfill(4)
                    roster.emit(opcode+value+f'{offset:04x}')
                    roster.branch('66', next_pattern)
                    offset += size
            roster.branch('60', 'short_name')
            roster.label(next_pattern)
    roster.branch('60', 'draw')
    roster.label('short_name')
    roster.emit('2f7c'+f'{0xc000+short_address:08x}'+'0008')
    roster.label('draw')
    roster.emit('4ef900011034')
    data = roster.finish()
    roster_draw = reserve(len(data), 'roster_draw_name')
    put(roster_draw, data)
    speed_initial = reserve(64, 'speed_initial_selection')
    s = Code(); s.emit('74000c430019'); s.branch('66', 'done')
    s.emit('14390007fd59020200033002d040d840')  # cursor row = top + 2*speed
    s.label('done'); s.emit('1d7c00fffffd4e75')
    put(speed_initial, s.finish())
    backgrounds = reserve(3 * NAME_COLUMNS * 4, 'nameplate_backgrounds')
    native = reserve(16, 'speech_native_entry')
    put(native, bytes.fromhex('48e73020242f00144ef900012ee8'))
    helper = reserve(192, 'speech_pages')
    c = Code()
    c.emit('4e56ff8048e73030246e0010')  # frame, D2/D3/A2/A3; text argument
    c.label('page'); c.emit('47eeff804242')
    c.label('scan'); c.emit('101a'); c.branch('67', 'last')
    c.emit('0c00000a'); c.branch('66', 'copy')
    c.emit('4a42'); c.branch('67', 'newline')
    c.emit('4a12'); c.branch('67', 'last')
    c.emit('4213'); c.branch('61', 'draw')
    # Exactly the native wait-and-restore used for portrait speech. The final
    # page remains visible for the caller's normal acknowledgement or yes/no.
    c.emit('487800024eb900012e7a588f'); c.branch('60', 'page')
    c.label('newline'); c.emit('5242')
    c.label('copy'); c.emit('16c0'); c.branch('60', 'scan')
    c.label('last'); c.emit('4213'); c.branch('61', 'draw')
    c.emit('4cdf0c0c4e5e4e75')
    c.label('draw')
    c.emit('486eff802f2e000c2f2e00084eb9'+f'{0xc000+native:08x}'+'4fef000c4e75')
    data = c.finish(); assert len(data) <= 192
    put(helper, data)
    return dict(name_columns=NAME_COLUMNS, speed_initial=speed_initial, backgrounds=backgrounds,
                background_bytes=3*NAME_COLUMNS*4, speech_pages=helper,
                speech_pages_size=len(data), speech_native=native,
                speech_lines=2, speech_page_buffer=128,
                prisoner_frame=[16, 7, 14, 8], prisoner_columns=12,
                roster_draw=roster_draw)


def patches(data):
    result = [
        (0xb01e, '4eb900011034', '4eb9'+f'{0xc000+data["roster_draw"]:08x}'),
        # This prompt is a complete question; do not append generic "Хорошо?".
        (0x21b24, '00017460', '00017436'),
        # Speed selection: update a complete ten-column second line inside
        # the compact speech frame, away from the arrow menu at column 25.
        (0xf730, '48780012', '48780008'),
        (0xf744, '000578d8', '000598e2'),
        (0xf74e, '00033222', '000345d4'),
        (0xf8e2, '42021d7c00fffffd', '4eb9'+f'{0xc000+data["speed_initial"]:08x}'+'4e71'),
        (0x6ee0, '48e73020242f0014', '4ef9'+f'{0xc000+data["speech_pages"]:08x}'+'4e71'),
        # Grow local two-row tilemap and all save/copy/restore dimensions.
        (0x7256, '49eeffd8', '49eeffc8'),
        (0x73dc, '4cee3c1cffbc', '4cee3c1cffac'),
        (0x71da, '4878000c', '48780010'),  # icon + all fourteen text columns
        (0x732a, '720a', '720e'), (0x7334, '700a', '700e'),
        (0x734e, '48780014', '4878001c'),
        (0x7376, '41e80014', '41e8001c'),
        # Three name pools, after date/price (0..11), before speech (58..103).
        # The footer no longer includes a country: 18 cells cover a two-digit
        # province number, colon and 14-cell name. Reclaim its old 32..39 slots
        # for the advisor. The third portrait replaces the footer and retains
        # the original intentional sharing with that hidden panel.
        (0x489de, '0016001f000c001500200029', '001a0027000c001900280035'),
        (0xec4a, '48780020', '48780028'),
        # Descriptor 12 is 14x8; descriptor 7 is only 8x10. Use the same
        # native descriptor for drawing and background save/restore.
        (0x2398a, '48780008', '4878000c'),
        (0x23992, '48780016', '48780010'),
        (0x239ac, '48780017', '48780011'),
        (0x239ba, '48780017', '48780011'),
        (0x239f6, '48780006', '4878000c'),
        (0x239fe, '48780017', '48780011'),
        # Draw the full goods name at the left margin of the second speech line.
        (0x1a562, '4878000e', '48780008'),
        (0x1a91e, '4878000e', '48780008'),
        # Both callers skipped the original leading newline. The translated
        # field starts with a Cyrillic pair, so +1 entered its second byte.
        (0x120a2, '00057f7c', '00057f7b'),
        (0x120dc, '00057f7c', '00057f7b'),
    ]
    for offset in (0x7200, 0x7288, 0x7356):
        result.append((offset, 'c0fc0028', 'c0fc0038'))
    for offset in (0x7206, 0x728e, 0x735c):
        result.append((offset, '0005d834', struct.pack('>I', 0xc000+data['backgrounds']).hex()))
    for offset in (0x7212, 0x729a, 0x73c4):
        result.append((offset, '4878000a', '4878000e'))
    return [('SMAIN.PRG;1', off, old, new) for off, old, new in result] + [
        # Battle questions/reports: centered 24-column frame, 22 inside.
        ('HEX.PRG;1', 0xf90, '48780012', '48780018'),
        ('HEX.PRG;1', 0xf98, '48780007', '48780004'),
        ('HEX.PRG;1', 0xfb2, '48780008', '48780005'),
        ('HEX.PRG;1', 0xfbc, '48780008', '48780005'),
    ]


def apply(image, source, files, data):
    for file, off, old, new in patches(data):
        a = files[file]['lba'] * 2048 + off
        before, after = bytes.fromhex(old), bytes.fromhex(new)
        assert len(before) == len(after) and source[a:a+len(before)] == before, hex(off)
        image[a:a+len(after)] = after
