from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cd-music'));import qa
from capture import wr
qa.O=Path(__file__).resolve().parent;O=qa.O
v=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'));im=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
payload={f['path']:im[f['lba']*2048:][:f['size']] for f in v['files']}
def refresh(source):
 s=bytearray(Path(source).read_bytes())
 for name,a in [('SMAIN.PRG;1',0xc000),('INIT.PRG;1',0x66000)]:
  b=payload[name];wr(s,a,b+(b'\0' if len(b)%2 else b''))
 return s
def entry(s,code):
 wr(s,0x7da00,code);struct.pack_into('<I',s,1016136,0x7da00);return s
if __name__=='__main__':
 s=refresh(qa.R/'analysis/qa-japan-release.state');wr(s,0x7fd54,b'\x08\0');entry(s,qa.call(0x67c1a)+qa.waitloop)
 (O/'fixture.state').write_bytes(s)
 qa.run('question',O/'fixture.state',600)
 print('PC',hex(struct.unpack_from('<I',(O/'question.state').read_bytes(),1016136)[0]))
