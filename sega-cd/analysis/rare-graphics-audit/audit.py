"""Read-only audit of the current disc; renders graphics from native pointers."""
from pathlib import Path
import json, sys, struct, hashlib, re
import numpy as np

O=Path(__file__).resolve().parent
R=O.parents[1]
sys.path.insert(0,str(R/'tools'))
from koei_decode import decode
from emulate import png
from opening_text import canvas
from ending_graphics import FIELDS

v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'))
m=json.loads((R/'build/manifest.json').read_text('utf8'))
im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
src=(R/'disc'/v['image']).read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
original={f['path']:src[f['lba']*2048:][:f['size']] for f in v['files']}
assert hashlib.sha256(im).hexdigest()==m['iso_sha256']
palette=np.array([(32,32,32),(255,255,255),(220,80,50),(240,150,70),(230,205,120),(130,190,110),(70,170,140),(90,90,90),(80,125,210),(150,100,180),(205,120,160),(80,60,50),(110,140,110),(150,150,150),(210,210,210),(0,0,0)],dtype=np.uint8)

def tiled(raw,w):
    assert len(raw)%32==0 and len(raw)*2%w==0
    a=np.frombuffer(raw,dtype=np.uint8)
    p=np.stack((a>>4,a&15),axis=1).reshape(-1,8,8)
    return p.reshape(-1,w//8,8,8).transpose(0,2,1,3).reshape(-1,w)

def save(name,p,scale=3):
    rgb=palette[p].repeat(scale,0).repeat(scale,1)
    png(O/name,rgb.shape[1],rgb.shape[0],rgb.tobytes())

digits=['111101101101111','010110010010111','111001111100111','111001111001111','101101111001001','111100111001111','111100111101111','111001001001001','111101111101111','111101111001111','010101111101101','110101110101110','111100100100111','110101101101110','111100110100111','111100110100100']
def label(a,x,y,n):
    for k,c in enumerate(f'{n:02X}'):
        p=np.array([int(v)*4 for v in digits[int(c,16)]],dtype=np.uint8).reshape(5,3)
        a[y:y+5,x+4*k:x+4*k+3]=p

g=files['GH2GRP.DAT;1'];old=original['GH2GRP.DAT;1']
widths=json.loads((R/'analysis/graphics-audit-widths.json').read_text('utf8'))
ptr=struct.unpack_from('>255I',g,0x939c);optr=struct.unpack_from('>255I',old,0x939c)
records=[];images=[]
for n,p in enumerate(ptr):
    raw,used=decode(g[p-0xb2800:]);before,_=decode(old[optr[n]-0xb2800:])
    w=widths[f'{n:02X}'];a=tiled(raw,w);images.append(a)
    records.append(dict(resource=f'{n:02X}',offset=p-0xb2800,size=len(raw),width=w,height=a.shape[0],changed=raw!=before,sha256=hashlib.sha256(raw).hexdigest()))
cellw=max(a.shape[1] for a in images)+8;cellh=max(a.shape[0] for a in images)+12
for start in range(0,255,64):
    sheet=np.zeros((cellh*8,cellw*8),dtype=np.uint8)
    for i,a in enumerate(images[start:start+64]):
        x=i%8*cellw;y=i//8*cellh;label(sheet,x,y,start+i)
        sheet[y+8:y+8+a.shape[0],x:x+a.shape[1]]=a
    save(f'icons-{start:02x}.png',sheet,2)
for n in [8,0x2d,0x2e,0x2f,0x30,0x31,0x32,0x33,0x34,0xe7]:save(f'icon-{n:02x}.png',images[n],8)
catalog=[]
for e in m['catalog_graphics']['labels']:
    p=struct.unpack_from('>I',g,e['pointer_offset'])[0]+0x273000
    assert p==e['new_offset']
    raw,_=decode(g[p:]);assert hashlib.sha256(raw).hexdigest()==e['raw_sha256']
    catalog.append(tiled(raw,32))
save('catalog.png',np.concatenate(catalog,0),3)

oe=files['G2GRPOE.DAT;1']
for off,w,h,title in ((0xf0,14,2,'presents'),(0x128,24,3,'genre'),(0x1b8,28,2,'producer')):
    save('opening-'+title+'.png',np.array(canvas(oe,off,w,h,oe[0x356:0x356+0x17e*32],0x2c0)))
save('opening-quote.png',np.array(canvas(oe,0x3800,28,22,oe[0x3800+0x354c:0x3800+0x354c+0x263*32],0x200)))
titlebank=oe[0x3800+0x22a3c:0x3800+0x247b0]
save('title.png',np.array(canvas(oe,0x3800+0x3314,24,11,titlebank,0x200)))
save('title-start.png',np.array(canvas(oe,0x3800+0x247b8,18,2,titlebank,0x200)))
for i,(mp,tiles,first) in enumerate(FIELDS):save(f'ending-{i}.png',tiled(oe[tiles:tiles+448],56),4)

entries=m['applied']+m['text_compositor']['relocated_texts']
rare=[e for e in entries if (e['file']=='SMAIN.PRG;1' and (0x27776<=int(e['offset'],16)<=0x27e92 or 0x2aad0<=int(e['offset'],16)<=0x2b06a)) or e.get('kind') in ('ending_caption','unification_chronicle','narrative','xxx_dialogue','event','composite_event')]
for e in rare:
    a=int(e['offset'],16);load=0xc000 if e['file']=='SMAIN.PRG;1' else 0x66000
    refs=[f'{i:X}' for i in range(0,len(original[e['file']])-3,2) if original[e['file']][i:i+4]==struct.pack('>I',load+a)]
    e['original_direct_references']=refs
    if 'storage_offset' in e:
        e['current_bytes']=files['SMAIN.PRG;1'][e['storage_offset']:].split(b'\0',1)[0].hex()
    else:e['current_bytes']=files[e['file']][a:].split(b'\0',1)[0].hex()
(O/'rare-texts.json').write_text(json.dumps(rare,ensure_ascii=False,indent=2)+'\n','utf8')
(O/'graphics.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],icons=records,catalog=m['catalog_graphics']['labels']),ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS',len(records),'common graphics,',len(catalog),'catalog graphics; opening/title/5 endings extracted;',len(rare),'rare/system/ending text fields')
