"""Translate wheel detents into native menu selection changes."""
from mouse_movement import ShortCode


def capture():
    """Queue signed wheel runs with the pointer tile sampled in that VBlank."""
    c = ShortCode()
    c.emit('321f7000102a000c9001d000'); c.branch('67','lock')
    c.emit('4a2a000f'); c.branch('67','received')
    c.emit('4a2a0011'); c.branch('66','received')
    c.emit('4880e2404440342a000841ea00147200122a000e')
    c.emit('b22a0010'); c.branch('67','append')
    c.emit('59410241003cb4701002'); c.branch('66','tail')
    c.emit('d1701000'); c.branch('66','lock')  # merge consecutive detents at the same tile
    c.emit('1541000e'); c.branch('60','lock')
    c.label('tail'); c.emit('122a000e')
    c.label('append'); c.emit('318010003182100258410241003c1541000e')
    c.emit('b22a0010'); c.branch('66','lock')
    c.emit('582a0010022a003c0010')
    c.label('lock'); c.emit('4a92'); c.branch('67','received')
    c.emit('50ea0011')  # the new click follows all detents through this frame
    c.label('received')
    return c.finish()


def core(save):
    # The whole sampled run is over a real item. Discard its unconsumed
    # detents together, so an immediate click need not wait for idle polls.
    # The queue head may already have advanced after its final detent.
    c = ShortCode()
    c.emit('40e7007c07001028000db0290010'); c.branch('66','done')
    c.emit('58000200003c13400010')
    c.label('done'); c.emit('46df429070004e75')
    save('wheel_ignore',c)

    # On a two-answer question the wheel works over either button. A move
    # sampled on that same tile must not undo the detent on the next poll.
    # Keep any newer motion to a different tile for ordinary hover.
    c = ShortCode()
    c.emit('40e7007c070030280002b0690008'); c.branch('66','done')
    c.emit('42290006')
    c.label('done'); c.emit('46df4e75')
    save('wheel_answer',c)

    # On a real miss, return directly to the native game poll. A left press
    # on the background confirms the current focus. Only a wheel probe
    # returns to the selector-specific scrolling code after this JSR.
    c = ShortCode()
    c.emit('0c2800080001'); c.branch('67','scroll')
    c.emit('70000c2800010001'); c.branch('66','return')
    c.emit('7020')
    c.label('return'); c.emit('588f')
    c.label('scroll'); c.emit('42904e75')
    save('wheel_miss',c)

    # A0 is the menu packet. Offset 14 holds the signed navigation step.
    c = ShortCode()
    c.emit('d068000e'); c.branch('6b','last')       # current + step
    c.emit('b041'); c.branch('65','done')
    c.emit('7000'); c.branch('60','done')
    c.label('last'); c.emit('30015340')
    c.label('done'); c.emit('4e75')
    save('wheel_index',c)

    # D0 is the old icon, D1 its palette group. Its native loop paints the
    # new coordinates and tooltip on the next iteration.
    c = ShortCode()
    c.emit('2f002f0142a74eb90001499c4fef000c70004e75')
    save('wheel_erase',c)

    c = ShortCode()
    c.emit('3f00e448c0c1321f02410003d241064100124e75')
    save('wheel_grid_tiles',c)  # four rows per column, row zero at tile 18

    for name,previous,following in [('vertical',1,2),('horizontal',4,8)]:
        c = ShortCode()
        c.emit('4a68000e'); c.branch('6b','previous')
        c.emit(f'70{following:02x}4e75')
        c.label('previous'); c.emit(f'70{previous:02x}4e75')
        save('wheel_'+name,c)


def guard(c):
    # Probe the real pointer using the same hit boxes as clicks. Stop before
    # changing a register, moving a sprite, paging or confirming a choice.
    c.emit('0c2800080001'); c.branch('67','wheel_hit')


