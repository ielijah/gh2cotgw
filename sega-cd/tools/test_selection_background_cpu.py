"""Execute the selector's save/draw/restore helpers with guarded 68000 stacks."""
from pathlib import Path
import json
import struct
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import *

R = Path(__file__).resolve().parents[1]
m = json.loads((R/'build/manifest.json').read_text('utf8'))
inventory = json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
image = (R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
f = next(f for f in inventory['files'] if f['path'] == 'SMAIN.PRG;1')
main = image[f['lba']*2048:f['lba']*2048+f['size']]
d = m['text_compositor']['selection_layout']
u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0, 0x100000)
u.mem_write(0xc000, main)
u.reg_write(UC_M68K_REG_SR, 0x2700)
planes = [[0x1000*p+i for i in range(32*32)] for p in range(2)]
original = [p.copy() for p in planes]
sprites = {i: b'untouched' for i in range(64) if not 22 <= i < 47}
original_sprites = sprites.copy()
commands = []


def hook(uc, pc, size, data):
    if pc not in (0xc0f4, 0x14ea4):
        return
    sp = uc.reg_read(UC_M68K_REG_A7)
    def arg(n):
        return int.from_bytes(uc.mem_read(sp+4+n*4, 4), 'big')
    if pc == 0xc0f4:
        cmd = arg(0)
        commands.append(cmd)
        if cmd in (0x1a, 0x1b, 0x1c):
            plane, x, y, w, h, ptr = [arg(i) for i in range(1, 7)]
            assert plane in (0, 1) and x+w <= 32 and y+h <= 32
            positions = [(y+row)*32+x+col for row in range(h) for col in range(w)]
            if cmd == 0x1c:
                uc.mem_write(ptr, struct.pack('>'+str(w*h)+'H', *(planes[plane][i] for i in positions)))
            else:
                values = ([ptr]*len(positions) if cmd == 0x1a else
                          struct.unpack('>'+str(w*h)+'H', uc.mem_read(ptr, w*h*2)))
                for index, value in zip(positions, values):
                    planes[plane][index] = value
        elif cmd == 0x0f:
            first, count, ptr, x, y = [arg(i) for i in range(1, 6)]
            assert (first, count, x, y) == (22, 25, 208, 184)
            tiles = [struct.unpack('>4H', uc.mem_read(ptr+i*8, 8)) for i in range(count)]
            assert tiles == [(row, 0x0f00, 0x6010, col)
                             for row in range(0, 160, 32) for col in range(0, 160, 32)]
            for i, tile in enumerate(tiles):
                sprites[first+i] = tile
        elif cmd == 0x10:
            assert (arg(1), arg(2)) == (22, 25)
            for i in range(22, 47):
                sprites.pop(i, None)
        else:
            assert cmd == 0x0e and arg(1) == 1
    uc.reg_write(UC_M68K_REG_PC, int.from_bytes(uc.mem_read(sp, 4), 'big'))
    uc.reg_write(UC_M68K_REG_A7, sp+4)


u.hook_add(UC_HOOK_CODE, hook)
regs = [UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
        UC_M68K_REG_D4, UC_M68K_REG_D5, UC_M68K_REG_D6, UC_M68K_REG_D7,
        UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2, UC_M68K_REG_A3,
        UC_M68K_REG_A4, UC_M68K_REG_A5, UC_M68K_REG_A6]


def call(address, args=(), preserve=True):
    sp = 0x8f980
    stack = struct.pack('>'+str(len(args)+1)+'I', 0x81000, *args) + b'ARGGUARD'
    u.mem_write(sp, stack)
    u.mem_write(0x8f400, b'STACKGUARD')
    u.mem_write(0x8fff8, b'LOCALEND')
    for i, reg in enumerate(regs):
        u.reg_write(reg, 0x90000 if reg == UC_M68K_REG_A6 else 0x123000+i)
    saved = [u.reg_read(reg) for reg in regs]
    u.reg_write(UC_M68K_REG_A7, sp)
    u.emu_start(address, 0x81000, count=100000)
    assert u.reg_read(UC_M68K_REG_PC) == 0x81000
    assert u.reg_read(UC_M68K_REG_A7) == sp+4
    if preserve:
        assert [u.reg_read(reg) for reg in regs] == saved
    assert bytes(u.mem_read(sp, len(stack))) == stack
    assert bytes(u.mem_read(0x8f400, 10)) == b'STACKGUARD'
    assert bytes(u.mem_read(0x8fff8, 8)) == b'LOCALEND'


call(0xc000+d['roster_save'])
assert commands == [0x1c, 0x1c]
call(0xc000+d['roster_frame_draw'])
assert commands[-4:] == [0x1a, 0x1b, 0x0f, 0x0e]
assert int.from_bytes(u.mem_read(0x559bc, 2), 'big') == 16
assert all(sprites[i] == value for i, value in original_sprites.items())
call(0xc000+d['roster_restore'])
assert commands[-3:] == [0x10, 0x1b, 0x1b]
assert planes == original and sprites == original_sprites
# Compact argument pushes must retain all other native border geometries.
for descriptor in range(14):
    call(0x14aa2, (0, 0, descriptor), preserve=False)
    w, h = struct.unpack_from('>HH', main, 0x499b4+descriptor*4)
    assert tuple(planes[0][i] for i in (0, w-1, (h-1)*32, (h-1)*32+w-1)) == (0x8024, 0x8026, 0x8029, 0x802b)
print('PASS: 25 native shadow sprites, bounded slots, all registers and stack guards; both planes restored; 14 frame geometries')
