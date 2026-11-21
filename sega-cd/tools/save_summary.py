"""Compact slot dates and bounded, two-line native save descriptions."""
from text_encoding import encode_stream
from single_letters import code

SEASONS = ('Весна', 'Лето', 'Осень', 'Зима')
TEXTS = [dict(ru=t) for t in SEASONS + (' г., ', 'Отсутствует', 'Нет записей\nНужно ')]


def allocate(reserve, put, pairs, Code):
    def compact(t):
        if len(t) % 2 and not t[-1].isascii():
            return encode_stream(t[:-1], pairs) + code(t[-1])
        return encode_stream(t, pairs)
    seasons = reserve(64, 'save_seasons')
    for i, t in enumerate(SEASONS): put(seasons+i*16, compact(t)+b'\0')
    unit = reserve(32, 'save_year_unit'); put(unit, compact(' г., ')+b'\0')
    fmt = reserve(32, 'save_slot_format'); put(fmt, b'%d %s %4d\0')
    unavailable=fmt+16; put(unavailable,compact('Отсутствует')+b'\0')
    fallback = reserve(32, 'save_slot_fallback'); put(fallback, b'%d ----\0')
    number=fallback+16;put(number,b'%d\0')
    missing=reserve(96,'save_slot_unavailable')
    tail = reserve(160, 'save_caption_tail')
    live = reserve(96, 'save_caption_live')
    cached = reserve(64, 'save_caption_cached')
    slots = reserve(160, 'save_slot_draw')
    addr = lambda x: f'{0xc000+x:08x}'
    # Leave a visible blank cell after the number by advancing the cursor.
    # No glyph is needed for that space: nine long unavailable labels then
    # fit the font area below portrait tiles at 0x200.
    c=Code();c.emit('48e7fffe7000300252802f004879'+addr(number)+'4eb900011034508f')
    c.emit('70003003d04050402f0070110c420009');c.branch('65','one_digit')
    c.emit('5280');c.label('one_digit');c.emit('2f004eb90001047c508f')
    c.emit('4879'+addr(unavailable)+'4eb900010af8588f4cdf7fff4e75')
    raw=c.finish();assert len(raw)<=96;put(missing,raw)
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
    c.emit('700030390008dd562f00')
    c.emit('700010390008dd1f02400003e94841f9'+addr(seasons)+'d0c02f08')
    c.emit('7000300252802f00')
    c.emit('4879'+addr(fmt)+'4eb9000110344fef0010'); c.branch('60','done')
    c.label('failed'); c.emit('7000300252802f004879'+addr(fallback)+'4eb900011034508f')
    c.label('done'); c.emit('4cdf7fff4e75')
    raw=c.finish(); assert len(raw)<=160; put(slots,raw)
    # BRAM without a directory can report FFFF in the count half-word.
    # Never pass that signed error to the native 16-byte record arithmetic.
    c=Code();c.emit('48e72020242f000c4a42');c.branch('6a','valid')
    c.emit('4242');c.label('valid');c.emit('4ef900030d50')
    raw=c.finish();directory=reserve(len(raw),'memory_directory_count');put(directory,raw)
    no_records=reserve(32,'memory_no_records');put(no_records,encode_stream('Нет записей\nНужно ',pairs)+b'\0')
    c=Code();c.emit('4a43');c.branch('66','records')
    c.emit('4879'+addr(no_records));c.branch('60','compose')
    c.label('records');c.emit('487900036d04')
    c.label('compose');c.emit('4eb900011ac6707790442f004eb900011af4')
    c.emit('487900036cf24eb900011ade487900059ec842a74eb9000130684fef00144e75')
    raw=c.finish();memory_prompt=reserve(len(raw),'memory_space_prompt');put(memory_prompt,raw)
    return dict(seasons=seasons,year_unit=unit,format=fmt,fallback=fallback,
                tail=tail,live=live,cached=cached,slots=slots,unavailable=unavailable,missing=missing,
                caption_bytes=44,name_bytes=14,list_columns=14,list_x=15,
                glyph_first=60,glyph_last=175,glyph_cells=116,
                directory=directory,memory_prompt=memory_prompt,no_records=no_records)


def patches(d):
    jsr=lambda key:'4eb9'+f'{0xc000+d[key]:08x}'
    return [('SMAIN.PRG;1',off,old,new) for off,old,new in [
        (0x24d48,'48e72020242f000c','4ef9'+f'{0xc000+d["directory"]:08x}'+'4e71'),
        (0x250f6,'487900036d044eb900011ac670779044',jsr('memory_prompt')+'600000d4'+'4e71'*3),
        (0x25f4e,'4879000370062f0a4e93',jsr('live')+'60000066'),
        (0x24828,'487900036c062f0a4e93',jsr('live')+'60000066'),
        (0x24a12,'487900036c0c2f0a4e95',jsr('cached')+'6000002c'),
        # Empty writable slots branch to 31924: retain its printf/pop seam.
        (0x25916,'7000300252802f00487900036f46',jsr('slots')+'6000000a'+'4e71'*2),
        (0x259e6,'7000300252802f00487900036f126026',jsr('slots')+'4ef900031a20'+'4e71'*2),
        (0x2598c,'7000300252802f00487900036f264e92',jsr('missing')+'4e71'*5),
        (0x2599c,'4fef0014','4fef000c'),
        # Page redraw must erase the full date width, including the three
        # unused rows on the shorter second page.
        (0x25892,'4878000b','4878000e'),
        # Preserve slots 0..59 for all three nameplates and stop before
        # portrait tiles at 0x200. A first page consumes at most 108 cells.
        (0x258aa,'487800a5','487800af'),
        (0x258ae,'4878003a','4878003c'),
        # Highlight and restore the complete row, including its number. The
        # native 64-byte tile buffer holds up to 16 two-tile-high columns.
        (0x25b26,'48780007','4878000e'),
        (0x25b2e,'48780013','4878000f'),
        (0x25b58,'48780007','4878000e'),
        (0x25b60,'48780013','4878000f'),
        (0x25b72,'48780007','4878000e'),
        (0x25b7a,'48780013','4878000f'),
    ]]


def apply(image,source,files,d):
    for file,off,old,new in patches(d):
        a=files[file]['lba']*2048+off; before=bytes.fromhex(old);after=bytes.fromhex(new)
        assert len(before)==len(after) and source[a:a+len(before)]==before,hex(off)
        image[a:a+len(after)]=after
