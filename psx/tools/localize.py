"""Apply Japanese/Russian text records to the Japanese PS1 executable."""
import struct
import textwrap

from analyze import BASE, biographies, c_string, sega_programs, translated_rows, text_matches
from biobank import compress, install_reader
from sources import display_text

BIO_START, BIO_END, BIO_TABLE = 0x5428, 0x151b8, 0xbe00c
GENERAL_NAMES = 0xbc280
GENERAL_COUNT = 342

# These are the three variant biographies in the PS1 pressing. Preserve its
# family details and gameplay traits within the same seven-line card window.
PS1_BIOGRAPHIES={
    155: "Дайдахур, вождь\nтуматов, сибирского\nнарода охотников.\nПосле него правила\nжена Ботохой-Таргун.\nУ монголов той поры\nтак бывало нередко.",
    407: "Дочь Мотонари, жена\nХидэхиры. Имя забыто.\nВ 1143 г. отец стал\nглавой Муцу. В 1155 г.\nродила Ясухиру. Дети\nобаятельны и сильны\nв управлении.",
    414: "Хориути, дочь Адати\nЯсумори. В 1261 г.\nвышла за Токимунэ,\n8-го регента Камакуры.\n12.12.1271 родила\nСадатоки. Дети сильны\nв бою и командовании.",
}

class TextBank:
    """The original 453 biography pointers are the sole owners of this pool."""
    def __init__(self, exe, original, entries):
        self.exe = exe
        spans = sorted({(int(row['ps1'],16), int(row['ps1'],16)+len(row['ja_ps1'].encode('cp932'))+1) for row in entries})
        cursor = BIO_START
        for start,end in spans:
            if not (cursor <= start <= cursor+3) or any(original[cursor:start]):
                raise ValueError(f"Unexpected data in biography pool at {cursor:#x}")
            cursor = end
        if cursor != BIO_END:
            raise ValueError("Unexpected end of original biography pool")
        for i,(address,) in enumerate(struct.iter_unpack('<I',original)):
            if BIO_START <= address-BASE < BIO_END and not BIO_TABLE <= i*4 < BIO_TABLE+453*4:
                raise ValueError(f"External biography pointer at {i*4:#x}")
        self.regions = [(BIO_START,BIO_END)]
        self.locations = {}
        self.exe[BIO_START:BIO_END] = bytes(BIO_END-BIO_START)

    def reserve(self, data, name, alignment=1, region=None):
        low, high = region or (BIO_START,BIO_END)
        for i,(begin,end) in enumerate(self.regions):
            lo = max(begin,low)
            start = (lo+alignment-1) // alignment * alignment
            stop = start+len(data)
            if stop > min(end,high):
                continue
            self.exe[start:stop] = data
            self.regions[i:i+1] = [(a,b) for a,b in ((begin,start),(stop,end)) if a<b]
            self.locations[start] = (name,len(data))
            return start
        raise ValueError(f"No room for {name} ({len(data)} bytes) in {region}")

    def available(self):
        return sum(b-a for a,b in self.regions)


def biography_text(row):
    if row["traits_only"]:
        names = {"政治力":"управлению", "指揮力":"командованию", "戦闘力":"военному делу", "魅力":"общению"}
        traits = row["ja_ps1"].split("ﾉ高ｲ子ｦ産ﾑ")[0]
        if traits == row["ja_ps1"]:
            raise ValueError(f"Unknown trait sentence at {row['ps1']}")
        return textwrap.fill("Её дети проявляют способности к " +
                             " и ".join(names[key] for key in traits.split("･")), width=22)
    if not row["exact"]:
        return display_text(PS1_BIOGRAPHIES[row["index"]])
    return display_text(row["ru_sega_cd"])


def install_biographies(exe, bank, letters, entries):
    result, known = [], {}
    source=[letters.encode(biography_text(row))+b'\0' for row in entries]
    tree,packed=compress(source)
    install_reader(exe,bank,tree)
    for row in entries:
        ru = biography_text(row)
        if not ru or len(ru.splitlines())>7 or max(map(len,ru.splitlines()))>22:
            raise ValueError(f"Biography {row['index']} does not fit its 22×7 layout")
        encoded = letters.encode(ru) + b'\0'
        if encoded not in known:
            known[encoded] = bank.reserve(packed[encoded], f"biography {row['index']}")
        dest = known[encoded]
        index = row['index']
        struct.pack_into('<I',exe,BIO_TABLE+index*4,BASE+dest)
        result.append(dict(index=index,source=row['ps1'],offset=hex(dest),text=ru,
                           source_match=row['exact'],traits_only=row['traits_only']))
    return result
