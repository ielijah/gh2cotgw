"""Execute the native info dispatch and alliance composer, including stack checks."""
from pathlib import Path
import json
import struct
import sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_encoding import encode

r = Path(__file__).resolve().parents[1]
m = json.loads((r/'build/manifest.json').read_text('utf8'))
v = json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
f = next(f for f in v['files'] if f['path'] == 'SMAIN.PRG;1')
im = (r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
main = im[f['lba']*2048:][:f['size']]
pairs = {k: bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0, 0x100000)
u.mem_write(0xc000, main)
u.reg_write(UC_M68K_REG_SR, 0x2700)

def word(a): return int.from_bytes(u.mem_read(a, 4), 'big')
def string(a): return bytes(u.mem_read(a, 512)).split(b'\0')[0]
def encoded(text): return encode(text, pairs)

choices = []
shown = []
mode = 'info'
callbacks = [word(0x591a6+4*i) for i in range(6)]

def hook(uc, pc, size, data):
    sp = uc.reg_read(UC_M68K_REG_A7)
    def arg(n): return word(sp+4+4*n)
    def ret(value=0):
        uc.reg_write(UC_M68K_REG_D0, value)
        uc.reg_write(UC_M68K_REG_PC, word(sp))
        uc.reg_write(UC_M68K_REG_A7, sp+4)
    if mode == 'info':
        if pc == 0x1b800:
            assert arg(0) == 20
            ret(choices.pop(0))
        elif pc == 0x1a7e8:
            shown.append(string(arg(0)))
            assert arg(1) == 0
            ret()
        elif pc in callbacks: ret()
    elif mode == 'alliance':
        if pc == 0x1382e: ret(0x7e200)
        elif pc == 0x1c8cc:
            assert arg(0) == 0x7e200 and arg(2) == 2
            shown.append(string(arg(1)))
            ret()

u.hook_add(UC_HOOK_CODE, hook)

def call(pc, *args):
    stack = struct.pack('>'+str(len(args)+1)+'I', 0x81000, *args)+b'ARGGUARD'
    u.mem_write(0x90000, stack)
    u.mem_write(0x8f800, b'STACKGUARD')
    u.reg_write(UC_M68K_REG_A7, 0x90000)
    saved = {UC_M68K_REG_D2: 0x12345678, UC_M68K_REG_A2: 0x23456,
             UC_M68K_REG_A3: 0x34568, UC_M68K_REG_A6: 0x91000}
    for reg, value in saved.items(): u.reg_write(reg, value)
    u.emu_start(pc, 0x81000, count=200000)
    assert u.reg_read(UC_M68K_REG_PC) == 0x81000
    assert u.reg_read(UC_M68K_REG_A7) == 0x90004
    assert bytes(u.mem_read(0x90000, len(stack))) == stack
    assert bytes(u.mem_read(0x8f800, 10)) == b'STACKGUARD'
    assert all(u.reg_read(reg) == value for reg,value in saved.items())

for selection in range(6):
    choices[:] = [selection, 255]
    shown.clear()
    call(0x28986)
    if selection == 1:
        expected = encoded('Разведка чужой\nтерритории')
    else:
        suffix_operand = 0x289be if selection in (2,3) else 0x289b6
        expected = (string(word(0x591be+4*selection)) +
                    string(word(suffix_operand)) + string(0x34c38))
    assert shown == [expected], (selection, shown, expected)
    assert not choices

mode = 'alliance'
u.mem_write(0x7e000+22, struct.pack('>I', 0x7e100))
u.mem_write(0x7e100, encoded('Ваньянь Фусин')+b'\0')
u.mem_write(0x7e111, b'\0')
for country in ('Корё', 'Япония', 'Киевская Русь', 'Монгольская империя'):
    shown.clear()
    u.mem_write(0x7e300, encoded(country)+b'\0')
    call(0x1e3f6, 0x7e000, 0x7e300)
    expected = encoded('Союз расторгнут\n')+encoded(country)
    assert shown == [expected], (country, shown)
    assert max(map(len, ('Союз расторгнут\n'+country).splitlines())) <= 22

print('PASS: six native information paths and four alliance notifications; '
      'two-line scouting, unchanged other prompts, no ruler prefix, stack and registers intact')
