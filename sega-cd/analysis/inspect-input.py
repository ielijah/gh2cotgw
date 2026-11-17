from pathlib import Path
import sys,struct,json
from capstone import Cs, CS_ARCH_M68K, CS_MODE_BIG_ENDIAN, CS_MODE_M68K_000
r=Path(__file__).resolve().parents[1]
mode=sys.argv[1]
if mode=='md': b=(r.parent/'mega-drive/rom/original.gen').read_bytes();base=0
elif mode=='sub':
 s=(r/'analysis'/sys.argv[2]).read_bytes();raw=s[229614:229614+0x80000];b=bytearray(raw);b[::2],b[1::2]=raw[1::2],raw[::2];base=0
 sys.argv.pop(2)
elif mode=='iso':
 v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'));b=(r/'disc'/v['image']).read_bytes();base=0
else: raise ValueError(mode)
if sys.argv[2]=='find':
 for needle in sys.argv[3:]:
  n=bytes.fromhex(needle);print(needle,[hex(i) for i in range(0,len(b)-len(n)+1,2) if b[i:i+len(n)]==n])
else:
 a,z=[int(x,16) for x in sys.argv[2:4]]
 for x in Cs(CS_ARCH_M68K,CS_MODE_BIG_ENDIAN|CS_MODE_M68K_000).disasm(b[a:z],a+base):
  print(f'{x.address:06x}: {x.bytes.hex():20} {x.mnemonic:10} {x.op_str}')
