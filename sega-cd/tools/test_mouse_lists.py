"""Run the native Ordo and backup-memory selectors with a port-two pointer."""
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mouse_movement import DISC, PRG_RAM, ROOT, refresh, run, swap


def check(work):
    campaign = work/'campaign.state'
    refresh(ROOT/'analysis/qa-bugs/birth-mother.state',campaign,battle=False)
    marker = 0x7d100
    waiting = 0xffffffff
    def write(state, address, data):
        start = PRG_RAM + address
        state[start:start+len(data)] = swap(data)

    def open_list(name, code, rows=()):
        state = bytearray(campaign.read_bytes())
        write(state,0x7d000,bytes.fromhex(code+'23c00007d10060fe'))
        write(state,marker,struct.pack('>I',waiting))
        if rows:
            write(state,0x59b14,struct.pack('>'+str(len(rows))+'I',*rows))
        struct.pack_into('<I',state,1016136,0x7d000)
        source = work/(name+'.state')
        source.write_bytes(state)
        result = run(work,name,source,frames=550)
        assert struct.unpack_from('>I',result,marker)[0] == waiting
        return work/name/'game.state'

    def result(name, source, clicks=(), keys=()):
        ram = run(work,name,source,clicks,keys)
        return struct.unpack_from('>I',ram,marker)[0]

    def click(x,y,button=2,start=30):
        return (start,start+4,x,y,button)

    # The expanded children picker has its own copy of the text selector.
    # Pass six live-format records so the second page has only one row.
    children=open_list('children','42a7487900059b14487800064eb900023982',
                       [0x7f634+22*(i%5) for i in range(6)])
    assert result('child-hover-c',children,[click(98,119,0),click(30,32,start=100)]) == 2
    assert result('child-direct',children,[click(100,136)]) == 3
    assert result('child-wheel-up',children,[(30,31,30,32,4),click(30,32,start=80)]) == 4
    assert result('child-wheel-down',children,[(30,31,30,32,5),click(30,32,start=80)]) == 1
    assert result('child-right',children,[click(98,119,3)]) == 255
    for name,mouse,keys in [('middle',[click(30,32,6)],[]),('a',[],[(30,34,1)])]:
        assert result('child-page-'+name,children,mouse,keys)==waiting
        page=work/('child-page-'+name)/'game.state'
        assert result('child-last-'+name,page,[click(100,88)]) == 5
        assert result('child-wrap-'+name,page,[click(30,32,6),click(30,32,start=170)]) == 0

    # Use actual campaign candidates, then exercise short final pages with
    # eleven distinct pointers into the game's native wife record table.
    actual = open_list('wives','4eb900023ea62f004eb900023ffe')
    assert result('wife-real',actual,[click(171,72)]) == 0x7f808
    assert result('wife-pad',actual,keys=[(30,34,8)]) == 0x7f808
    records = [0x7f808+22*i for i in range(11)]
    wives = open_list('wives-eleven','4878000b4eb900023ffe',records)
    assert result('wife-middle',wives,[click(128,150)]) == records[5]
    assert result('wife-ninth',wives,[click(174,202)]) == records[8]
    assert result('wife-background-c',wives,[click(110,72)]) == records[0]
    assert result('wife-back',wives,[click(165,89,3)]) == 0
    page = click(173,210)
    assert result('wife-last',wives,[page,click(174,92,start=150)]) == records[10]
    assert result('wife-empty',wives,[page,click(174,111,start=150)]) == records[9]
    officers = open_list('officers','487900059b144878000a4eb90001706a',[0x7e002+26*i for i in range(10)])
    assert result('officer-fifth',officers,[click(131,135)]) & 255 == 4
    assert result('officer-tenth',officers,[page,click(140,72,start=150)]) & 255 == 9
    # Native write-slot mode returns 1..15. Stop at the selector's return,
    # before the calling save command can write backup RAM.
    slots = open_list('slots','4878000f42a74878000f4eb900031a58')
    assert result('slot-second',slots,[click(170,89)]) & 255 == 2
    assert result('slot-next',slots,[page,click(170,89,start=150)]) & 255 == 11
    # The load preview has its own release/press loops in INIT. Run both
    # from the built disc, so this regression needs no personal save file.
    inventory = json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))
    init = next(f for f in inventory['files'] if f['path']=='INIT.PRG;1')
    with (DISC.parent/'track01.iso').open('rb') as iso:
        iso.seek(init['lba']*2048+0x13b0)
        preview_wait = iso.read(0x13c4-0x13b0)
    # The caller ignores which button ended the wait. Mark its fall-through.
    preview = open_list('load-preview',preview_wait.hex()+'7001')
    assert result('preview-hover',preview,[click(40,50,0)]) == waiting
    assert result('preview-left',preview,[click(40,50)]) == result('preview-pad-c',preview,keys=[(30,34,8)]) == 1
    assert result('preview-right',preview,[click(220,180,3)]) == result('preview-pad-b',preview,keys=[(30,34,0)]) == 1
    # Hover across two entries, leave the list over its page tab, then press
    # C on the controller. The last pointed row must still be active.
    for tag,source,x,y,expected in [('wives',wives,170,150,records[5]),
                                    ('officers',officers,131,135,4),
                                    ('slots',slots,170,89,2)]:
        hover = [click(x,72,0),click(x,y,0,65),click(173,210,0,115)]
        assert result(tag+'-hover',source,hover)==waiting
        value = result(tag+'-hover-c',work/(tag+'-hover')/'game.state',keys=[(40,46,8)])
        assert (value if tag=='wives' else value & 255)==expected

    # The private-room menu is a separate overlay. Take the real active
    # five-button panel, including the missing third row of its second column.
    room = work/'room.state'
    refresh(ROOT/'analysis/harem-menu.state',room,battle=False)
    state = bytearray(room.read_bytes())
    file = next(f for f in inventory['files'] if f['path']=='XXX.PRG;1')
    with (DISC.parent/'track01.iso').open('rb') as iso:
        iso.seek(file['lba']*2048)
        write(state,0x66000,iso.read(0x5000))
    # Intercept the return from the already active native selector.
    fp = struct.unpack_from('<I',state,1016072+14*4)[0]
    write(state,fp+4,struct.pack('>I',0x7d000))
    write(state,0x7d000,bytes.fromhex('23c00007d10060fe'))
    write(state,marker,struct.pack('>I',waiting))
    room.write_bytes(state)
    assert result('room-right-column',room,[click(62,170)]) & 255 == 4
    assert result('room-empty',room,[click(62,184)]) == result('room-c',room,keys=[(30,36,8)])
    assert result('room-back',room,[click(10,60,3)]) == 255
    assert result('room-hover',room,[click(62,170,0)])==waiting
    assert result('room-hover-c',work/'room-hover/game.state',keys=[(40,46,8)]) & 255 == 4
    # The inventory/order panels bypass both shared graphic selectors.
    for tag,driver,x,y,index in [
        ('order-icons','42a74878000a4878000c487800114eb90001af9a',178,169,9),
        ('unit-icons','42a72f390007fd484eb9000285b2',110,187,10),
        ('five-rows','48790007d10442a748780005487800014eb900030e62',89,140,3)]:
        start=open_list(tag,driver)
        assert result(tag+'-over',start,[click(x,y,0)])==waiting
        assert result(tag+'-pick',work/(tag+'-over')/'game.state',keys=[(30,36,8)]) & 255 == index
        if tag=='order-icons':
            # Ten entries: four in each of the first two columns, two in
            # the last. Consecutive VBlanks exercise a burst before a click.
            for label,ticks,expected in [('last',[4],9),('second-col',[5]*4,4),
                                         ('reverse',[5]*4+[4],3),('loop',[5]*10,0)]:
                events=[(30+i*2,31+i*2,12,30,b) for i,b in enumerate(ticks)]
                events.append(click(12,30,start=31+2*len(ticks)))
                assert result('wheel-'+label,start,events) & 255 == expected,label
            assert result('wheel-over-icon',start,[(25,26,x,y,0),(46,47,x,y,5),click(12,30,start=108)]) & 255 == index
            mixed=[(25,26,29,148,0),(60,61,29,148,4),(62,63,12,30,5),click(12,30,start=65)]
            assert result('wheel-two-positions',start,mixed) & 255 == 1
    print('PASS: Ordo and campaign selectors, off-item C/B, column order, short columns, wraparound, '
          'queued wheel ticks, pointer movement during scrolling and immediate confirmation')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='gh2-lists-') as tmp:
        check(Path(tmp))
