from pathlib import Path
import sys,json,struct,hashlib,shutil
import numpy as np
O=Path(__file__).resolve().parent;R=O.parents[1];sys.path.insert(0,str(O));from emulator import png
sys.path.insert(0,str(R/'sega-cd/tools'));from koei_decode import decode
def tiled(raw,w):
 a=np.frombuffer(raw,np.uint8);p=np.stack((a>>4,a&15),1).reshape(-1,8,8);return p.reshape(-1,w//8,8,8).transpose(0,2,1,3).reshape(-1,w)
pal=np.full((16,3),65,np.uint8);pal[14]=238;pal[15]=0
v=json.loads((R/'sega-cd/analysis/disc-inventory.json').read_text('utf8'));b=(R/'sega-cd/build/genchou-hishi-ru-experimental.iso').read_bytes();f=next(f for f in v['files'] if f['path']=='GH2GRP.DAT;1');g=b[f['lba']*2048:f['lba']*2048+f['size']]
for i,a in enumerate([0x3093ba,0x30944e,0x3094e8]):
 assert int.from_bytes(g[0x30971c+i*4:0x309720+i*4],'big')+0x273000==a
 raw,_=decode(g[a:]);png(O/f'graphics/cd/unused-{i+5}.png',pal[tiled(raw,32)].repeat(6,0).repeat(6,1))
rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes();records=json.loads((O/'graphics/smd/graphics.json').read_text('utf8'));out=[]
palette=np.array([(32,32,32),(255,255,255),(220,80,50),(240,150,70),(230,205,120),(130,190,110),(70,170,140),(90,90,90),(80,125,210),(150,100,180),(205,120,160),(80,60,50),(110,140,110),(150,150,150),(210,210,210),(0,0,0)],dtype=np.uint8)
for n in [4,5,6,0xdc,0xdd,0xde,0xdf,0xe0,0xe1,0xf0]:
 rec=records[n];raw,_=decode(rom[rec['offset']:]);png(O/f'graphics/smd/remaining-{n:02x}.png',palette[tiled(raw,rec['width'])].repeat(6,0).repeat(6,1));out.append(rec)
(O/'graphics/smd/remaining.json').write_text(json.dumps(out,indent=2),'utf8')
# Earlier extracted decorative backgrounds: revalidate the original resource
# range against the current image, and label the images as archival extraction.
orig=(R/'sega-cd/disc'/v['image']).read_bytes();old=orig[f['lba']*2048:f['lba']*2048+f['size']]
a,z=0x9f*2048,0xd5*2048;assert old[a:z]==g[a:z]
for tag in ['scene-'+str(i) for i in range(9)]+['scene-4-detail','scene-7-detail']:
 shutil.copyfile(R/'sega-cd/analysis/rare-graphics-audit'/(tag+'.png'),O/'graphics/cd'/(tag+'.png'))
(O/'graphics/cd/decorative-validation.json').write_text(json.dumps(dict(file='GH2GRP.DAT;1',start=a,end=z,sha256=hashlib.sha256(g[a:z]).hexdigest(),method='Earlier extracted scene images; source resource range matches original/current image byte for byte. Not a newly captured gameplay frame.'),indent=2),'utf8')
print('Extracted unused graphics; revalidated decorative resource range')
