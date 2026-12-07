"""Wider nameplates/prisoner choices and two-line pages for portrait speech.

The native speech frame saves only six tile rows. Longer composed messages
must be paged before drawing, so its existing background restore stays valid.
"""
import struct
from single_letters import code
from text_encoding import encode, encode_fragment

NAME_COLUMNS = 14
ROSTER_NAMES = ('Вада Ёсихиса', 'Вада ёсихиса')
SHORT_ROSTER_NAME = 'Ёсихиса'
TEXTS = [dict(ru=name) for name in (*ROSTER_NAMES, SHORT_ROSTER_NAME, 'ёсихиса', 'Вада')]
MERCHANTS = ('Уйгурские купцы', 'Китайские купцы', 'Исламские купцы', 'Венецианские купцы')
MERCHANT_STRIDE = 20
TEXTS.extend(dict(ru=name) for name in MERCHANTS)
ORDER_PROMPTS = (
    ('Отдать приказ\nатаки?', 'Кому атаковать?'),
    ('Отдать приказ о\nперемещении войск?', 'Кому переместить\nвойска?'),
    ('Отдать приказ\nпересылки?', 'Кому переслать?'),
    ('Отдать приказ\nдипломатии?', 'Кому приказать?'),
)
CARGO_PROMPTS = (
    (0x16bfe, 0x1a810, 0, 'В этой провинции\nнет золота'),
    (0x16c12, 0x1753e, 1, 'Куда послать\nпродовольствие?'),
    (0x16ce0, 0x173be, 0, 'Сколько\nзолота?'),
)
TEXTS.extend(dict(ru=text) for order in ORDER_PROMPTS for text in order)
TEXTS.extend(dict(ru=text) for _,_,_,text in CARGO_PROMPTS)
ATTACK_GOLD = 'Недостаточно золота\nдля атаки'
TEXTS.append(dict(ru=ATTACK_GOLD))
NO_GROOM = 'Нет подходящего\nжениха'
TEXTS.append(dict(ru=NO_GROOM))


