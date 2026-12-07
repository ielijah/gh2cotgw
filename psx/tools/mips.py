"""Small MIPS-I emitter for the native text routines used by this patch."""
import struct
from letters import jump

REGS = 'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split()


class Code:
    def __init__(self):
        self.words=[]
        self.labels={}
        self.branches=[]

    def mark(self,label):
        self.labels[label]=len(self.words)

    def put(self,op,*args):
        r=REGS.index
        if op=='nop':
            word=0
        elif op in ('lui','li'):
            rt,imm=args
            word=(15 if op=='lui' else 13)<<26 | r(rt)<<16 | imm&65535
        elif op in ('addiu','andi','ori','sltiu'):
            rt,rs,imm=args
            word={'addiu':9,'andi':12,'ori':13,'sltiu':11}[op]<<26 | r(rs)<<21 | r(rt)<<16 | imm&65535
        elif op in ('sll','srl'):
            rd,rt,n=args
            word=r(rt)<<16|r(rd)<<11|n<<6|(2 if op=='srl' else 0)
        elif op in ('addu','subu','sltu','xor','or','and','sllv'):
            rd,rs,rt=args
            word=r(rs)<<21|r(rt)<<16|r(rd)<<11|{'addu':33,'subu':35,'sltu':43,'xor':38,'or':37,'and':36,'sllv':4}[op]
        elif op in ('lw','lbu','lhu','sw','sb','sh'):
            rt,imm,rs=args
            word={'lw':35,'lbu':36,'lhu':37,'sw':43,'sb':40,'sh':41}[op]<<26 | r(rs)<<21|r(rt)<<16|imm&65535
        elif op in ('beq','bne'):
            rs,rt,label=args
            self.branches.append((len(self.words),label))
            word=(4 if op=='beq' else 5)<<26 | r(rs)<<21 |r(rt)<<16
        elif op=='blez':
            rs,label=args
            self.branches.append((len(self.words),label))
            word=6<<26 | r(rs)<<21
        elif op in ('j','jal'):
            word=jump(2 if op=='j' else 3,args[0])
        elif op=='divu':
            word=r(args[0])<<21 | r(args[1])<<16 | 27
        elif op in ('mflo','mfhi'):
            word=r(args[0])<<11 | (18 if op=='mflo' else 16)
        elif op=='jr':
            word=r(args[0])<<21|8
        elif op=='jalr':
            word=r(args[0])<<21|31<<11|9
        else:
            raise ValueError(f'Unsupported instruction {op}')
        self.words.append(word)

    def load(self,register,address):
        self.put('lui',register,address>>16)
        self.put('ori',register,register,address&65535)

    def finish(self):
        words=list(self.words)
        for pos,label in self.branches:
            words[pos]|=(self.labels[label]-pos-1)&65535
        # R3000A loads become visible after one more instruction. Several
        # software MIPS emulators omit this pipeline detail.
        for i,(before,after) in enumerate(zip(words,words[1:])):
            if before>>26 not in (35,36,37):
                continue
            reg=before>>16&31
            op=after>>26
            rs,rt=after>>21&31,after>>16&31
            if op==0:
                fn=after&63
                reads=(rt,) if fn in (0,2,3) else (rs,) if fn in (8,9) else () if fn in (16,18) else (rs,rt)
            elif op in (2,3,15):
                reads=()
            else:
                reads=(rs,rt) if op in (4,5,40,41,43) else (rs,)
            if reg and reg in reads:
                raise ValueError(f'PS1 load delay for {REGS[reg]} at instruction {i+1}')
        return struct.pack(f'<{len(words)}I',*words)
