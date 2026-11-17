"""The disc-loaded transition must copy full titles without calling SMAIN storage."""
from pathlib import Path
import json, sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import *

sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_encoding import encode

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / 'build/manifest.json').read_text('utf8'))
inventory = json.loads((root / 'analysis/disc-inventory.json').read_text('utf8'))
file = next(f for f in inventory['files'] if f['path'] == 'INIT.PRG;1')
image = (root / 'build/genchou-hishi-ru-experimental.iso').read_bytes()
init = image[file['lba'] * 2048:][:file['size']]
pairs = {k: bytes.fromhex(v) for k, v in manifest['paired_glyphs'].items()}
bank = next(b for b in manifest['text_compositor']['chronicle_tables']['banks']
            if b['name'] == 'shogunates')
cases = [b'', b'A'] + [encode(s, pairs) for s in bank['ru']]
for raw in cases:
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    uc.mem_map(0, 0x100000)
    # Every former font-code address is deliberately invalid. No saved SMAIN
    # revision or font allocation may be necessary for this copy operation.
    uc.mem_write(0x40000, bytes.fromhex('4afc') * 0x13000)
    uc.mem_write(0x66000, init)
    uc.mem_write(0x80000, raw + b'\0' + b'GUARD')
    uc.mem_write(0x81000, b'\xa5' * 32)
    uc.reg_write(UC_M68K_REG_SR, 0x2700)
    uc.reg_write(UC_M68K_REG_A0, 0x80000)
    uc.reg_write(UC_M68K_REG_A5, 0x81004)
    uc.reg_write(UC_M68K_REG_A7, 0x90000)
    uc.mem_write(0x90000, bytes.fromhex('0123456789abcdef'))
    uc.emu_start(0x6629c, 0x662a2, count=200)
    assert uc.reg_read(UC_M68K_REG_PC) == 0x662a2
    expected = b'\xa5' * 4 + raw + b'\0'
    expected += b'\xa5' * (32 - len(expected))
    assert bytes(uc.mem_read(0x81000, 32)) == expected
    assert bytes(uc.mem_read(0x80000, len(raw) + 6)) == raw + b'\0GUARD'
    assert uc.reg_read(UC_M68K_REG_A5) == 0x81004
    assert uc.reg_read(UC_M68K_REG_A7) == 0x90000
    assert bytes(uc.mem_read(0x90000, 8)) == bytes.fromhex('0123456789abcdef')
print(f'PASS: {len(cases)} title copies; complete strings, guard bytes and stack; no SMAIN code dependency')
