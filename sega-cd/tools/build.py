"""Experimental, size-preserving SEGA CD patch. Source images remain local."""
from pathlib import Path
import hashlib, json, struct, re, sys, os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from apply_buttons import apply as apply_buttons

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
from build_edition import modules, output_dir, read_edition
edition = read_edition()
cards, options = modules(edition)
OUT = output_dir(edition)
OUT.mkdir(exist_ok=True)
inventory = json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))
source = (ROOT/'disc'/inventory['image']).read_bytes()
assert hashlib.sha256(source).hexdigest() == inventory['sha256']
image = bytearray(source)
files = {f['path']: f for f in inventory['files']}
def payload(name):
    f = files[name]
    return source[f['lba']*2048:f['lba']*2048+f['size']]

# SMAIN loads at C000: the renderer at file 4A1C searches the sorted
# Shift-JIS table at CPU 53690 and reads four 1bpp tiles at CPU 43490.
main = bytearray(payload('SMAIN.PRG;1'))
assert main[0x4a34:0x4a3a] == bytes.fromhex('263c00043490')
assert main[0x49fc:0x4a02] == bytes.fromhex('207c00053690')
FONT, TABLE, COUNT = 0x37490, 0x47690, 2064
codes = list(struct.unpack('>'+str(COUNT)+'H', main[TABLE:TABLE+COUNT*2]))
assert codes == sorted(set(codes))
# Conservative static exclusion: candidate codes must not occur anywhere in
# retained executable/overlay bytes outside replaced text and the font tables. This is not
# a proof for dynamically assembled text or resource banks; emulator QA remains required.
alphabet = ''.join(chr(ord('А')+n) for n in range(64))+'Ёё'
font_path = ROOT/'assets'/'cyrillic-8x16.bin'
font = font_path.read_bytes()
assert len(font)==66*16
reuse = json.loads((ROOT/'analysis/mega-drive-reuse.json').read_text('utf8'))
assert hashlib.sha256(font).hexdigest()==reuse['fonts']['regular']['sha256'], 'Mega Drive font provenance mismatch'
md_reference=json.loads((ROOT/'translation/mega-drive-reference.json').read_text('utf8'))
translations = json.loads((ROOT/'translation/interface.json').read_text('utf8'))
translations.extend(json.loads((ROOT/'translation/harem-screen.json').read_text('utf8')))
translations.extend(json.loads((ROOT/'translation/harem-ui.json').read_text('utf8')))
translations.extend(json.loads((ROOT/'translation/gameplay-dialogue.json').read_text('utf8')))
# Do not reserve Japanese glyphs solely referenced by text slots that are
# replaced in this very build. Keep every byte of other text/code in the scan.
search_parts=[]
for name in files:
    if not name.endswith('.PRG;1'): continue
    part=bytearray(payload(name))
    for entry in translations:
        if entry['file']!=name: continue
        offset=int(entry['offset'],16)
        original=entry['ja'].encode('shift_jis')+b'\0'+bytes(entry.get('original_padding_bytes',0))
        assert part[offset:offset+len(original)]==original, entry
        part[offset:offset+len(original)]=bytes(len(original))
    if name=='SMAIN.PRG;1':
        part[0x36490:TABLE+COUNT*2]=bytes(TABLE+COUNT*2-0x36490)
    search_parts.append(part)
# Relocated strings are dead only when every aligned absolute reference,
# including references into their suffixes, is in the reviewed redirect list.
# Reclaim their Japanese glyphs too; long-lived child data needs resident RAM.
from collections import defaultdict
relocated = json.loads((ROOT/'translation/relocated-text.json').read_text('utf8'))
address_refs=defaultdict(set)
for name in files:
    if not name.endswith('.PRG;1'):continue
    part=payload(name)
    for off in range(0,len(part)-3,2):
        # Font pixels and glyph codes are not address references. Exclude
        # the same native font span as the glyph-usage scan above.
        if name=='SMAIN.PRG;1' and 0x36490<=off<TABLE+COUNT*2: continue
        address_refs[int.from_bytes(part[off:off+4],'big')].add((name,off))
