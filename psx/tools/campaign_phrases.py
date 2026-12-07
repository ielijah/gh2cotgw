"""Use complete Russian phrases for native menus built from Japanese fragments."""
import hashlib
import struct
from analyze import BASE
from mips import Code

MERCHANTS=('Уйгурский купец','Китайский купец','Мусульманский купец','Венецианский купец')
ORDERS=('Начать поход за границу?','Перебросить войска за границу?','Отправить груз за границу?')


def install(exe,original,bank,letters):
    def pointers(phrases):
        return struct.pack('<'+'I'*len(phrases),*(BASE+bank.reserve(letters.encode(s)+b'\0',s) for s in phrases))
    def write(start,end,expected,c,raw):
        if hashlib.sha256(original[start:end]).hexdigest()!=expected:
            raise ValueError(f'Unexpected composed dialogue at {start:#x}')
        blob=c.finish()+raw
        if len(blob)>end-start:raise ValueError('Phrase selector crosses a live instruction')
        exe[start:end]=blob.ljust(end-start,b'\0')
    # The same category names are also used as a column of standalone labels.
    # Only the portrait's combined "(nation merchant)" takes the new wording.
    c=Code();p=c.put
    p('andi','v1','s1',255);p('sll','v1','v1',2)
    c.load('v0',BASE+0x25e38);p('addu','v0','v0','v1');p('lw','v0',0,'v0')
    p('j',0x25e4c);p('nop')
    write(0x25e18,0x25e4c,'36280368e11981bdadecb1f4ea835ae491206f430cc61d9b198879797c77134d',c,pointers(MERCHANTS))
    # Buying/sending/appointing use separate handlers. The first three
    # foreign orders shared a five-byte Japanese noun and a question ending.
    table=BASE+0x34464
    c=Code();p=c.put
    p('lui','v0',(table+0x8000)>>16);p('sll','a0','s0',2);p('addu','v0','v0','a0')
    p('lw','a0',table&65535,'v0');p('j',0x344d4);p('andi','s0','s1',255)
    write(0x3444c,0x34470,'a888996821488fd2c2be89de735be0c2d27fd395a714c3979aee22f582daab27',c,pointers(ORDERS))
    return dict(merchants=list(MERCHANTS),foreign_orders=list(ORDERS))
