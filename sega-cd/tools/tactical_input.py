"""SMD cadence and latched confirmation in the individual troop movement preview."""
LOAD=0xc000

def allocate(reserve,put,Code):
    data=reserve(8,'tactical_input_state')  # active, pending, held, pad, tick.w, direction, pad
    a=LOAD+data
    out=dict(state=data)
    def save(name,c):
        code=c.finish();off=reserve(len(code),'tactical_input_'+name)
        put(off,code);out[name]=off;out[name+'_size']=len(code)
    c=Code()
    # JMP hook: reproduce the original frame without adding a return address.
    c.emit('4e56fffc48e7203c')
    c.emit('13fc00ff'+f'{a+6:08x}')
    c.emit('4239'+f'{a+1:08x}'+'10390000738a80390000738c13c0'+f'{a+2:08x}')
    c.emit('13fc0001'+f'{a:08x}'+'4ef90007647a')
    save('enter',c)
    c=Code();c.emit('4239'+f'{a:08x}'+'4239'+f'{a+1:08x}')
    c.emit('4cee3c04ffe84e75');save('leave',c)
    c=Code();c.emit('48e7c000')
    c.emit('4a39'+f'{a:08x}');c.branch('67','done')
    c.emit('700010390000738a80390000738c72001239'+f'{a+2:08x}')
    c.emit('13c0'+f'{a+2:08x}'+'4601c20002010030')
    c.emit('8339'+f'{a+1:08x}')
    c.label('done');c.emit('4cdf00034a790000c9c64e75')
    save('frame',c)
    c=Code();c.emit('4eb900010060')
    # Atomic exchange prevents an interrupt between reading and clearing edges.
    c.emit('40e7007c070072001239'+f'{a+1:08x}'+'4239'+f'{a+1:08x}'+'46df')
    c.emit('0240ffcf4a01');c.branch('67','done')
    c.emit('700002010020');c.branch('67','cancel')
    c.emit('7020');c.branch('60','done')
    c.label('cancel');c.emit('7010')
    c.label('done');c.emit('4e75');save('poll',c)
    c=Code();c.emit('4a39'+f'{a:08x}');c.branch('66','done')
    c.emit('487800024878000e4eb90000c0f4508f')
    # The replaced PEA pair remains part of the caller's later 28-byte cleanup.
    # Leave those eight argument bytes on its stack even when no wait is needed.
    c.label('done');c.emit('205f518f4ed0');save('pose_wait',c)
    c=Code();c.emit('74044a44');c.branch('67','done');c.emit('7408')
    c.label('done');c.emit('70001012d0444e75');save('steps',c)
    c=Code();c.emit('33f900007380'+f'{a+4:08x}'+'2079000657004e75')
    save('step_begin',c)
    # Include time spent copying graphics in the 4/8-frame SMD budget, instead
    # of adding another frame after every potentially VBlank-crossing upload.
    c=Code();c.label('again');c.emit('3039000073809079'+f'{a+4:08x}'+'b046')
    c.branch('62','done');c.emit('487800014878000e4eb90000c0f4508f');c.branch('60','again')
    c.label('done');c.emit('205f518f4ed0');save('step_wait',c)
    c=Code();c.emit('4a39'+f'{a:08x}');c.branch('67','native')
    c.emit('b639'+f'{a+6:08x}');c.branch('67','done')
    c.emit('13c3'+f'{a+6:08x}')
    c.label('native');c.emit('4ef9000719dc')
    c.label('done');c.emit('4e75');save('direction',c)
    return out

def patches(d):
    jsr=lambda key:'4eb9'+f'{LOAD+d[key]:08x}'
    return [
        ('SMAIN.PRG;1',0x2c,'4a790000c9c6',jsr('frame')),
        ('HEX.PRG;1',0x10472,'4e56fffc48e7203c','4ef9'+f'{LOAD+d["enter"]:08x}'+'4e71'),
        ('HEX.PRG;1',0x1058e,'4cee3c04ffe8',jsr('leave')),
        ('HEX.PRG;1',0x104b0,'4eb900010060',jsr('poll')),
        ('HEX.PRG;1',0xff82,'487800024878000e4e93',jsr('pose_wait')+'4e714e71'),
        ('HEX.PRG;1',0xff32,'4eb9000719dc',jsr('direction')),
        ('HEX.PRG;1',0x102cc,'740470001012d044',jsr('steps')+'4e71'),
        ('HEX.PRG;1',0x10336,'207900065700',jsr('step_begin')),
        ('HEX.PRG;1',0x10448,'487800044878000e4e95',jsr('step_wait')+'4e714e71'),
    ]

def apply(image,source,files,d):
    for file,off,before,after in patches(d):
        a=files[file]['lba']*2048+off;old=bytes.fromhex(before);new=bytes.fromhex(after)
        assert len(old)==len(new) and source[a:a+len(old)]==old,(file,hex(off))
        image[a:a+len(new)]=new
