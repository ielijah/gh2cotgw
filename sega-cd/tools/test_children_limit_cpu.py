"""Real 68000 paths: birth capacity, family isolation, save/load, aging and menus."""
from pathlib import Path
import sys,json,struct,random
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from children_limit import MAGIC,EXT,EXT_SIZE
r=Path(__file__).resolve().parents[1]
m=json.loads((r/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['children_limit']
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'));im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:f['size']] for f in v['files']}
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0xc000,files['SMAIN.PRG;1']);u.reg_write(UC_M68K_REG_SR,0x2700)
addr=lambda key:0xc000+d[key]
read=lambda a,n:bytes(u.mem_read(a,n))
def call(pc,*args):
    regs=[UC_M68K_REG_D2+i for i in range(6)]+[UC_M68K_REG_A2+i for i in range(5)]
    keep={reg:u.reg_read(reg) for reg in regs}
    sp=0x90000;end=0x81000
    stack=struct.pack('>'+str(len(args)+1)+'I',end,*args)+b'ARGGUARD'
    u.mem_write(sp,stack);u.reg_write(UC_M68K_REG_A7,sp)
    u.emu_start(pc,end,count=1000000)
    assert u.reg_read(UC_M68K_REG_PC)==end,hex(u.reg_read(UC_M68K_REG_PC))
    assert u.reg_read(UC_M68K_REG_A7)==sp+4,hex(u.reg_read(UC_M68K_REG_A7))
    assert all(u.reg_read(reg)==value for reg,value in keep.items()),[(reg,hex(u.reg_read(reg)),hex(value)) for reg,value in keep.items() if u.reg_read(reg)!=value]
    assert read(sp,len(stack))==stack
    return u.reg_read(UC_M68K_REG_D0)

rng=random.Random(16)

# Load a native save containing the six old scenario spellings. This covers
# a promoted child, both army slots and both families' child pools.
from scenario_names import LEGACY_FAMILY_NAMES
applied={int(e['offset'],16):e for e in m['applied'] if e['file']=='SMAIN.PRG;1'}
slots=[0x7e002+108*26,0x7f6b6+7*26,0x7f634,0x7f634+338,0x7f564,0x7e002]
for off,dest in zip(LEGACY_FAMILY_NAMES,slots):
    ja=applied[off]['ja'].encode('shift_jis')+b'\0'
    u.mem_write(dest,ja.ljust(15,b'\0')+b'FLAG')
longer=applied[LEGACY_FAMILY_NAMES[0]]['ja'].encode('shift_jis')+b'X\0'
u.mem_write(0x7e002+26,longer)
call(addr('unpack'))
for off,dest in zip(LEGACY_FAMILY_NAMES,slots):
    assert read(dest,15)==read(0xc000+off,15) and read(dest+15,4)==b'FLAG'
assert read(0x7e002+26,len(longer))==longer
for i in range(2):assert read(addr('pool'+str(i)),22)==read(0x7f634+i*338,22)
def record(i,female=False):
    name=('Child%02d'%i).encode();return name+bytes(16-len(name))+bytes([i%14,rng.randrange(256),rng.randrange(256),(32 if female else 0)|rng.randrange(32)])+struct.pack('>H',600+i)
countries=[0x7f1c8,0x7f1e4]
for i in range(33):u.mem_write(0x7f1c8+i*28+26,b'\x80')
for family,country in enumerate(countries):
    u.mem_write(country+26,bytes([0x40+family*16]))
    legacy=b''.join(record(i, bool(i%2)) for i in range(5))
    u.mem_write(0x7f634+family*0x152,legacy)
    assert call(0x13ae2,country)==addr('pool'+str(family))
    if family==0:call(addr('reset'))
call(addr('reset'))
assert call(0x13ae2,0x7f200)==0
for family,country in enumerate(countries):
    pool=addr('pool'+str(family));other=addr('pool'+str(1-family))
    assert read(pool,110)==read(0x7f634+family*0x152,110)
    assert all(read(pool+i*22+19,1)==b'\x80' for i in range(5,16))
    for count in range(17):
        slots=b''.join(record(i) if i<count else bytes(19)+b'\x80\0\0' for i in range(16))
        u.mem_write(pool,slots);before=read(other,352)
        assert call(0x1ddba,country)==(pool+count*22 if count<16 else 0),count
        assert read(pool,352)==slots and read(other,352)==before
    # A grown/married/deceased child frees exactly that slot.
    for hole in range(16):
        u.mem_write(pool+hole*22+19,b'\x80');assert call(0x1ddba,country)==pool+hole*22
        u.mem_write(pool+hole*22+19,b'\0')

original=[b''.join(record(16*f+i,bool(i%2)) for i in range(16)) for f in range(2)]
for f in range(2):u.mem_write(addr('pool'+str(f)),original[f])
campaign=read(0x7e000,0x1da8)
call(addr('sync'))
for f in range(2):assert read(0x7f634+f*0x152,110)==original[f][:110]
# Full extension round trip; every field including all 15 possible name bytes.
for f in range(2):
    data=bytearray(original[f])
    for i in range(5,16):data[i*22:i*22+16]=bytes(65+(i%26) for _ in range(15))+b'\0'
    original[f]=bytes(data);u.mem_write(addr('pool'+str(f)),bytes(data))
u.mem_write(EXT-2,b'LK'+bytes(EXT_SIZE)+b'RIGHT')
call(addr('pack'));assert read(EXT-2,2)==b'LK' and read(EXT+EXT_SIZE,5)==b'RIGHT'
assert read(EXT,4)==struct.pack('>I',MAGIC)
assert read(EXT+4,2)==struct.pack('>H',sum(read(EXT+6,462))&65535)
assert call(addr('validate'))==1
valid_checksum=call(addr('load_checksum'),0,0x1d60)&65535
for f in range(2):u.mem_write(addr('pool'+str(f)),bytes(352))
call(addr('unpack'))
for f in range(2):assert read(addr('pool'+str(f)),352)==original[f]
for corrupt in (0,4,6,50,467):
    old=read(EXT+corrupt,1);u.mem_write(EXT+corrupt,bytes([old[0]^1]));assert call(addr('validate'))==0
    assert call(addr('load_checksum'),0,0x1d60)&65535 != valid_checksum
    u.mem_write(EXT+corrupt,old)
# Loading a native five-child save must clear extras from the previous family.
u.mem_write(EXT,bytes(EXT_SIZE));assert call(addr('validate'))==1
call(addr('unpack'))
for f in range(2):
    pool=addr('pool'+str(f));assert read(pool,110)==original[f][:110]
    assert all(read(pool+i*22+19,1)==b'\x80' for i in range(5,16))
# Native campaign backup/restore also covers the independent pools.
for f in range(2):u.mem_write(addr('pool'+str(f)),original[f])
call(0x314ea)
for f in range(2):u.mem_write(addr('pool'+str(f)),bytes([0xaa])*352)
call(0x31518)
for f in range(2):assert read(addr('pool'+str(f)),352)==original[f]
# The annual event dispatcher visits 16 active children in BOTH human families.
u.mem_write(0x82000,bytes.fromhex('206f0004522800104e75'))
call(0x1c9b6,0x82000)
for f in range(2):
    after=read(addr('pool'+str(f)),352);expected=bytearray(original[f])
    for i in range(16):expected[i*22+16]+=1
    assert after==expected
print('PASS: 0..16 children, hard stop at 16, every freed slot reused, both families isolated; all fields round-trip, corrupt and legacy saves, cancel restore, annual events')

# Native appointment/marriage gatherers: all sixteen entries and their real
# indexed reads, followed by each native epilogue. UI-only services are stubbed.
def ret(value=0):
    sp=u.reg_read(UC_M68K_REG_A7)
    u.reg_write(UC_M68K_REG_D0,value)
    u.reg_write(UC_M68K_REG_PC,int.from_bytes(read(sp,4),'big'))
    u.reg_write(UC_M68K_REG_A7,sp+4)
def args(n):return struct.unpack('>'+str(n)+'I',read(u.reg_read(UC_M68K_REG_A7)+4,4*n))
u.mem_write(0x7fd44,struct.pack('>I',countries[0]))
for female,start,selected,epilogue in ((False,0x23a4e,0x23b04,0x23bce),(True,0x23bd8,0x23c8c,0x23e9c)):
    u.mem_write(addr('pool0'),b''.join(record(i,female) for i in range(16)))
    seen=[]
    def menu_hook(uc,pc,size,data):
        if pc in (0x185e6,0x22f2c):ret(1)
        elif pc==0x23982:
            count,ptr,_=args(3);assert count&255==16
            assert read(ptr,64)==struct.pack('>16I',*[addr('pool0')+22*i for i in range(16)])
            seen.append('array');ret(15)
        elif pc==selected:
            assert u.reg_read(UC_M68K_REG_A2)==addr('pool0')+330
            seen.append('last');u.reg_write(UC_M68K_REG_PC,epilogue)
    h=u.hook_add(UC_HOOK_CODE,menu_hook);call(start);u.hook_del(h)
    assert seen==['array','last']

# Both failures used to go through the generic "nobody to assign" composer.
# Check the real dispatcher, including the oldest selectable daughter in slot 16.
from text_encoding import encode_fragment, encode_stream
pair_codes = {k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
no_daughter = encode_stream('У вас нет дочери,\nготовой выйти замуж',pair_codes)
no_groom = encode_fragment('Нет подходящего\nжениха',pair_codes)
for suitors,age,expected in [(0,None,no_daughter),(1,None,no_daughter),(0,7,no_daughter),(0,8,no_groom)]:
    vacant = bytes(19)+b'\x80\0\0'
    u.mem_write(addr('pool0'),vacant*16)
    if age is not None:
        child = bytearray(record(15,True)); child[16] = age
        u.mem_write(addr('pool0')+15*22,bytes(child))
    shown = []
    def refusal_hook(uc,pc,size,data):
        if pc==0x22f2c: ret(suitors)
        elif pc==0x1a810:
            shown.append(read(args(1)[0],80).split(b'\0')[0]); ret()
    h=u.hook_add(UC_HOOK_CODE,refusal_hook); call(0x23bd8); u.hook_del(h)
    assert shown==[expected],(suitors,age,shown)

# Succession builds sixteen adult previews in the enlarged local frame, uses
# the last child pointer and copies that preview before destroying all temps.
u.mem_write(addr('pool0'),b''.join(record(i) for i in range(16)))
u.mem_write(countries[0]+18,bytes(4)) # no province chain in this isolated fixture
u.mem_write(0x7ea2a,b'PROVINCE-GUARD')
succession=[];previews=[]
def successor_hook(uc,pc,size,data):
    if pc==0x16e30:ret(0x7eb14)
    elif pc==0x11dd6:ret(1) # only randomness is stubbed; native conversion runs
    elif pc==0x13c76:ret(0) # no existing adult relatives in this fixture
    elif pc in (0x1a75c,0x18e66,0x1348a,0x19f84,0x133e6,0x14da0):ret()
    elif pc==0x1706a:
        count,ptr,_=args(3);assert count&255==16
        frame=u.reg_read(UC_M68K_REG_A6)
        previews[:]=[frame-0x2cc+26*i for i in range(16)]
        assert read(ptr,64)==struct.pack('>16I',*previews)
        for i,p in enumerate(previews):assert read(p,8)==read(addr('pool0')+22*i,8)
        succession.append('array');ret(15)
    elif pc==0x13a70:ret(0x7e002)
    elif pc==0x17436:ret(1)
    elif pc==0x1c5f6:ret(1)
    elif pc==0x13a4c:ret(0x7e002)
    elif pc==0x13d0c:ret(0)
    elif pc==0x1a316:
        assert read(0x7e002,16)==read(addr('pool0')+330,16)
        assert read(addr('pool0')+330+19,1)[0]&128
        assert all(not read(addr('pool0')+22*i+19,1)[0]&128 for i in range(15))
        succession.append('selected');u.reg_write(UC_M68K_REG_PC,0x1a340)
    elif pc==0x1a348:
        assert all(read(p+23,1)[0]&128 for p in previews)
        succession.append('cleanup');u.reg_write(UC_M68K_REG_PC,0x1a384)
h=u.hook_add(UC_HOOK_CODE,successor_hook);call(0x19fd8,countries[0],0);u.hook_del(h)
assert succession==['array','selected','cleanup']
assert read(0x7ea2a,14)==b'PROVINCE-GUARD'

# The INIT overlay uses the same pools for scenario reset, transfer and aging.
u.mem_write(0x66000,files['INIT.PRG;1'])
u.mem_write(addr('pool1'),original[1]);u.mem_write(addr('pool0'),original[0])
call(addr('move_family'),0x7f6b6,0x7f564,0x152)
assert read(addr('pool0'),352)==original[1]
before=read(addr('pool1'),352)
u.mem_write(0x82000,bytes(208)+original[0][:110]+bytes(20))
call(addr('scenario_family'),0x82000,0x7f564,338)
assert read(addr('pool1'),352)==before
assert read(addr('pool0'),110)==original[0][:110]
assert all(read(addr('pool0')+i*22+19,1)==b'\x80' for i in range(5,16))
visited=[]
def age_hook(uc,pc,size,data):
    if pc==0x663ca:visited.append(args(2));ret()
u.mem_write(addr('pool0'),original[0])
h=u.hook_add(UC_HOOK_CODE,age_hook);call(0x66402,0x7f564,3);u.hook_del(h)
assert visited==[(addr('pool0')+22*i,3) for i in range(16)]
print('PASS: sixteen sons/daughters selected without stack damage; sixteenth successor, isolated previews and cleanup; INIT family reset, transfer and sixteen-child aging')

# Duplicate name/portrait detection must reach the added records, including
# family 1's sixteenth slot, before the native generators accept a candidate.
for family in range(2):
    call(addr('reset'))
    pool=addr('pool'+str(family));u.mem_write(pool+330,record(99))
    u.mem_write(0x82000,b'Child99\0')
    assert call(0x176f0,0x82000)==0
    assert call(0x18182,699)==0
    u.mem_write(pool+349,b'\x80')
    assert call(0x176f0,0x82000)==1
    assert call(0x18182,699)==1
print('PASS: duplicate names and generated portraits checked through child 16 of both families')
