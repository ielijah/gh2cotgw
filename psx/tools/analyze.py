"""Compare SLPS-01579 with the Japanese disc and the active Russian Sega CD sources."""
import argparse
import hashlib
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from disc import BUILD, EXE, PSX, inventory, load_disc, payload

SEGA = PSX.parent / "sega-cd"
BASE = 0x8000F800  # PS-X EXE load address minus its 0x800-byte header
NARROW, WIDE, CODES, COUNT = 0x9AEF8, 0x9BEF8, 0xAC0F8, 2064
SOURCES = ("interface", "relocated-text", "gameplay-dialogue", "harem-screen", "harem-ui")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def c_string(data, offset):
    if not 0 <= offset < len(data):
        raise ValueError(f"Invalid string offset {offset:#x}")
    return data[offset:data.index(0, offset)]


def translated_rows():
    for name in SOURCES:
        for row in read_json(SEGA / "translation" / (name + ".json")):
            if row.get("ja") and (row.get("ru") or row.get("traits_only")):
                yield name, row


def sega_programs():
    index = read_json(SEGA / "analysis/disc-inventory.json")
    programs = {}
    with (SEGA / "disc" / index["image"]).open("rb") as stream:
        for entry in index["files"]:
            if entry["path"] in ("INIT.PRG;1", "SMAIN.PRG;1"):
                stream.seek(entry["lba"] * 2048)
                programs[entry["path"]] = stream.read(entry["size"])
    return programs


def compare_fonts(exe, main):
    pairs = ((NARROW, 0x36490, 256*16), (WIDE, 0x37490, COUNT*32))
    result = {}
    for label, (ps, cd, size) in zip(("8x16", "16x16"), pairs):
        pixels = exe[ps:ps+size]
        result[label] = {"ps1_offset": hex(ps), "sega_cd_offset": hex(cd), "bytes": size,
                         "identical": pixels == main[cd:cd+size], "sha256": hashlib.sha256(pixels).hexdigest()}
    result["same_order_of_2064_codes"] = (
        struct.unpack_from(f"<{COUNT}H", exe, CODES) == struct.unpack_from(f">{COUNT}H", main, 0x47690))
    return result


def biographies(exe, init, rows):
    ps_offsets = [v - BASE for v in struct.unpack_from("<453I", exe, 0xBE00C)]
    cd_offsets = [v - 0x66000 for v in struct.unpack_from(">453I", init, 0x16FBA)]
    translations = {int(row["offset"], 16): row for _, row in rows
                    if row.get("kind") == "biography" and row["file"] == "INIT.PRG;1"}
    result = []
    for index, (ps, cd) in enumerate(zip(ps_offsets, cd_offsets)):
        a, b = c_string(exe, ps), c_string(init, cd)
        row = translations[cd]
        if b != row["ja"].encode("cp932"):
            raise ValueError(f"Sega CD biography source mismatch at {cd:#x}")
        result.append({"index": index, "ps1": hex(ps), "sega_cd": hex(cd), "exact": a == b,
                       "ja_ps1": a.decode("cp932"), "ja_sega_cd": row["ja"], "ru_sega_cd": row["ru"],
                       "traits_only": row.get("traits_only", False)})
    return result


def text_matches(exe, rows):
    # Look up entire zero-terminated strings. A preceding NUL or a stored pointer
    # to the first byte excludes suffix hits. Code and font data are excluded.
    pointers = {p[0] - BASE for p in struct.iter_unpack("<I", exe)}
    ranges = ((0x800, 0x15D00), (0x88E00, NARROW), (CODES + 2*COUNT, 0xC3000))
    grouped = defaultdict(list)
    for source, row in rows:
        if not row["ru"]:
            continue
        grouped[row["ja"]].append({"source": source, "file": row["file"], "offset": row["offset"],
                                   "kind": row.get("kind"), "ru": row["ru"]})
    found = []
    for ja, candidates in grouped.items():
        needle = ja.encode("cp932") + b"\0"
        offsets = []
        for first, last in ranges:
            p = exe.find(needle, first, last)
            while p >= 0:
                if exe[p-1] == 0 or p in pointers:
                    offsets.append(hex(p))
                p = exe.find(needle, p+1, last)
        if offsets:
            found.append({"ja": ja, "ps1_offsets": offsets, "sega_cd": candidates,
                          "multiple_russian_variants": len({r["ru"] for r in candidates}) > 1})
    return sorted(found, key=lambda x: int(x["ps1_offsets"][0], 16))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cue", type=Path)
    args = parser.parse_args()
    data, _ = load_disc(args.cue)
    files = inventory(data)
    exe = payload(data, *files[EXE])
    rows = list(translated_rows())
    programs = sega_programs()
    fonts = compare_fonts(exe, programs["SMAIN.PRG;1"])
    bios = biographies(exe, programs["INIT.PRG;1"], rows)
    matches = text_matches(exe, rows)
    summary = {"files": len(files), "exe": EXE, "lba": files[EXE][0], "size": len(exe),
               "fonts": fonts, "exact_japanese_strings": len(matches),
               "matched_ps1_offsets": sum(len(r["ps1_offsets"]) for r in matches),
               "strings_with_multiple_translations": sum(r["multiple_russian_variants"] for r in matches),
               "biography_entries": len(bios), "distinct_ps1_biography_addresses": len({r["ps1"] for r in bios}),
               "identical_biography_entries": sum(r["exact"] for r in bios),
               "identical_bios_with_russian_text": sum(bool(r["ru_sega_cd"]) and r["exact"] for r in bios),
               "traits_only_entries": sum(r["traits_only"] for r in bios),
               "different_biography_indexes": [r["index"] for r in bios if not r["exact"]]}
    write_json(BUILD / "analysis/inventory.json", files)
    write_json(BUILD / "analysis/text-matches.json", matches)
    write_json(BUILD / "analysis/biographies.json", bios)
    write_json(BUILD / "analysis/summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
