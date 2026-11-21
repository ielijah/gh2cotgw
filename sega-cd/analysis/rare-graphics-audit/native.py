"""Native-renderer fixtures and guards for rare-event text/unused graphics."""
from pathlib import Path
import sys,json,struct,hashlib
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(R/'analysis/cd-music'));import qa
sys.path.insert(0,str(R/'tools'));from capture import wr
from text_encoding import encode,encode_stream
qa.O=O;m=qa.m
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
entries={(e['file'],int(e['offset'],16)):e for e in m['applied']+m['text_compositor']['relocated_texts']}
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
def raw(off,file='SMAIN.PRG;1'):
    e=entries[file,off]
    b=files['SMAIN.PRG;1'][e['storage_offset']:] if 'storage_offset' in e else files[file][off:]
    return b.split(b'\0',1)[0]

rare=json.loads((O/'rare-texts.json').read_text('utf8'))
for e in rare:
    expected=encode_stream(e['ru'],pairs) if '\x1b' in e['ru'] or '%s' in e['ru'] or e.get('native_stream') else encode(e['ru'],pairs,formatted='%' in e['ru'])
    actual=raw(int(e['offset'],16),e['file'])
    assert actual in (expected,expected+b'\x1bW'),(e['file'],e['offset'],actual.hex(),expected.hex())
print('PASS: all',len(rare),'rare-event/system/ending fields match Russian bytes in current ISO',flush=True)

# The native catalogue loader explicitly skips graphic indices >= 5.
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_CODE
from unicorn.m68k_const import *
u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN);u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
u.mem_map(0,0x100000);u.mem_write(0x66000,files['INIT.PRG;1'])
g=files['GH2GRP.DAT;1'];u.mem_write(0x94000,g[0x307000:0x309800])
seen=[]
def hook(uc,pc,size,data):
    if pc in (0xd4d4,0xe832,0xc0f4):
        sp=uc.reg_read(UC_M68K_REG_A7)
        ret=int.from_bytes(uc.mem_read(sp,4),'big')
        if pc==0xd4d4:seen.append(int.from_bytes(uc.mem_read(sp+8,4),'big'))
        uc.reg_write(UC_M68K_REG_A7,sp+4);uc.reg_write(UC_M68K_REG_PC,ret)
u.hook_add(UC_HOOK_CODE,hook)
for i in range(8):
    seen.clear();u.mem_write(0xf0000,struct.pack('>IIII',0xe0000,2,2,i));u.reg_write(UC_M68K_REG_A7,0xf0000)
    u.emu_start(0x68782,0xe0000,count=2000)
    assert seen==([struct.unpack_from('>I',g,0x309708+i*4)[0]] if i<5 else []),(i,seen)
print('PASS: native catalogue only loads indices 0..4; Japanese graphic labels 5..7 are skipped',flush=True)

assert (R/'analysis/turn-deployment/cold-hash.txt').read_text()==m['iso_sha256']
base=(R/'analysis/turn-deployment/background.state').read_bytes()
screens=[]
def speech(tag,b,frames=300):
    s=bytearray(base);wr(s,0x7d800,b+b'\0')
    code=qa.call(0x130aa,0x7d800)+qa.waitloop
    wr(s,0x7da00,code);struct.pack_into('<I',s,1016136,0x7da00)
    path=O/(tag+'-driver.state');path.write_bytes(s)
    qa.run(tag,path,frames)
    screens.append(tag)
for off,tag in [(0x27c2a,'changchun-rumour'),(0x27c02,'changchun-invitation'),(0x27ae8,'changchun-question'),(0x27ace,'changchun-insist'),(0x27b12,'changchun-medicine'),(0x27b2c,'changchun-immortality'),(0x27b58,'changchun-honesty'),(0x27b74,'changchun-apology'),(0x27b98,'changchun-strength'),(0x27834,'old-age'),(0x27a88,'rich-harvest'),(0x2abde,'unformatted-memory'),(0x2ad58,'insufficient-memory')]:speech(tag,raw(off))
name=encode('Темучин',pairs);wife=encode('Бортэ',pairs)
speech('birth',name+raw(0x270a4)+raw(0x277fc)+raw(0x277f4)+raw(0x277ee)+wife+raw(0x277e0))
speech('wife-death',raw(0x2793e)+wife+raw(0x277c0))
speech('successor',name+raw(0x278aa))
speech('rebellion',encode('Монголия',pairs)+raw(0x29840))
for off,tag in [(0x27988,'epidemic'),(0x2798e,'drought'),(0x27994,'typhoon'),(0x2799a,'cold'),(0x279a0,'sandstorm')]:speech(tag,raw(0x27a02)+raw(off)+raw(0x279f0))
(O/'native-report.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],verified_russian_fields=len(rare),catalogue_loaded_indices=list(range(5)),catalogue_skipped_indices=[5,6,7],screens=screens,method='Prepared calls to current native renderer; not natural random-event playthrough'),ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS:',len(screens),'native rare-event/system message screenshots')