def allocate(reserve, put, Code, pairs):
    policy_format = reserve(6, 'policy_value_format')
    put(policy_format, b'%-16s\0')
    scout = Code()
    scout.emit('0c020001'); scout.branch('66', 'native')
    # The info menu composes a shared suffix. Scouting has its own complete
    # two-line caption, so pass that table entry instead of the shared buffer.
    scout.emit('2f79000591c20004')
    scout.label('native'); scout.emit('4ef90001a7e8')
    scout_code = scout.finish()
    scout_prompt = reserve(len(scout_code), 'scout_prompt')
    put(scout_prompt, scout_code)
    # The generals caption is a complete sentence. Other personnel actions
    # still append the menu's shared question suffix to their table entries.
    c = Code(); c.emit('0c020002'); c.branch('66','append')
    c.emit('4e75'); c.label('append'); c.emit('4ef900011ade')
    personnel_suffix = reserve(len(c.data), 'personnel_suffix')
    put(personnel_suffix,c.finish())
    short_name = encode(SHORT_ROSTER_NAME, pairs) + b'\0'
    short_address = reserve(len(short_name), 'roster_short_name')
    put(short_address, short_name)
    roster = Code()
    roster.emit('206f0008')  # second printf argument: character name
    for index, name in enumerate(ROSTER_NAMES):
        family, given = name.split()
        family_bytes = encode(family, pairs)
        given_bytes = encode(given[:-1], pairs) + code(given[-1])
        # The native generator can add a separator beside the surname's space.
        patterns = (encode(name, pairs), family_bytes + b' ' + given_bytes,
                    family_bytes + b'  ' + given_bytes)
        for variant, pattern in enumerate(patterns):
            next_pattern = f'name_{index}_{variant}'
            pattern += b'\0'
            offset = 0
            for size, opcode in ((4, '0ca8'), (2, '0c68'), (1, '0c28')):
                while offset + size <= len(pattern):
                    value = pattern[offset:offset+size].hex().zfill(4)
                    roster.emit(opcode+value+f'{offset:04x}')
                    roster.branch('66', next_pattern)
                    offset += size
            roster.branch('60', 'short_name')
            roster.label(next_pattern)
    roster.branch('60', 'draw')
    roster.label('short_name')
    roster.emit('2f7c'+f'{0xc000+short_address:08x}'+'0008')
    roster.label('draw')
    roster.emit('4ef900011034')
    data = roster.finish()
    roster_draw = reserve(len(data), 'roster_draw_name')
    put(roster_draw, data)
    s = Code(); s.emit('74000c430019'); s.branch('66', 'done')
    s.emit('14390007fd59020200033002d040d840')  # cursor row = top + 2*speed
    s.label('done'); s.emit('1d7c00fffffd4e75')
    speed_initial = reserve(len(s.data), 'speed_initial_selection')
    put(speed_initial, s.finish())
    backgrounds = reserve(3 * NAME_COLUMNS * 4, 'nameplate_backgrounds')
    native = reserve(16, 'speech_native_entry')
    put(native, bytes.fromhex('48e73020242f00144ef900012ee8'))
    c = Code()
    c.emit('4e56ff8048e73030246e0010')  # frame, D2/D3/A2/A3; text argument
    c.label('page'); c.emit('47eeff804242')
    c.label('scan'); c.emit('101a'); c.branch('67', 'last')
    c.emit('0c00000a'); c.branch('66', 'copy')
    c.emit('4a42'); c.branch('67', 'newline')
    c.emit('4a12'); c.branch('67', 'last')
    c.emit('4213'); c.branch('61', 'draw')
    # Exactly the native wait-and-restore used for portrait speech. The final
    # page remains visible for the caller's normal acknowledgement or yes/no.
    c.emit('487800024eb900012e7a588f'); c.branch('60', 'page')
    c.label('newline'); c.emit('5242')
    c.label('copy'); c.emit('16c0'); c.branch('60', 'scan')
    c.label('last'); c.emit('4213'); c.branch('61', 'draw')
    c.emit('4cdf0c0c4e5e4e75')
    c.label('draw')
    c.emit('486eff802f2e000c2f2e00084eb9'+f'{0xc000+native:08x}'+'4fef000c4e75')
    data = c.finish(); assert len(data) <= 192
    helper = reserve(len(data), 'speech_pages')
    put(helper, data)
    merchant_names = reserve(len(MERCHANTS)*MERCHANT_STRIDE, 'merchant_captions')
    for index, name in enumerate(MERCHANTS):
        # Sixteen columns between the portrait and the merchant icon column.
        caption = name if len(name)<=16 else name.replace(' ', '\n')
        raw = encode_fragment(caption, pairs) + b'\0'
        assert len(raw) <= MERCHANT_STRIDE
        put(merchant_names+index*MERCHANT_STRIDE, raw)
    order_tables = []
    for stage in zip(*ORDER_PROMPTS):
        strings = [encode_fragment(line,pairs)+b'\0' for line in stage]
        table = reserve(4*len(stage)+sum((len(raw)+1)&~1 for raw in strings),'order_prompts')
        pos = table+4*len(stage)
        for index,raw in enumerate(strings):
            put(table+4*index,struct.pack('>I',0xc000+pos))
            put(pos,raw); pos+=(len(raw)+1)&~1
        order_tables.append(table)
    cargo_hooks = []
    for _,draw_address,mode,line in CARGO_PROMPTS:
        raw = encode_fragment(line,pairs)+b'\0'
        prompt = reserve(len(raw),'cargo_prompt'); put(prompt,raw)
        c = Code(); c.emit('0c02'+f'{mode:04x}'); c.branch('66','draw')
        c.emit('2f7c'+f'{0xc000+prompt:08x}'+'0004')
        c.label('draw'); c.emit('4ef9'+f'{draw_address:08x}')
        hook = reserve(len(c.data),'cargo_draw'); put(hook,c.finish())
        cargo_hooks.append(hook)
    raw = encode_fragment(ATTACK_GOLD,pairs)+b'\0'
    prompt = reserve(len(raw),'attack_gold_text'); put(prompt,raw)
    # The refusal normally appends an order name to its reason. Replace the
    # composition only for reason 2 and the attack label in the live table.
    c = Code(); c.emit('0c3900020005a116'); c.branch('66','append')
    c.emit('202f0004b0b90005930c'); c.branch('66','append')
    c.emit('2f7c'+f'{0xc000+prompt:08x}'+'00044ef900011ac6')
    c.label('append'); c.emit('4ef900011ade')
    attack_gold = reserve(len(c.data),'attack_gold_reason'); put(attack_gold,c.finish())
    groom_text = encode_fragment(NO_GROOM,pairs)+b'\0'
    no_groom = reserve(len(groom_text),'no_groom'); put(no_groom,groom_text)
    # D4 counts available generals. Always inspect the ruler's daughters first.
    # Without a suitor, the original minimum age determines which reason to show.
    c = Code(); c.emit('4a04'); c.branch('66','store')
    c.emit('0c2a00080010'); c.branch('65','next')
    c.emit('4ef900023bfa')
    c.label('next'); c.emit('4ef900023c4c')
    c.label('store'); c.emit('70001003e5484ef900023c46')
    check_daughter = reserve(len(c.data),'marriage_eligibility'); put(check_daughter,c.finish())
    return dict(name_columns=NAME_COLUMNS, speed_initial=speed_initial, backgrounds=backgrounds,
                background_bytes=3*NAME_COLUMNS*4, speech_pages=helper,
                speech_pages_size=len(data), speech_native=native,
                speech_lines=2, speech_page_buffer=128,
                prisoner_frame=[14, 7, 16, 8], prisoner_columns=14,
                roster_draw=roster_draw, policy_format=policy_format,
                policy_columns=16, scout_prompt=scout_prompt, personnel_suffix=personnel_suffix,
                character_card_y=17, action_cost_color=1, merchant_names=merchant_names,
                order_tables=order_tables, cargo_hooks=cargo_hooks, attack_gold=attack_gold,
                no_groom=no_groom, check_daughter=check_daughter)


