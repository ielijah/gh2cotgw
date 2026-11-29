"""Replay destination clicks against in-game campaign and encounter snapshots."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import zlib
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mouse_menu import boot_patches, sub_program, SUB_BASE, SMAIN

ROOT = Path(__file__).resolve().parents[1]
DISC = ROOT/'build/playable-dub/game.cue'
PRG_RAM = 229614  # raw Genesis Plus GX 1.7.6 state


def swap(raw):
    out = bytearray(raw)
    out[::2], out[1::2] = raw[1::2], raw[::2]
    return out


def refresh(source, target, battle=True):
    # Load the finished disc's programs in a copy of an older encounter.
    # Unit placements, terrain, movement costs and saves stay fixture-local.
    state = bytearray(source.read_bytes())
    assert state.startswith(b'GENPLUS-GX 1.7.6')
    def write(offset, data):
        state[offset:offset+len(data)] = swap(data)
    for off, old, new in boot_patches():
        write(16+off-0x200, new)
    manifest = json.loads((ROOT/'build/manifest.json').read_text('utf8'))
    resident, layout, _, _ = sub_program(manifest['battle_overlay']['mouse_attack'])
    write(PRG_RAM+SUB_BASE, resident)
    write(PRG_RAM+0x6276, struct.pack('>h',layout['receive']-0x6276))
    files = json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))['files']
    with (DISC.parent/'track01.iso').open('rb') as iso:
        for name, base in [('SMAIN.PRG;1',SMAIN), ('HEX.PRG;1',0x66000)]:
            if name.startswith('HEX') and not battle:
                continue
            f = next(f for f in files if f['path']==name)
            size = manifest['battle_overlay']['size'] if name.startswith('HEX') else f['size']
            iso.seek(f['lba']*2048)
            write(PRG_RAM+base,iso.read(size))
    write(PRG_RAM+SMAIN,bytes.fromhex('41fa005c7000'))  # already past installation
    target.write_bytes(state)


def run(work, name, source, mouse=(), keys=(), frames=250, trace=None):
    out = work/name
    out.mkdir(exist_ok=True)
    target = out/'game.state'
    env = dict(os.environ, EMULATOR_OUTPUT_DIR=str(out), EMULATOR_SAVE_DIR=str(out),
               STATE_OUT=str(target), MOUSE_EVENTS=json.dumps(mouse),
               CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}')
    if source:
        env['STATE_IN'] = str(source)
    else:
        env.pop('STATE_IN',None)
    if trace:
        env.update(TRACE_FIELDS=json.dumps(trace),TRACE_OUT=str(out/'frames.json'))
    subprocess.run([sys.executable,str(ROOT/'tools/emulate.py'),str(DISC),str(frames),json.dumps(keys)],
                   env=env, check=True, stdout=subprocess.DEVNULL)
    state = target.read_bytes()
    return swap(state[PRG_RAM:PRG_RAM+0x80000])


def bracket_at(screen,x,y):
    png = screen.read_bytes()
    stride = 1+3*int.from_bytes(png[16:20],'big')
    pixels = zlib.decompress(png[png.index(b'IDAT')+4:])
    # The outer edge of each corner is eight white pixels wide.
    return all(pixels[start:start+24]==b'\xee'*24
               for row in (y,y+31) for col in (x,x+24)
               for start in [row*stride+1+col*3])


def suite(work):
    fixtures = ROOT/'analysis/input-timing'
    march = work/'march.state'
    refresh(fixtures/'move-ready.state', march)
    ready = work/'ready.state'
    refresh(fixtures/'tactical-auto.state', ready)
    def click(x,y,button=2):
        return [(30,36,x,y,button)]
    run(work,'enter-movement',ready,click(128,16),frames=240)
    troop = work/'enter-movement/game.state'
    def cursor(b):
        return b[0x65e9c], b[0x65c1e]
    def formation(b):
        return tuple(b[0x657c8:0x657ca]), b[0x65990]
    # March from (5,0) to (5,1). The resulting order and cursor must match
    # the ordinary Down/C path. Also try a remote tile in an even column.
    expected = run(work,'march-pad',march,keys=[(25,29,5),(95,100,8)])
    actual = run(work,'march-click',march,click(104,48))
    assert cursor(actual) == cursor(expected) == (5,1), (cursor(actual),cursor(expected))
    assert actual[0x6571c:0x6572c] == expected[0x6571c:0x6572c]
    far = run(work,'march-far',march,click(152,120))
    assert cursor(far) == (8,5), cursor(far)
    far_legion = far[0x6571c:0x6572c]
    assert cursor(run(work,'march-hud',march,click(36,208))) == (5,0)
    # Right of the active formation is (12,11), costing 2 points.
    expected = run(work,'troop-pad',troop,keys=[(20,24,7),(90,95,8)])
    actual = run(work,'troop-click',troop,click(48,152))
    assert formation(actual) == formation(expected) == ((12,11),9), (formation(actual),formation(expected))
    far = run(work,'troop-far',troop,click(100,156),trace={
        'sprite_x':(PRG_RAM+0x65512,2), 'points':(PRG_RAM+0x65990,2)})
    assert formation(far) == ((12,8),3), formation(far)
    trace = json.loads((work/'troop-far/frames.json').read_text())
    walk = [int.from_bytes(bytes.fromhex(f['sprite_x']),'little') for f in trace]
    # The idle pose faces the other way and is offset by one pixel.
    assert walk[0] in (143,144) and walk[-1]==208
    assert all(0<=b-a<16 for a,b in zip(walk,walk[1:])), sorted(set(walk))
    assert all(bytes.fromhex(f['points'])[1]==11 for x,f in zip(walk,trace) if x<208)
    # A costly anchor in the direct line leaves a legal route one row away.
    state = bytearray(troop.read_bytes())
    state[PRG_RAM+((0x65a28+9*20+12)^1)] = 255
    detour = work/'detour.state'
    detour.write_bytes(state)
    result = run(work,'detour',detour,click(100,156),trace={'y':(PRG_RAM+0x6550c,2)})
    assert formation(result)==formation(far)
    y = [int.from_bytes(bytes.fromhex(f['y']),'little')
         for f in json.loads((work/'detour/frames.json').read_text())]
    assert max(y)-min(y)>=8 and y[-1]==264
    # Retarget while the first walk is still animating, then confirm.
    turn = run(work,'turn',troop,[(25,26,100,156,0),(40,41,48,152,0),(90,95,48,152,2)])
    assert formation(turn)==((12,11),9)
    for name, event in [('blocked',click(220,72)),('hud',click(48,208)),('cancel',click(96,152,3))]:
        assert formation(run(work,'troop-'+name,troop,event)) == ((12,12),11)
    # The sprite follows the newest reachable position while the unit record
    # and points remain untouched. A miss keeps the last valid preview.
    hover = [(30,31,48,152,0),(31,32,100,156,0)]
    preview = run(work,'hover',troop,hover)
    def sprite(b):
        y, x = struct.unpack_from('>H4xH', b, 0x6550c)
        return x,y
    assert formation(preview) == ((12,12),11) and sprite(preview) == (208,264)
    blocked = run(work,'hover-outside',troop,hover+[(95,96,220,72,0)])
    assert formation(blocked) == formation(preview) and sprite(blocked) == sprite(preview)
    confirmed = run(work,'hover-confirm',troop,hover+[(100,110,100,156,2)])
    cancelled = run(work,'hover-cancel',troop,hover+[(100,110,100,156,3)])
    assert formation(confirmed) == ((12,8),3)
    assert formation(cancelled) == ((12,12),11) and sprite(cancelled) == (144,264)
    # Stationary mouse yields control to the pad after a preview.
    mixed = run(work,'hover-pad',troop,hover,keys=[(110,115,6),(175,180,8)])
    assert formation(mixed)[0] == (12,9), formation(mixed)
    middle = run(work,'middle',ready,[(10,55,64,64,6)],frames=35)
    pad_a = run(work,'pad-a',ready,keys=[(10,55,1)],frames=35)
    assert middle[0x738a:0x738c] == pad_a[0x738a:0x738c] == b'\x40\x00'
    attack_targets(work,ready)
    deployment(work)
    orders = work/'legions.state'
    refresh(fixtures/'orders.state',orders)
    run(work,'choose-legion',orders,click(24,16))
    run(work,'choose-march',work/'choose-legion/game.state',click(31,16))
    target = run(work,'give-order',work/'choose-march/game.state',click(152,120))
    assert cursor(target) == (8,5) and target[0x6571c:0x6572c] == far_legion
    campaign_selectors(work)
    composition(work)
    native_battle_load(work)
    print('PASS: campaign and battle orders, animated walking, detours, steering, deployment, '
          'target hover, confirm, cancel, mixed input and middle-button A')


def attack_targets(work,ready):
    # Place two real enemy formations near the player. Move their eight
    # occupancy cells and sprite coordinates with them in this fixture.
    state = bytearray(ready.read_bytes())
    ram = swap(state[PRG_RAM:PRG_RAM+0x80000])
    for unit,row,col in [(4,12,10),(5,8,10)]:
        off = 0x657c8+unit*14
        old_row,old_col = ram[off:off+2]
        ram[off:off+2] = bytes([row,col])
        for dx in range(2):
            for dy in range(4):
                old = 0x65598+(old_col+dx)*20+old_row+dy
                new = 0x65598+(col+dx)*20+row+dy
                ram[new],ram[old] = ram[old],0xf0
        off = 0x6550c+8*unit
        y,x = struct.unpack_from('>H4xH',ram,off)
        struct.pack_into('>H',ram,off,y+8*(row-old_row))
        struct.pack_into('>H',ram,off+6,x-16*(col-old_col))
    state[PRG_RAM:PRG_RAM+0x80000] = swap(ram)
    source = work/'encounter.state'
    source.write_bytes(state)
    def press(x,y,button=2):
        return [(30,36,x,y,button)]
    run(work,'attack',source,press(160,16))
    menu = work/'attack/game.state'
    # Compare all three button palettes with the native D-pad rendering,
    # including clearing the old highlight when skipping over a button.
    def bar(screen):
        png = screen.read_bytes()
        pixels = zlib.decompress(png[png.index(b'IDAT')+4:])
        stride = 1+3*int.from_bytes(png[16:20],'big')
        return b''.join(pixels[y*stride+1+112*3:y*stride+1+208*3] for y in range(8,24))
    reference = [bar(menu.with_name('screen-latest.png'))]
    for name,key in [('bar-pad-right',7),('bar-pad-left',6)]:
        run(work,name,menu,keys=[(30,36,key)])
        reference.append(bar(work/name/'screen-latest.png'))
    assert len(set(reference))==3
    for tag,button,index in [('last',4,2),('next',5,1)]:
        ram=run(work,'bar-wheel-'+tag,menu,[(30,31,12,196,button)])
        assert ram[0x656d5]==index and bar(work/('bar-wheel-'+tag)/'screen-latest.png')==reference[index]
    current = menu
    for name,x,y,selected in [('charge',200,10,2),('close',116,21,0),('bow',150,16,1),
                              ('off-end',212,16,1),('over-enemy',64,152,1)]:
        ram = run(work,'bar-'+name,current,press(x,y,0))
        current = work/('bar-'+name)/'game.state'
        assert ram[0x656d5]==selected and ram[0x65990]==11 and ram[0x656b0]==255
        assert bar(current.with_name('screen-latest.png'))==reference[selected],name
    selected = run(work,'bar-confirm',current,keys=[(30,36,8)])
    assert selected[0x6513c:0x6513f]==bytes([5,4,255])
    for name,y,enemy in [('close',152,4),('bow',118,5)]:
        result = run(work,'direct-'+name,menu,press(64,y),frames=500)
        assert result[0x656b0] == enemy and result[0x65990] < 11, (name,result[0x656b0])
        assert result[0x657cc+14*enemy] < 200
    for tag,x,y in [('ground',120,85),('ally',28,150),('remote',222,118)]:
        miss = run(work,'direct-'+tag,menu,press(x,y))
        assert miss[0x656b0] == 255 and miss[0x65990] == 11
        # Background C enters the target picker for the focused attack.
        retry = run(work,'retry-'+tag,work/('direct-'+tag)/'game.state',press(64,152),frames=500)
        assert retry[0x656b0] == 4
    for name,x,choices in [('melee',128,[4]),('ranged',160,[5,4])]:
        before = run(work,name,menu,press(x,16))
        assert before[0x6513c:0x6513d+len(choices)] == bytes(choices+[255])
        target = work/name/'game.state'
        for tag,x,y in [('ally',28,150),('ground',120,85),('remote-enemy',222,118)]:
            miss = run(work,name+tag,target,press(x,y))
            assert miss[0x656b0] == 255 and miss[0x65990] == 11
        if name == 'melee':
            miss = run(work,'melee-unreachable',target,press(64,118))
            assert miss[0x656b0] == 255 and miss[0x65990] == 11
        else:
            # Hovering from enemy 5 to 4 moves the bracket without attacking.
            for tag,y in [('first',118),('second',152)]:
                ram = run(work,'aim-'+tag,target,[(25,26,64,y,0)])
                assert ram[0x656b0]==255 and ram[0x65990]==11
                assert ram[0x65804]==before[0x65804] and ram[0x65812]==before[0x65812]
                target = work/('aim-'+tag)/'game.state'
                screen = target.with_name('screen-latest.png')
                assert bracket_at(screen,48,104 if tag=='first' else 136)
                assert not bracket_at(screen,48,136 if tag=='first' else 104)
            aimed = run(work,'aim-pad-confirm',target,keys=[(30,36,8)],frames=420)
            assert aimed[0x656b0]==4
            target = work/name/'game.state'
            second = run(work,'pick-second',target,press(64,152),frames=420)
            assert second[0x656b0] == 4
            assert second[0x65804] < before[0x65804] and second[0x65812] == before[0x65812]
        result = run(work,name+'-hit',target,press(64,118 if name=='ranged' else 152),frames=420)
        pad = run(work,name+'-pad',target,keys=[(30,36,8)],frames=420)
        assert result[0x656b0] == pad[0x656b0] == choices[0]
        assert result[0x65990] == pad[0x65990] < 11
        hp = 0x657c4 + 14*choices[0] + 8
        assert result[hp] < before[hp]


def deployment(work):
    start = work/'deployment-question.state'
    refresh(ROOT/'analysis/deployment-text/encounter.state',start)
    def point(name,source,x,y,button=0,frames=240):
        ram = run(work,name,source,[(30,36,x,y,button)],frames=frames)
        return work/name/'game.state',ram
    manual,ram = point('manual',start,100,60,2,600)
    assert ram[0x656fc:0x656fe]==bytes([0,6])
    hover,ram = point('manual-hover',manual,30,151)
    assert ram[0x656fc]==3 and ram[0x65598+12*20+12]==0xf0
    assert bracket_at(hover.with_name('screen-latest.png'),16,136)
    outside,ram = point('manual-outside',hover,224,50,2)
    assert ram[0x656fc]==3 and ram[0x65598+12*20+12]==0xf0
    placed,ram = point('manual-place',outside,30,151,2)
    assert ram[0x65598+12*20+12]!=0xf0
    upper,ram = point('manual-top',placed,20,50)
    assert ram[0x656fc]==0
    _,ram = point('manual-occupied',upper,30,151,2)
    assert ram[0x656fc]==0 and ram[0x65598+12*20]==0xf0


def native_battle_load(work):
    # Read the enlarged file using the game's CD loader from campaign mode.
    # Poison the extension first and guard the first bytes beyond the DMA.
    # The sub BIOS caches the ISO directory at boot. A pre-patch save
    # remembers the old file length even after SMAIN has been refreshed.
    run(work,'cold-for-load',None,keys=[(300,310,3),(900,910,8),(1500,1510,3),(2100,2110,8)],frames=3500)
    state = bytearray((work/'cold-for-load/game.state').read_bytes())
    entry = 0x7d000
    code = bytes.fromhex('4eb900015f6060fe')
    state[PRG_RAM+entry:PRG_RAM+entry+len(code)] = swap(code)
    guard = b'ENDGUARD'
    state[PRG_RAM+0x7b800:PRG_RAM+0x7c000] = b'\xee'*2048
    state[PRG_RAM+0x7c000:PRG_RAM+0x7c008] = swap(guard)
    struct.pack_into('<I',state,1016136,entry)
    source = work/'disc-load.state'
    source.write_bytes(state)
    result = run(work,'disc-load',source,frames=1800)
    inv = json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))
    size = json.loads((ROOT/'build/manifest.json').read_text('utf8'))['battle_overlay']['size']
    with (DISC.parent/'track01.iso').open('rb') as iso:
        iso.seek(2048*next(f['lba'] for f in inv['files'] if f['path']=='HEX.PRG;1'))
        assert result[0x66000:0x66000+size] == iso.read(size)
    assert result[0x7c000:0x7c008] == guard


def composition(work):
    # Run the normal 4x4 troop picker with a province's deployment stock.
    src = work/'composition.state'
    refresh(ROOT/'analysis/turn-deployment/background.state',src,battle=False)
    state = bytearray(src.read_bytes())
    ram = swap(state[PRG_RAM:PRG_RAM+0x80000])
    province = struct.unpack_from('>I',ram,0x637ac)[0]
    prompt = ram[0x2d24e:0x2d252]
    stock = bytes(0 if i==7 else i+1 for i in range(16))
    ram[province+24:province+40] = stock
    driver = (bytes.fromhex('4878000142a72f3c')+struct.pack('>I',province)+
              bytes.fromhex('2f3c')+prompt+bytes.fromhex('4eb90002c92c13c00007d90060fe'))
    ram[0x7d000:0x7d000+len(driver)] = driver
    ram[0x7d900] = 0xfe
    state[PRG_RAM:PRG_RAM+len(ram)] = swap(ram)
    struct.pack_into('<I',state,1016136,0x7d000)
    src.write_bytes(state)
    run(work,'composition-open',src,frames=400)
    opened = work/'composition-open/game.state'
    for index in range(16):
        col,row = divmod(index,4)
        # Alternate between the icon and its stock figure.
        x = (4+6*col+(4 if row%2 else 1))*8+4
        y = (18+2*row)*8+6
        result = run(work,'composition-'+str(index),opened,[(20,26,x,y,2)])
        assert result[0x7d900]==(0xfe if index==7 else index), (index,result[0x7d900])
        if index!=7:
            assert struct.unpack_from('>HH',result,0x59c9c)==(4+col*6,18+row*2)
    result = run(work,'composition-hover',opened,[(20,21,144,168,0)],keys=[(70,76,8)])
    assert result[0x7d900]==9
    result = run(work,'composition-wheel',opened,[(30,31,8,32,4),(45,50,8,32,2)])
    assert result[0x7d900]==15
    result = run(work,'composition-miss',opened,[(20,26,32,130,2)])
    assert result[0x7d900]==run(work,'composition-pad-c',opened,keys=[(20,26,8)])[0x7d900]
    result = run(work,'composition-back',opened,[(20,26,32,130,3)])
    assert result[0x7d900]==0xff

    # Select consecutive units through the expedition command itself.
    # The upper panel and the stock figures both use these native records.
    home = struct.unpack_from('>I',ram,0x7fd48)[0]
    ram[home+24:home+40] = bytes([1,1,0,0,1,0,0,0,0,1,0,3,0,0,0,0])
    setup = bytes.fromhex('48780003487800014878000142a74eb90002d09023c00007d90060fe')
    ram[0x7d000:0x7d000+len(setup)] = setup
    state[PRG_RAM:PRG_RAM+len(ram)] = swap(ram)
    start = work/'assemble.state'
    start.write_bytes(state)
    for name,events in [('assemble-intro',()),('assemble-grid',[(30,34,90,85,2)]),
                        ('assemble-first',[(30,34,92,149,2)]),('assemble-next',[(30,34,142,200,2)])]:
        result = run(work,name,start,events,frames=440)
        start = work/name/'game.state'
    assert (result[0x63704+4],result[0x63704+11])==(1,1)
    assert (result[home+24+4],result[home+24+11])==(0,2)


def campaign_selectors(work):
    # Run both native order selectors from a campaign with original province
    # ownership and borders. Capture their returned zero-based province ID.
    campaign = work/'campaign.state'
    refresh(ROOT/'analysis/qa-bugs/cold.state',campaign,battle=False)
    marker = 0x7d0fe
    for name, routine in [('province',0x1bd14),('neighbour',0x1c432)]:
        s = bytearray(campaign.read_bytes())
        code = b'\x4e\xb9'+struct.pack('>I',routine)+bytes.fromhex('13c00007d0fe60fe')
        s[PRG_RAM+0x7d000:PRG_RAM+0x7d000+len(code)] = swap(code)
        s[PRG_RAM+marker:PRG_RAM+marker+2] = swap(b'\xfe\x00')
        struct.pack_into('<I',s,1016136,0x7d000)
        source = work/(name+'.state')
        source.write_bytes(s)
        run(work,name,source,frames=500)
        active = work/name/'game.state'
        def select(tag,x,y,button=2):
            return run(work,name+'-'+tag,active,[(30,36,x,y,button)])[marker]
        assert select('outside',8,215) == 0xfe
        assert select('back',80,80,3) == 0xff
        assert select('hover-three',211,159,0) == 0xfe
        focused = work/(name+'-hover-three')/'game.state'
        assert run(work,name+'-confirm-hover',focused,keys=[(30,36,8)])[marker] == 2
        if name == 'province':
            assert select('ten',109,78) == 9
            assert select('three',211,159) == 2
        else:
            # Province 2 may march on 3. Province 10 is not adjacent.
            assert select('unreachable',109,78) == 0xfe
            assert select('three',211,159) == 2


if __name__ == '__main__':
    with TemporaryDirectory(prefix='gh2-movement-') as temp:
        suite(Path(temp))
