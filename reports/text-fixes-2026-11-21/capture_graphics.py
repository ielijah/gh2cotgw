from pathlib import Path
import json,sys,numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'reports/text-audit-2026-11-21'));from emulator import png
sys.path.insert(0,str(R/'mega-drive/tools'));from graphics_codec import decode
records=json.loads((R/'reports/text-audit-2026-11-21/graphics/smd/graphics.json').read_text('utf8'))
before=(R/'mega-drive/rom/original.gen').read_bytes();after=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes()
pal=np.full((16,3),65,np.uint8);pal[14]=238;pal[15]=0;pal[8]=[232,208,100];pal[9]=[65,68,65]
for n in [0xdc,0xdd,0xde,0xdf,0xe0,0xe1,0xf0,4,5,6]:
 for tag,b in [('before',before),('after',after)]:
  a=int.from_bytes(b[0xa663c+n*4:0xa6640+n*4],'big');raw,_=decode(b[a:]);w=records[n]['width']
  px=np.frombuffer(raw,np.uint8);px=np.stack((px>>4,px&15),1).reshape(-1,8,8).reshape(-1,w//8,8,8).transpose(0,2,1,3).reshape(-1,w)
  png(O/f'smd-graphic-{n:02x}-{tag}.png',pal[px].repeat(4,0).repeat(4,1))
print('Extracted 10 before/after graphic resources from original/final SMD ROMs')