def patches(data):
    result = [
        (0x17bf8, '6618', '6018'),
        (0x17bfa, '48790003449c6100f30c', '4879'+f'{0xc000+data["no_groom"]:08x}'+'60064e71'),
        (0x17c40, '70001003e548', '4ef9'+f'{0xc000+data["check_daughter"]:08x}'),
        # Character cards must start below both expanded ruler/advisor plates.
        # D2 selects the frame/text row; D4 selects the matching label/icon map.
        (0xcea2, '7401', '7411'),
        (0xcea6, '7409', '7411'),
        (0xceb6, '380348c4', '78024e71'),
        # Every pending action cost uses the native red palette index, even
        # when there are enough action points to pay it.
        (0xeb24, '4878000f', '48780001'),
        (0xeb2a, '4878000e', '48780001'),
        # Policy values have a whole second line before the icon menu.
        (0x4b8d4, '100e0e11', '08080808'),
        (0xf6e2, '000331fe', f'{0xc000+data["policy_format"]:08x}'),
        (0x1c9d2, '4eb90001a7e8', '4eb9'+f'{0xc000+data["scout_prompt"]:08x}'),
        (0x1857c, '4eb900011ade', '4eb9'+f'{0xc000+data["personnel_suffix"]:08x}'),
        # D4 is the merchant ID. Give the measured speech frame the entire
        # caption and bypass the native region-name/suffix concatenation.
        (0xf61c, '4879000331504eb900011ac670001004',
         '70001004c0fc'+f'{MERCHANT_STRIDE:04x}'+'0680'+f'{0xc000+data["merchant_names"]:08x}'+'6020'),
        (0xf65c, '4fef0014', '4fef000c'),
        # D2 indexes the four orders. Pass complete sentences directly to
        # the original speech and map selectors, retaining their other args.
        (0x16e56, '207c00058692', '207c'+f'{0xc000+data["order_tables"][0]:08x}'),
        (0x16e5c, '2f3000004eb900011ac6', '2070000060104e714e71'),
        (0x16e7e, '487900059ec8', '2f084e714e71'),
        (0x16e92, '4fef0014', '4fef000c'),
        (0x168e4, '487900034058', '600a4e714e71'),
        (0x168f6, '207c00058692', '207c'+f'{0xc000+data["order_tables"][1]:08x}'),
        (0x16900, '4eb900011ade', '60164e714e71'),
        (0x1691e, '4fef0010', '4fef0004'),
        (0x16a4a, '4eb900017460', '4eb900017436'),
        (0x16dca, '4eb900017460', '4eb900017436'),
        (0xd35a, '4eb900011ade', '4eb9'+f'{0xc000+data["attack_gold"]:08x}'),
        # Alliance expiry is already identified by the advisor and country.
        # Start an empty composition instead of prepending the ruler's name.
        (0x12408, '2f2a00164eb90001a63a', '423900059ec84e714e71'),
        (0xb01e, '4eb900011034', '4eb9'+f'{0xc000+data["roster_draw"]:08x}'),
        # This prompt is a complete question; do not append generic "Хорошо?".
        (0x21b24, '00017460', '00017436'),
        (0x2621a, '4eb900017460', '4eb900017436'),  # exit confirmation
        # Speed selection: update a complete ten-column second line inside
        # the compact speech frame, away from the arrow menu at column 25.
        (0xf730, '48780012', '48780008'),
        (0xf744, '000578d8', '000598e2'),
        (0xf74e, '00033222', '000345d4'),
        (0xf8e2, '42021d7c00fffffd', '4eb9'+f'{0xc000+data["speed_initial"]:08x}'+'4e71'),
        (0x6ee0, '48e73020242f0014', '4ef9'+f'{0xc000+data["speech_pages"]:08x}'+'4e71'),
        # Grow local two-row tilemap and all save/copy/restore dimensions.
        (0x7256, '49eeffd8', '49eeffc8'),
        (0x73dc, '4cee3c1cffbc', '4cee3c1cffac'),
        (0x71da, '4878000c', '48780010'),  # icon + all fourteen text columns
        (0x732a, '720a', '720e'), (0x7334, '700a', '700e'),
        (0x734e, '48780014', '4878001c'),
        (0x7376, '41e80014', '41e8001c'),
        # Three name pools, after date/price (0..11), before speech (58..103).
        # The footer no longer includes a country: 18 cells cover a two-digit
        # province number, colon and 14-cell name. Reclaim its old 32..39 slots
        # for the advisor. The third portrait replaces the footer and retains
        # the original intentional sharing with that hidden panel.
        (0x489de, '0016001f000c001500200029', '001a0027000c001900280035'),
        (0xec4a, '48780020', '48780028'),
        # Descriptor 4 is 16x8: full Russian choices plus a blank margin.
        # Drawing, background restore and selection use matching dimensions.
        (0x2398a, '48780008', '48780004'),
        (0x23992, '48780016', '4878000e'),
        (0x239ac, '48780017', '4878000f'),
        (0x239ba, '48780017', '4878000f'),
        (0x239f6, '48780006', '4878000e'),
        (0x239fe, '48780017', '4878000f'),
        # Draw the full goods name at the left margin of the second speech line.
        (0x1a562, '4878000e', '48780008'),
        (0x1a91e, '4878000e', '48780008'),
        # Both callers skipped the original leading newline. The translated
        # field starts with a Cyrillic pair, so +1 entered its second byte.
        (0x120a2, '00057f7c', '00057f7b'),
        (0x120dc, '00057f7c', '00057f7b'),
    ]
    for (site,native,_,_),hook in zip(CARGO_PROMPTS,data['cargo_hooks']):
        result.append((site,'4eb9'+f'{native:08x}','4eb9'+f'{0xc000+hook:08x}'))
    for offset in (0x7200, 0x7288, 0x7356):
        result.append((offset, 'c0fc0028', 'c0fc0038'))
    for offset in (0x7206, 0x728e, 0x735c):
        result.append((offset, '0005d834', struct.pack('>I', 0xc000+data['backgrounds']).hex()))
    for offset in (0x7212, 0x729a, 0x73c4):
        result.append((offset, '4878000a', '4878000e'))
    return [('SMAIN.PRG;1', off, old, new) for off, old, new in result] + [
        # Battle questions/reports: centered 24-column frame, 22 inside.
        ('HEX.PRG;1', 0xf90, '48780012', '48780018'),
        ('HEX.PRG;1', 0xf98, '48780007', '48780004'),
        ('HEX.PRG;1', 0xfb2, '48780008', '48780005'),
        ('HEX.PRG;1', 0xfbc, '48780008', '48780005'),
    ]


def apply(image, source, files, data):
    for file, off, old, new in patches(data):
        a = files[file]['lba'] * 2048 + off
        before, after = bytes.fromhex(old), bytes.fromhex(new)
        assert len(before) == len(after) and source[a:a+len(before)] == before, hex(off)
        image[a:a+len(after)] = after
