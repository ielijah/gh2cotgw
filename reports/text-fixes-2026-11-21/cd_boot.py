from pathlib import Path
import sys,json,struct
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'reports/text-audit-2026-11-21'));from emulator import *
e=Emulator(R/'sega-cd/build/playable-dub/game.cue')
route=json.loads((R/'sega-cd/analysis/bulk-review-inputs.json').read_text('utf8'))
e.run(5801,route['inputs']);e.shot(O/'cd-memory.png');s=e.state();(O/'cd-memory.state').write_bytes(s)
def rd(a,n):
 b=s[229614+a:229614+a+n];z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];return bytes(z)
print('PC',hex(struct.unpack_from('<I',s,1016136)[0]))
print('list',rd(0x8c000,128).hex())
print('text',rd(0x59ec8,128).hex())
e.close()
