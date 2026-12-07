"""Identify PS1 text and select the corresponding translation at each use."""
import re
import struct
from collections import defaultdict
from analyze import BASE, NARROW, CODES, COUNT, c_string

KANJI = re.compile(r"[ぁ-ヿ一-龯｡-ﾟ]")
DATA_RANGES = ((0x800,0x15d00),(0x88e00,NARROW),(CODES+COUNT*2,0xc25f8))


def display_text(text):
    """Apply PS1 punctuation to a complete displayed text, keeping layout spaces."""
    content = text.strip()
    if not content:
        return text
    start = len(text) - len(text.lstrip())
    end = start + len(content)
    content = content.rstrip('.…')
    if content.startswith('(') and content.endswith(')'):
        content = content[1:-1].rstrip('.…')
    return text[:start] + content + text[end:]


def japanese_at(data, offset):
    if not any(start<=offset<end for start,end in DATA_RANGES):
        return None
    raw=c_string(data,offset)
    if not 1<=len(raw)<=1600:
        return None
    try:
        text=raw.decode("cp932")
    except UnicodeError:
        return None
    if not KANJI.search(text):
        return None
    if any(ord(c)<32 and c not in "\n\x1b" or ord(c)>0xff9f or 0xe000<=ord(c)<0xf900 for c in text):
        return None
    return text


def without_style(s):
    return s.replace('\x1bK','').replace('\x1bH','')


def source_rows(rows):
    exact,plain = defaultdict(list),defaultdict(list)
    for name,row in rows:
        if not row.get('ru') or row.get('kind')=='biography':
            continue
        entry = dict(row,source=name)
        exact[row['ja']].append(entry)
        plain[without_style(row['ja'])].append(entry)
    return exact,plain


def nearest_variant(offset, candidates, anchors):
    # The linker orders adjacent literals in both ports. Use locally matched
    # Sega file/offset neighbours when one Japanese fragment has several uses.
    if len({r['ru'] for r in candidates}) == 1:
        return candidates[0]
    def distance(candidate):
        file = candidate['file']
        cd = int(candidate['offset'],16)
        distances = [abs(ps-offset)+abs(src-cd) for ps,src in anchors.get(file,())
                     if abs(ps-offset)<0x600 and abs(src-cd)<0x1000]
        return min(distances,default=0x100000)
    return min(candidates,key=distance)
