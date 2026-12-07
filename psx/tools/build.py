"""Build the Russian PlayStation disc using the project's Sega CD translation."""
import argparse
import hashlib
import os
import shutil
import struct
import sys
import uuid
from contextlib import ExitStack
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import BASE, CODES, COUNT, NARROW, SEGA, WIDE, c_string, read_json, translated_rows, write_json
from letters import Letters
from sources import display_text
from localize import TextBank, install_biographies
from bulk import install_texts
from catalog import install_layout, install_directory
from graphics import SHEETS, apply_graphics
from literals import install as install_literals
from title import localize_title, localize_alternate, localize_publisher_still
from cinematics import install as install_frames, read_captions
import names
import keyboard
import voices
import save_title
import speech
import calendar_hud
import legacy_saves
import province_hud
import questions
import campaign_phrases
import campaign_windows
import panel_plaques
import troops
from analyze import biographies, sega_programs
from disc import BUILD, EXE, SECTOR, inventory, load_disc, payload, replace_file

# Pairs are PS1 file offset and source string offset inside Sega CD INIT.PRG.
MENU = {
    0x52EC: 0x4E98, 0x52D8: 0x4E86, 0x52C8: 0x4E76, 0x5300: 0x4EB0,
    0x5190: 0x4CDC, 0x519C: 0x4D44, 0x51B4: 0x4D2C, 0x51E8: 0x4D00,
    0x51F8: 0x4CF0, 0x5208: 0x4DC6, 0x525C: 0x4E22, 0x5288: 0x4E00,
}
SCENARIOS = [(0x5178, 0x4CB6), (0x516C, 0x4CAA), (0x5154, 0x4C96),
             (0x5148, 0x4C8A), (0x5138, 0x4C7C)]
ALPHABET = "".join(chr(i) for i in range(ord("А"), ord("я")+1)) + "Ёё"


