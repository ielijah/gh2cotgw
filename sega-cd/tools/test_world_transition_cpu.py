"""Exercise the native candidate gatherer through its caller's stack frame."""
from pathlib import Path
import json, struct
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *

r = Path(__file__).resolve().parents[1]
v = json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
original = (r/'disc'/v['image']).read_bytes()
patched = (r/'build/genchou-hishi-ru-experimental.iso').read_bytes()


def run(image, count):
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0, 0x100000)
    for file, load in [('SMAIN.PRG;1', 0xc000), ('INIT.PRG;1', 0x66000)]:
        f = next(f for f in v['files'] if f['path'] == file)
        u.mem_write(load, image[f['lba']*2048:][:f['size']])
    u.reg_write(UC_M68K_REG_SR, 0x2700)
    u.reg_write(UC_M68K_REG_A7, 0x90000)
    u.reg_write(UC_M68K_REG_A6, 0x87654)
    saved = {reg: 0x81010+32*i for i, reg in enumerate((
        UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_D4, UC_M68K_REG_D5,
        UC_M68K_REG_A2, UC_M68K_REG_A3, UC_M68K_REG_A4, UC_M68K_REG_A5))}
    for reg, value in saved.items():
        u.reg_write(reg, value)
    u.mem_write(0x90000, struct.pack('>I', 0x81000))
    remaining = max(0, count-8)
    observed = []

    def ret(value=0):
        sp = u.reg_read(UC_M68K_REG_A7)
        u.reg_write(UC_M68K_REG_D0, value)
        u.reg_write(UC_M68K_REG_PC, int.from_bytes(u.mem_read(sp, 4), 'big'))
        u.reg_write(UC_M68K_REG_A7, sp+4)

    def hook(uc, pc, size, data):
        nonlocal remaining
        if pc == 0x13c76:
            sp = u.reg_read(UC_M68K_REG_A7)
            out = int.from_bytes(u.mem_read(sp+4, 4), 'big')
            n = min(count, 8)
            u.mem_write(out, struct.pack('>'+str(n)+'I', *[0x7e002+26*i for i in range(n)]))
            ret(n)
        elif pc == 0x6841a:
            ret(int(remaining > 0))
            remaining -= int(remaining > 0)
        elif pc in (0x1384c, 0x13a4c, 0x13a70):
            ret(0x7e002)
        elif pc == 0x11a76:
            ret(1)
        elif pc in (0x11e34, 0x15016, 0x1047c, 0x10562, 0x10af8, 0x151be):
            ret()
        elif pc == 0x6796a:
            out = u.reg_read(UC_M68K_REG_A5)
            observed.append((u.reg_read(UC_M68K_REG_D0)&255,
                             bytes(u.mem_read(out+count*4, 4))))
            # Exercise the real epilogue after the list is no longer needed.
            u.reg_write(UC_M68K_REG_PC, 0x67c10)

    u.hook_add(UC_HOOK_CODE, hook)
    u.emu_start(0x678ac, 0x81000, count=100000)
    assert observed == [(count, bytes(4))], observed
    assert u.reg_read(UC_M68K_REG_A7) == 0x90004
    assert all(u.reg_read(reg) == value for reg, value in saved.items())
    return u.reg_read(UC_M68K_REG_A6)


assert run(original, 36) == 0, 'original overflow must reproduce'
for count in range(37):
    assert run(patched, count) == 0x87654, count
print('PASS: original 36-candidate saved-frame overwrite reproduced; all 0..36 candidates preserve caller frame, stack and NULL terminator after patch')
