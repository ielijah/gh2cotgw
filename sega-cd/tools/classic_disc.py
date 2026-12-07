"""Keep native illustrations and update only the sizes of translated programs."""
import struct

from harem_success_europe import directory, HOOK, SLOT

SECTOR = 2048
DIRECTORY = 20 * SECTOR


def check_extent(source, files, name, size):
    item = files[name]
    start = item['lba'] * SECTOR
    next_lba = min((f['lba'] for f in files.values() if f['lba'] > item['lba']),
                   default=len(source) // SECTOR)
    end = start + (size + SECTOR - 1) // SECTOR * SECTOR
    assert item['size'] <= size and end <= next_lba * SECTOR
    assert not any(source[start + item['size']:end])


def apply(image, source, files, resized_files):
    sizes = {**resized_files, 'XXX.PRG;1': 0x5000}
    rows = directory(source)
    for row in rows:
        name = bytes(row[33:33 + row[32]]).decode('ascii')
        if name in sizes:
            size = sizes[name]
            check_extent(source, files, name, size)
            row[10:18] = struct.pack('<I', size) + struct.pack('>I', size)
    image[DIRECTORY:DIRECTORY + SECTOR] = b''.join(rows).ljust(SECTOR, b'\0')
    report = dict(resized_files=resized_files, resource=None, source_size=len(source),
                  expanded_size=len(image), size=0, cards=[], groups=[], ranges=[(DIRECTORY, SECTOR)])
    verify(source, image, files, report)
    return report


def verify(source, image, files, report):
    assert len(source) == len(image) == report['expanded_size'] and report['size'] == 0
    assert not report['cards'] and report['resource'] is None
    assert image[16*SECTOR:17*SECTOR] == source[16*SECTOR:17*SECTOR]
    sizes = {**report['resized_files'], 'XXX.PRG;1': 0x5000}
    original_rows = directory(source)
    rows = directory(image)
    assert len(rows) == len(original_rows)
    for old, new in zip(original_rows, rows):
        name = bytes(old[33:33 + old[32]]).decode('ascii')
        if name in sizes:
            assert struct.unpack_from('<I', new, 10)[0] == struct.unpack_from('>I', new, 14)[0] == sizes[name]
            assert old[:10] == new[:10] and old[18:] == new[18:]
        else:
            assert old == new
    start = (files['GH2GRP.DAT;1']['lba'] + 0x16b) * SECTOR
    assert image[start:start + 11*SLOT] == source[start:start + 11*SLOT]
    room = files['XXX.PRG;1']['lba'] * SECTOR
    assert image[room + 0x3fac:room + HOOK + 6] == source[room + 0x3fac:room + HOOK + 6]
    menu = files['SMAIN.PRG;1']['lba'] * SECTOR + 0x4b949
    assert image[menu] == source[menu] == 7
    print('PASS: native selector, seven menu items and all eleven original illustrations')