reclaimed_text=[]
for entry in relocated:
    load=0xc000 if entry['file']=='SMAIN.PRG;1' else 0x66000
    off=int(entry['offset'],16);size=len(entry['ja'].encode('shift_jis'))+1
    known={(ref['file'],int(ref['offset'],16)) for ref in entry['references']}
    actual={ref for value in range(load+off,load+off+size-1)
            for ref in address_refs.get(value,()) if load==0xc000 or ref[0]==entry['file']}
    if actual<=known:reclaimed_text.append((entry['file'],off,size))
for name,part in zip((n for n in files if n.endswith('.PRG;1')),search_parts):
    for owner,off,size in reclaimed_text:
        if owner==name:part[off:off+size]=bytes(size)
search=b''.join(search_parts)
unused=[code for code in codes if code>=0x889f and code.to_bytes(2,'big') not in search]
assert len(unused)>=len(alphabet)
for entry in translations:
    if 'md_key' in entry:
        assert entry['ru']==md_reference[entry['md_section']][entry['md_key']], entry
letter_rows = {ch:font[n*16:(n+1)*16] for n,ch in enumerate(alphabet)}
letter_rows[' '] = bytes(16)
# Reuse the original half-width punctuation/digits. Native table indices are
# defined by the ASCII branch at SMAIN 4B96..4C7C, not by Unicode values.
for ch in ',?!.:;()0123456789/CIVX-+':
    value=ord(ch)
    delta = 0xc0 if 0x21<=value<=0x27 else 0xd9 if 0x28<=value<=0x2b else 0xbc if ch==',' else 0xaf if 0x3a<=value<=0x3f else 0xd1 if ch in 'CIVX' else 0xd8
    index = (value+delta)&255
    letter_rows[ch] = bytes(main[0x36490+index*16:0x36490+(index+1)*16])
