from pathlib import Path
import json,sys
r=Path(__file__).resolve().parents[2]
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'));im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes()
m=json.loads((r/'build/manifest.json').read_text('utf8'))
s=bytearray(Path(sys.argv[1]).read_bytes())
for name,a in [('SMAIN.PRG;1',0xc000),('HEX.PRG;1',0x66000)]:
 f=next(f for f in v['files'] if f['path']==name);size=m['harem_success'].get('resized_files',{}).get(name,f['size']);b=im[f['lba']*2048:f['lba']*2048+size]
 if len(b)%2:b+=b'\0'
 z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];s[229614+a:229614+a+len(b)]=z
Path(sys.argv[2]).write_bytes(s)
