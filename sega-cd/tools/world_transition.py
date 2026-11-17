"""World campaign handoff: candidate storage and full-width character lists."""


def patches():
    p = [
        # 8 army officers + 28 provincial officers + terminating NULL.
        # The original 36-pointer array overwrote saved A6 at maximum capacity.
        (0x18ac, '4e56ff70', '4e56ff60'),
        (0x18ba, '4beeff70', '4beeff60'),
        (0x1c10, '4cee3c3cff50', '4cee3c3cff40'),
        # Reuse the native 28x10 descriptor for four full-width candidates.
        (0x199a, '4878000b', '48780000'),
        (0x19a2, '4878000e', '48780002'),
        (0x19b4, '0c050006', '0c050004'),
        (0x19be, '487800ca', '487800a2'),
        (0x19c2, '487800a8', '487800d8'),
        (0x2080, '7206', '7204'),
        (0x2092, '7206', '7204'),
        # page * 4 pointers, in place of page * 6 pointers
        (0x20b2, '2200d080d081d080e588', 'e9884e714e714e714e71'),
        (0x20c6, 'c4fc0006', 'c4fc0004'),
        (0x21b0, '0c030006', '0c030004'),
        (0x21c0, '7206', '7204'),
        (0x21fe, 'c6fc0006', 'c6fc0004'),
        (0x2242, 'c0fc0006', 'c0fc0004'),
        # Nonoverlapping dynamic glyph pools: prompt 0..43, list 44..107,
        # card 108..175. A 14-column name plus statistics needs >23 cells.
        (0x254a, '4878003b', '4878002b'),
        (0x209e, '48780083', '4878006b'),
        (0x20a2, '4878003c', '4878002c'),
        (0x1ef8, '48780099', '4878006c'),
        (0x2100, '4878000f', '48780003'),
        (0x2146, '48780011', '48780005'),
        (0x215c, '48780013', '48780007'),
        (0x219e, '4878000f', '48780003'),
        (0x2190, '000e', '0012'),
        # Prompts below the list; full names and confirmation remain visible.
        (0x2524, '4878000a', '48780004'),
        (0x2528, '4878000c', '4878001c'),
        (0x252c, '48780011', '48780017'),
        (0x2556, '48780011', '48780017'),
        (0x25b8, '48780016', '48780017'),
        (0x25bc, '48780009', '48780019'),
        # Roster: eight complete names in one column; advisor on top line.
        (0x16fa, '48780013', '48780017'),
        (0x1702, '48780003', '48780000'),
        (0x173e, '48780009', '48780003'),
        (0x1760, '48780004', '48780001'),
        (0x1764, '4878000c', '48780003'),
        (0x1776, '48780007', '48780001'),
        (0x17ae, '48780007', '48780001'),
        (0x17c6, '4878000a', '48780004'),
        (0x17ec, '72044eb9000324b4', '4e714e714e714e71'),
        (0x1800, '700010026c025680e480720d4eb9000323ca', '70004e714e714e714e714e714e714e714e71'),
        (0x1ba6, '48780017', '48780018'),
    ]
    for off in (0x21d6, 0x2256, 0x226c):
        p.append((off, '4878000a', '4878000e'))
    for off in (0x21de, 0x225e, 0x2274):
        p.append((off, '48780013', '48780007'))
    for off in (0x17fa, 0x183a, 0x1870):
        p.append((off, '0640000d', '06400006'))
    # Pad every redraw to the new width, clearing remnants of longer names.
    for off in (0x4da0, 0x4db4, 0x4ed2, 0x4ed8):
        p.append((off, '252d313073', '252d313473'))
    return [('INIT.PRG;1', off, before, after) for off, before, after in p] + [
        # Chronicle date starts at the inner margin, independent of name length.
        ('SMAIN.PRG;1', 0x15514, '700010042f00', '487800044e71'),
    ]


def apply(image, source, files):
    for file, off, before, after in patches():
        a = files[file]['lba'] * 2048 + off
        old, new = bytes.fromhex(before), bytes.fromhex(after)
        assert len(old) == len(new) and source[a:a+len(old)] == old, (file, hex(off))
        image[a:a+len(new)] = new