from font_symbols import ROWS as SYMBOL_ROWS
letter_rows.update(SYMBOL_ROWS)
# Digits, slash and spaces already have the same native half-width pixels.
# Two native bytes occupy the same 16px as a paired glyph, without consuming
# another Japanese font slot. Keep Cyrillic pairs on the imported font.
from text_encoding import NATIVE, pieces, encode, encode_fragment, decimal_tokens, stream_tokens, stream_pieces, encode_stream
native_pair = lambda pair: all(ch in NATIVE for ch in pair)
prompt = json.loads((ROOT/'translation/start-menu-prompt.json').read_text('utf8'))
relocated = json.loads((ROOT/'translation/relocated-text.json').read_text('utf8'))
from chronicle_tables import TEXTS as CHRONICLE_TEXTS, apply as apply_chronicle_tables
from battle_text import TEXTS as BATTLE_TEXTS, apply as apply_battle_text
from dialogue_layout import TEXTS as DIALOGUE_LAYOUT_TEXTS
pairs = []
from women_traits import texts as women_trait_texts, apply as apply_women_traits
HAREM_OPTIONS_TEXTS = options.TEXTS if options else []
from recruitment_text import TEXTS as RECRUITMENT_TEXTS, apply as apply_recruitment_text
from save_summary import TEXTS as SAVE_SUMMARY_TEXTS, apply as apply_save_summary
from children_limit import TEXTS as CHILDREN_TEXTS, apply as apply_children_limit
from campaign_text import TEXTS as CAMPAIGN_TEXTS, apply as apply_campaign_text
for entry in translations + [prompt] + relocated + CHRONICLE_TEXTS + BATTLE_TEXTS + DIALOGUE_LAYOUT_TEXTS + HAREM_OPTIONS_TEXTS + RECRUITMENT_TEXTS + SAVE_SUMMARY_TEXTS + CHILDREN_TEXTS + CAMPAIGN_TEXTS + [{'ru':t} for t in women_trait_texts()]:
    # A fragment followed by another sentence may end with an internal stop.
    # Biography cards are catalogue prose, separate from the dialogue.
    if entry.get('kind') != 'biography' and not entry.get('continues_dialogue'):
        assert not re.search(r'(?<!\.)\.\s*\Z', entry['ru']), ('Final full stop', entry)
    formatted=entry.get('native_decimal_format',False)
    if entry.get('native_stream'):
        oldstream=re.sub(r'\x1b[KH]','',entry['ja'])
        assert stream_tokens(oldstream)==stream_tokens(entry['ru']),entry
    elif formatted:
        # Decimal field widths are layout, not arguments. Keep the exact
        # number/type of substitutions while allowing compact slot numbers.
        assert len(decimal_tokens(entry['ja']))==len(decimal_tokens(entry['ru'])),entry
    else: assert '%' not in entry['ru']
    if 'max_lines' in entry:
        assert len(entry['ru'].split('\n'))<=entry['max_lines'], entry
    if entry.get('kind')=='scenario_title':
        from selection_layout import SCENARIO_FRAME
        assert '\n' not in entry['ru'] and len(entry['ru'])<=SCENARIO_FRAME[2]-2, entry
    elif 'max_columns' in entry:
        assert all((len(line)+1)//2*2<=entry['max_columns'] for line in entry['ru'].split('\n')), entry
    for kind,value in (stream_pieces(entry['ru']) if entry.get('native_stream') else pieces(entry['ru'],formatted)):
        if kind=='pair':
            assert all(ch in letter_rows for ch in value),value
            if value not in pairs:pairs.append(value)
from generated_names_data import required_pairs
for pair in required_pairs():
    if not native_pair(pair) and pair not in pairs:pairs.append(pair)
from scenario_families import catalogue_texts
for text in catalogue_texts():
    for kind,value in pieces(text):
        if kind=='pair' and value not in pairs:
            assert all(ch in letter_rows for ch in value), value
            pairs.append(value)
from text_compositor import install
compositor, pair_codes = install(main, codes, unused, pairs, letter_rows, prompt['ru'], relocated, options)
from battle_overlay import prepare as prepare_battle_overlay, apply as apply_battle_overlay
battle_overlay = prepare_battle_overlay(compositor)
replaced = []

def encode_text(text, formatted=False):
    return encode(text,pair_codes,formatted)
start = files['SMAIN.PRG;1']['lba']*2048
image[start:start+len(main)] = main
from relocated_text import apply as apply_relocated_text
apply_relocated_text(image, source, files, compositor['relocated_texts'])
apply_chronicle_tables(image,source,files,compositor['chronicle_tables'])
from world_transition import apply as apply_world_transition
apply_world_transition(image,source,files)
applied = []
from biography_bank import offsets as biography_offsets, apply as apply_biographies
bio_offsets = set(biography_offsets(source, files))
for entry in translations:
    f = files[entry['file']]
    original = payload(entry['file'])
    old = entry['ja'].encode('shift_jis')
    padding=entry.get('original_padding_bytes',0)
    if padding:
        position=int(entry['offset'],16)
        if entry['file']=='INIT.PRG;1':
            assert 0x15232<=position<0x16ce6 and (position-0x15232)%20==0
            limit=entry.get('name_capacity',10);assert limit in (10,14)
            assert padding==limit-len(old)>0
            assert original[position:position+limit+1]==old+bytes(limit+1-len(old))
            assert original[position:position+14]==old+bytes(14-len(old)), entry
        else:
            from scenario_names import valid_offset, valid_country_offset, valid_province_offset
            country=entry.get('kind')=='scenario_country'
            limit=16 if country else 14
            assert entry['file']=='SMAIN.PRG;1' and (valid_country_offset(position) if country else valid_province_offset(position) if entry.get('kind')=='province' else valid_offset(position))
            assert padding==limit-len(old)>0 and len(entry['ru'])<=limit
            assert original[position:position+limit+1]==old+bytes(limit+1-len(old)),entry
        old+=bytes(padding)
    if entry.get('kind')=='scenario_title':
        new = encode_fragment(entry['ru'],pair_codes)
    else:
        new = encode_stream(entry['ru'],pair_codes) if entry.get('native_stream') else encode_text(entry['ru'],entry.get('native_decimal_format',False))
    controls = re.findall(b'\x1b(.)',old)
    if entry.get('native_prefix'):
        prefix=bytes.fromhex(entry['native_prefix'])
        assert prefix==b'\x1bB2' and old.startswith(prefix) and controls.count(b'B')==1, entry
        new=prefix+new
        controls.remove(b'B')
    if entry.get('native_stream'):
        assert re.findall(rb'\x1b[CB][0-9A-F]',old)==re.findall(rb'\x1b[CB][0-9A-F]',new),entry
        controls=[code for code in controls if code not in (b'C',b'B')]
    assert all(code in (b'K',b'H',b'W') for code in controls), entry
    if b'W' in controls:
        assert old.endswith(b'\x1bW') and controls.count(b'W')==1, entry
        new += b'\x1bW'  # Preserve the original wait command, not just its text.
    offset = int(entry['offset'],16)
    assert original[offset:offset+len(old)+1] == old+b'\0', entry
    is_bio = entry['file']=='INIT.PRG;1' and offset in bio_offsets
    assert is_bio or len(new)<=len(old), (entry,len(new),len(old))
    address = f['lba']*2048+offset
    if not is_bio:
        image[address:address+len(old)+1] = new+bytes(len(old)+1-len(new))
    applied.append(dict(**entry, original_bytes=len(old), translated_bytes=len(new)))
from relocated_text import copy_overlay_text
copy_overlay_text(image,files,compositor['relocated_texts'],applied)
biography_bank=apply_biographies(image,source,files,applied,encode_text)
from catalog_index import apply as apply_catalog_index
catalog_index=apply_catalog_index(image,source,files,applied,compositor['relocated_texts'])
women_traits=apply_women_traits(image,source,files,biography_bank,catalog_index['wives']['order'],encode_text)
from menu_frame import apply as apply_menu_frame
menu_frame=apply_menu_frame(image,source,files,compositor['start_prompt']['offset'])
from opening_text import apply as apply_opening
opening_text=apply_opening(image,source,files)
from ending_graphics import apply as apply_ending_graphics
ending_graphics=apply_ending_graphics(image,source,files)
from title_graphics import apply as apply_title_graphics
title_graphics=apply_title_graphics(image,source,files)
buttons=apply_buttons(image,source,files)
from map_colors import patches as map_color_patches
for offset, pixels in map_color_patches(source, files['GH2GRP.DAT;1']['lba'] * 2048):
    image[offset:offset+len(pixels)] = pixels
assert len(image)==len(source)
# Encode and replay standard IPS. No source file is included in the patch.
from catalog_graphics import apply as apply_catalog_graphics
catalog_graphics=apply_catalog_graphics(image,source,files)
from music_titles import apply as apply_music_titles
apply_music_titles(image,source,files,compositor['music_titles'])
from catalog_list import apply as apply_catalog_list
apply_catalog_list(image,source,files,compositor['catalog_list'])

from dialogue_buffers import apply as apply_dialogue_buffers
dialogue_buffers=apply_dialogue_buffers(image,source,files)
apply_battle_text(image,source,files,compositor['battle_text'])
from dialogue_layout import apply as apply_dialogue_layout
apply_dialogue_layout(image,source,files,compositor['dialogue_layout'])
from bottom_nameplate import apply as apply_bottom_nameplate
apply_bottom_nameplate(image,files,compositor['bottom_nameplate'])
from tactical_input import apply as apply_tactical_input
apply_tactical_input(image,source,files,compositor['tactical_input'])
from attack_speed import apply as apply_attack_speed
apply_attack_speed(image,source,files,compositor['attack_speed'])
from cd_music import apply as apply_cd_music
apply_cd_music(image,source,files,compositor['cd_music'])
from portrait_cache import apply as apply_portrait_cache
apply_portrait_cache(image,source,files,compositor['portrait_cache'])
apply_recruitment_text(image,source,files,compositor['recruitment_text'])
apply_save_summary(image,source,files,compositor['save_summary'])
apply_campaign_text(image,source,files,compositor['campaign_text'])
from selection_layout import apply as apply_selection_layout
apply_selection_layout(image,source,files,compositor['selection_layout'])
from mouse_menu import patches as mouse_patches
mouse_changes, mouse_sizes = mouse_patches(files, battle_overlay['mouse_attack'])
for pos, old, new in mouse_changes:
    assert len(old) == len(new) and image[pos:pos+len(old)] == old, hex(pos)
    image[pos:pos+len(new)] = new
apply_children_limit(image,source,files,compositor['children_limit'])
from scenario_courts import apply as apply_scenario_courts
scenario_courts=apply_scenario_courts(image,source,files,women_traits,compositor['children_limit'],
    encode=encode_text, catalogue=catalog_index, biography_bank=biography_bank)
apply_battle_overlay(image,source,files,compositor,battle_overlay)

if options:
    options.apply(image,source,files,compositor['harem_options'])
from map_labels import apply as apply_map_labels
apply_map_labels(image,source,files,compositor['map_labels'])
harem_success=cards.apply(image,source,files,resized_files={
    battle_overlay['file']:battle_overlay['size'],'INIT.PRG;1':compositor['selection_layout']['init_size'],**mouse_sizes})
if edition == 'boosty':
    cards.check_release(harem_success)

# A full set of streamed scenes can grow past the 24-bit IPS address space.
wide_patch = len(image) > 1 << 24
address_bytes = 4 if wide_patch else 3
patch_end = b'EEOF' if wide_patch else b'EOF'
patch = bytearray(b'IPS32' if wide_patch else b'PATCH')
pos = 0
while pos<len(image):
    if pos<len(source) and source[pos]==image[pos]: pos+=1; continue
    start=pos
    while pos<len(image) and (pos>=len(source) or source[pos]!=image[pos]) and pos-start<65535: pos+=1
    if start == int.from_bytes(patch_end,'big'):
        start -= 1  # include the preceding byte to avoid the reserved end marker
        pos = min(pos, start + 65535)
    patch += start.to_bytes(address_bytes,'big')+(pos-start).to_bytes(2,'big')+image[start:pos]
patch += patch_end
replayed=bytearray(source);pos=5
while patch[pos:pos+address_bytes]!=patch_end:
    address=int.from_bytes(patch[pos:pos+address_bytes],'big');pos+=address_bytes
    size=int.from_bytes(patch[pos:pos+2],'big');pos+=2
    replayed[address:address+size]=patch[pos:pos+size];pos+=size
assert replayed==image
stem='genchou-hishi-ru-experimental'
(OUT/(stem+'.iso')).write_bytes(image)
(OUT/(stem+('.ips32' if wide_patch else '.ips'))).write_bytes(patch)
report=dict(edition=edition,scenario_courts=scenario_courts,battle_overlay=battle_overlay,harem_success=harem_success,version='0.0.5-experimental', source_sha256=inventory['sha256'],
            iso_sha256=hashlib.sha256(image).hexdigest(), ips_sha256=hashlib.sha256(patch).hexdigest(),
            iso_size=len(image), audio_tracks_modified=0, applied=applied, glyph_replacements=replaced,
            translated_field_count=len(applied)+len(relocated),
            paired_glyphs={pair:code.hex() for pair,code in pair_codes.items()},buttons=buttons,
            text_compositor=compositor, biography_bank=biography_bank, women_traits=women_traits, dialogue_buffers=dialogue_buffers, catalog_graphics=catalog_graphics, catalog_index=catalog_index, menu_frame=menu_frame, opening_text=opening_text, ending_graphics=ending_graphics, title_graphics=title_graphics,
            limitations=['8px glyphs packed in native 16px cells; UI width must be checked.',
                         'Compositor and font data occupy statically unused glyph cells; dynamic/resource usage not proven.',
                         'Partial interface and harem dialogue translation.'])
(OUT/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(f'PASS: IPS replay, expanded ISO {len(source)} -> {len(image)}, {len(applied)+len(relocated)} fields ({len(relocated)} relocated), 66 source Cyrillic glyphs, {len(pairs)} pairs; CDDA unchanged')

from package_disc import package, sync_dub_image
build_packages = os.getenv('GH2_SKIP_PACKAGES') != '1'
if build_packages:
    package('japanese-audio', OUT)
if build_packages and all((ROOT/f'build/audio-ru/track{n:02}-ru.wav').is_file() for n in (*range(2,80),90)):
    package('dub', OUT)
elif edition == 'classic':
    sync_dub_image(OUT/(stem+'.iso'), report['iso_sha256'])
if build_packages:
    for old_name in ('genchou-hishi-ru-experimental.cue','genchou-hishi-ru-dub.cue'):
        old=OUT/old_name
        if old.exists(): old.replace(OUT/(old_name+'.disabled'))
