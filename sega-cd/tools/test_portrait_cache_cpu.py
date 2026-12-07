"""Exercise cache hits, real portrait bytes, bounds, IO failure and overlays."""
from pathlib import Path
import json,struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
from portrait_cache import HEADER,TABLE,DATA,CAPACITY,STRIDE,MAGIC

R=Path(__file__).resolve().parents[1]
m=json.loads((R/'build/manifest.json').read_text('utf8'))
d=m['text_compositor']['portrait_cache'];music=m['text_compositor']['cd_music']
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
def file(name):
    f=next(f for f in v['files'] if f['path']==name+';1')
    return im[f['lba']*2048:][:f['size']]
main=file('SMAIN.PRG');graphics=file('GH2GRP.DAT')
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000);u.mem_map(0,0x100000)
u.mem_write(0xc000,main)
def get(a,n=2):return int.from_bytes(u.mem_read(a,n),'big')
def put(a,v,n=2):u.mem_write(a,v.to_bytes(n,'big'))
def ret():
    sp=u.reg_read(UC_M68K_REG_A7);pc=get(sp,4)
    u.reg_write(UC_M68K_REG_A7,sp+4);u.reg_write(UC_M68K_REG_PC,pc)
events=[];position=0;failure=None;culture=0
def hook(uc,pc,size,data):
    global position
    sp=u.reg_read(UC_M68K_REG_A7)
    if pc==0xc1ee:
        cmd=get(sp+4,4);events.append(cmd)
        result=0
        if cmd==11:result=7 if failure!='open' else -1
        elif cmd==15:
            assert get(sp+8,4)==7
            position=get(sp+12,4);result=position if failure!='seek' else -1
        elif cmd==14:
            dst,n,fd=(get(sp+x,4) for x in (8,12,16))
            assert fd==7 and dst==0xbc000 and 0<n<=7*2048
            if failure=='read':result=-1
            else:
                u.mem_write(dst,graphics[position:position+n]);position+=n;result=n
        elif cmd==12:assert get(sp+8,4)==7
        else:raise AssertionError(cmd)
        u.reg_write(UC_M68K_REG_D0,result&0xffffffff);ret()
    elif pc==0x13a0a:u.reg_write(UC_M68K_REG_D0,culture);ret()
    elif pc==0xfdd4:
        src,dst,n=(get(sp+x,4) for x in (4,8,12))
        assert n==480
        assert dst==0x5db54 or DATA<=dst<=DATA+(CAPACITY-1)*STRIDE
        u.mem_write(dst,bytes(u.mem_read(src,n*2)));ret()
    elif pc in (0xc000+music['service'],0xc000+music['native_cd_stop']):ret()
    elif pc==0x15564:events.append('native');u.emu_stop()
u.hook_add(UC_HOOK_CODE,hook)
saved=[UC_M68K_REG_D2,UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_D5,UC_M68K_REG_D6,UC_M68K_REG_D7,
       UC_M68K_REG_A2,UC_M68K_REG_A3,UC_M68K_REG_A4,UC_M68K_REG_A5,UC_M68K_REG_A6]
def call(pc,*args,native=False):
    u.reg_write(UC_M68K_REG_SR,0x2000);u.reg_write(UC_M68K_REG_A7,0x90000)
    u.mem_write(0x90000,struct.pack('>'+'I'*(len(args)+1),0x82000,*args))
    for i,reg in enumerate(saved):u.reg_write(reg,0x12340000+i)
    u.emu_start(pc,0x82000,count=300000)
    if native:assert events[-1]=='native';return
    assert u.reg_read(UC_M68K_REG_PC)==0x82000,hex(u.reg_read(UC_M68K_REG_PC))
    assert u.reg_read(UC_M68K_REG_A7)==0x90004
    for i,reg in enumerate(saved):assert u.reg_read(reg)==0x12340000+i,(reg,hex(u.reg_read(reg)))
def index(p):return p if p<120 else 118+((p>>12)&7)*224+(((p>>9)&7)%7)*32+((p>>4)&31)
records=[0x7f564+338*f+26*i for f in range(2) for i in range(8)]
records += [0x7e002+26*i for i in range(109)]
children=m['text_compositor']['children_limit']
child_slots=[0xc000+children['pool'+str(f)]+22*i for f in range(2) for i in range(16)]
def reset(ids):
    global failure
    failure=None;events.clear();put(HEADER,0,4);put(0xc000+d['state'],0)
    u.mem_write(DATA,b'\xcc'*(STRIDE*CAPACITY));u.mem_write(DATA+STRIDE*CAPACITY,b'GUARDEND')
    from children_limit import MAGIC as CHILD_MAGIC
    put(0xc000+children['state'],CHILD_MAGIC,4)
    for a in child_slots:put(a+19,128,1)
    put(0x7fda6,0,1)
    for i,a in enumerate(records):
        u.mem_write(a,bytes(26));put(a+23,0 if i<len(ids) else 128,1)
        if i<len(ids):put(a+24,ids[i])
