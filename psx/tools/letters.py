"""Russian 8×16 letter pairs for the PS1 game's 16×16 text path."""
import hashlib
import re
import struct
from pathlib import Path

from analyze import BASE, NARROW, SEGA, read_json

ALPHABET = "".join(chr(n) for n in range(ord("А"), ord("я")+1)) + "Ёё"
TRAILS = (*range(0x40, 0x7f), *range(0x80, 0xfd))
FORMAT = re.compile(r"(%[-+ 0#]*[0-9]*(?:\.[0-9]+)?[cdsuxX%]|\x1b[BC].|\x1b[A-Za-z]|\n)", re.S)


def jump(opcode, offset):
    return opcode << 26 | ((BASE+offset) & 0x0fffffff) >> 2


def native_glyph(code):
    if code == 0x20 or 0x2d <= code <= 0x39:
        return (code - 0x28) & 255 if code != 0x20 else 0
    if 0x21 <= code <= 0x27:
        return (code - 0x40) & 255
    if 0x28 <= code <= 0x2b:
        return code - 0x27
    if code == 0x2c:
        return (code - 0x44) & 255
    if 0x3a <= code <= 0x3f:
        return (code - 0x51) & 255
    if 0x41 <= code <= 0x5e:
        return code - 0x2f
    if 0x61 <= code <= 0x7a:
        return code - 0x4f
    raise ValueError(f"No native glyph for {chr(code)!r}")


class Letters:
    def __init__(self, original):
        font = (SEGA/"assets/cyrillic-8x16.bin").read_bytes()
        expected = read_json(SEGA/"analysis/mega-drive-reuse.json")["fonts"]["regular"]["sha256"]
        if hashlib.sha256(font).hexdigest() != expected or len(font) != len(ALPHABET)*16:
            raise ValueError("Unexpected Sega CD Cyrillic font")
        self.tiles = {c:font[i*16:i*16+16] for i,c in enumerate(ALPHABET)}
        for char in " 0123456789.,!?-:;/()IVXCBDEF%":
            i = NARROW + 16*native_glyph(ord(char))
            self.tiles[char] = original[i:i+16] if char != " " else bytes(16)
        self.tiles["№"] = bytes([0,0,0x93,0x95,0xd5,0xd7,0xb0,0xb0,0xb7,0x90,0x90,0x90,0,0,0,0])
        from calendar_hud import add_tiles
        add_tiles(self.tiles)
        # A campaign save stores historical names using this dictionary. Keep
        # existing codes stable when new dialogue introduces different pairs.
        order=read_json(Path(__file__).resolve().parents[1]/'translation/glyph-order.json')
        self.pairs={}
        for i,pair in enumerate(order):
            lead,trail=divmod(i,len(TRAILS))
            if len(pair)!=2 or pair in self.pairs or lead>=12 or any(c not in self.tiles for c in pair):
                raise ValueError(f'Invalid persistent PS1 glyph pair {pair!r}')
            self.pairs[pair]=((0xf0+lead)<<8)|TRAILS[trail]

    def encode(self, text):
        output = bytearray()
        for part in FORMAT.split(text):
            if not part:
                continue
            if FORMAT.fullmatch(part) or part.isascii():
                output.extend(part.encode("ascii"))
                continue
            # Keep edge punctuation native when that makes the remaining number
            # of characters even. This preserves spaces next to substitutions.
            if len(part)%2 and part[0].isascii():
                output.append(ord(part[0]))
                part = part[1:]
            suffix = b""
            if len(part)%2 and part[-1].isascii():
                suffix = part[-1].encode("ascii")
                part = part[:-1]
            for i in range(0,len(part),2):
                chunk = part[i:i+2]
                if len(chunk)==1 and chunk in ALPHABET:
                    output.extend((0xfc,TRAILS[ALPHABET.index(chunk)]))
                    continue
                pair = chunk.ljust(2)
                if pair.isascii():
                    output.extend(pair.encode("ascii"))
                    continue
                for c in pair:
                    if c not in self.tiles:
                        raise ValueError(f"Unknown Russian typeface character {c!r} in {text!r}")
                if pair not in self.pairs:
                    lead, trail = divmod(len(self.pairs), len(TRAILS))
                    if lead >= 12:
                        raise ValueError("Reserved PS1 character range is full")
                    self.pairs[pair] = ((0xf0+lead)<<8) | TRAILS[trail]
                output.extend(self.pairs[pair].to_bytes(2, "big"))
            output.extend(suffix)
        return bytes(output)

    def install(self, exe, reserve):
        chars = list(self.tiles)
        tiles = b"".join(self.tiles[c] for c in chars)
        font = BASE + reserve(tiles, "Russian glyphs", alignment=4)
        ids = bytearray(2*((max(self.pairs.values()) & 0xfff)+1))
        for (left,right), code in self.pairs.items():
            pos = (code & 0xfff)*2
            ids[pos:pos+2] = bytes((chars.index(left),chars.index(right)))
        table = BASE + reserve(ids, "Russian pairs", alignment=4)
        # Native caller has saved ra/s0/s1 and passes the wide glyph in a0.
        # Form a tiled temporary glyph at sp+32. The native palette, clipping
        # and transfer to VRAM are shared with the Japanese character path.
        code = [
            0x3408f000, 0x0088102b,        # ori t0,zero,0xf000 / sltu v0,a0,t0
            0x10400003, 0,                 # beqz v0,russian / nop
            jump(2,0x184fc), 0,            # original Japanese font lookup
            0x30880fff, 0x00084040,        # andi t0,a0,4095 / sll t0,t0,1
            0x3c090000 | (table>>16), 0x35290000 | (table&65535),
            0x01094021,                    # addu t0,t0,t1
            0x910a0000, 0x910b0001,        # lbu t2,0(t0) / lbu t3,1(t0)
            0x3c090000 | (font>>16), 0x35290000 | (font&65535),
            0x000a5100, 0x000b5900,        # sll t2,t2,4 / sll t3,t3,4
            0x01495021, 0x01695821,        # addu t2,t2,t1 / addu t3,t3,t1
            0x27b00020,                    # addiu s0,sp,32
        ]
        for reg,src,dst in ((10,0,0),(11,0,8),(10,8,16),(11,8,24)):
            code.extend((0x8c0c0000 | reg<<21 | src, 0x8c0d0000 | reg<<21 | (src+4),
                         0xae0c0000 | dst, 0xae0d0000 | (dst+4)))
        code.extend((jump(2,0x185a0),0))
        helper = reserve(struct.pack(f"<{len(code)}I", *code), "Russian glyph renderer", alignment=4)
        for offset, old, new in ((0x18570,0x27bdffe0,0x27bdffc0),
                                 (0x18584,jump(3,0x184fc),jump(3,helper)),
                                 (0x1868c,0x27bd0020,0x27bd0040)):
            if struct.unpack_from("<I",exe,offset)[0] != old:
                raise ValueError(f"Font code mismatch at {offset:#x}")
            struct.pack_into("<I",exe,offset,new)
        return dict(glyphs=len(chars), pairs=len(self.pairs), font=hex(font-BASE),
                    table=hex(table-BASE), renderer=hex(helper))
