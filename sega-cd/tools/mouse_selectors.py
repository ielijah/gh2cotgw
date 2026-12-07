"""Hit testing for screens that bypass the game's shared menu routines."""
from mouse_movement import ShortCode
import mouse_menu_wheel as wheel


# Local native selectors, indexed by the address of their controller poll.
STRATEGY = {
    'orders_grid': (0xf0ae,), 'unit_grid': (0x1c66a,),
    'officer_grid': (0x18952,), 'household_grid': (0x1ae18,),
    'allocation': (0x15f98, 0x19c6a), 'five_rows': (0x24f0c,),
    'character_grid': (0x11530,), 'portrait_grid': (0x118c8,),
}
SETUP = {
    'six_rows': (0x229c,), 'music_program': (0x4270,),
    'music_choice': (0x4694,), 'music_player': (0x4810,),
}
BATTLE = {
    'battle_roster': (0x6f56,),
    'campaign_battle_answer': (0x2f34,),
    'tactical_battle_answer': (0xc57a,),
}


def selector(kind, menus, base=None):
    c = ShortCode(base=base)
    c.transfer(menus['menu_fetch'], call=True)
    c.branch('66','event'); c.transfer(0x100b0)
    c.label('event'); c.branch('6a','coords'); c.emit('429070104e75')
    c.label('coords')

    def axis(reg, start, span, pitch):
        # Relative tile -> row/column, with unsigned rejection at both ends.
        c.emit(f'044{reg}{start:04x}0c4{reg}{span:04x}')
        c.branch('64','miss')
        if pitch in (2,4,8):
            c.emit(f'{({2:0xe248,4:0xe448,8:0xe648}[pitch]+reg):04x}')
        elif pitch != 1:
            c.emit(f'028{reg}0000ffff{0x80fc+(reg<<9):04x}{pitch:04x}')

    def compare(instruction, decrease, increase):
        c.emit(instruction)
        c.branch('65',decrease); c.branch('62',increase)

    if kind in ('orders_grid','unit_grid','officer_grid','household_grid'):
        x, pitch, columns, cur_x, cur_y = {
            'orders_grid': (3,9,3,3,2), 'unit_grid': (4,4,4,4,3),
            'officer_grid': (4,8,2,5,4), 'household_grid': (3,9,2,5,4)
        }[kind]
        axis(0,x,pitch*columns,pitch); axis(1,18,8,2)
        if kind=='orders_grid':
            # Validate the shortened final column before steering the menu.
            c.emit('3f00e548d041b005'); c.branch('65','available')
            c.emit('548f'); c.branch('60','miss')
            c.label('available'); c.emit('301f')
        wheel.guard(c)
        c.emit(f'c0fc{pitch:04x}0640{x:04x}d24106410012')
        # Leave a short last column before moving down into a longer one.
        c.emit(f'{0xb040+cur_x:04x}'); c.branch('65','left')
        compare(f'{0xb240+cur_y:04x}','up','down')
        c.emit(f'{0xb040+cur_x:04x}'); c.branch('62','right')
    elif kind=='allocation':
        axis(0,22,8,1); axis(1,7,10,2)
        c.emit('0c410004'); c.branch('66','row')
        c.emit('4a12'); c.branch('66','miss')  # points remaining: four editable rows
        c.label('row'); wheel.guard(c); compare('b202','up','down')
    elif kind=='five_rows':
        axis(0,7,11,1); axis(1,12,10,2)
        c.emit('b246'); c.branch('62','miss')
        wheel.guard(c)
        compare('b242','up','down')
    elif kind=='six_rows':
        axis(0,15,14,1); axis(1,13,12,2)
        c.emit('b205'); c.branch('64','miss')  # d5 = count on current page
        wheel.guard(c)
        c.emit('d2410641000d')
        compare('b242','up','down')
    elif kind=='character_grid':
        # Native font picker has a one-tile gutter between its two groups.
        axis(0,6,21,1); c.emit('0c40000a'); c.branch('67','miss')
        c.branch('65','first_half'); c.emit('5340')
        c.label('first_half'); c.emit('0240fffe5c400c400010')
        c.branch('65','column'); c.emit('5240')
        c.label('column'); axis(1,7,20,2); c.emit('d2415e41b244')
        c.branch('62','miss')
        wheel.guard(c)
        c.emit('b042'); c.branch('66','point'); c.emit('b243'); c.branch('67','settled')
        c.label('point'); c.emit('3400360170004e75')
        c.label('settled')
    elif kind=='portrait_grid':
        axis(0,3,27,3); axis(1,7,21,3)
        c.emit('b245'); c.branch('62','miss'); c.branch('65','portrait')
        c.emit('b046'); c.branch('62','miss')
        c.label('portrait')
        wheel.guard(c)
        c.emit('b042'); c.branch('66','point'); c.emit('b243'); c.branch('67','settled')
        c.label('point'); c.emit('3400360170004e75')
        c.label('settled')
    elif kind in ('music_choice','music_player'):
        axis(0,26,4,1); axis(1,10,16,2)
        if kind=='music_player':
            c.emit('4a6efffa'); c.branch('66','miss')
        wheel.guard(c)
        c.emit('3401' if kind=='music_choice' else '3a01')
    elif kind=='music_program':
        axis(0,1,10,2); axis(1,1,8,2)
        wheel.guard(c)
        c.emit('c2fc0005d2403401')  # playlist cell, native redraw tracks d4
    elif kind in ('campaign_battle_answer', 'tactical_battle_answer'):
        # HEX draws the same two 4x2 buttons at different X origins.
        # D3 is the highlighted answer. Steer through the native redraw
        # before consuming a hover or confirming a click.
        axis(0, 2 if kind=='campaign_battle_answer' else 14, 8, 4)
        axis(1, 1, 2, 1)
        wheel.guard(c)
        compare('b043','left','right')
    elif kind=='battle_roster':
        axis(0,8,18,9); axis(1,12,8,2)
        c.emit('b23600fe'); c.branch('64','miss')  # count at -2(a6,column.w)
        wheel.guard(c)
        compare('b014','left','right'); compare('b213','up','down')
    else:
        raise ValueError(kind)

    c.emit('7020'); c.transfer(menus['finish_menu'])
    for label,key in [('left',4),('right',8),('up',1),('down',2)]:
        if any(ref==label for _,ref in c.refs):
            c.label(label); c.emit(f'70{key:02x}4e75')
    wheel.actions(c,kind,menus)
    return c
