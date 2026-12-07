"""Cold-boot Genesis Plus GX, then compare tablet clicks with real joypad routes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

ROOT = Path(__file__).resolve().parents[1]
ROUTE = json.loads((ROOT/'analysis/qa-bugs/cold-route.json').read_text())


def check_scenario_titles(screen):
    # Check the actual foreground pixels. A wrapped VRAM glyph ring can overwrite
    # earlier rows even when the strings and the selector bounds are correct.
    font = (ROOT/'assets/cyrillic-8x16.bin').read_bytes()
    alphabet = ''.join(chr(ord('А')+n) for n in range(64))+'Ёё'
    glyphs = {ch:font[n*16:n*16+16] for n,ch in enumerate(alphabet)}
    glyphs[' '] = bytes(16)
    stride = 1+3*int.from_bytes(screen[16:20], 'big')
    pixels = zlib.decompress(screen[screen.index(b'IDAT')+4:])
    titles = ('Стяг Монголии','Война Гэмпэй','Путь Чингисхана','Эпоха Юань','Покорение мира')
    # An odd-length title must leave the colored stripe in the next tile intact.
    stripe_x = 230  # Original right-hand stripe, just inside tile boundary 29.
    text_x = stripe_x-6-8*max(map(len,titles))
    for y in range(128,128+16*len(titles)):
        p = y*stride+1+3*stripe_x
        assert pixels[p:p+3] == bytes((0,206,98)), ('scenario frame',y)
    for row,title in enumerate(titles):
        color = bytes((32,238,98)) if row == 0 else bytes((238,238,238))
        for col,ch in enumerate(title):
            start = (128+16*row)*stride+1+(text_x+8*col)*3
            for y,bits in enumerate(glyphs[ch]):
                for x in range(8):
                    p = start+y*stride+3*x
                    assert (pixels[p:p+3] == color) == bool(bits & (128>>x)), (title,col,x,y)


def check_opening(run, start_keys, main):
    # Reach the publisher and the voiced parchment through the installed disc.
    publisher = run('publisher',9150,keys=start_keys)
    story = run('story',900,'publisher')
    assert publisher != story
    title = run('skip-story',450,'story',clicks=[(20,22,12,30,2)])
    held = run('skip-publisher',440,'publisher',clicks=[(30,440,128,180,2)])
    assert held == title and title != main
    assert run('publisher-no-click',440,'publisher') != title
    assert run('story-no-click',450,'story') != title
    # A held skip cannot also activate the prompt under the same pointer.
    assert run('second-press',400,'skip-publisher',clicks=[(30,32,128,181,2)]) == main
    assert run('title-pad-start',400,'skip-publisher',keys=[(30,40,3)]) == main
    def prompt_pixels(screen):
        raw = zlib.decompress(screen[screen.index(b'IDAT')+4:])
        stride = 1+3*int.from_bytes(screen[16:20],'big')
        return b''.join(raw[y*stride+241:y*stride+529] for y in range(176,192))
    dark = run('blink-off',30,'skip-story')
    assert any(prompt_pixels(title)) and not any(prompt_pixels(dark))
    for x,y,source in [(0,0,'blink-off'),(255,0,'skip-story'),
                       (0,223,'skip-story'),(255,223,'blink-off'),(128,112,'skip-story')]:
        assert run(f'title-click-{x}-{y}',400,source,clicks=[(1,3,x,y,2)]) == main
    assert run('title-held',400,'skip-story',clicks=[(1,400,128,136,2)]) == main
    assert run('title-right',320,'skip-story',clicks=[(30,33,120,182,3)]) == run('title-idle',320,'skip-story')


def run_suite(work):
    def run(name, frames, source=None, keys=(), clicks=(), board=True):
        out = work/name
        out.mkdir()
        env = dict(os.environ, EMULATOR_OUTPUT_DIR=str(out), EMULATOR_SAVE_DIR=str(out),
                   STATE_OUT=str(out/'game.state'),
                   CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}')
        for key in ('STATE_IN','MOUSE_EVENTS'):
            env.pop(key,None)
        if board:
            env['MOUSE_EVENTS'] = json.dumps(clicks)
        if source:
            env['STATE_IN'] = str(work/source/'game.state')
        subprocess.run([sys.executable, str(ROOT/'tools/emulate.py'),
                        str(ROOT/'build/playable-dub/game.cue'), str(frames), json.dumps(keys)],
                       env=env, check=True, stdout=subprocess.DEVNULL)
        return (out/'screen-latest.png').read_bytes()

    # CUE boots with no existing BRAM files. Stop at the first Yes/No box.
    intro = [(300,310,3),(900,910,8),(1500,1510,3),(2100,2110,8)]
    dialog = run('dialog',3500,keys=intro)
    assert run('pad-only',3500,keys=intro,board=False) == dialog
    assert run('outside',150,'dialog',clicks=[(30,33,42,160,2)]) == run('outside-pad-c',150,'dialog',keys=[(30,36,8)])
    rejected = run('no',150,'dialog',clicks=[(30,32,215,87,2)])
    assert rejected != dialog
    assert rejected == run('pad-no',150,'dialog',keys=[(10,20,5),(30,40,8)])

    start_keys = [key for key in ROUTE if key[0] <= 8200]
    start_keys += [(8730,8740,0),(8900,8910,8),(9300,9310,3),
                   (10100,10115,3),(11050,11065,3),(11850,11860,3)]
    main = run('main-menu',12400,keys=start_keys)
    check_opening(run,start_keys,main)
    catalog = run('catalog',500,'main-menu',clicks=[(30,180,144,167,2)])
    assert catalog != main
    assert catalog == run('pad-catalog',500,'main-menu',keys=[(30,40,5),(90,100,5),(160,170,8)])
    question = run('exit-question',220,'catalog',clicks=[(30,36,120,120,3)])
    assert question != catalog
    for name, button, pad, expected in [('yes',2,8,main),('no',3,0,catalog)]:
        answer = run('exit-'+name,500,'exit-question',clicks=[(30,36,112,160,button)])
        assert answer == expected == run('exit-pad-'+name,500,'exit-question',keys=[(30,40,pad)])
    children = run('children',500,'catalog',clicks=[(30,34,30,40,2)])
    assert children != catalog
    assert children == run('pad-children',500,'catalog',keys=[(30,40,5),(100,110,8)])
    wives = run('wives',500,'catalog',clicks=[(30,34,30,54,2)])
    letters = run('letter-group',550,'wives',clicks=[(30,34,183,103,2)])
    assert letters != wives
    assert letters == run('pad-letters',550,'wives',keys=[(10,20,7),(60,70,5),(110,120,5),(165,175,8)])
    name = run('biography-card',550,'letter-group',clicks=[(30,34,99,77,2)])
    assert name != letters
    assert name == run('pad-card',550,'letter-group',keys=[(10,20,5),(65,75,5),(110,120,8)])
    for tag,source,ticks,pad_keys in [
        ('letters-cross','wives',[5]*5,[7]), ('letters-wrap','wives',[4],[6,4]),
        # Wrap to the last name, then past the first, regardless of group size.
        ('short-name-list','letter-group',[4,5,5],[5])]:
        events=[(35+i*2,36+i*2,12,25,key) for i,key in enumerate(ticks)]
        keys=[(35+i*60,43+i*60,key) for i,key in enumerate(pad_keys)]
        assert run('wheel-'+tag,300,source,clicks=events)==run('pad-'+tag,300,source,keys=keys),tag
    scenarios = run('scenarios',500,'main-menu',clicks=[(30,36,125,136,2)])
    check_scenario_titles(scenarios)
    assert scenarios != main
    assert run('scenario-outside',240,'scenarios',clicks=[(30,36,75,198,0),(90,96,235,198,0)]) == scenarios
    assert run('back',500,'scenarios',clicks=[(30,34,128,125,3)]) == main
    player = run('fourth-scenario',1000,'scenarios',clicks=[(10,13,157,182,2)])
    assert player != scenarios
    assert player == run('pad-fourth',1000,'scenarios',keys=[(10,20,5),(60,70,5),(110,120,5),(170,180,8)])
    last=run('wheel-scenario-last',1000,'scenarios',clicks=[(25,26,9,28,4),(85,90,9,28,2)])
    assert last==run('pad-scenario-last',1000,'scenarios',keys=[(25,32,4),(85,93,8)])
    assert run('wheel-scenario-back',500,'scenarios',clicks=[(25,26,9,28,5),(85,90,9,28,3)])==main
    # Compare visible hover-only selections against the same game screens
    # driven by the native pad, then confirm with a separate C press.
    for tag,source,x,y,directions in [
        ('yes-no','dialog',215,87,[5]), ('scenario','scenarios',157,182,[5,5,5]),
        ('category','catalog',30,40,[5]), ('letter','wives',183,103,[7,5,5]),
        ('name','letter-group',99,77,[5,5])]:
        moved=run('hover-'+tag,240,source,clicks=[(30,36,x,y,0)])
        native=run('focus-'+tag,240,source,keys=[(30+40*i,36+40*i,k) for i,k in enumerate(directions)])
        assert moved==native,tag
        accept=[(30,36,8)]
        assert run('accept-'+tag,300,'hover-'+tag,keys=accept)==run('accept-pad-'+tag,300,'focus-'+tag,keys=accept),tag

    run('orders-prompt',37900,keys=ROUTE)
    commands = run('commands',750,'orders-prompt',clicks=[(40,46,190,64,2)])
    run('personnel',290,'commands',clicks=[(30,34,190,105,2)])
    run('evening-question',350,'personnel',clicks=[(30,34,223,104,2)])
    run('spouse-list',600,'evening-question',clicks=[(30,34,163,71,2)])
    for tag, actions in [('spouse-click',dict(clicks=[(30,35,174,73,2)])),
                         ('spouse-pad',dict(keys=[(30,35,8)]))]:
        run(tag,650,'spouse-list',**actions)
        # The campaign records Borte as the visitor in both runs. The
        # following animations may be a frame apart between pad and tablet.
        state = (work/tag/'game.state').read_bytes()
        pos = 229614+0x5ef7c
        assert state[pos:pos+4] == bytes.fromhex('070008f8')
    info = run('province-info',380,'commands',clicks=[(40,48,225,120,2)])
    assert info != commands
    def command_panel(screen):
        pixels=zlib.decompress(screen[screen.index(b'IDAT')+4:])
        return b''.join(pixels[y*769+1+176*3:y*769+1+240*3] for y in range(64,128))
    focused=run('command-hover',300,'commands',clicks=[(30,36,225,120,0)])
    pad=run('command-focus',300,'commands',keys=[(25,33,7),(85,93,5),(145,153,5),(205,213,5)])
    assert command_panel(focused)==command_panel(pad)!=command_panel(commands)
    last=run('commands-wheel-up',300,'commands',clicks=[(40,41,20,30,4)])
    assert command_panel(last)==command_panel(focused)
    cross=run('commands-wheel-column',300,'commands',clicks=[(40+i*2,41+i*2,20,30,5) for i in range(4)])
    right=run('commands-pad-column',300,'commands',keys=[(40,46,7)])
    assert command_panel(cross)==command_panel(right)!=command_panel(commands)
    accepted=run('command-hover-c',380,'command-hover',keys=[(40,48,8)])
    assert command_panel(accepted)==command_panel(info)
    # The Info submenu displays a magnifying glass. Compare its pixels with
    # a controller capture, independent of map animation or cursor timing.
    # emulate.png writes RGB rows with filter 0 in a single IDAT chunk.
    rows = zlib.decompress(info[info.index(b'IDAT')+4:])
    stride = 1 + 3*int.from_bytes(info[16:20], 'big')
    icon = b''.join(rows[y*stride+1+181*3:y*stride+1+203*3] for y in range(65,77))
    assert hashlib.sha256(icon).hexdigest() == '5fb54cfdad6e353d03cd3f23c3a12ce613431cedd4c0b2805c3d480d303848e5'
    print('PASS: publisher and voiced intro skip, full-screen title clicks in both blink phases, both ports, held click, Yes/No, main menu, '
          'catalog, letter groups, names, scenario selection, cancel, strategic command grid and visiting Borte')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='gh2-mouse-') as tmp:
        run_suite(Path(tmp))