def verify(ids):
    expected=sorted(set(min(index(p),1909) for p in ids))
    count=get(HEADER+4);got=[get(TABLE+2*i) for i in range(count)]
    assert sorted(got)==expected,(got,expected)
    for slot,p in enumerate(got):
        off=0x235*2048+p*1024
        assert bytes(u.mem_read(DATA+slot*STRIDE,STRIDE))==graphics[off:off+STRIDE],(slot,p)
        events.clear();call(0x1555c,p)
        assert not events and get(0x5a122)==1
        assert bytes(u.mem_read(0x5db54,STRIDE))==graphics[off:off+STRIDE]
    assert bytes(u.mem_read(DATA+STRIDE*CAPACITY,8))==b'GUARDEND'
cases=0
for ids in ([],[1],[1,1,2,3,119],[0x8000,0x8e00,0x9fff,0xffff],list(range(92))):
    reset(ids);call(0xc000+d['warm']);assert get(0x59f50)==65535
    verify(ids);events.clear();call(0xc000+d['warm']);assert not events
    cases+=1
reset([1,3]);call(0xc000+d['warm']);old=bytes(u.mem_read(DATA,2*STRIDE))
put(records[2]+23,0,1);put(records[2]+24,0x8120)
events.clear();call(0xc000+d['warm']);assert events.count(11)==events.count(12)==1
assert bytes(u.mem_read(DATA,2*STRIDE))==old;verify([1,3,0x8120]);cases+=1
reset(list(range(92)));call(0xc000+d['warm'])
replacement=list(range(100,110))+list(range(10,92))
for a,p in zip(records,replacement):put(a+24,p)
events.clear();call(0xc000+d['warm']);verify(replacement)
assert get(HEADER+4)==92;cases+=1
# Exercise the tail of the 109-record list, both families, expanded children
# and the separate female preset bank used in the spouse selection screen.
reset([])
for a,p in [(records[15],51),(records[-1],0xc2f0)]:
    put(a+23,0,1);put(a+24,p)
for a,flag,p in [(child_slots[-1],0,43),(child_slots[12],32,5),(child_slots[1],32,0x8e00)]:
    put(a+19,flag,1);put(a+20,p)
put(0x7fda6,2,1);put(0x7f808+17,128,1);put(0x7f808+22+17,0,1);put(0x7f808+22+20,9)
call(0xc000+d['warm']);verify([51,0xc2f0,43,79,0x8e00,83]);cases+=1
# More live faces than slots: retain household priority, never loop or
# repeatedly reload the same full set at the next menu.
reset(list(range(105)));call(0xc000+d['warm']);verify(list(range(96)))
events.clear();call(0xc000+d['warm']);assert not events
put(records[0]+24,113);call(0xc000+d['warm']);verify([113]+list(range(1,96)));cases+=1
for bad in ('open','seek','read'):
    reset([1,2]);failure=bad;call(0xc000+d['warm'])
    assert get(HEADER+4)==0 and get(0xc000+music['state']+2)==0
    events.clear();call(0x1555c,1,native=True);cases+=1
# The real wrapper must keep caching inhibited throughout an overlay, restore
# depth on return, and preserve the overlay result.
reset([1]);u.mem_write(HEADER,bytes.fromhex('4eb9')+(0xc000+d['warm']).to_bytes(4,'big')+bytes.fromhex('702a4e75'))
call(0xdec0,HEADER);assert not events and get(0xc000+d['state'])==0
assert u.reg_read(UC_M68K_REG_D0)==42;cases+=1
for culture in range(8):
    reset([1]);u.reg_write(UC_M68K_REG_A7,0x90000);u.reg_write(UC_M68K_REG_A6,0x91111)
    u.mem_write(0x90000,struct.pack('>II',0x82000,0x7eb48))
    u.emu_start(0x1667c,0x16684,count=300000)
    assert u.reg_read(UC_M68K_REG_PC)==0x16684
    assert u.reg_read(UC_M68K_REG_A6)==0x8fffc and u.reg_read(UC_M68K_REG_A7)==0x8fff8
    assert get(0x8fff8,4)==0x7eb48
    if culture==6:assert not events and get(HEADER,4)==0
    else:assert get(HEADER,4)==MAGIC and get(HEADER+4)==1
    cases+=1
print(f'PASS: {cases} portrait cache/append/IO-failure/overlay scenarios and byte-exact portrait hits')
