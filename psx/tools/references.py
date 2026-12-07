"""Find PS-X EXE string references in pointer tables and compiled MIPS address loads."""
import collections
import struct
from dataclasses import dataclass

from analyze import BASE

GP = 0x800d020c
TEXT_START, TEXT_END = 0x15d00, 0x88e00

@dataclass(frozen=True)
class Reference:
    offset: int
    mode: str
    upper: int = 0


def word(data, i):
    return struct.unpack_from("<I",data,i)[0]


def address_index(data):
    refs = collections.defaultdict(list)
    for i,(v,) in enumerate(struct.iter_unpack("<I",data)):
        off = i*4
        if not TEXT_START <= off < TEXT_END and BASE+0x800 <= v < BASE+0xc25f8:
            refs[v-BASE].append(Reference(off,"pointer"))
    # Track pristine LUI values only. A written register invalidates its base.
    upper = {}
    pending = None
    for i in range(TEXT_START, TEXT_END, 4):
        w = word(data,i)
        op,rs,rt,rd = w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31
        imm = w & 0xffff
        signed = imm if imm<0x8000 else imm-0x10000
        writes = None
        if op in (8,9,13):
            if rs == 28 and op != 13:
                target = GP + signed - BASE
                refs[target].append(Reference(i,"gp"))
            elif rs in upper:
                origin,hi = upper[rs]
                target = hi+(imm if op==13 else signed)-BASE
                if 0x800 <= target < 0xc25f8:
                    refs[target].append(Reference(i,"absolute",origin))
        if op == 0:
            if (w&63) not in (8,12,13,17,19,24,25,26,27):
                writes = rd
        elif op in (*range(8,16),*range(32,40),48,56):
            writes = rt
        if writes is not None:
            upper.pop(writes,None)
        if op==15:
            upper[rt]=(i,imm<<16)
        # Clear caller-saved constants after observing a call's delay slot.
        if pending:
            if pending == "return":
                upper.clear()
            else:
                for register in (*range(2,16),24,25):
                    upper.pop(register,None)
            pending=None
        if op==3 or (op==0 and (w&63)==9):
            pending="call"
        elif op==0 and (w&63)==8 and rs==31:
            pending="return"
    return refs
