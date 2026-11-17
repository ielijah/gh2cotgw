from pathlib import Path
import json, sys, struct
from capstone import Cs, CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000
r=Path(__file__).resolve().parents[1]
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'))
image=(r/'disc'/v['image']).read_bytes()
files={f['path']:image[f['lba']*2048:f['lba']*2048+f['size']] for f in v['files']}
if sys.argv[1]=='asm':
    f=sys.argv[2]+'.PRG;1';a,b=[int(x,16) for x in sys.argv[3:5]];load=0xc000 if f.startswith('SMAIN') else 0x66000
    for x in Cs(CS_ARCH_M68K,CS_MODE_BIG_ENDIAN|CS_MODE_M68K_000).disasm(files[f][a:b],a):
        print(f'{x.address:06x} ({x.address+load:06x}): {x.bytes.hex():20} {x.mnemonic:10} {x.op_str}')
elif sys.argv[1]=='refs':
    b=files[sys.argv[2]+'.PRG;1']
    for value in sys.argv[3:]:
        key=struct.pack('>I',int(value,16));print(value,[hex(p) for p in range(0,len(b)-3,2) if b[p:p+4]==key])
elif sys.argv[1]=='data':
    b=files[sys.argv[2]+'.PRG;1'];a,z=[int(x,16) for x in sys.argv[3:5]]
    print(b[a:z].hex())
elif sys.argv[1] in ('text','offset'):
    for name in ('gameplay-dialogue','interface','relocated-text'):
        for e in json.loads((r/f'translation/{name}.json').read_text('utf8')):
            if (any(t.lower() in e['ru'].lower() for t in sys.argv[2:]) if sys.argv[1]=='text' else e['offset'].upper() in [t.upper() for t in sys.argv[2:]]):
                print(name,json.dumps(e,ensure_ascii=False))
                f=e['file'];load=0xc000 if f.startswith('SMAIN') else 0x66000
                key=struct.pack('>I',load+int(e['offset'],16));b=files[f]
                print('refs',','.join(f'{p:X}' for p in range(0,len(b)-3,2) if b[p:p+4]==key))