def build_exe(original, extra_data=None):
    rows = list(translated_rows())
    programs = sega_programs()
    source = {int(row["offset"], 16): row for _, row in rows if row["file"] == "INIT.PRG;1"}
    letters = Letters(original)
    encode = letters.encode
    exe = bytearray(original)
    entries = biographies(original, programs["INIT.PRG;1"], rows)
    bank = TextBank(exe, original, entries)

    edits = []
    for offset, sega_offset in MENU.items():
        src = source[sega_offset]
        old = c_string(original, offset)
        if old != src["ja"].encode("cp932"):
            raise ValueError(f"Menu source mismatch at {offset:#x}")
        ru = (" " if old.startswith(b" ") else "") + display_text(src["ru"])
        new = encode(ru)
        if len(new) > len(old):
            raise ValueError(f"Menu string exceeds slot at {offset:#x}")
        exe[offset:offset+len(old)] = new.ljust(len(old), b"\0")
        edits.append({"ps1": hex(offset), "sega_init": hex(sega_offset), "ru": ru})

    # All five names share one read-only pool and a five-pointer menu table.
    # Repack the pool because the two shortest Japanese names grow in Russian.
    start, end = 0x5138, 0x5190
    table = 0xBC13C
    body = bytearray()
    for n, (old_offset, sega_offset) in enumerate(SCENARIOS, start=1):
        src = source[sega_offset]
        old = c_string(original, old_offset).decode("cp932")
        if not src["ja"].startswith("･") or old != f"{n}." + src["ja"][1:]:
            raise ValueError(f"Scenario {n} source mismatch")
        ptr = table + (n-1)*4
        if struct.unpack_from("<I", original, ptr)[0] != BASE + old_offset:
            raise ValueError("Unexpected scenario pointer")
        offset = start + len(body)
        ru = display_text(src["ru"])
        body.extend(encode(ru) + b"\0")
        struct.pack_into("<I", exe, ptr, BASE + offset)
        edits.append({"ps1": hex(old_offset), "new_ps1": hex(offset), "sega_init": hex(sega_offset), "ru": ru})
    if len(body) > end-start:
        raise ValueError("Scenario labels exceed their original pool")
    exe[start:end] = body.ljust(end-start, b"\0")

    # Origin, frame width, text origin and selection width in 8-pixel cells.
    # Move the left edge three cells left while keeping the right edge fixed.
    for off, before, after in (
        (0x709FC, 13, 10), (0x70A04, 16, 19), (0x70A20, 14, 11),
        (0x70A24, 14, 11), (0x70A6C, 14, 11),
        (0x6FA7C, 14, 11), (0x6FA80, 14, 11), (0x6FA94, 13, 10),
        (0x6FA9C, 17, 20), (0x6FAE4, 14, 11), (0x6FAF4, 15, 18),
    ):
        instruction = struct.unpack_from("<I", original, off)[0]
        if instruction >> 21 != 0x120 or instruction & 0xFFFF != before:
            raise ValueError(f"Unexpected menu dimension at {off:#x}")
        struct.pack_into("<H", exe, off, after)
    # The original main menu used its x coordinate as its width (both 14).
    if original[0x70A78:0x70A7C] != bytes.fromhex("21308000"):
        raise ValueError("Unexpected main menu width instruction")
    struct.pack_into("<I", exe, 0x70A78, 0x24060011)  # 17 selection cells
    supplements = {int(r['offset'],16):(r['ja'],r['ru']) for r in
                   read_json(Path(__file__).resolve().parents[1]/"translation/ps1-text.json")}
    reserved = set(MENU)|dict(SCENARIOS).keys()|troops.original_offsets(original)|{0xc1aac,0xc1ba8}
    bulk = install_texts(exe, original, bank, letters, rows, programs, reserved, supplements)
    if bulk['pending']:
        raise ValueError(f"Uninstalled translated strings: {bulk['pending']}")
    bulk['texts'].extend(install_literals(exe,original,bank,letters))
    terms,bulk['terminology'] = troops.install(exe,original,bank,letters,rows)
    bulk['texts'].extend(terms)
    bulk['composed_phrases']=campaign_phrases.install(exe,original,bank,letters)
    install_layout(exe)
    bio_records = install_biographies(exe, bank, letters, entries)
    install_directory(exe,bank,letters,bulk['records'],bio_records)
    names.prepare(letters)
    aliases=province_hud.prepare(exe,bank,letters,bulk['records'])
    free_title_area=save_title.install(exe,original)
    bulk['question_layout'],save_area=questions.install(exe,original,free_title_area,letters)
    bulk['texts'].append(dict(offset='0xc1aac',destination=bulk['question_layout']['price_heading'],text='Цена в золоте: '))
    font_info = letters.install(exe, bank.reserve)
    bulk['keyboard']=keyboard.install(exe,original,bank,letters,font_info)
    bulk['generated_names']=names.install(exe,bank,letters,font_info,bulk['keyboard'])
    voices.install_routing(exe,bank)
    bulk['portrait_dialogue']=speech.install(exe,bank,font_info)
    bulk['province_hud']=province_hud.install(exe,original,bank,aliases,int(bulk['portrait_dialogue']['line_reader'],16))
    calendar_hud.install(exe,original,bank,letters)
    bulk['legacy_saves']=legacy_saves.install(exe,original,bank,bulk['records'],save_area)
    campaign_windows.install(exe)
    panel_plaques.install(exe,original,bulk['texts'])
    return exe, edits, letters.pairs, {"biographies": bio_records, "font": font_info, "free_pool": bank.available(), **bulk}


def bps_number(value):
    result = bytearray()
    while value >= 128:
        result.append(value & 127)
        value = (value >> 7) - 1
    result.append(value | 128)
    return result


