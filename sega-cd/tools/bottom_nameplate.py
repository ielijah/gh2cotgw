"""Two word-wrapped rows for the lowest portrait, ending before statistics."""
import struct
from capstone import Cs, CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000
from single_letters import ALPHABET, code

LOAD = 0xc000


def relocate(main, start, end, reserve, put, substitutions, row_helper, kind):
    """Copy a native plate routine, relocating its local branches and calls."""
    cs = Cs(CS_ARCH_M68K, CS_MODE_BIG_ENDIAN | CS_MODE_M68K_000)
    ins = list(cs.disasm(bytes(main[start:end]), LOAD+start))
    assert sum(x.size for x in ins) == end-start
    rows = []
    positions = {}
    size = 0
    for x in ins:
        raw = bytes(x.bytes)
        target = None
        if raw[0] & 0xf0 == 0x60:
            delta = struct.unpack('>b', raw[1:2])[0] if raw[1] else struct.unpack('>h', raw[2:4])[0]
            target = x.address+2+delta
            if raw[0] == 0x61 and not LOAD+start <= target < LOAD+end:
                raw = bytes.fromhex('4eb9')+struct.pack('>I', row_helper if target == 0x13188 else target)
                target = None
            else:
                raw = raw[:1]+b'\0\0\0'
        for old, new in substitutions.items():
            raw = raw.replace(struct.pack('>I', old), struct.pack('>I', new))
        positions[x.address] = size
        rows.append((raw, target, size))
        size += len(raw)
    off = reserve(size, kind)
    result = bytearray()
    for raw, target, pos in rows:
        if target is not None:
            raw = raw[:2]+struct.pack('>h', positions[target]-pos-2)
        result.extend(raw)
    put(off, result)
    return off, size