def actions(c, kind, menus):
    """Append separate hit/miss exits to the native selector adapter."""
    def jump(name):
        c.transfer(menus['wheel_'+name])
    def step():
        c.transfer(menus['wheel_index'], call=True)

    c.label('wheel_hit')
    if kind in ('yes_no','campaign_battle_answer','tactical_battle_answer'):
        c.transfer(menus['wheel_answer'], call=True)
    else:
        jump('ignore')
    c.label('miss'); c.transfer(menus['wheel_miss'], call=True)
    if kind in ('text','catalog','roster','paged_rows','allocation','five_rows',
                'six_rows','music_choice','music_player','battle_text_menu'):
        if kind=='music_player':
            c.emit('4a6efffa'); c.branch('66','wheel_hit')
        jump('vertical')
    elif kind in ('legions','battle_commands','campaign_battle_answer','tactical_battle_answer'):
        jump('horizontal')
    elif kind=='yes_no':
        c.emit('4a43'); c.branch('67','across')
        jump('vertical')
        c.label('across'); jump('horizontal')
    elif kind in ('commands','buttons'):
        # Native index and height of the first column. Single-column menus
        # use the same layout with the total count equal to the height.
        c.emit('70001002' if kind=='commands' else '70001004')
        c.emit('7200122efffe')
        c.emit('4a55' if kind=='commands' else '4a54'); c.branch('66','count')
        c.emit('d241')
        c.label('count'); step()
        c.emit('7200122efffe80c122004841e548d046d241d247')
        if kind=='commands':
            c.emit('3a00380170001002323c02da')
        else:
            c.emit('36003401700010043205')
        jump('erase')
    elif kind in ('orders_grid','unit_grid','officer_grid','household_grid','composition'):
        current,count,pitch,x = {
            'orders_grid': ('1004','72001205',9,3),
            'unit_grid': ('1002','7210',4,4),
            'officer_grid': ('100302400007','7208',8,4),
            'household_grid': ('100202400007','7208',9,3),
            'composition': ('1002','7210',6,4),
        }[kind]
        c.emit('7000'+current+count); step()
        if kind=='composition':
            c.emit('42673c00'); c.branch('60','composition_focus')
        else:
            c.emit(f'72{pitch:02x}4eb9'+f'{menus["wheel_grid_tiles"]:08x}'+f'{0x5040+(x<<9):04x}')
            c.emit({'orders_grid':'36003401','unit_grid':'38003601',
                    'officer_grid':'3a003801','household_grid':'3a003801'}[kind])
            c.emit('7000'+current+'323c0276'); jump('erase')
    elif kind=='letters':
        c.emit('70003007720a'); step()
        c.emit('80fc00053600c6fc000a0643000a48403400c4fc00035c4270004e75')
    elif kind=='names':
        c.emit('70003003e748d04232055241'); step()
        c.emit('340002420007e648360070004e75')
    elif kind=='room':
        c.emit('700010027200122e0017'); step()
        c.emit('14007600b407'); c.branch('63','return')
        c.emit('7601')
        c.label('return'); c.emit('70004e75')
    elif kind=='music_program':
        # The music player stores the twenty slots across rows of five.
        c.emit('7000300280fc000522004840e548d0417214'); step()
        c.emit('3200e44802410003c2fc0005d041340070004e75')
    elif kind=='battle_roster':
        c.emit('700010134a14'); c.branch('67','count')
        c.emit('d02efffe')
        c.label('count'); c.emit('7200122efffed22effff'); step()
        c.emit('72001214e549d2133f017200122efffeb041'); c.branch('65','first')
        c.emit('904118bc0001'); c.branch('60','row')
        c.label('first'); c.emit('4214')
        c.label('row'); c.emit('16807000301f323c02ca'); jump('erase')
    elif kind=='character_grid':
        c.emit('4a68000e'); c.branch('6b','up')
        c.emit('b644'); c.branch('64','next_col')
        c.emit('5443'); c.branch('60','return')
        c.label('next_col'); c.emit('36067008')
        c.label('direction'); c.emit('4e75')
        c.label('up'); c.emit('b646'); c.branch('63','prev_col')
        c.emit('5543'); c.branch('60','return')
        c.label('prev_col'); c.emit('36047004'); c.branch('60','direction')
        c.label('return'); c.emit('70004e75')
    elif kind=='portrait_grid':
        # The final row can stop halfway across. Columns after d6 have one
        # fewer portrait, and a one-row page has only d6+1 columns.
        c.emit('4a68000e'); c.branch('6b','up')
        c.emit('3005b446'); c.branch('63','height')
        c.emit('5340')
        c.label('height'); c.emit('b640'); c.branch('64','next_col')
        c.emit('5243'); c.branch('60','return')
        c.label('next_col'); c.emit('4243524270084a45'); c.branch('66','width')
        c.emit('3006')
        c.label('width'); c.emit('b440'); c.branch('63','return')
        c.emit('4242'); c.branch('60','return')
        c.label('up'); c.emit('4a43'); c.branch('67','prev_col')
        c.emit('5343'); c.branch('60','return')
        c.label('prev_col'); c.emit('5342'); c.branch('6a','last_row')
        c.emit('74084a45'); c.branch('66','last_row')
        c.emit('3406')
        c.label('last_row'); c.emit('3605b446'); c.branch('63','return')
        c.emit('5343')
        c.label('return'); c.emit('70004e75')
    else:
        raise ValueError(kind)
