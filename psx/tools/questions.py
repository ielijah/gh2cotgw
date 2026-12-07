"""Complete native confirmation questions and select Russian year endings."""
import struct
from analyze import BASE
from letters import jump
from mips import Code

QUESTIONS=(0x1e81c,0x2ff44,0x300a4,0x30204,0x30434,0x3056c,0x31104,0x31498,
           0x31800,0x31ae4,0x333e4,0x337d0,0x33ab4,0x34234,0x35728,0x35c90,
           0x399a4,0x39db8,0x3a390,0x3fd00,0x43ff4)


def install(exe,original,free_title_area,letters):
    cursor,limit=free_title_area
    def store(data):
        nonlocal cursor
        at=(cursor+3)&~3
        if at+len(data)>limit or any(exe[at:at+len(data)]):
            raise ValueError('Year formatter overlaps the BIOS title')
        exe[at:at+len(data)]=data
        cursor=at+len(data)
        return at
    def replace(at,old,new):
        if struct.unpack_from('<I',original,at)[0]!=old:raise ValueError(f'Unexpected instruction at {at:#x}')
        struct.pack_into('<I',exe,at,new)
    def save(c):return store(c.finish())
    for at in QUESTIONS:replace(at,jump(3,0x1f9a0),jump(3,0x1f960))
    # The compiler copied the retail gold kanji as three fixed bytes. Copy
    # the whole Russian price heading into each native transaction buffer.
    if original[0x356f0:0x3570c]!=bytes.fromhex('0000c3800100c4800000a3a00100a4a00200c380000000000200a3a0'):
        raise ValueError('Unexpected sell-price heading')
    if original[0x35c64:0x35c74]!=bytes.fromhex('0000c3840200c4802800a3a72a00a4a3'):
        raise ValueError('Unexpected buy-price heading')
    heading_text=letters.encode('Цена в золоте: ')
    buy_text=letters.encode('.\nКупить?')
    # The retail buy buffer is sp+0x28 through sp+0x47. Allow the game's
    # maximum four-digit price and the terminating NUL.
    if len(heading_text)+4+len(buy_text)+1>32:
        raise ValueError('Buy price exceeds the original transaction buffer')
    heading=BASE+store(heading_text+b'\0')
    for hi,lo in [(0x356e0,0x356e8),(0x35c5c,0x35c60)]:
        replace(hi,0x3c02800d,0x3c020000|((heading+0x8000)>>16))
        replace(lo,0x244612ac,0x24460000|(heading&65535))
    for at,size,stack in [(0x356f0,28,False),(0x35c64,16,True)]:
        c=Code();p=c.put
        if stack:p('addiu','a0','sp',40)
        else:p('addu','a0','a1','zero')
        p('sb','zero',0,'a0');p('jal',0x73db8);p('addu','a1','a2','zero')
        exe[at:at+size]=c.finish().ljust(size,b'\0')
    buy=BASE+store(buy_text+b'\0')
    replace(0x35c84,0x3c05800d,0x3c050000|((buy+0x8000)>>16))
    replace(0x35c8c,0x24a512b0,0x24a50000|(buy&65535))
    # Reserve room for «Стр.» before moving the original page counter.
    replace(0x37914,0x24040019,0x24040015);replace(0x3791c,0x00802821,0x24050019)
    replace(0x3f5f0,0x2404000d,0x24040011)
    def table(formats):
        return store(b''.join((letters.encode(f)+b'\0').ljust(16,b'\0') for f in formats))
    age=table(['%3d год','%3d года','%3d лет'])
    years=table([' год',' года',' лет'])
    # t5 = count, t7 = table base, t9 = tail routine. The last two digits
    # govern 11..14, otherwise the final digit selects the grammatical form.
    c=Code();p=c.put
    p('li','t1',100);p('divu','t5','t1');p('mfhi','t2')
    p('addiu','t1','t2',-11);p('sltiu','t1','t1',4)
    p('bne','t1','zero','many');p('li','t1',10)
    p('divu','t2','t1');p('mfhi','t2');p('li','t1',1)
    p('beq','t2','t1','send');p('addu','t0','t7','zero')
    p('addiu','t2','t2',-2);p('sltiu','t2','t2',3)
    p('bne','t2','zero','send');p('addiu','t0','t7',16)
    c.mark('many');p('addiu','t0','t7',32)
    c.mark('send');p('jr','t9');p('nop')
    classify=save(c)
    for target,argument,forms,sites in [
        (0x18c58,'a0',age,[0x68470]),(0x19fcc,'a0',years,[0x39ff0]),(0x73db8,'a1',years,[0x3da38])]:
        tail=Code();tail.put('j',target);tail.put('addu',argument,'t0','zero')
        adapter=save(tail)
        c=Code();p=c.put
        c.load('t9',BASE+adapter);c.load('t7',BASE+forms)
        if target==0x73db8:
            c.load('t3',0x800d171c);p('lbu','t5',0,'t3');p('j',classify);p('nop')
        else:
            p('j',classify);p('andi','t5','a1' if target==0x18c58 else 'fp',255)
        wrapper=save(c)
        for at in sites:replace(at,jump(3,target),jump(3,wrapper))
    report=dict(confirmations=len(QUESTIONS),year_selector=hex(classify),age_forms=hex(age),year_forms=hex(years),
                price_heading=hex(heading-BASE))
    return report,((cursor+3)&~3,limit)
