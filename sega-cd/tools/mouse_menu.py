"""Absolute menu input for the dubbed CD using the second-port Graphic Board.

The boot VBlank reads the tablet's 8-bit axes and sends a press through the
second pad's mailbox. The sub CPU consumes it before pad processing. Menu
handlers use their live tile bounds and follow the original pad selection path.
"""
from struct import pack
from text_compositor import Code
from selection_layout import init_menu_program
import mouse_movement
import mouse_opening
import mouse_quantity
import mouse_selectors
import mouse_menu_wheel as wheel
from android_touch import emit_gestures

SMAIN = 0xc000
# The initial program loads file $200..$7ff at $ff0000.
IP_BASE = 0xff0000 - 0x200
READER = 0x5d4
STATE = 0xff05e8  # zero-filled IP padding: buttons, wheel count, last packet.w
SUB_BASE = 0xb080  # keep four entries of SMAIN's diagnostic command history
EVENT = SUB_BASE   # press.l, press TTL.b, edge latch.b, new position.b, pad.b, position.w
OPENING_MODE = EVENT+10  # phase.b, accepted left press.b
PAGE_PRESS = EVENT+19    # A edge retained through the children's highlight redraw
POLLS = dict(text=0x524a, buttons=0x5408, yes_no=0x598e,
             commands=0xfa4e, roster=0xb198, paged_rows=0x18128)
CATALOG_POLL = 0x3888
HAREM_INPUT = 0x4f00  # space after the optional portrait loader in XXX.PRG
INIT_INPUT = init_menu_program()[1]['init_size']


def boot_patches(shared_input=True):
    reader_at = READER if shared_input else 0x620
    c = mouse_movement.ShortCode(wide=('absent', 'restore')) if shared_input else Code()
    c.emit('21f8fe20fde8')              # replay the BIOS pad mailbox copy
    c.emit('41f900a10005')              # port 2 data, control at +6
    c.emit('43f9'+f'{STATE:08x}')
    c.emit('10100200001f'); c.branch('66', 'absent')  # idle board ID
    mouse_quantity.sample_wheel(c, shared_input)
    c.emit('1a2800061c10')              # retain previous direction/output bits
    c.emit('117c0060000610bc006010bc0040')
    c.emit('1610460302030007')          # active-high pen, menu and do buttons
    for level in (0, 0x40):
        c.emit('10bc'+f'{level:04x}'+'10100200001f0c00000f')
        c.branch('66', 'restore')
    # Edges 3..6 supply X high, X low, Y high, Y low.
    for read_high, merge_low in [('700010100200000fe948','8001'),  # X in D0
                                 ('740014100202000fe94a','8401')]: # Y in D2
        c.emit('10bc0000'+read_high)
        c.emit('10bc004012100201000f'+merge_low)
    if shared_input:
        emit_gestures(c)
    c.emit('4278fdea')                  # board bits never act as a second pad
    c.emit('181112834604c803')           # new presses = held & ~previous
    c.emit('08030001'); c.branch('67', 'click')
    c.emit('08f80006fde8')              # middle held = A on pad 1
    c.emit('08040001'); c.branch('67', 'click')
    c.emit('08f80006fde9')
    c.label('click')
    c.emit('e648')                      # X / 8 for 256 px
    c.emit('c4fc0007ec4a')              # Y * 224 / 256 / 8
    c.emit('e148804200400080')          # 0wwx xxxx : 1RMy yyyy
    c.emit('02040005'); c.branch('66','button')
    c.emit('00400020'); c.branch('60','store')  # position without a button edge
    c.label('button')
    c.emit('08040000'); c.branch('67', 'store')
    c.emit('00400040')                  # right click
    c.label('store')
    mouse_quantity.send_packet(c)
    c.emit('31c0fdea')
    c.label('restore')
    c.emit('1086114500064e75')
    c.label('absent')
    if shared_input:
        c.emit('42290004')              # discard a gesture on disconnect
    c.emit('42114e75')
    reader = c.finish()
    assert reader_at+len(reader) <= STATE-IP_BASE, len(reader)
    return [(0x470, bytes.fromhex('21f8fe20fde8'),
             bytes.fromhex('4eb9'+f'{IP_BASE+reader_at:08x}')),
            (reader_at, bytes(len(reader)), reader)]


