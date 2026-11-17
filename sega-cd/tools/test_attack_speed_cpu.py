"""Check production 68000 wait scaling, command forwarding and caller state."""
from pathlib import Path
import json, struct
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *

r = Path(__file__).resolve().parents[1]
m = json.loads((r/'build/manifest.json').read_text('utf8'))
v = json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
im = (r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
d = m['text_compositor']['attack_speed']
u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0, 0x100000)
f = next(x for x in v['files'] if x['path'] == 'SMAIN.PRG;1')
u.mem_write(0xc000, im[f['lba']*2048:f['lba']*2048+f['size']])
calls = []

def native(uc, pc, size, data):
    if pc != 0xc0f4:
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    cmd, value = struct.unpack('>II', uc.mem_read(sp+4, 8))
    calls.append((cmd, value))
    if cmd == 14:
        tick = int.from_bytes(uc.mem_read(0x7380, 2), 'big')
        uc.mem_write(0x7380, struct.pack('>H', (tick+value)&65535))
    uc.reg_write(UC_M68K_REG_A7, sp+4)
    uc.reg_write(UC_M68K_REG_PC, int.from_bytes(uc.mem_read(sp, 4), 'big'))

u.hook_add(UC_HOOK_CODE, native)

def call(cmd, value, sr):
    args = struct.pack('>III', 0x81000, cmd, value)+b'ARGGUARD'
    u.reg_write(UC_M68K_REG_SR, sr)
    u.reg_write(UC_M68K_REG_A7, 0x90000)
    u.mem_write(0x90000, args)
    regs = [UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_A2]
    for i, reg in enumerate(regs):
        u.reg_write(reg, 0x12345678+i)
    u.emu_start(0xc000+d['wait'], 0x81000, count=1000)
    assert u.reg_read(UC_M68K_REG_PC) == 0x81000
    assert u.reg_read(UC_M68K_REG_A7) == 0x90004
    assert u.reg_read(UC_M68K_REG_SR) == sr
    assert bytes(u.mem_read(0x90000, len(args))) == args
    for i, reg in enumerate(regs):
        assert u.reg_read(reg) == 0x12345678+i

cases = 0
for sr in (0x2000, 0x201f, 0x2504):
    for carry in (0, 1):
        u.mem_write(0xc000+d['state'], struct.pack('>HHI', 0, 0, carry))
        u.mem_write(0x7380, b'\0\0')
        total, waited = carry, 0
        for frames in (1, 1, 5, 2, 3, 1, 4, 60, 65535, 0):
            calls.clear()
            call(14, frames, sr)
            assert all(cmd == 14 and n > 0 for cmd, n in calls)
            waited += sum(n for _, n in calls)
            total += frames
            assert waited == total//2
            assert int.from_bytes(u.mem_read(0xc000+d['state']+4, 4), 'big', signed=True) == total & 1
            cases += 1
    for cmd in range(32):
        if cmd == 14:
            continue
        calls.clear()
        before = bytes(u.mem_read(0xc000+d['state'], 8))
        call(cmd, 0x12345678, sr)
        assert calls == [(cmd, 0x12345678)]
        assert bytes(u.mem_read(0xc000+d['state'], 8)) == before
        cases += 1
for start in (0, 65530):
    u.mem_write(0xc000+d['state'], struct.pack('>HHI', start, 0, 0))
    tick, debt, original, actual = start, 0, 0, 0
    for rendering, frames in ((6, 1), (0, 2), (2, 5), (0, 5), (1, 3), (4, 20), (0, 1)):
        tick = (tick+rendering)&65535
        u.mem_write(0x7380, struct.pack('>H', tick))
        expected_wait = max(0, (debt+frames-rendering)//2)
        debt += frames-rendering-expected_wait*2
        calls.clear()
        call(14, frames, 0x201f)
        assert sum(n for _, n in calls) == expected_wait
        assert int.from_bytes(u.mem_read(0xc000+d['state']+4, 4), 'big', signed=True) == debt
        tick = (tick+expected_wait)&65535
        original += rendering+frames
        actual += rendering+expected_wait
        assert original-2*actual == debt
        cases += 1
print(f'PASS: {cases} attack wait/forwarding/render-budget cases, timer wrap, SR/registers/stack/arguments preserved')
