"""Point to a province, a marching legion's destination or a tactical formation."""
from text_compositor import Code


class ShortCode(Code):
    """68000 byte branches for small routines inside the final CD sector."""
    def __init__(self, wide=(), base=None):
        super().__init__(base)
        self.wide = wide

    def branch(self, op, name):
        if name in self.wide:
            return super().branch(op,name)
        self.emit(op+'00')
        self.refs.append((len(self.data)-1, name))

    def finish(self):
        for pos, name in self.refs:
            if name in self.wide:
                self.data[pos:pos+2] = (self.labels[name]-pos).to_bytes(2,'big',signed=True)
                continue
            displacement = self.labels[name]-(pos+1)
            assert -128 <= displacement <= 127 and displacement != 0, (name,pos,displacement)
            self.data[pos] = displacement & 255
        return bytes(self.data)


def quick_attack(event):
    """Direct attacks run from the battle overlay while HEX owns the grid."""
    c = Code()
    c.emit('b5fc0007b1c6'); c.branch('66','miss')  # only the attack-type command bar
    c.emit('d26e000e5b410c410014'); c.branch('64','miss')
    c.emit('0240001fe24844400640000e0c40000e'); c.branch('64','miss')
    c.emit('2f002f014eb900073186508f0c000020'); c.branch('64','miss')
    c.emit('48e7380074001400e44a7600')  # d2=unit from native occupancy, d3=kind
    c.label('kind')
    c.emit('206e001c4a303000'); c.branch('67','next_kind')  # enabled attack
    c.emit('41f90007b1ae3803e54c2070400042a74e90588f')  # build native list without drawing
    c.emit('41f90006513c')
    c.label('scan'); c.emit('10180c0000ff'); c.branch('67','next_kind')
    c.emit('b002'); c.branch('66','scan')
    c.emit('1683520213c2'+f'{event+7:08x}'+'4cdf001c70204e75')
    c.label('next_kind'); c.emit('52430c430002'); c.branch('65','kind')
    c.emit('4cdf001c')
    c.label('miss'); c.emit('70004e75')
    # Once the normal command code rebuilds the target list, validate the
    # saved unit again. Fall back to the native selector on any mismatch.
    choose = ShortCode()
    choose.emit('70001039'+f'{event+7:08x}'); choose.branch('67','manual')
    choose.emit('4239'+f'{event+7:08x}'+'530041f90006513c')
    choose.label('scan'); choose.emit('12180c0100ff')
    choose.branch('67','manual')
    choose.emit('b200'); choose.branch('66','scan')
    choose.emit('13c0000656b04e75')
    choose.label('manual'); choose.emit('4ef9000727d6')
    return {'point':c.finish(), 'choose':choose.finish()}