def bps_patch(original, result, changed):
    patch = bytearray(b"BPS1") + bps_number(len(original)) + bps_number(len(result)) + bps_number(0)
    position = 0
    for sector in changed:
        begin = sector * SECTOR
        if begin > position:
            patch.extend(bps_number((begin-position-1) << 2))  # SourceRead
        patch.extend(bps_number(((SECTOR-1) << 2) | 1))  # TargetRead
        patch.extend(result[begin:begin+SECTOR])
        position = begin + SECTOR
    if position < len(original):
        patch.extend(bps_number((len(original)-position-1) << 2))
    patch.extend(struct.pack("<II", zlib.crc32(original), zlib.crc32(result)))
    patch.extend(struct.pack("<I", zlib.crc32(patch)))
    return patch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cue", type=Path)
    args = parser.parse_args()
    data, audio = load_disc(args.cue)
    files = inventory(data)
    original = payload(data, *files[EXE])
    exe, edits, glyphs, details = build_exe(original)
    result, changed, details['voices'] = voices.install(data,files,original,exe)
    result, executable_sectors = replace_file(result, files[EXE][0], original, exe)
    changed.extend(executable_sectors)
    if payload(result, *files[EXE]) != exe:
        raise ValueError("Executable read-back failed")
    sheets = {name:payload(data,*files[name]) for name in SHEETS}
    graphics,details['graphics'] = apply_graphics(sheets)
    sheets['GRP/TITLE.BIN']=payload(data,*files['GRP/TITLE.BIN'])
    graphics['GRP/TITLE.BIN']=localize_title(sheets['GRP/TITLE.BIN'])
    sheets['GRP/OPEN.BIN']=payload(data,*files['GRP/OPEN.BIN'])
    graphics['GRP/OPEN.BIN']=localize_alternate(sheets['GRP/OPEN.BIN'])
    sheets['GRP/1998END.BIN']=payload(data,*files['GRP/1998END.BIN'])
    graphics['GRP/1998END.BIN']=localize_publisher_still(sheets['GRP/1998END.BIN'])
    for name,pixels in graphics.items():
        result,sectors = replace_file(result,files[name][0],sheets[name],pixels)
        if payload(result,*files[name]) != pixels:
            raise ValueError(f"Texture sheet read-back failed for {name}")
        changed.extend(sectors)
    details['movie_captions']={}
    for name,frames in read_captions().items():
        old=payload(data,*files[name])
        new=install_frames(old,frames)
        result,sectors=replace_file(result,files[name][0],old,new)
        if payload(result,*files[name])!=new:
            raise ValueError(f'Movie read-back failed for {name}')
        details['movie_captions'][name]=len(frames)
        changed.extend(sectors)
    changed.sort()
    out = BUILD / "ru"
    out.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        # Published files must inherit the same access as the game directory.
        stage = BUILD / ('publish-'+uuid.uuid4().hex)
        stage.mkdir()
        cleanup.callback(shutil.rmtree,stage)
        (stage/"track1.bin").write_bytes(result)
        shutil.copyfile(audio, stage/"track2.bin")
        (stage/"Genchou-Hishi-RU.cue").write_text(
            'FILE "track1.bin" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n'
            'FILE "track2.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n', encoding="ascii")
        (stage/"Genchou-Hishi-RU.bps").write_bytes(bps_patch(data, result, changed))
        write_json(stage/"manifest.json", {"track1_sha1": hashlib.sha1(result).hexdigest(),
                   "changed_sectors": changed, "strings": edits, "glyph_pairs": glyphs, **details})
        # A running emulator may hold either BIN open on Windows. Keep its
        # files valid and publish the new CUE only after both tracks exist.
        track = "track1.bin"
        try:
            os.replace(stage/track, out/track)
        except PermissionError:
            for candidate in ('track1-ru.bin','track1-ru-next.bin',f"track1-{hashlib.sha1(result).hexdigest()[:12]}.bin"):
                try:
                    os.replace(stage/"track1.bin",out/candidate)
                    track=candidate
                    break
                except PermissionError:
                    if (out/candidate).is_file() and hashlib.sha1((out/candidate).read_bytes()).digest()==hashlib.sha1(result).digest():
                        track=candidate
                        break
            else:
                raise
            cue = stage/"Genchou-Hishi-RU.cue"
            cue.write_text(cue.read_text("ascii").replace('"track1.bin"', f'"{track}"'),"ascii")
        try:
            os.replace(stage/"track2.bin",out/"track2.bin")
        except PermissionError:
            if not (out/"track2.bin").is_file() or (out/"track2.bin").read_bytes() != (stage/"track2.bin").read_bytes():
                raise
        for name in ("manifest.json","Genchou-Hishi-RU.bps","Genchou-Hishi-RU.cue"):
            os.replace(stage/name,out/name)
    print(f"{len(edits)+len(details['texts'])} menu/dialogue strings, {len(details['records'])} name fields, "
          f"{len(details['biographies'])} biographies, {len(changed)} changed sectors. {out}")


if __name__ == "__main__":
    main()
