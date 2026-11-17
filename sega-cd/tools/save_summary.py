"""Compact slot dates and bounded, two-line native save descriptions."""
from text_encoding import encode_stream
from single_letters import code

SEASONS = ('весна', 'лето', 'осень', 'зима')
TEXTS = [dict(ru=t) for t in SEASONS + (' г., ',)]


def allocate(reserve, put, pairs, Code):
    def compact(t):
        if len(t) % 2 and not t[-1].isascii():
            return encode_stream(t[:-1], pairs) + code(t[-1])
        return encode_stream(t, pairs)
    seasons = reserve(64, 'save_seasons')
    for i, t in enumerate(SEASONS): put(seasons+i*16, compact(t)+b'\0')
    unit = reserve(32, 'save_year_unit'); put(unit, compact(' г., ')+b'\0')
    fmt = reserve(32, 'save_slot_format'); put(fmt, b'%2d: %4d, %s\0')
    fallback = reserve(32, 'save_slot_fallback'); put(fallback, b'%2d: ----\0')
    tail = reserve(160, 'save_caption_tail')
    live = reserve(96, 'save_caption_live')
    cached = reserve(64, 'save_caption_cached')
    slots = reserve(160, 'save_slot_draw')
    addr = lambda x: f'{0xc000+x:08x}'
    # (end-of-year destination, season, ruler): the original five-digit year
    # and S/scenario prefix stay intact. Never copy a nation or exceed 14 name
    # bytes. Native callers supply a 44-byte local buffer and display it at +3.
    c=Code(); c.emit('4e56000048e72030246e0008266e0010')
    c.emit('41f9'+addr(unit)); c.branch('61','copy')
    c.emit('7000102e000f02400003e94841f9'+addr(seasons)+'d0c0')
    c.branch('61','copy'); c.emit('14fc000a740e')
    c.label('name'); c.emit('101b'); c.branch('67','done')
    c.emit('14c05342'); c.branch('66','name')
    c.label('done'); c.emit('42124cdf0c044e5e4e75')
    c.label('copy'); c.emit('1018'); c.branch('67','return')
    c.emit('14c0'); c.branch('60','copy')
    c.label('return'); c.emit('4e75')
    raw=c.finish(); assert len(raw)<=160; put(tail,raw)
    # Both live-data formatters have the same A2 and LINK/MOVEM contract.
    # Return to their native epilogue through a small caller-specific seam.
    c=Code(); c.emit('2f390007fd484eb900013a4c588f2f00')
    c.emit('700010390007fd1f2f002f0a4eb9'+addr(tail)+'4fef000c4e75')
    raw=c.finish(); assert len(raw)<=96; put(live,raw)
    c=Code(); c.emit('2f0c700010052f002f0a4eb9'+addr(tail)+'4fef000c4e75')
    raw=c.finish(); assert len(raw)<=64; put(cached,raw)
    # D2 is the zero-based slot ID. Read its native BRAM file into the normal
    # staging bank, without loading it into live game RAM or writing BRAM.
    # The same entry serves the save and load lists, including their next page.
    c=Code(); c.emit('48e7fffe70003002e548207c000598a6')
    c.emit('48790008c0002f3000004878002b4eb90000c0f44fef000c')
    c.emit('4a80'); c.branch('67','failed')
    c.emit('700010390008dd1f02400003e94841f9'+addr(seasons)+'d0c02f08')
    c.emit('700030390008dd562f007000300252802f00')
    c.emit('4879'+addr(fmt)+'4eb9000110344fef0010'); c.branch('60','done')
    c.label('failed'); c.emit('7000300252802f004879'+addr(fallback)+'4eb900011034508f')
    c.label('done'); c.emit('4cdf7fff4e75')
    raw=c.finish(); assert len(raw)<=160; put(slots,raw)
    return dict(seasons=seasons,year_unit=unit,format=fmt,fallback=fallback,
                tail=tail,live=live,cached=cached,slots=slots,
                caption_bytes=44,name_bytes=14,list_columns=16)


def patches(d):
    jsr=lambda key:'4eb9'+f'{0xc000+d[key]:08x}'
    return [('SMAIN.PRG;1',off,old,new) for off,old,new in [
        (0x25f4e,'4879000370062f0a4e93',jsr('live')+'60000066'),
        (0x24828,'487900036c062f0a4e93',jsr('live')+'60000066'),
        (0x24a12,'487900036c0c2f0a4e95',jsr('cached')+'6000002c'),
        # Empty writable slots branch to 31924: retain its printf/pop seam.
        (0x25916,'7000300252802f00487900036f46',jsr('slots')+'6000000a'+'4e71'*2),
        (0x259e6,'7000300252802f00487900036f126026',jsr('slots')+'4ef900031a20'+'4e71'*2),
    ]]


def apply(image,source,files,d):
    for file,off,old,new in patches(d):
        a=files[file]['lba']*2048+off; before=bytes.fromhex(old);after=bytes.fromhex(new)
        assert len(before)==len(after) and source[a:a+len(before)]==before,hex(off)
        image[a:a+len(after)]=after