def sub_program(quick):
    # +12/+13: quantity counter/sample. +14..17: wheel queue tail, menu
    # lifetime, head and click barrier. +18: province report wheel baseline.
    # +20: sixteen (delta, XY) runs.
    data = bytearray(20+16*4)
    init_data = bytearray()
    section, base = data, SUB_BASE
    out = {}
    def save(key, c):
        addr = base + len(section)
        section.extend(c.finish())
        out[key] = addr
        return f'{addr:08x}'

    def local_branch(c, opcode, target):
        pc = base + len(section) + len(c.data) + 2
        c.emit(opcode + pack('>h',target-pc).hex())

    c = mouse_movement.ShortCode(wide=('absent','release'))
    # $6268 has just copied all four BIOS communication longs. P2 held then
    # newly-pressed are at $738c. A Start edge without Start held identifies
    # our packet; an ordinary pad cannot generate it.
    c.emit('48e7e0a045f9'+f'{EVENT:08x}'+'7000102a000c3f00')  # save original wheel count
    c.emit('083900060000738b'); c.branch('67','no_page_press')
    c.emit('50ea'+f'{PAGE_PRESS-EVENT:04x}')
    c.label('no_page_press')
    c.emit('4a2a000f'); c.branch('67','press_ttl')
    c.emit('532a000f')
    c.label('press_ttl')
    c.emit('4a2a0004'); c.branch('67','check')
    c.emit('532a0004'); c.branch('66','check')
    c.emit('4292')
    c.label('check')
    c.emit('700030390000738c')
    mouse_quantity.receive_wheel(c)
    c.emit('320002411f1f08000005'); c.branch('66','motion')
    c.emit('35410008422a00064a2a0005'); c.branch('66','done')
    c.emit('50ea00054a2a000a'); c.branch('67','normal')
    c.emit('08000006'); c.branch('66','done')
    c.emit('4eb9'+f'{mouse_opening.PRESS_HANDLER:08x}'); c.branch('60','done')
    c.label('normal'); c.emit('720108000006'); c.branch('67','queue')
    c.emit('7202')
    c.label('queue')
    c.emit('484102401f1f80812480157c00180004')
    c.branch('60','done')
    c.label('motion')
    c.emit('b26a0008'); c.branch('67','release')
    c.emit('3541000850ea0006'); c.branch('60','release')
    c.label('absent'); c.emit('422a0006')
    c.label('release'); c.emit('422a0005')
    c.label('done')
    c.emit(wheel.capture().hex())
    c.emit('4cdf05074ef900006356')     # resume original sub BIOS handler
    save('receive',c)

    state_addr = f'{SUB_BASE+len(data):08x}'
    data.extend(bytes(20))  # packet, owner, budget, direction and deferred C
    # a0 -> pending x/y packet, poll return address, menu frame, step budget
    c = mouse_movement.ShortCode()
    c.emit('41f9'+state_addr+'43f9'+f'{EVENT:08x}'+'40e7007c0700201142914a80')
    c.branch('66','sampled')
    c.emit('4a290006'); c.branch('67','sampled')
    c.emit('422900060c2800010001'); c.branch('67','sampled')
    c.emit('7004484030290008')  # kind 4 is a new hover, with the latest tile
    c.label('sampled'); c.emit('46df')
    c.emit('4a80'); c.branch('67', 'pending')
    c.emit('2080216f00040004214e0008117c0020000c')
    c.label('pending')
    c.emit('2010'); c.branch('67', 'done')
    c.emit('222f0004b2a80004'); c.branch('66', 'clear')
    c.emit('bde80008'); c.branch('66', 'clear')  # cmpa.l 8(a0),a6
    c.emit('5328000c'); c.branch('67', 'clear')
    c.label('done')
    # Z means no pending click, N means cancel, both clear means X/Y in d0/d1.
    c.emit('4a80'); c.branch('67','return')
    c.emit('08000011'); c.branch('66','right')
    c.emit('2200024100ffe048024000ff023c00f34e75')
    c.label('right'); c.emit('003c0008')
    c.label('return'); c.emit('4e75')
    c.label('clear'); c.emit('429070004e75')
    save('fetch', c)
    fetch_pending = out['fetch'] + c.labels['pending']

    # A new menu discards input queued for the previous menu. Probe the tile
    # recorded with each detent and deliver a deferred C after its predecessors.
    c = mouse_movement.ShortCode()
    c.emit('41f9'+state_addr+'43f9'+f'{EVENT:08x}'+'40e7007c0700')
    c.emit('202f0006b0a80004'); c.branch('66','enter')
    c.emit('bde80008'); c.branch('66','enter')
    c.emit('4a29000f'); c.branch('66','active')
    c.label('enter'); c.emit('429042a8001021400004214e00081369000e001042290011')
    c.label('active'); c.emit('4a91'); c.branch('67','sample')
    c.emit('0c2900020001'); c.branch('66','left_press')
    c.emit('42a800101369000e001042290011'); c.branch('60','poll')  # B always cancels immediately
    c.label('left_press'); c.emit('215100104291')
    c.label('sample')
    c.emit('4a90'); c.branch('66','poll')
    c.emit('700010290010b029000e'); c.branch('66','run')
    c.emit('22a8001042a8001042290011'); c.branch('60','poll')
    c.label('run'); c.emit('1140000d32310014'); c.branch('6a','next_item')
    c.emit('72ff'); c.branch('60','step')
    c.label('next_item'); c.emit('7201')
    c.label('step')
    c.emit('3141000e93710014'); c.branch('66','probe')
    c.emit('582900100229003c0010')
    c.label('probe'); c.emit('323100163141000230bc0008117c0020000c137c0040000f46df')
    local_branch(c,'6000',fetch_pending)  # preserve later physical motion until after this tick
    c.label('poll'); c.emit('137c0040000f46df')
    local_branch(c,'6000',out['fetch'])
    save('menu_fetch',c)
    wheel.core(save)

    # Return a key only for an actual press. A page tab also waits for a
    # click before advancing. Clear the packet once the target is reached.
    c = mouse_movement.ShortCode()
    c.emit('0c2800040001'); c.branch('65','finish')
    c.emit('7000')
    c.label('finish'); c.emit('42904e75')
    save('finish_menu',c)
    for kind in (*POLLS, 'catalog', 'letters', 'names'):
        if kind in ('catalog','letters','names'):
            section, base = init_data, 0x66000 + INIT_INPUT
        c = mouse_movement.ShortCode(base=base+len(section))
        def call_menu(opcode, name):
            if section is data:
                local_branch(c,'6100' if opcode=='4eb9' else '6000',out[name])
            else:
                c.emit(opcode+f'{out[name]:08x}')
        def finish_key(key):
            c.emit(f'70{key:02x}')
            call_menu('4ef9','finish_menu')
        def only_hover(instructions):
            c.emit('0c2800040001'); c.branch('66','click_result')
            c.emit(instructions)
            c.label('click_result')

        call_menu('4eb9','menu_fetch')
        c.branch('66','event'); c.transfer(0x100b0)
        c.label('event'); c.branch('6a','coords'); c.emit('429070104e75')
        c.label('coords')
        # d0 = target X tile, d1 = target Y tile. Registers d2..d7/a2..a6
        # belong to the native selector and must survive every polling call.
        if kind == 'text':
            c.emit('9046b045'); c.branch('64','miss')  # x - left >= width
            c.emit('9244'); c.branch('65','miss')
            c.emit('e249b22e0017'); c.branch('64','miss')
            wheel.guard(c)
            only_hover('36023401d442d444')  # previous tile, new tile = top + 2*row
            c.emit('1d41ffff')          # result slot, native code clears old highlight
        elif kind in ('roster', 'paged_rows'):
            # The native page tab at (168,210) cycles through groups of nine.
            if kind == 'roster':
                c.emit('4a07'); c.branch('67','roster_row')
            else:
                c.emit('0c2e0009000b'); c.branch('63','roster_row')
            # Tile row 25 is still the lower half of the ninth name.
            c.emit('0c41001a'); c.branch('65','roster_row')
            c.emit('0c41001c'); c.branch('64','roster_row')
            c.emit('0c400015'); c.branch('65','roster_row')
            c.emit('0c400017'); c.branch('64','roster_row')
            finish_key(0x40)
            c.label('roster_row')
            if kind == 'roster':
                c.emit('0440000b0c400012'); c.branch('64','miss')
                c.emit('0241fffeb246'); c.branch('65','miss')
                c.emit('b243'); c.branch('62','miss')
                wheel.guard(c)
                only_hover('3a023401')
                c.emit('9246e24970001004c0fc0009d2401d41ffff')
            else:
                # Wife and save-slot selectors both number the rows at x=15.
                # d3.b is the page and d6 is the index consumed by native C.
                c.emit('0440000f0c40000e'); c.branch('64','miss')
                c.emit('92450c410012'); c.branch('64','miss')
                c.emit('e24970001003c0fc0009d240b22e000b'); c.branch('64','miss')
                wheel.guard(c)
                only_hover('380234019440d442d445')  # undo page offset for tile Y
                c.emit('3c01')
        elif kind == 'yes_no':
            c.emit('90459244')          # x - left, y - top
            c.emit('b06efffe'); c.branch('64','miss')
            c.emit('b26efffc'); c.branch('64','miss')
            c.emit('4a43'); c.branch('67','horizontal')
            c.emit('e2497001'); c.branch('60','yes_index')
            c.label('horizontal'); c.emit('e44832007008')
            c.label('yes_index')
            wheel.guard(c)
            c.emit('0c2800040001'); c.branch('66','yes_click')
            c.emit('b202'); c.branch('67','confirm')
            c.emit('42904e75')  # native direction erases old palette before toggling
            c.label('yes_click'); c.emit('3401')
        elif kind == 'catalog':
            # INIT draws its small top-left category menu with a separate loop.
            c.emit('55400c400004'); c.branch('64','miss')
            c.emit('0241fffe0c410002'); c.branch('65','miss')
            c.emit('b244'); c.branch('62','miss')  # d4 = last visible row
            wheel.guard(c)
            only_hover('3401')
            c.emit('5541e2493c01')                # native result register d6
        elif kind == 'letters':
            # INIT positions each two-tile-high label three tiles below the last.
            # The native result in d7 is 5 * column + row.
            c.emit('0440000a0c400005'); c.branch('65','first_column')
            c.emit('0440000a0c400005'); c.branch('64','miss')
            c.emit('7005'); c.branch('60','letter_row')
            c.label('first_column'); c.emit('7000')
            c.label('letter_row')
            c.emit('0281000000ff5d410c41000f'); c.branch('64','miss')
            c.emit('82fc000348410c410002'); c.branch('67','miss')
            wheel.guard(c)
            c.emit('4841')
            only_hover('3401d442d4415c423600d6430643000a')
            c.emit('d2403e01')
        elif kind == 'names':
            # The biography list has eight names per column, sixteen per page.
            c.emit('4a46'); c.branch('67','name_row')
            c.emit('0c400014'); c.branch('65','name_row')
            c.emit('0c400018'); c.branch('64','name_row')
            c.emit('0c410002'); c.branch('65','name_row')
            c.emit('0c410004'); c.branch('64','name_row')
            finish_key(0x40)
            c.label('name_row')
            c.emit('044000080c400016'); c.branch('64','miss')
            c.emit('0c40000b'); c.branch('65','name_left')
            c.emit('7008'); c.branch('60','name_index')
            c.label('name_left'); c.emit('7000')
            c.label('name_index')
            c.emit('5b410c410010'); c.branch('64','miss')
            c.emit('e249d240b245'); c.branch('62','miss')  # d5 = last name on page
            wheel.guard(c)
            c.emit('340102420007e64836003004e948d2403d41fffe')
        else:
            # Both graphic selectors lay out 4 x 2 tile buttons column first.
            # Move through the native loop so tooltips and disabled choices
            # are updated before the normal confirm action is dispatched.
            c.emit('90469247')          # relative to d6/d7 origin
            c.emit('e2490c410080'); c.branch('64','miss')
            c.emit('b22efffe'); c.branch('64','miss')
            c.emit('0c400004'); c.branch('65','column_ok')
            c.emit('4a54' if kind=='buttons' else '4a55')
            c.branch('66','miss')
            c.emit('0c400008'); c.branch('64','miss')
            c.label('column_ok')
            wheel.guard(c)
            c.emit('0240fffc d046')     # absolute column tile
            c.emit('b043' if kind=='buttons' else 'b045')
            c.branch('65','left'); c.branch('62','right')
            c.emit('d241d247')          # absolute row tile
            c.emit('b242' if kind=='buttons' else 'b244')
            c.branch('65','up'); c.branch('62','down')
        c.label('confirm'); finish_key(0x20)
        if kind in ('buttons','commands'):
            for label, key in [('left',4),('right',8),('up',1),('down',2)]:
                c.label(label); c.emit(f'70{key:02x}4e75')
        wheel.actions(c,kind,out)
        save(kind,c)
    for name in mouse_selectors.SETUP:
        save(name,mouse_selectors.selector(name,out,base+len(section)))
    section, base = data, SUB_BASE
    for name in mouse_selectors.STRATEGY:
        save(name,mouse_selectors.selector(name,out,base+len(section)))
    # The INIT question first waits for a key twice, then reads its value.
    # Peek for those readiness checks so the actual poll receives the edge.
    c = mouse_movement.ShortCode()
    c.emit('2039'+f'{EVENT:08x}'); c.branch('67','pad')
    c.emit('70014e75')
    c.label('pad'); c.emit('4ef900010090')
    save('peek',c)
    c = mouse_movement.ShortCode()
    c.emit('40e7007c07002039'+f'{EVENT:08x}'+'42b9'+f'{EVENT:08x}'+'46df4a80')
    c.branch('67','done')  # RTS into the original poll when there is no press
    c.emit('588f08000011'); c.branch('67','yes')
    c.emit('70104e75')
    c.label('yes'); c.emit('7020')
    c.label('done'); c.emit('4e75')
    save('dialog_key',c)
    for name, native in [('wait_any',0x10090), ('wait_key',0x10060), ('wait_repeat',0x100b0)]:
        c = Code()
        c.emit('4879'+f'{native:08x}')
        local_branch(c,'6000',out['dialog_key'])
        save(name,c)
    # The two province pages share a blocking pad wait with other dialogs.
    # Baseline on entry, including when reopened after using a different menu.
    c = mouse_movement.ShortCode()
    c.emit('13f9'+f'{EVENT+12:08x}{EVENT+18:08x}'+'267c000636f54e75')
    save('report_enter',c)
    c = mouse_movement.ShortCode(base=base+len(section))
    # $fc90 saves D2-D4. Its caller's return PC is thus 16(sp) at $fca6.
    c.emit('0caf000279c00010'); c.branch('66','pad')
    c.emit('4a43'); c.branch('66','pad')  # honor the native held-key release
    c.emit('41f9'+f'{EVENT:08x}'+'4a90'); c.branch('66','pad')
    c.emit('1028000c90280012d000'); c.branch('67','pad')
    c.branch('6b','down')
    c.emit('5228001270044e75')  # positive wheel count = up = left
    c.label('down'); c.emit('5328001270084e75')
    c.label('pad'); c.transfer(out['wait_key'])
    save('report_key',c)
    mouse_quantity.quantity_program(save,EVENT+12,out['wait_repeat'])
    movement, addresses, battle = mouse_movement.program(SUB_BASE + len(data), EVENT, quick, out)
    data.extend(movement)
    out.update(addresses)
    # Replay the native frame countdown. An accepted opening click wakes
    # long publisher/title waits on the next frame, even during a fade.
    c = Code()
    c.emit('4cdf40014a39'+f'{OPENING_MODE+1:08x}'+'660451c8')
    c.emit(pack('>h',0xc3cc-(SUB_BASE+len(data)+len(c.data))).hex())
    c.emit('4ef90000c122')
    save('frame_wait',c)
    assert SUB_BASE + len(data) <= SMAIN
    return bytes(data), out, battle, bytes(init_data)


