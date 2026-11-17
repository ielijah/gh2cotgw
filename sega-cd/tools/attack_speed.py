"""Double tactical attack animation speed without changing combat calculations."""
LOAD = 0xc000

# BIOS command dispatchers used only by the tactical attack animation routines
# 0x78446..0x79853: shaking, melee, projectiles, impacts, and their cleanup.
# Keep the opcodes and redirect only the address operand. Other BIOS commands
# pass through unchanged; command 14 is the frame wait.
SITES = {
    0x1244a: '247c', 0x12672: '267c', 0x12814: '287c',
    0x13010: '267c', 0x132d6: '287c', 0x134e0: '267c', 0x135a6: '287c',
    **{off: '4eb9' for off in (
        0x127f8, 0x12a80, 0x12b1a, 0x12b72, 0x12bb6, 0x12bcc,
        0x12c72, 0x12c80, 0x12ce8, 0x12cf6, 0x12d6a, 0x12d78,
        0x12de6, 0x12df4, 0x12e08, 0x13160, 0x13190,
    )},
}
ENTRIES = {
    0x10698: '4e56fff848e73f38',  # melee / charge
    0x131a0: '4e56000048e73e38',  # ranged unit type 3
    0x133c6: '4e56000048e73c30',  # ranged unit type 8
    0x13596: '4e56fff848e73f3c',  # other ranged units
}


def allocate(reserve, put, Code):
    state = reserve(8, 'attack_clock')  # last tick.w, padding.w, signed half-frame budget.l
    a = LOAD + state
    entries = {}
    for entry, original in ENTRIES.items():
        c = Code()
        c.emit(original+'33f900007380'+f'{a:08x}'+'42b9'+f'{a+4:08x}')
        c.emit('4ef9'+f'{0x66000+entry+8:08x}')
        code = c.finish()
        off = reserve(len(code), 'attack_entry_'+f'{entry:x}')
        put(off, code)
        entries[str(entry)] = off
    c = Code()
    # Native dispatch preserves SR. Preserve it across our command check too.
    c.emit('40e70c6f000e0008')
    c.branch('67', 'wait')
    c.emit('46df4ef90000c0f4')
    c.label('wait')
    c.emit('48e7c00070003039000073809079'+f'{a:08x}')
    c.emit('7200322f00149280d2b9'+f'{a+4:08x}')
    # Half the complete elapsed animation, including rendering between waits.
    # Carry fractional frames and rendering overruns into the following wait.
    c.emit('23c1'+f'{a+4:08x}'+'33f900007380'+f'{a:08x}'+'e281')
    c.branch('6f', 'done')
    c.emit('2f014878000e4eb90000c0f4508f')
    c.emit('70003039000073809079'+f'{a:08x}'+'d08091b9'+f'{a+4:08x}')
    c.emit('33f900007380'+f'{a:08x}')
    c.label('done')
    c.emit('4cdf000346df4e75')
    code = c.finish()
    off = reserve(len(code), 'attack_wait')
    put(off, code)
    return dict(state=state, wait=off, wait_size=len(code), entries=entries, speed_multiplier=2)


def patches(d):
    target = f'{LOAD+d["wait"]:08x}'
    return ([('HEX.PRG;1', off, op+'0000c0f4', op+target)
             for off, op in sorted(SITES.items())] +
            [('HEX.PRG;1', off, original, '4ef9'+f'{LOAD+d["entries"][str(off)]:08x}'+'4e71')
             for off, original in ENTRIES.items()])


def apply(image, source, files, d):
    for file, off, before, after in patches(d):
        a = files[file]['lba']*2048+off
        old, new = bytes.fromhex(before), bytes.fromhex(after)
        assert len(old) == len(new) and source[a:a+len(old)] == old, (file, hex(off))
        image[a:a+len(new)] = new