def allocate(main, reserve, put, Code, alphabet, root, font):
    out = dict(columns=10, lines=2, x=4, y=23, right=14, pools=[[40,49],[50,59]])
    def save(name, c):
        b = c.finish(); off = reserve(len(b), 'bottom_name_'+name)
        put(off, b); out[name] = off; out[name+'_size'] = len(b)
        return LOAD+off
    # The two native row routines each save a 10x2-tile background.
    bg = reserve(80, 'bottom_name_background')
    flags = reserve(4, 'bottom_name_flags')
    pools = reserve(8, 'bottom_name_pools')
    put(pools, struct.pack('>4H', 40,49,50,59))
    out.update(backgrounds=bg, flags=flags, background_bytes=80)
    letters = reserve(len(alphabet)*2, 'bottom_name_alphabet')
    put(letters, b''.join(code(ch) if ch in ALPHABET else struct.pack('>H', ord(ch)) for ch in alphabet))
    c = Code(); c.emit('302f0006d040064000174e75')
    row = save('row', c)
    substitutions = {0x5d834:LOAD+bg, 0x5d824:LOAD+flags, 0x549de:LOAD+pools}
    for name, start, end in [('native_draw',0x7246,0x73e6), ('native_clear',0x71c4,0x7246)]:
        out[name], out[name+'_size'] = relocate(main,start,end,reserve,put,substitutions,row,'bottom_name_'+name)

    # Pair index D0 -> alphabet indices D0/D1. Use the compositor's own paged
    # dictionary, so spaces within packed Cyrillic pairs remain word breaks.
    c = Code(); c.emit('48e720e0340043f9'+f'{LOAD+font:08x}')
    c.emit('e048d04041f9'+f'{LOAD+root:08x}'+'72003230000041f11800')
    c.emit('3002e8480240000fd04072003230000041f11800')
    c.emit('30020240000fd0403430000041f9'+f'{LOAD+letters:08x}')
    c.emit('70003002e048d0403030000072001202d241323010004cdf07044e75')
    lookup = save('lookup', c)

    # Decode A0 source into A1 16-bit character tokens, capped at 30 tokens.
    c = Code(); c.emit('7400')
    c.label('next'); c.emit('70001018'); c.branch('67','done')
    c.emit('0c42001c'); c.branch('64','done')
    c.emit('0c400080'); c.branch('65','single')
    c.emit('e14810180c40f040'); c.branch('65','single')
    c.emit('0c40fbfc'); c.branch('62','single')
    c.emit('3200e049044100f0c2fc00bc024000ff04400040')
    c.emit('0c40003f'); c.branch('65','index'); c.emit('5340')
    c.label('index'); c.emit('d0414eb9'+f'{lookup:08x}'+'32c032c15442'); c.branch('60','next')
    c.label('single'); c.emit('32c05242'); c.branch('60','next')
    c.label('done'); c.emit('4a42'); c.branch('67','terminated')
    c.emit('0c690020fffe'); c.branch('66','terminated')
    c.emit('55895342'); c.branch('60','done')
    c.label('terminated'); c.emit('42514e75')
    decode = save('decode', c)

    # A0 token cursor, A1 encoded output. D0 is the visible row width. Prefer
    # the last space/hyphen within ten cells; split a longer single word safely.
    c = Code(); c.emit('424242832448')  # width D2, last break D3, A2 scan
    c.label('leading'); c.emit('0c500020'); c.branch('66','scan'); c.emit('54882448'); c.branch('60','leading')
    c.label('scan'); c.emit('3012'); c.branch('67','choose')
    c.emit('72010c400080'); c.branch('65','width')
    c.emit('72020c40fc40'); c.branch('65','width'); c.emit('7201')
    c.label('width'); c.emit('d2420c41000a'); c.branch('62','choose')
    c.emit('3401548a0c400020'); c.branch('67','space')
    c.emit('0c40002d'); c.branch('66','scan'); c.emit('260a'); c.branch('60','scan')
    c.label('space'); c.emit('260a5583'); c.branch('60','scan')
    c.label('choose'); c.emit('4a52'); c.branch('67','copy_start')
    c.emit('4a83'); c.branch('67','copy_start'); c.emit('2443')
    c.label('copy_start'); c.emit('4242')
    c.label('copy'); c.emit('b1ca'); c.branch('64','finish')
    c.emit('30180c400080'); c.branch('65','ascii')
    c.emit('3200e04912c112c052420c40fc40'); c.branch('64','copied'); c.emit('5242'); c.branch('60','copied')
    c.label('ascii'); c.emit('12c05242')
    c.label('copied'); c.branch('60','copy')
    c.label('finish'); c.emit('421130024e75')
    wrap = save('wrap', c)

    # Public formatter: cdecl (source, output), two 32-byte encoded row buffers.
    c = Code(); c.emit('4e56ffc048e73f3c206e000843eeffc04eb9'+f'{decode:08x}')
    c.emit('41eeffc0226e000c4eb9'+f'{wrap:08x}')
    c.emit('226e000c43e900204eb9'+f'{wrap:08x}')
    c.emit('4cdf3cfc4e5e4e75')
    formatter = save('format', c)
    c = Code(); c.emit('4e56ffc048e73030246e000c486effc02f0a4eb9'+f'{formatter:08x}'+'508f')
    # A fresh native plate lifecycle must discard any private stale row flags.
    c.emit('4a790005d828'); c.branch('66','draw')
    c.emit('42b9'+f'{LOAD+flags:08x}')
    c.label('draw'); c.emit('486effc042a74eb9'+f'{LOAD+out["native_draw"]:08x}'+'508f')
    c.emit('486effe0487800014eb9'+f'{LOAD+out["native_draw"]:08x}'+'508f')
    c.emit('33fc00010005d8284cdf0c0c4e5e4e75')
    draw = save('draw', c)
    c = Code(); c.emit('48e730004a790005d828'); c.branch('67','done')
    c.emit('42a74eb9'+f'{LOAD+out["native_clear"]:08x}'+'588f')
    c.emit('487800014eb9'+f'{LOAD+out["native_clear"]:08x}'+'588f42790005d828')
    c.label('done'); c.emit('4cdf000c4e75')
    clear = save('clear', c)
    for name, target, replay, resume in [('draw_hook',draw,'4e56ffc848e7383c',0x1324e),
                                        ('clear_hook',clear,'48e73000242f000c',0x131cc)]:
        c = Code(); c.emit('0c6f00020006'); c.branch('66','native')
        c.emit('4ef9'+f'{target:08x}')
        c.label('native'); c.emit(replay+'4ef9'+f'{resume:08x}')
        save(name,c)
    return out


def patches(d):
    return [
        ('SMAIN.PRG;1',0x7246,'4e56ffd848e7383c','4ef9'+f'{LOAD+d["draw_hook"]:08x}'+'4e71'),
        ('SMAIN.PRG;1',0x71c4,'48e73000242f000c','4ef9'+f'{LOAD+d["clear_hook"]:08x}'+'4e71'),
        ('SMAIN.PRG;1',0x6f24,'4878003a','4878003c'),
    ]


def apply(image, files, d):
    for file, off, before, after in patches(d):
        a = files[file]['lba']*2048+off
        old,new = bytes.fromhex(before),bytes.fromhex(after)
        assert image[a:a+len(old)] == old, (file,hex(off))
        image[a:a+len(new)] = new