def pack_resident(data):
    """Encode literal runs and backward copies in the last SMAIN sector."""
    packed = bytearray()
    literals = bytearray()
    def flush():
        if literals:
            packed.append(len(literals)-1)
            packed.extend(literals)
            literals.clear()
    pos = 0
    while pos < len(data):
        length = 4
        match = -1
        while length <= min(131,len(data)-pos):
            previous = data.rfind(data[pos:pos+length], 0, pos)
            if previous < 0:
                break
            match = previous
            length += 1
        if match >= 0:
            flush()
            size = length-1
            packed.append(0x80+size-4)
            packed.extend(pack('>H',pos-match))
            pos += size
        else:
            literals.append(data[pos])
            pos += 1
            if len(literals)==128:
                flush()
    flush()
    if len(packed)%2:
        packed.append(0)
    return packed


def patches(files, quick):
    changes = boot_patches()
    data, layout, _, init_data = sub_program(quick)
    # Stage the resident code in the last, partially filled SMAIN sector.
    # The sub BIOS uses RAM above its own program during boot. Install the
    # mailbox hook only once SMAIN has started and owns the history buffer.
    f = files['SMAIN.PRG;1']
    main = f['lba']*2048
    temp = SMAIN+f['size']
    finish_addr = SUB_BASE+len(data)
    finish = Code()
    finish.emit('33fc'+pack('>h',layout['receive']-0x6276).hex()+'00006276')
    finish.emit('23fc41fa005c0000c00033fc70000000c004')
    finish.emit('425951c8fffc46df4ef90000c000')  # clear staging range, restore SR
    data += finish.finish()
    assert SUB_BASE + len(data) <= SMAIN
    packed = pack_resident(data)
    install = mouse_movement.ShortCode()
    install.emit('40e7007c070048e7403041f9'+f'{temp:08x}'+'43f9'+f'{SUB_BASE:08x}')
    install.emit('247c'+f'{SUB_BASE+len(data):08x}')
    install.label('packet'); install.emit('70001018'); install.branch('6a','literal')
    install.emit('0240007f564072001218e1491218264996c112db51c8fffc')
    install.branch('60','next')
    install.label('literal'); install.emit('12d851c8fffc')
    install.label('next'); install.emit('b3ca'); install.branch('65','packet')
    install.emit('4cdf0c02')
    install.emit('43f9'+f'{temp:08x}'+'303c')
    words = (len(packed)+len(install.data)+8)//2
    install.emit(f'{words-1:04x}'+'4ef9'+f'{finish_addr:08x}')
    entry = temp+len(packed)
    staged = packed+install.finish()
    # The next sector is also empty. The installer clears the whole staging
    # range before SMAIN initializes its variables there.
    assert len(staged)==words*2 and f['size']+len(staged) <= ((f['size']+2047)//2048+1)*2048
    changes.extend([(main+f['size'],bytes(len(staged)),staged),
                    (main,bytes.fromhex('41fa005c7000'),bytes.fromhex('4ef9'+f'{entry:08x}'))])
    changes.append((main+0xcc, bytes.fromhex('028000000fff'), bytes.fromhex('02800000007f')))
    changes.append((main+0x3d4,bytes.fromhex('4cdf400151c8fff2'),
                    b'\x4e\xf9'+pack('>I',layout['frame_wait'])+b'\x4e\x71'))
    for key, off in POLLS.items():
        changes.append((main+off, bytes.fromhex('4eb9000100b0'),
                        bytes.fromhex('4eb9'+f'{layout[key]:08x}')))
    init = files['INIT.PRG;1']['lba']*2048
    init_size = INIT_INPUT + len(init_data)
    assert init_size <= 0x18000
    changes.append((init+INIT_INPUT,bytes(len(init_data)),init_data))
    for start, group in [(main,mouse_selectors.STRATEGY),(init,mouse_selectors.SETUP),
                         (files['HEX.PRG;1']['lba']*2048,mouse_selectors.BATTLE)]:
        for name, sites in group.items():
            for site in sites:
                changes.append((start+site,bytes.fromhex('4eb9000100b0'),b'\x4e\xb9'+pack('>I',layout[name])))
    for file, off, old, new in mouse_movement.patches(layout):
        changes.append((files[file]['lba']*2048+off, bytes.fromhex(old), bytes.fromhex(new)))
    # The five Ordo panels place buttons in 4 x 2 tile cells at (2,18).
    # d7.b is the last row of column one, argument 4 is the live item count.
    c = mouse_movement.ShortCode()
    c.emit('4eb9'+f'{layout["menu_fetch"]:08x}'); c.branch('67','pad'); c.branch('6b','back')
    c.emit('55400c400008'); c.branch('64','miss')
    c.emit('044100120c410006'); c.branch('64','miss')
    c.emit('e2490c400004'); c.branch('64','second')
    c.emit('b207'); c.branch('62','miss'); c.branch('60','row')
    c.label('second')
    c.emit('b207'); c.branch('62','miss')
    c.emit('d2075201')
    c.label('row')
    c.emit('b22e0017'); c.branch('64','miss')
    wheel.guard(c)
    c.emit('14017600b407'); c.branch('63','active')
    c.emit('7601')
    c.label('active'); c.emit('70204ef9'+f'{layout["finish_menu"]:08x}')
    c.label('back'); c.emit('429070104e75')
    wheel.actions(c,'room',layout)
    c.label('pad'); c.emit('4ef9000100b0')
    room = files['XXX.PRG;1']['lba']*2048
    panel = c.finish()
    assert HAREM_INPUT + len(panel) <= 0x5000
    changes.extend([(room+0xd44, bytes.fromhex('4eb9000100b0'),
                     b'\x4e\xb9'+pack('>I',0x66000+HAREM_INPUT)),
                    (room+HAREM_INPUT,bytes(len(panel)),panel)])
    target_call = files['HEX.PRG;1']['lba']*2048+0x11312
    changes.append((target_call,bytes.fromhex('4eb9000727d6'),b'\x4e\xb9'+pack('>I',quick['choose'])))
    changes.append((main+0x9f60,bytes.fromhex('4878002b'),bytes.fromhex('4878002c')))
    for pos, original, name in [(main+0x55dc,0x10090,'quantity_ready'),
                                (main+0x5642,0x100b0,'quantity'),
                                (main+0x25bb4,0x100b0,'paged_rows'),
                                (init+CATALOG_POLL,0x100b0,'catalog'),
                                # After previewing a save, discard the selecting
                                # press, then accept a fresh click or pad press.
                                (init+0x13b0,0x10090,'wait_any'),
                                (init+0x13ba,0x10090,'wait_any'),
                                (init+0x2686,0x10090,'peek'),
                                (init+0x26c6,0x10060,'wait_key'),
                                (init+0x3a0a,0x100b0,'letters'),
                                (init+0x348c,0x100b0,'names'),
                                (main+0x3c4a,0x10090,'wait_any'),
                                (main+0x3ca6,0x10060,'report_key')]:
        changes.append((pos,b'\x4e\xb9'+pack('>I', original),b'\x4e\xb9'+pack('>I', layout[name])))
    changes.append((main+0x1b99a,bytes.fromhex('267c000636f5'),
                    bytes.fromhex('4eb9')+pack('>I',layout['report_enter'])))
    opening, opening_size = mouse_opening.patches(files, OPENING_MODE)
    return changes+opening, {'SMAIN.PRG;1':f['size']+len(staged), 'INIT.PRG;1':init_size,
                             mouse_opening.FILE:opening_size}
