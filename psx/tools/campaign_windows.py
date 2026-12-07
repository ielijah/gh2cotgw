"""Fit campaign menus, portrait plaques and shared tactical dialogue panels."""
import struct

from analyze import BASE
from letters import jump
from mips import Code


def selector_prompt(offset, text):
    # Retail draws these values after the speech window is measured. Reserve
    # a real second row, including when a shorter item follows a longer one.
    if offset in (0x2378, 0x240c, 0xafc5c):
        width = 20  # trade goods
    elif offset in (0x21dc, 0x2450, 0xafaac, 0xafbb4):
        width = 22
    elif offset in (0x1a34, 0x1a54, 0x1a6c, 0x1a80, 0x1a98, 0x1ab8, 0x1ad0, 0x1ae8, 0xafd08):
        width = 13  # military units, policy choices and merchants
    else:
        return text
    # This portrait frame always has two rows. Padding its first row sets
    # the width without consuming a second line in the speech paginator.
    return text.rstrip().ljust(width)


def install(exe):
    def replace(offset, expected, new):
        if struct.unpack_from('<I', exe, offset)[0] != expected:
            raise ValueError(f'Unexpected campaign window instruction at {offset:#x}')
        struct.pack_into('<I', exe, offset, new)

    # The original keeps one visible flag for each of the three portrait rows.
    # Store its occupied width there. The native reset routines already zero
    # these halfwords. Reserve a local stack slot for the row's pointer.
    replace(0x1c08c, 0x27bdffe0, 0x27bdffd8)
    replace(0x1c174, 0x27bd0020, 0x27bd0028)
    replace(0x1c0c8, 0, 0xafb00020)  # sw s0, 0x20(sp)
    replace(0x1c0dc, 0x24020001, 0x2402000a)

    # Clear exactly the uncovered tail when the next name is shorter.
    # In the retail game 10 minus an eleven-cell name wrapped to 65535.
    if struct.unpack_from('<I', exe, 0x1c12c)[0] != 0x12260007:
        raise ValueError('Unexpected portrait width calculation')
    code = Code()
    p = code.put
    p('lw', 't0', 32, 'sp')
    p('andi', 's1', 'v0', 65535)
    p('lhu', 'a2', 0, 't0')
    p('sh', 's1', 0, 't0')
    p('subu', 'a2', 'a2', 's1')
    p('blez', 'a2', 'draw')
    p('addu', 'a1', 's0', 'zero')
    p('addiu', 'a0', 's1', 4)
    p('jal', 0x1a56c)
    p('li', 'a3', 2)
    code.mark('draw')
    p('li', 'a0', 4)
    p('addu', 'a1', 's0', 'zero')
    p('jal', 0x1bfb4)
    p('addu', 'a2', 's1', 'zero')
    body = code.finish()
    if len(body) != 0x1c15c-0x1c124:
        raise ValueError('Unexpected plaque routine length')
    exe[0x1c124:0x1c15c] = body

    # Hiding a portrait clears the two icon cells plus its last visible name.
    if struct.unpack_from('<I', exe, 0x1bf70)[0] != 0x2406000c:
        raise ValueError('Unexpected portrait erase width')
    code = Code()
    p = code.put
    p('lui', 'v1', 0x800d)
    p('addiu', 'v1', 'v1', 0x1e78)
    p('addu', 'v1', 'v1', 's1')
    p('lhu', 'a2', 0, 'v1')
    p('andi', 'a1', 'v0', 65535)
    p('sh', 'zero', 0, 'v1')
    p('bne', 'a2', 'zero', 'erase')
    p('li', 'a0', 2)
    p('li', 'a2', 10)
    code.mark('erase')
    p('addiu', 'a2', 'a2', 2)
    p('jal', 0x1a56c)
    p('li', 'a3', 2)
    exe[0x1bf68:0x1bf9c] = code.finish().ljust(52, b'\0')

    # The open, close and refresh paths all read the same two arrays of
    # fourteen sizes. Append presets for setup, quantities, units and family.
    table = 0xad3a4
    widths = exe[table:table+14]
    heights = exe[table+14:table+28]
    if (widths[6], heights[6]) != (8, 12):
        raise ValueError('Unexpected original setup menu')
    # troops.install frees the duplicate merchant pointer table (48 bytes).
    sizes = bytes(widths) + bytes([11,16,18,23]) + bytes(heights) + bytes([12,8,10,14])
    address = BASE + 0xae85c
    exe[0xae85c:0xae85c+len(sizes)] = sizes
    for upper, lower, height in ((0x1d774, 0x1d778, 0x1d78c),
                                 (0x1d7fc, 0x1d800, 0x1d818),
                                 (0x1d8d4, 0x1d8ec, 0x1d8f8)):
        hi, lo, stride = (struct.unpack_from('<I', exe, off)[0] for off in (upper, lower, height))
        if (hi & 65535, lo & 65535, stride & 65535) != (0x800c, 0xcba4, 14):
            raise ValueError('Unexpected native window size table')
        replace(upper, hi, hi & 0xffff0000 | (address+0x8000) >> 16)
        replace(lower, lo, lo & 0xffff0000 | address & 65535)
        replace(height, stride, stride+4)
    replace(0x6fd90, 0x24050016, 0x24050013)  # left edge 19
    replace(0x6fd9c, 0x24070006, 0x2407000e)  # new preset
    for offset in (0x6fdb0, 0x6fdb4, 0x6fe08):
        replace(offset, 0x24040018, 0x24040014)  # first text cell 20
    replace(0x6fe10, 0x24060005, 0x24060008)  # selection spans eight cells
    replace(0x6fe18, 0x00c03821, 0x24070005)  # still five options

    # Both variants of the captive menu have a nine-cell longest option.
    # Anchor its right edge and erase precisely the rectangle that was drawn.
    for offset in (0x429e0, 0x42b70):
        replace(offset, 0x24040016, 0x24040013)  # left edge 19
    for offset in (0x429e8, 0x42b78):
        replace(offset, 0x24060008, 0x2406000b)  # eleven cells including borders
    for offset in (0x429ec, 0x42b80):
        replace(offset, 0x00c03821, 0x24070008)  # height is still eight
    for offset in (0x42a08, 0x42a0c, 0x42aac):
        replace(offset, 0x24040017, 0x24040014)  # text, newline and cursor
    replace(0x42ab4, 0x24060006, 0x24060009)

    # The family list, marriage and promotion screens share the name/age
    # layout. Use a separate preset so unrelated fourteen-row panels keep
    # their size. The header sprite stays at the unchanged right edge.
    for offset in (0x315e8, 0x36fe4):
        replace(offset, 0x2405000e, 0x24050007)
    for offset in (0x315f4, 0x36ff0):
        replace(offset, 0x2407000b, 0x24070011)
    for offset in (0x31628, 0x31674, 0x37020):
        replace(offset, 0x2404000f, 0x24040008)
    replace(0x3167c, 0x2406000e, 0x24060015)

    # Deployment, battle reports and unit questions share this centered
    # panel. Its close routine restores the size recorded by the open routine.
    replace(0x55ea0, 0x24040007, 0x24040003)
    replace(0x55ea8, 0x24060012, 0x2406001a)
    for offset in (0x55ec0, 0x55ed0):
        replace(offset, 0x24040008, 0x24040004)

    # Highlighted command captions were assembled as "(" + label + ")".
    # Both strings are also read by the native menu when changing a choice.
    if exe[0xc11c8:0xc11d0] != b'(\0\0\0)\0\0\0':
        raise ValueError('Unexpected command caption delimiters')
    exe[0xc11c8:0xc11d0] = bytes(8)
    if exe[0xc0ab0:0xc0ab8] != b'(%s)\n%s\0':
        raise ValueError('Unexpected sound option format')
    exe[0xc0ab0:0xc0ab8] = b'%s\n%s\0\0\0'

    # Quantities, troop icons and the button grid retain their own positions.
    # The selected item starts at the same left margin as its prompt.
    for offset, old in ((0x32cbc,16),(0x36134,14),(0x3e61c,18),
                        (0x34c54,17),(0x35514,14),(0x35a7c,14),
                        (0x25de0,15),(0x25f58,18)):
        replace(offset, 0x24040000 | old, 0x24040008)
    if exe[0xc1340:0xc1344] != bytes([16,14,14,17]):
        raise ValueError('Unexpected policy caption coordinates')
    exe[0xc1340:0xc1344] = bytes([8])*4
    field = address + len(sizes)
    exe[field-BASE:field-BASE+6] = b'%-13s\0'
    for upper, lower, old in ((0x25e04,0x25e0c,0x0b14),
                              (0x25ef4,0x25f00,0x0b14)):
        replace(upper, 0x3c04800d, 0x3c040000 | (field+0x8000) >> 16)
        replace(lower, 0x24840000 | old, 0x24840000 | (field & 65535))

    # A long label replaces the already-read question with one quantity
    # panel between the portrait plaques, clear of the calendar and HUD.
    code = Code()
    p = code.put
    p('jal',0x17544)
    p('addu','a0','s4','zero')
    p('sltiu','t0','v0',7)
    p('li','s0',7)
    p('li','s1',23)
    p('bne','t0','zero','open')
    p('li','a3',8)
    p('addu','s1','v0','zero')
    p('jal',0x1ba24)
    p('li','a0',0)
    # Match the label plus both borders, keeping the right edge at column 31.
    # The longest retail labels fit 22 cells. Only this modal uses preset 15.
    p('sltiu','t0','s1',23)
    p('bne','t0','zero','size')
    p('li','s0',8)
    p('li','s1',22)
    code.mark('size')
    p('addiu','t0','s1',2)
    p('lui','t1',(address+15+0x8000)>>16)
    p('sb','t0',(address+15)&65535,'t1')
    p('li','t0',30)
    p('subu','s1','t0','s1')
    p('li','a3',15)
    code.mark('open')
    p('addiu','a1','s1',-1)
    p('li','a0',1)
    p('jal',0x1d71c)
    p('addu','a2','s0','zero')
    body = code.finish()
    if len(body)>0x60:
        raise ValueError('Quantity layout exceeds its retail instruction span')
    exe[0x1f7c0:0x1f820] = body.ljust(0x60,b'\0')
    replace(0x1f838,0x24050008,0x26050001)
    replace(0x1f854,0x2405000a,0x26050003)
    replace(0x1f868,0x3270ffff,0x3273ffff)
    replace(0x1f870,0x02003021,0x02603021)
    replace(0x1f878,0x2405000c,0x26050005)
    replace(0x1f884,0x02003821,0x02603821)
