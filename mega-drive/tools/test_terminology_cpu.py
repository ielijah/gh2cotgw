"""Exercise native selector stack seams, redraw caching and all CD unit names."""
from pathlib import Path
import sys,json,struct,ast
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import encode
from terminology import NAMES,OBJECTS,PROMPTS,MERCHANT_PROMPTS
R=Path(__file__).resolve().parents[1]
rom=(R/'build/genghis2-ru-experimental.gen').read_bytes()
d=json.loads((R/'build/manifest.json').read_text('utf8'))['terminology']
cd=ast.parse((R.parent/'sega-cd/tools/recruitment_text.py').read_text('utf8'))
for node in cd.body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('NAMES','OBJECTS'):
        assert globals()[node.targets[0].id]==ast.literal_eval(node.value)
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x200000);u.mem_map(0xff0000,0x10000);u.mem_write(0,rom);u.reg_write(UC_M68K_REG_SR,0x2700)
events=[]
def string(a):return bytes(u.mem_read(a,128)).split(b'\0')[0]
def word(a):return int.from_bytes(u.mem_read(a,2),'big')
def hook(uc,pc,size,data):
    count={0x7b74:3,0x5b2a:2,0x7cca:1}.get(pc)
    if count is None:return
    sp=uc.reg_read(UC_M68K_REG_A7);args=struct.unpack('>'+str(count)+'I',uc.mem_read(sp+4,4*count))
    events.append((pc,string(args[0]) if pc==0x7cca else args))
    for reg in [UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_A0,UC_M68K_REG_A1]:uc.reg_write(reg,0x12345678)
    uc.reg_write(UC_M68K_REG_PC,int.from_bytes(uc.mem_read(sp,4),'big'));uc.reg_write(UC_M68K_REG_A7,sp+4)
u.hook_add(UC_HOOK_CODE,hook)
regs=[UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_D2,UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_D5,UC_M68K_REG_D6,UC_M68K_REG_D7,UC_M68K_REG_A0,UC_M68K_REG_A1,UC_M68K_REG_A2,UC_M68K_REG_A3,UC_M68K_REG_A4,UC_M68K_REG_A5,UC_M68K_REG_A6]
u.mem_write(0xff2a35,b'\x09');cases=0
contexts=[('province',0x2b278,0x2b2c8,UC_M68K_REG_D3,-22,16,16),('merchant',0x2d65c,0x2d6ac,UC_M68K_REG_D2,-6,16,16)]
contexts += [(mode,0xe4da,0xe52e,UC_M68K_REG_D4,-6,4,count) for mode,count in [('gift',10),('sell',11),('buy',12)]]
for mode,start,stop,unit_reg,local,cleanup,count in contexts:
    u.mem_write(0xffc800+local,b'\xff\xff')
    for unit in list(range(count))+[3,1,0,255]:
        for repeat in (False,True):
            old=word(0xffc800+local);events.clear()
            keep={reg:0xa000+i*0x111 for i,reg in enumerate(regs)}
            keep[unit_reg]=0xabc00000|unit;keep[UC_M68K_REG_A6]=0xffc800
            if mode in ('gift','sell','buy'):keep[UC_M68K_REG_D5]=count
            for reg,value in keep.items():u.reg_write(reg,value)
            guard=b'ARGS'*4+b'STACKGUARD';u.mem_write(0xffc000,guard);u.reg_write(UC_M68K_REG_A7,0xffc000)
            u.emu_start(start,stop,count=1000)
            assert u.reg_read(UC_M68K_REG_PC)==stop and u.reg_read(UC_M68K_REG_A7)==0xffc000+cleanup
            assert all(u.reg_read(reg)==v for reg,v in keep.items()),(mode,unit,'registers')
            assert bytes(u.mem_read(0xffc000,len(guard)))==guard
            if unit<count and unit!=old:
                if mode in ('province','merchant'):text=encode((PROMPTS if mode=='province' else MERCHANT_PROMPTS)[unit])
                else:
                    bank=int.from_bytes(rom[d['goods']+(count-10)*4:d['goods']+(count-10)*4+4],'big')
                    text=string(int.from_bytes(rom[bank+unit*4:bank+unit*4+4],'big'))
                assert events==[(0x7b74,(7,9,22)),(0x5b2a,(64,95)),(0x7cca,text)],(mode,unit,events)
                assert max(map(len,text.split(b'\n')))<=22 and len(text.split(b'\n'))==2
                assert word(0xffc800+local)==unit
            else:assert not events,(mode,unit)
            cases+=1
# Execute each expanded LINK/MOVEM and the original MOVEM/UNLK/RTS exit.
for entry,resume,exit_pc,local in [(0x2b12a,0x2b132,0x2b4f6,-22),(0x2d556,0x2d55e,0x2d8d6,-6),(0xe430,0xe438,0xe73c,-6)]:
    keep={reg:0xb000+i*0x111 for i,reg in enumerate(regs)}
    for reg,value in keep.items():u.reg_write(reg,value)
    u.mem_write(0xffc000,bytes.fromhex('001f0000'));u.reg_write(UC_M68K_REG_A7,0xffc000)
    u.emu_start(entry,resume,count=1000)
    assert u.reg_read(UC_M68K_REG_A6)==0xffbffc
    assert u.reg_read(UC_M68K_REG_A7)==0xffbffc+local-40
    assert word(0xffbffc+local)==65535
    for reg in regs[2:14]:u.reg_write(reg,0x77777777)
    u.emu_start(exit_pc,0x1f0000,count=1000)
    assert u.reg_read(UC_M68K_REG_A7)==0xffc004
    assert all(u.reg_read(reg)==keep[reg] for reg in regs[2:8]+regs[10:]),hex(entry)
print(f'PASS: {cases} draw/cache/invalid-ID cases; all selector frames and returns; 16 full CD names and inflections')
