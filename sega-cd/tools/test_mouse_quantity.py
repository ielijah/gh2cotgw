"""Exercise shipment and expedition amounts on the dubbed disc with wheel ticks."""
from pathlib import Path
import json
import struct
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_mouse_movement import DISC, PRG_RAM, ROOT, refresh, run, swap


def check(work):
    # On the Windows frontend, core remaps consume a wheel bind before
    # Genesis Plus GX can read it. The libretro harness starts after that layer.
    assert 'input_remap_binds_enable = "false"' in (ROOT/'tools/retroarch-mouse.cfg').read_text()
    assert '--device 1:513' in (ROOT/'dub'/'play-with-mouse.cmd').read_text()
    source = work/'campaign.state'
    refresh(ROOT/'analysis/turn-deployment/background.state',source,battle=False)
    inv = json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))
    main_file = next(row for row in inv['files'] if row['path']=='SMAIN.PRG;1')
    with (DISC.parent/'track01.iso').open('rb') as iso:
        iso.seek(main_file['lba']*2048)
        main = iso.read(main_file['size'])
    marker = 0x7d900

    def enter(name,code,stock=b''):
        state = bytearray(source.read_bytes())
        def write(address,data):
            state[PRG_RAM+address:PRG_RAM+address+len(data)] = swap(data)
        write(0x7d000,code+bytes.fromhex('23c00007d90060fe'))
        write(marker,b'\xff'*4)
        write(0x7d700,stock)
        struct.pack_into('<I',state,1016136,0x7d000)
        start = work/(name+'.state')
        start.write_bytes(state)
        # Scroll while the previous screen is still being painted: the new
        # field must take its own baseline when it becomes ready for input.
        ram = run(work,name,start,[(2,3,20,50,4)],frames=320)
        return work/name/'game.state',ram

    def field(ram,return_pc):
        # Saved return PC identifies the live stack frame of native $11544.
        fp = ram.index(struct.pack('>I',return_pc),0xa000,0xb000)-4
        return ram[fp-6:fp].split(b'\0')[0].decode('ascii')

    def wheel(name,source,buttons,keys=()):
        events = [(20+i*10,21+i*10,30+(i%3)*70,89,b) for i,b in enumerate(buttons)]
        return run(work,name,source,events,keys,frames=120+len(buttons)*10)

    def over_digits(name,source,origin,edits,return_pc):
        events = [(25+i*18,26+i*18,origin+8*place,100+(i%2)*8,button)
                  for i,(place,button) in enumerate(edits)]
        return field(run(work,name,source,events),return_pc)

    # Use the expedition's own text, label, and actual call to the editor.
    army,ram = enter('army',bytes.fromhex('7806')+main[0x217f6:0x2180c])
    assert field(ram,0x173a6)=='0'
    for name,buttons,expected in [('last',[5],'6'),('wrap-up',[5,4],'0'),
                                 ('first',[4],'1'),('seven-up',[4]*7,'0')]:
        assert field(wheel(name,army,buttons),0x173a6)==expected
    assert int.from_bytes(wheel('take-six',army,[5,2])[marker:marker+4],'big')==6

    # The pictured payment dialog has its own label and three-digit maximum.
    gold,ram = enter('gold-174',bytes.fromhex('343c00ae')+main[0x1a190:0x1a1a6])
    assert field(ram,0x173a6)=='000'
    edits = [(0,4),(1,4),(2,4)]
    assert over_digits('gold-111',gold,23*8+4,edits,0x173a6)=='111'
    assert over_digits('gold-174-wrap',gold,23*8+4,[(0,5),(2,4)],0x173a6)=='000'

    # Both transfer commands compute min(stock, 9999 - receiving stock).
    # Use the actual dispatcher's string selection, arithmetic and quantity call.
    for kind,resource,stock,limit in [(0,'gold',(800,9962),37),(1,'provisions',(1001,300),1001)]:
        registers = bytes.fromhex('287c0007d7002a7c0007d702')+bytes([0x74,kind])
        src,ram = enter(resource,registers+main[0x16c9c:0x16ce6],struct.pack('>HH',*stock))
        digits = len(str(limit))
        assert field(ram,0x173a6)=='0'*digits
        origin = 23*8+4
        assert over_digits(resource+'-places',src,origin,[(i,4) for i in range(digits-1,-1,-1)],
                           0x173a6)==('11' if kind==0 else '0000')
        if kind==0:
            assert over_digits('gold-tens',src,origin,[(0,5),(0,5),(0,4)],0x173a6)=='37'
        assert int(field(wheel(resource+'-last',src,[5]),0x173a6))==limit
        assert field(wheel(resource+'-zero',src,[5,4]),0x173a6)=='0'*digits
        if kind==1:
            assert field(wheel('borrow',src,[5,5,5]),0x173a6)=='0999'
            assert field(wheel('carry',src,[5,5,5,4]),0x173a6)=='1000'
        selected = wheel(resource+'-confirm',src,[5,5,2])
        assert int.from_bytes(selected[marker:marker+4],'big')==limit-1

    # Enter the separately sized expedition food panel from its real prompt.
    supply = work/'supply.state'
    refresh(ROOT/'analysis/campaign-text/supply.state',supply,battle=False)
    run(work,'food',supply,keys=[(30,40,8)],frames=350)
    food = work/'food/game.state'
    origin = 15*8+4
    edits = [(0,4),(1,4),(2,4),(3,4)]
    assert over_digits('food-all-places',food,origin,edits,0x499ee)=='1111'
    assert over_digits('food-borrow',food,origin,[(0,4),(2,5)],0x499ee)=='0990'
    assert int.from_bytes(wheel('take-supply',food,[5,2])[marker:marker+4],'big')==1200
    assert int.from_bytes(wheel('cancel-supply',food,[4,3])[marker:marker+4],'big')==0xffff
    # Adjacent frames are consecutive notches. Include a simultaneous click
    # and a stationary-pointer tick when reversing direction.
    fast = [(22,28,100,70,4),(28,29,100,70,5),(32,33,175,82,4),(32,33,175,82,2)]
    assert int.from_bytes(run(work,'fast',army,fast)[marker:marker+4],'big')==6
    print('PASS: payment up to 174, shipments, expedition supplies, individual decimal places, wrap, carry, confirm and cancel')


if __name__=='__main__':
    with TemporaryDirectory(prefix='gh2-wheel-') as temp:
        check(Path(temp))
