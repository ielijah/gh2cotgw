"""Keep long portrait names visible while a right-aligned panel is open."""
import struct
from analyze import BASE, c_string
from letters import jump
from mips import Code
from references import address_index


def install(exe, original, texts):
    # These adjacent retail dialogue strings have all been relocated. Check
    # ownership and current references before reusing their original space.
    regions = [[0x1890,0x1920],[0x22e8,0x2330],[0x4c10,0x4c54],
               [0x1f80,0x1fc0],[0x1fcc,0x200c],[0x203c,0x2074],
               [0x2150,0x2180],[0x1274,0x1294],[0x185c,0x187c]]
    relocated = {int(r['offset'],16) for r in texts if r['offset']!=r['destination']}
    refs = address_index(exe)
    for start,end in regions:
        at=start
        while at<end:
            if at not in relocated:
                raise ValueError(f'Live dialogue at {at:#x}')
            at=(at+len(c_string(original,at))+4)&~3
        if at!=end or exe[start:end]!=original[start:end] or any(refs.get(i) for i in range(start,end)):
            raise ValueError(f'Unexpected references to the original dialogue at {start:#x}')
    def store(data):
        for region in sorted(regions,key=lambda pair:pair[1]-pair[0]):
            at,end=region
            if at+len(data)<=end:
                exe[at:at+len(data)]=data
                region[0]=at+len(data)
                return at
        raise ValueError(f'No space for {len(data)} bytes of portrait layout code')
    def patch(at,old,new):
        if struct.unpack_from('<I',exe,at)[0]!=old:
            raise ValueError(f'Unexpected portrait layout instruction at {at:#x}')
        struct.pack_into('<I',exe,at,new)

    slots=BASE+store(bytes(24))  # Three rows, each with a name pointer and x/y override.
    c=Code()
    p=c.put
    p('sll','t0','a0',3)
    c.load('t1',slots)
    p('addu','t0','t0','t1')
    p('sw','s2',0,'t0')
    p('lbu','t1',4,'t0')
    p('li','t2',4)
    p('bne','t1','zero','moved')
    p('sw','t2',36,'sp')
    p('j',0x1beb4)
    p('nop')
    c.mark('moved')
    p('lbu','v0',5,'t0')
    p('jr','ra')
    p('sw','t1',36,'sp')
    patch(0x1c0ac,jump(3,0x1beb4),jump(3,store(c.finish())))
    patch(0x1c0fc,0x24040004,0x8fa40024)
    patch(0x1c14c,0x34040004,0x8fa40024)

    # Run once per potentially covered name. Width zero denotes a hidden
    # plaque. The normal coordinates are restored as soon as the modal closes.
    c=Code()
    p=c.put
    p('sb','t2',4,'t1')
    p('sb','t3',5,'t1')
    p('addiu','sp','sp',-32)
    p('sw','ra',24,'sp')
    p('sw','a3',20,'sp')
    p('lw','t0',0,'t1')
    p('li','a3',2)
    p('jal',0x1a56c)
    p('sw','t0',16,'sp')
    p('lw','a1',16,'sp')
    p('lw','a0',20,'sp')
    p('lw','ra',24,'sp')
    p('j',0x1c08c)
    p('addiu','sp','sp',32)
    redraw=store(c.finish())
    c=Code()
    p=c.put
    p('sll','t0','a3',1)
    c.load('t1',0x800d1e78)
    p('addu','t1','t1','t0')
    p('lhu','a2',0,'t1')
    p('sll','t0','t0',2)
    c.load('t1',slots)
    p('addu','t1','t1','t0')
    p('beq','a2','zero','return')
    p('lbu','t2',4,'t1')
    p('beq','a0','zero','close')
    p('addiu','t3','a2',4)
    p('sltu','t3','a0','t3')
    p('beq','t3','zero','return')
    p('li','a0',4)
    p('li','a1',15)
    p('subu','a1','a1','t0')
    p('beq','a3','zero','bottom')
    p('li','t2',1)  # adviser below the portraits and command grid
    p('sltiu','t3','a2',15)
    p('beq','t3','zero','bottom')
    p('li','t2',16)  # exceptionally long ruler beside the lower nameplate
    p('li','t2',7)
    p('j',redraw)
    p('li','t3',1)
    c.mark('bottom')
    p('j',redraw)
    p('li','t3',27)
    c.mark('close')
    p('beq','t2','zero','return')
    p('addu','a0','t2','zero')
    p('lbu','a1',5,'t1')
    p('li','t3',0)
    p('j',redraw)
    p('li','t2',0)
    c.mark('return')
    p('jr','ra')
    p('nop')
    one=store(c.finish())
    c=Code()
    p=c.put
    p('addiu','sp','sp',-24)
    p('sw','ra',20,'sp')
    p('sw','a0',16,'sp')
    p('jal',one)
    p('li','a3',1)
    p('lw','a0',16,'sp')
    p('lw','ra',20,'sp')
    p('li','a3',0)
    p('j',one)
    p('addiu','sp','sp',24)
    move=store(c.finish())

    c=Code()
    p=c.put
    p('sltiu','t0','a3',15)
    p('bne','t0','zero','open')
    p('addiu','sp','sp',-32)
    for i,r in enumerate(('a0','a1','a2','a3','ra')):
        p('sw',r,32+4*i if i<4 else 24,'sp')
    p('jal',move)
    p('addu','a0','a1','zero')
    for i,r in enumerate(('a0','a1','a2','a3','ra')):
        p('lw',r,32+4*i if i<4 else 24,'sp')
    c.mark('open')
    p('j',0x1d724)
    p('addu','t0','a1','zero')
    patch(0x1d71c,0x27bdffe0,jump(2,store(c.finish())))
    patch(0x1d720,0x00a04021,0)
    c=Code()
    p=c.put
    p('jal',0x476c0)
    p('nop')
    p('lbu','t0',5,'s0')
    p('nop')
    p('sltiu','t0','t0',15)
    p('bne','t0','zero','closed')
    p('li','a0',0)
    p('jal',move)
    p('nop')
    c.mark('closed')
    p('j',0x1d824)
    p('nop')
    patch(0x1d81c,jump(3,0x476c0),jump(3,store(c.finish())))