def program(base, event, quick, menus):
    import mouse_menu_wheel as wheel
    data = bytearray()
    out = {}

    def store(name, c):
        addr = base + len(data)
        data.extend(c.finish())
        out[name] = addr
        return f'{addr:08x}'

    # Take a single press from the same interrupt mailbox used by the menus.
    # Leave the ordinary controller call on its original stack when idle.
    c = ShortCode()
    c.emit('40e7007c07002039'+f'{event:08x}'+'42b9'+f'{event:08x}'+'46df')
    c.emit('4a80'); c.branch('67','done')
    c.emit('08000011'); c.branch('66','right')
    c.emit('220002810000001fe0480240001f023c00f34e75')  # clear N,Z for left
    c.label('right'); c.emit('003c0008')  # N set, Z clear
    c.label('done'); c.emit('4e75')
    take = store('movement_click',c)

    def end(c):
        c.label('confirm'); c.emit('70204e75')
        c.label('miss'); c.emit('70004e75')
        c.label('cancel'); c.emit('70104e75')
        c.label('pad'); c.emit('4ef9000100b0')

    # a1 = native province symbol table, d7 = its count. Compare distances
    # to the centres of the printed map numbers in game-screen pixels.
    c = ShortCode()
    c.emit('48e73f00')                    # save d2..d7
    c.emit('e7480440002ee74904410010')    # tile centre minus map label offset (50,20)
    c.emit('740078ff7a01e14d')            # count, result, best squared distance = 256
    c.emit('5489')                        # skip unused province zero
    c.label('next')
    c.emit('5242760016199640c7c3')        # squared distance in x
    c.emit('7c001c199c41cdc6d686')        # plus squared distance in y
    c.emit('b685'); c.branch('64','skip')
    c.emit('2a033802')                    # best distance and one-based province
    c.label('skip'); c.emit('b447'); c.branch('65','next')
    c.emit('30044cdf00fc4e75')
    nearest = store('nearest_province',c)

    def read_map(c):
        c.emit('4eb9'+f'{menus["fetch"]:08x}'); c.branch('67','pad'); c.branch('6b','cancel')

    def end_map(c):
        c.label('confirm'); c.emit('70204ef9'+f'{menus["finish_menu"]:08x}')
        c.label('miss'); c.emit('429070004e75')
        c.label('cancel'); c.emit('429070104e75')
        c.label('pad'); c.emit('4ef9000100b0')

    c = ShortCode(); read_map(c)
    c.emit('2f07224b7e001e064eb9'+nearest+'2e1f')  # a3 = centres, d6 = count
    c.emit('4a40'); c.branch('6b','miss')
    c.emit('1400')                        # native unfiltered selector result d2.b
    end_map(c); store('province',c)

    c = ShortCode(); read_map(c)
    c.emit('2f07226efffc7e0e0c2e0002fffa'); c.branch('66','count_ready')
    c.emit('7e21')
    c.label('count_ready'); c.emit('4eb9'+nearest+'2e1f4a40'); c.branch('6b','miss')
    # Check precisely the five neighbours shown by this order, then run its
    # own alliance/ownership predicate before allowing the native C handler.
    c.emit('224c7204')
    c.label('neighbour'); c.emit('b019'); c.branch('67','allegiance')
    c.emit('5341'); c.branch('6a','neighbour'); c.branch('60','miss')
    c.label('allegiance')
    c.emit('2f082f012f39000637ac2f004eb90001befe221f')  # save packet, slot and previous province
    c.emit('b06e000a'); c.branch('66','ineligible')
    c.emit('588f16017004909f3d40fff6205f'); c.branch('60','confirm')
    c.label('ineligible'); c.emit('23df000637ac588f205f'); c.branch('60','miss')
    end_map(c); store('neighbour',c)

    # The high word of a left press is one. Motion supplies the same tile
    # coordinates with a zero high word. Keep the latest position through
    # native sprite uploads, even if the player stops moving during a redraw.
    c = ShortCode()
    c.emit('4eb9'+take); c.branch('66','done')
    c.emit('40e7007c070041f9'+f'{event:08x}'+'70004a280006'); c.branch('67','idle')
    c.emit('422800063028000846df32000241001fe048023c00f34e75')
    c.label('idle'); c.emit('46df7000')
    c.label('done'); c.emit('4e75')
    pointer = store('movement_pointer',c)

    # The expedition troop picker lays out four columns of four icons.
    # Each entry includes its stock figure. Let the native C handler check
    # the available stock and hand the choice back to the expedition.
    c = ShortCode()
    c.emit('4eb9'+f'{menus["menu_fetch"]:08x}'); c.branch('66','event'); c.emit('4ef9000100b0')
    c.label('event'); c.branch('6a','coords'); c.emit('429070104e75')
    c.label('coords')
    c.emit('59400c400018'); c.branch('64','miss')
    c.emit('044100120c410008'); c.branch('64','miss')
    wheel.guard(c)
    c.emit('429002800001ffff48403f004240484080fc00063c00e54ee249dc41')
    c.label('composition_focus')
    c.emit('b406'); c.branch('67','selected')
    c.emit('700010022f004878027642a74e934fef000c')  # erase the old highlight
    c.emit('14063806e44cc8fc00065844360602430003d643064300127a01')
    c.label('selected'); c.emit('301f'); c.branch('67','idle')
    c.emit('70204e75')
    wheel.actions(c,'composition',menus)
    c.label('idle'); c.emit('70004e75')
    store('composition',c)

    # The remaining handlers run only while the battle overlay is loaded.
    resident = bytes(data)
    data.clear()
    base = quick['battle']
    from mouse_selectors import BATTLE, selector
    for name in BATTLE:
        store(name,selector(name,menus))

    # The tactical deployment screen has five 32px slots along the active
    # edge. The native selector keeps its side in $656fd and row in $656fc.
    c = ShortCode()
    c.emit('0cb9000747c000065d5c'); c.branch('66','native_wait')
    c.label('release'); c.emit('4eb9000100904a40'); c.branch('66','release')
    c.emit('4e75')
    c.label('native_wait'); c.emit('4ef90000fc90')
    store('deployment_ready',c)
    c = Code()
    c.emit('0cb9000747c000065d5c'); c.branch('66','pad')
    c.emit('4eb9'+pointer); c.branch('67','pad'); c.branch('6b','cancel')
    c.emit('48e7300074001439000656fde54ad0420440001a0c400004')
    c.branch('64','outside')
    c.emit('5b410c410014'); c.branch('64','outside')
    c.emit('e449360148402f00')  # row slot and saved click flag
    c.emit('487800f04878000248780004e24a2f023001e5482f00')
    c.emit('4eb9000732a04fef00140c0000ff'); c.branch('66','occupied')
    c.emit('b639000656fc'); c.branch('67','selected')
    c.emit('13c3000656fc42a74eb9000743da588f')
    c.label('selected'); c.emit('201f4a404cdf000c'); c.branch('67','idle')
    c.emit('70204e75')
    c.label('occupied'); c.emit('588f')
    c.label('outside'); c.emit('4cdf000c')
    c.label('idle'); c.emit('70004e75')
    c.label('cancel'); c.emit('70104e75')
    c.label('pad'); c.emit('4ef900010060')
    store('deployment',c)

    route = base+len(data)  # active, confirm on arrival, destination row, column
    data.extend(bytes(4))
    for name, instruction in [('begin_march','247c00059ff4'),
                              ('begin_troop','42b9'+f'{route:08x}'+'287c00076012')]:
        c = Code()
        c.emit('4239'+f'{event+6:08x}'+instruction+'4e75')
        store(name,c)

    # The campaign battlefield is 14 staggered columns by ten rows. Both
    # marching and initial legion placement use this native cursor.
    c = ShortCode(); c.emit('4eb9'+pointer); c.branch('67','pad'); c.branch('6b','cancel')
    c.emit('55400c40001c'); c.branch('64','miss')
    c.emit('e248574108000000'); c.branch('66','odd_column')
    c.emit('5341')
    c.label('odd_column')
    c.emit('0c410014'); c.branch('64','miss')
    c.emit('e24913c000065e9c13c100065c1e')
    c.emit('48404a40'); c.branch('67','miss')  # cursor only until C
    end(c); store('march',c)

    # All battle command bars use the same palette and visible item window.
    c = Code()
    c.emit('4eb9'+f'{menus["menu_fetch"]:08x}'); c.branch('67','pad'); c.branch('6b','back')
    c.emit('926e000e0c410002'); c.branch('65','bar')
    c.emit('08000010'); c.branch('67','miss')
    c.emit('4290')
    c.emit('4eb9'+f"{quick['point']:08x}"+'70204e75')  # enemy hit or C on the focused command
    c.label('bar')
    c.emit('90460c400010'); c.branch('64','miss')
    c.emit('e44872001214d041b007'); c.branch('64','miss')
    wheel.guard(c); c.emit('4290')
    # Repaint both icons with the same palette routine as the D-pad. The
    # selected index and the visible highlight must agree even on a disabled
    # command where a click leaves the bar open.
    c.emit('b013'); c.branch('67','selected')
    c.emit('2f00700010132f004878026e42a74eb90001499c4fef000c')
    c.emit('7000102f000316802f004878026e487800014eb90001499c4fef000c201f')
    c.label('selected'); c.emit('08000010'); c.branch('67','pad')
    c.emit('70204e75')
    c.label('back'); c.emit('429070104e75')
    wheel.actions(c,'battle_commands',menus)
    c.label('pad'); c.emit('4ef9000100b0')
    store('battle_commands',c)

    # The legion list draws one three-tile badge per available legion.
    c = ShortCode()
    c.emit('4eb9'+f'{menus["menu_fetch"]:08x}'); c.branch('67','pad'); c.branch('6b','back')
    c.emit('53410c410002'); c.branch('64','miss')
    c.emit('5540'); c.branch('65','miss')
    c.emit('02800000ffff80fc0003b004'); c.branch('64','miss')
    wheel.guard(c)
    c.emit('b002'); c.branch('65','left'); c.branch('62','right')
    c.emit('70204ef9'+f'{menus["finish_menu"]:08x}')
    c.label('left'); c.emit('70044e75')
    c.label('right'); c.emit('70084e75')
    c.label('back'); c.emit('429070104e75')
    wheel.actions(c,'legions',menus)
    c.label('pad'); c.emit('4ef9000100b0')
    store('legions',c)

    # HEX has its own text-list renderer, with width in d4 and top in d5.
    c = ShortCode()
    c.emit('4eb9'+f'{menus["menu_fetch"]:08x}'); c.branch('67','pad'); c.branch('6b','cancel')
    c.emit('9046b044'); c.branch('64','miss')
    c.emit('9245'); c.branch('65','miss')
    c.emit('e249b22e0017'); c.branch('64','miss')
    wheel.guard(c)
    c.emit('1d41ffff429008000010'); c.branch('66','confirm')
    c.emit('36023401d442d445')
    c.emit('70004e75')
    c.label('confirm'); c.emit('70204e75')
    c.label('cancel'); c.emit('429070104e75')
    wheel.actions(c,'battle_text_menu',menus)
    c.label('pad'); c.emit('4ef9000100b0')
    store('battle_text_menu',c)

    # The native target list contains only troops eligible for this attack.
    # Its highlight starts at (13-col)*16, 40+row*8 and covers four tiles
    # on each axis. Return the list index expected by the original C path.
    c = ShortCode(); c.emit('4eb9'+pointer); c.branch('67','pad'); c.branch('6b','cancel')
    c.emit('48e730007400')
    c.label('target')
    c.emit('b405'); c.branch('64','empty')
    c.emit('760016332000c6fc000e41f9000657c4d0c3')
    c.emit('760016280005d643d6400443001a0c430004'); c.branch('64','next')
    c.emit('3601962800045b030c030004'); c.branch('65','hit')
    c.label('next'); c.emit('5242'); c.branch('60','target')
    c.label('empty'); c.emit('4cdf000c'); c.branch('60','miss')
    c.label('hit'); c.emit('18024cdf000c48404a40'); c.branch('67','miss')
    end(c); store('enemy',c)

    # For each candidate anchor of the 4-by-2 footprint check its cost and
    # the native passability routine, which also checks all eight cells.
    c = ShortCode()
    c.emit('0c420011'); c.branch('64','no')
    c.emit('0c43000d'); c.branch('64','no')
    c.emit('3003c0fc0014d04241f900065a28')
    c.emit('10300000b03900065990'); c.branch('62','no')
    c.emit('2f032f024eb900075e0a508f4e75')
    c.label('no'); c.emit('70004e75')
    legal = store('legal_formation',c)

    # Breadth-first search over cardinal neighbours of the preview anchor.
    # Each visited anchor stores the first pad direction on a shortest path.
    # Scratch lives on the stack: 260 visited bytes and at most 221 row/col
    # pairs. Both the point budget and the entire formation apply at each step.
    c = Code()
    c.emit('48e73f3e3f3900065e964feffd402c4f49ef01042a4c204e7040')
    c.label('clear'); c.emit('429851c8fffc')
    c.emit('74001413760016121ac21ac33003c0fc0014d0421dbc00ff0000')
    c.label('pop'); c.emit('b9cd'); c.branch('67','no_path')
    c.emit('7800181c7a001a1c3005c0fc0014d0447c001c360000')
    c.emit('b839'+f'{route+2:08x}'); c.branch('66','neighbours')
    c.emit('ba39'+f'{route+3:08x}'); c.branch('66','neighbours')
    c.emit('3006'); c.branch('60','return')
    c.label('neighbours')
    for key,delta in [(8,'5343'),(4,'5243'),(2,'5242'),(1,'5342')]:
        c.emit('34043605'+delta+f'7e{key:02x}'); c.branch('61','enqueue')
    c.branch('60','pop')
    c.label('enqueue')
    c.emit('0c420011'); c.branch('64','skip')
    c.emit('0c43000d'); c.branch('64','skip')
    c.emit('3003c0fc0014d04245f600004a12'); c.branch('66','skip')
    c.emit('50d24eb9'+legal+'4a40'); c.branch('67','skip')
    c.emit('0c0600ff'); c.branch('67','first')
    c.emit('3e06')
    c.label('first'); c.emit('14871ac21ac3')
    c.label('skip'); c.emit('4e75')
    c.label('no_path'); c.emit('7000')
    c.label('return'); c.emit('4fef02c033df00065e964cdf7cfc4e75')
    next_step = store('walk_direction',c)

    c = Code()
    # The existing tactical poll has already sampled the pad and its latch.
    # Its return value is the fallback. Preserve it even if the mouse is idle.
    c.emit('2f004eb9'+pointer); c.branch('67','pad'); c.branch('6b','cancel')
    # Ignore further hover until a clicked destination is reached.
    c.emit('4a39'+f'{route+1:08x}'); c.branch('66','follow')
    c.emit('55400c40001c'); c.branch('64','miss')
    c.emit('5b410c410014'); c.branch('64','miss')
    c.emit('2f0048e73f083f3900065e96')   # pointer, d2..d7/a4, native validity flag
    c.emit('38013200e2497a0d9a413c055346')  # y on screen increases with row
    c.emit('08000000'); c.branch('67','anchors')
    c.emit('cb46')                        # right half: prefer the next anchor
    c.label('anchors')
    # In increasing distance from the click to a formation's centre.
    c.emit('49fa0000'); c.refs.append((len(c.data)-2,'offsets'))  # lea offsets(pc),a4
    c.emit('7e07')
    c.label('try'); c.emit('7000101c3404944036054a1c'); c.branch('67','check')
    c.emit('3606')
    c.label('check'); c.emit('4eb9'+legal+'4a40'); c.branch('66','found')
    c.emit('5347'); c.branch('6a','try')
    c.emit('33df00065e964cdf10fc588f'); c.branch('60','miss')
    c.label('found')
    c.emit('41f9'+f'{route:08x}'+'50d01142000211430003')
    c.emit('33df00065e964cdf10fc201f484011400001')
    c.label('follow'); c.emit('41f9'+f'{route:08x}'+'4a10'); c.branch('67','idle')
    c.emit('10280002b013'); c.branch('66','step')
    c.emit('10280003b012'); c.branch('66','step')
    c.emit('4a280001'); c.branch('67','miss')
    c.emit('7020'); c.branch('60','stop')
    c.label('step'); c.emit('4eb9'+next_step+'4a40'); c.branch('66','used')
    c.label('miss'); c.emit('7000'); c.branch('60','stop')
    c.label('idle'); c.emit('7000'); c.branch('60','used')
    c.label('cancel'); c.emit('7010')
    c.label('stop'); c.emit('42b9'+f'{route:08x}')
    c.label('used'); c.emit('588f'); c.branch('60','resume')
    c.label('pad'); c.emit('302f0002'); c.branch('67','follow')
    c.emit('2017'); c.branch('60','stop')
    c.label('resume'); c.emit('340002800000ffff4e75')  # displaced instructions
    c.label('offsets'); c.emit('0200 0100 0201 0101 0300 0000 0301 0001')
    store('troop',c)
    return resident, out, bytes(data)


