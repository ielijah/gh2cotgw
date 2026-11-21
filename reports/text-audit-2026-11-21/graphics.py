"""Re-extract both graphic banks from the current images (no repainting)."""
from pathlib import Path
import sys,json,struct,hashlib
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(O));from emulator import png
import numpy as np
dest=O/'graphics/cd';dest.mkdir(parents=True,exist_ok=True)
p=R/'sega-cd/analysis/rare-graphics-audit/audit.py'
src=p.read_text('utf8').replace('O=Path(__file__).resolve().parent\nR=O.parents[1]',f'O=Path({str(dest)!r})\nR=Path({str(R/"sega-cd")!r})')
g={ '__file__':str(p),'__name__':'__main__' };exec(compile(src,str(p),'exec'),g)
sys.path.insert(0,str(R/'mega-drive/tools'));from graphics_codec import decode
rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes();widths=json.loads((R/'sega-cd/analysis/graphics-audit-widths.json').read_text('utf8'))
dest=O/'graphics/smd';dest.mkdir(parents=True,exist_ok=True);records=[];images=[]
for n in range(255):
 a=int.from_bytes(rom[0xa663c+n*4:0xa6640+n*4],'big');raw,_=decode(rom[a:]);w=widths[f'{n:02X}']
 if len(raw)//32%(w//8):w=8 if len(raw)==32 else 16
 im=g['tiled'](raw,w);images.append(im);records.append(dict(resource=f'{n:02X}',offset=a,width=w,height=len(im),sha256=hashlib.sha256(raw).hexdigest()))
cw=max(x.shape[1] for x in images)+8;ch=max(x.shape[0] for x in images)+12
for start in range(0,255,64):
 a=np.zeros((ch*8,cw*8),dtype='uint8')
 for k,im in enumerate(images[start:start+64]):
  x=k%8*cw;y=k//8*ch;g['label'](a,x,y,start+k);a[y+8:y+8+len(im),x:x+im.shape[1]]=im
 png(dest/f'icons-{start:02x}.png',g['palette'][a].repeat(2,0).repeat(2,1))
(dest/'graphics.json').write_text(json.dumps(records,indent=2),'utf8')
print('SMD 255 graphic resources extracted')
