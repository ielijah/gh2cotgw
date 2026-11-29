"""Mouse-only transitions in the opening overlay, loaded at $66000."""
import struct
from text_compositor import Code

FILE = 'OPENING.PRG;1'
LOAD = 0x66000
EXTENSION = 0x24c6  # end of the original file, within its fifth sector
PRESS_HANDLER = LOAD+EXTENSION


def patches(files, mode):
    f = files[FILE]
    assert f['size'] == EXTENSION
    base = f['lba']*2048
    handlers = {}
    code = bytearray()
    changes = []
    phase = f'{mode:08x}'
    pressed = f'{mode+1:08x}'

    def save(name, routine):
        handlers[name] = LOAD+EXTENSION+len(code)
        code.extend(routine.finish())

    # The mailbox interrupt delivers one left-button edge per press.
    # The intro and title accept it anywhere on the game screen.
    c = Code()
    c.emit('50ea000b4e75')
    save('press',c)

    c = Code(); c.emit('33fc0100'+phase+'4ef900015d00')
    save('begin',c)
    c = Code(); c.emit('33fc0200'+phase+'267c0006676c4e75')
    save('title',c)
    c = Code(); c.emit('4279'+phase+'4a79000650004e75')
    save('end',c)

    # Discard the publisher drawing frame through its own LINK epilogue.
    # The caller still loads the next resource bank and initializes video.
    c = Code(); c.emit('4a39'+pressed); c.branch('67','draw')
    c.emit('4ef90006646e')
    c.label('draw'); c.emit('4ef90000c0f4')
    save('publisher',c)

    c = Code(); c.emit('4a39'+pressed); c.branch('67','story')
    c.emit('33fc0001000650004e75')
    c.label('story'); c.emit('4ef900066d3e')
    save('narration',c)

    # The opening and both halves of the title blink use the same Start poll.
    c = Code(); c.emit('4a39'+pressed); c.branch('67','pad')
    c.emit('303c00804e75')
    c.label('pad'); c.emit('4ef900010060')
    save('start',c)

    for off, old, name in [
        (0x1f16,'4eb900015d00','begin'),(0x1d12,'267c0006676c','title'),
        (0x1f4e,'4a7900065000','end'),(0x780,'4eb900010060','start'),
        *((off,'4eb90000c0f4','publisher') for off in
          (0xec,0x238,0x2ba,0x2d4,0x300,0x35c,0x3ae,0x418,0x44c)),
    ]:
        changes.append((base+off,bytes.fromhex(old),b'\x4e\xb9'+struct.pack('>I',handlers[name])))
    off = 0x1e90
    changes.append((base+off,bytes.fromhex('6100eeac'),
                    b'\x61\x00'+struct.pack('>h',handlers['narration']-(LOAD+off+2))))
    size = EXTENSION+len(code)
    assert size <= (EXTENSION+2047)//2048*2048
    changes.append((base+EXTENSION,bytes(len(code)),bytes(code)))
    return changes, size
