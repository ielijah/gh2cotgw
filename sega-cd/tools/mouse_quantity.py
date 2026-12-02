"""Wheel transport and the campaign's shared decimal quantity editor."""
from mouse_movement import ShortCode
from text_compositor import Code


def sample_wheel(c, shared_input=False):
    # The BIOS just read A/B/C from port one and left TH high. Finish its
    # six-button handshake. The final ID nibble excludes a three-button pad.
    c.emit('45f900a10003')
    if shared_input:
        c.emit('50e90007')  # Three-button pad: Android releases to the neutral coordinates.
    c.emit('14bc000014bc004014bc00004e714e7110120200000f')
    c.branch('66','wheel_idle')
    c.emit('14bc00404e714e71121214bc00004e714e7110120200000f0c00000f')
    c.branch('66','wheel_idle')
    c.emit('460102010005')
    if shared_input:
        c.emit('42290007 0c010005'); c.branch('66','single_wheel')
        c.emit('52290007'); c.branch('60','wheel_idle')  # L+R overlay signals finger down.
        c.label('single_wheel')
    c.emit('0c010004'); c.branch('66','wheel_down')
    c.emit('52290001'); c.branch('60','wheel_idle')
    c.label('wheel_down'); c.emit('0c010001'); c.branch('66','wheel_idle')
    c.emit('53290001')
    c.label('wheel_idle'); c.emit('14bc0040')


def send_packet(c):
    # A stationary pointer sends the complete seven-bit wheel count. Moving
    # and click packets carry its low two bits alongside both coordinates.
    c.emit('b0690002'); c.branch('66','coords')
    c.emit('08000005'); c.branch('67','coords')
    c.emit('7000102900010240007fe148004000e0'); c.branch('60','wheel_store')
    c.label('coords')
    c.emit('33400002')  # last ordinary packet (first motion after a press releases it)
    c.emit('72001229000102410003eb49e1498041')
    c.label('wheel_store')


def receive_wheel(c):
    # A real pad cannot assert a Start edge without also holding Start.
    c.emit('3200024180800c410080'); c.branch('66','absent')
    c.emit('42790000738c3200024100600c410060'); c.branch('66','partial_count')
    c.emit('e0481540000c'); c.branch('60','release')
    c.label('partial_count')
    c.emit('3200e75902410003922a000c024100030c410003')
    c.branch('66','count_ready')
    c.emit('72ff')
    c.label('count_ready'); c.emit('d32a000c')


def quantity_program(save, total, poll):
    c = ShortCode()
    c.emit('4239'+f'{total+3:08x}')  # the amount editor owns the wheel until its menu returns
    c.emit('50f9'+f'{total-6:08x}'+'13f9'+f'{total:08x}{total+1:08x}'+'4ef900010090')
    save('quantity_ready',c)

    c = Code()
    # Read the tile pair atomically with the wheel and motion flags.
    c.emit('48e7210040e7007c070041f9'+f'{total:08x}'+'101012009228000111400001')
    c.emit('d2014881e2413028fffc1428fffa4228fffa46df7e014a02')
    c.branch('66','position')
    c.emit('4a41'); c.branch('67','poll')
    c.label('position')
    # d4/d6 are the native field origin. Each digit is one tile wide and two tall.
    c.emit('3400024200ff94460c420002'); c.branch('64','wheel')
    c.emit('e0489044b045'); c.branch('64','wheel')
    c.emit('3600340594435342'); c.branch('67','wheel')
    c.label('place'); c.emit('cefc000a5342'); c.branch('66','place')
    c.label('wheel'); c.emit('3401'); c.branch('67','poll')
    c.branch('6a','read')
    c.emit('44424487')  # absolute notch count, negative step
    c.label('read'); c.emit('2f0a4eb90000fd1a588f7200322e0016b081')
    c.branch('63','tick'); c.emit('2001')
    # Wrap each individual notch at the live stock limit, including a batch
    # arriving during a paint. Lower places carry or borrow within the range.
    c.label('tick'); c.emit('d087'); c.branch('6a','upper')
    c.emit('2001'); c.branch('60','next')
    c.label('upper'); c.emit('b081'); c.branch('63','next')
    c.emit('7000')
    c.label('next'); c.emit('5342'); c.branch('66','tick')
    c.label('display'); c.emit('2f052f002f0a4eb90001113a')
    c.emit('2f062f044e952f0a4e944fef0018')
    c.label('poll'); c.emit('4cdf00844ef9'+f'{poll:08x}')
    save('quantity',c)