def patches(d):
    for file, off, old, name in [
        ('SMAIN.PRG;1',0xfdfe,'4eb9000100b0','province'),
        ('SMAIN.PRG;1',0x10146,'4eb9000100b0','neighbour'),
        ('SMAIN.PRG;1',0x20a7c,'4eb9000100b0','composition'),
        ('HEX.PRG;1',0x13e6,'4eb9000100b0','march'),
        ('HEX.PRG;1',0x1322,'247c00059ff4','begin_march'),
        ('HEX.PRG;1',0x10482,'287c00076012','begin_troop'),
        ('HEX.PRG;1',0x494,'4eb9000100b0','battle_commands'),
        ('HEX.PRG;1',0x868,'4eb9000100b0','battle_text_menu'),
        ('HEX.PRG;1',0x1830,'4eb9000100b0','legions'),
        ('HEX.PRG;1',0xc8c2,'4eb9000100b0','enemy'),
        ('HEX.PRG;1',0xc118,'4eb900010060','deployment'),
        ('HEX.PRG;1',0xbb2e,'4eb90000fc90','deployment_ready'),
        ('HEX.PRG;1',0x2f34,'4eb9000100b0','wait_repeat'),
        ('HEX.PRG;1',0xc57a,'4eb9000100b0','wait_repeat'),
        ('HEX.PRG;1',0x104b6,'340002800000ffff','troop'),
    ]:
        yield file, off, old, '4eb9'+f'{d[name]:08x}'+('4e71' if len(old)==16 else '')
