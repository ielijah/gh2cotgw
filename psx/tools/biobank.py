"""Lossless symbol coding for the character directory's Russian text."""
import collections
import heapq
import itertools
import struct
from analyze import BASE
from letters import jump
from mips import Code


def symbols(data):
    i=0
    while i<len(data):
        size=2 if data[i]>=0xf0 else 1
        yield int.from_bytes(data[i:i+size],'big')
        i+=size


def compress(strings):
    unique={s:tuple(symbols(s)) for s in strings}
    counts=collections.Counter(k for value in unique.values() for k in value)
    order=itertools.count()
    heap=[(n,next(order),k) for k,n in sorted(counts.items())]
    heapq.heapify(heap)
    while len(heap)>1:
        a,_,left=heapq.heappop(heap)
        b,_,right=heapq.heappop(heap)
        heapq.heappush(heap,(a+b,next(order),(left,right)))
    tree=heap[0][2]
    packed_tree=bytearray()
    alphabet={}
    def branch(node,path):
        if isinstance(node,int):
            alphabet[node]=path
            return node|0x8000
        dest=len(packed_tree)
        packed_tree.extend(bytes(4))
        left=branch(node[0],path+'0')
        right=branch(node[1],path+'1')
        struct.pack_into('<HH',packed_tree,dest,left,right)
        return dest
    branch(tree,'')
    packed={}
    for raw,seq in unique.items():
        bits=''.join(alphabet[k] for k in seq)
        bits=bits.ljust((len(bits)+7)//8*8,'0')
        encoded=bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8))
        check=[]
        pos=0
        for bit in bits:
            pos=struct.unpack_from('<H',packed_tree,pos+2*int(bit))[0]
            if pos&0x8000:
                value=pos if pos>=0xf000 else pos&255
                check.append(value)
                if value==0:
                    break
                pos=0
        if tuple(check)!=seq:
            raise ValueError('Biography compression round-trip failed')
        packed[raw]=encoded
    return bytes(packed_tree),packed


def install_reader(exe,bank,tree):
    table=BASE+bank.reserve(tree,'Biography Huffman tree',alignment=4)
    code=Code()
    op=code.put
    op('addiu','sp','sp',-256)
    op('sw','ra',252,'sp')
    op('addiu','t1','sp',32)
    code.load('t0',table)
    op('li','t2',0)
    op('li','t7',128)
    code.mark('root')
    op('addu','t4','t0','zero')
    code.mark('bit')
    op('bne','t2','zero','ready')
    op('nop')
    op('lbu','t3',0,'a0')
    op('addiu','a0','a0',1)
    op('li','t2',8)
    code.mark('ready')
    op('srl','t5','t3',7)
    op('andi','t5','t5',1)
    op('sll','t5','t5',1)
    op('addu','t6','t4','t5')
    op('lhu','t4',0,'t6')
    op('sll','t3','t3',1)
    op('andi','t6','t4',0x8000)
    op('bne','t6','zero','leaf')
    op('addiu','t2','t2',-1)
    op('beq','zero','zero','bit')
    op('addu','t4','t4','t0')
    code.mark('leaf')
    op('srl','t6','t4',8)
    op('beq','t6','t7','single')
    op('nop')
    op('sb','t6',0,'t1')
    op('addiu','t1','t1',1)
    code.mark('single')
    op('sb','t4',0,'t1')
    op('andi','t6','t4',0x7fff)
    op('bne','t6','zero','root')
    op('addiu','t1','t1',1)
    op('jal',0x18c30)
    op('addiu','a0','sp',32)
    op('lw','ra',252,'sp')
    op('addiu','sp','sp',256)
    op('jr','ra')
    op('nop')
    reader=bank.reserve(code.finish(),'Biography decoder',alignment=4)
    if struct.unpack_from('<I',exe,0x7200c)[0]!=jump(3,0x18c30):
        raise ValueError('Unexpected directory text writer')
    struct.pack_into('<I',exe,0x7200c,jump(3,reader))
