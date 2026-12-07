"""Regenerate the two localized native-video caption sequences from the original disc."""
import argparse
import math
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import SEGA,read_json
from cinematics import ASSET,MAGIC,MOVIES
from disc import SECTOR,inventory,load_disc,payload
from title import localize_title,small_caption

# PS1 quantization uses the MPEG intra matrix. Each block contains a signed
# ten-bit DC, optional run/level AC values and an end-of-block marker.
MATRIX=np.array([[2,16,19,22,26,27,29,34],[16,16,22,24,27,29,34,37],
 [19,22,26,27,29,34,34,38],[22,22,26,27,29,34,37,40],[22,26,27,29,32,35,40,48],
 [26,27,29,32,35,40,48,58],[26,27,29,34,38,46,56,69],[27,29,35,38,46,56,69,83]])
COS=np.array([[math.cos((2*x+1)*k*math.pi/16)*(.5 if k else math.sqrt(1/8)) for x in range(8)] for k in range(8)])
ZIG=[(i,j-i) for j in range(15) for i in (range(max(0,j-7),min(7,j)+1) if j%2 else reversed(range(max(0,j-7),min(7,j)+1)))]
# Common MPEG-1 run/level codes. The escape represents every other value.
CODES={}
for run,seq in enumerate([[(3,2),(4,4),(5,5),(6,7),(38,8),(33,8),(10,10)],
 [(3,3),(6,6),(37,8),(12,10)],[(5,4),(4,7),(11,10)],[(7,5),(36,8)],[(6,5),(15,10)],[(7,6)],[(5,6)],[(4,6)],[(7,7)],[(5,7)],[(39,8)],[(35,8)],[(34,8)],[(32,8)]]):
    for level,(n,width) in enumerate(seq,1):
        for sign in (0,1):
            CODES[run,-level if sign else level]=format(n,f'0{width}b')+str(sign)
DC=[format(i,'010b') for i in range(1024)]
RUN=[format(i,'06b') for i in range(64)]


def transform(rgb):
    rgb=rgb.astype(float)
    rr,gg,bb=rgb.transpose(2,0,1)
    y=.299*rr+.587*gg+.114*bb-128
    cb=(-.168736*rr-.331264*gg+.5*bb).reshape(120,2,160,2).mean((1,3))
    cr=(.5*rr-.418688*gg-.081312*bb).reshape(120,2,160,2).mean((1,3))
    def tiled(plane):
        h,w=plane.shape
        return plane.reshape(h//8,8,w//8,8).transpose(2,0,1,3)
    lum=tiled(y)
    blocks=np.stack([tiled(cr),tiled(cb),lum[::2,::2],lum[1::2,::2],lum[::2,1::2],lum[1::2,1::2]],axis=2).reshape(-1,8,8)
    return COS@blocks@COS.T


def encode(rgb,capacity):
    coeff=transform(rgb)
    dcs=(np.rint(coeff[:,0,0]/2).astype(int).clip(-512,511)&1023).tolist()
    iy,ix=zip(*ZIG[1:])
    for scale in (4,6,8,10,14,18,24,32,48):
        levels=np.rint(coeff[:,iy,ix]*8/(scale*MATRIX[iy,ix])).astype(int).clip(-512,511)
        bits=[]; words=0
        for dc,row in zip(dcs,levels):
            bits.append(DC[dc]); prev=-1
            for column in np.flatnonzero(row).tolist():
                v=int(row[column]);run=column-prev-1;code=CODES.get((run,v))
                bits.append(code or '000001'+RUN[run]+DC[v&1023])
                words+=1;prev=column
            bits.append('10');words+=2
        bits.append('0111111111')
        joined=''.join(bits); joined+='0'*(-len(joined)%32)
        byte_data=int(joined,2).to_bytes(len(joined)//8,'big')
        frame=struct.pack('<4H',((words+63)//64)*32,0x3800,scale,2)+np.frombuffer(byte_data,'>u2').astype('<u2').tobytes()
        if len(frame)<=capacity:
            return frame
    raise ValueError('Frame exceeds original sector allocation')


def caption_mask(word,top):
    font=read_json(SEGA.parent/'mega-drive/translation/menu-font.json')
    mask=np.zeros((240,320),bool)
    width=sum(4 if c==' ' else 1+len(font[c][0]) for c in word)
    x=(320-2*width)//2
    for ch in word:
        if ch==' ':
            x+=8;continue
        glyph=np.array([[c=='1' for c in row] for row in font[ch]]).repeat(2,0).repeat(2,1)
        h,w=glyph.shape;mask[top:top+h,x:x+w]=glyph;x+=w+2
    return mask


def producer_credit(source,clean,mask,n):
    # The camera is stationary while the wolf jumps past the credit. Retain
    # the tree and clouds from the same shot and the brightness of this frame.
    # Interpolating the change above and below the letters also preserves fog.
    image=source.astype(float)
    reference=clean.astype(float)
    region=image[102:124,28:293]
    top=(image[99:103,28:293]-reference[99:103,28:293]).mean(0)
    bottom=(image[123:127,28:293]-reference[123:127,28:293]).mean(0)
    y=np.linspace(0,1,len(region))[:,None,None]
    field=reference[102:124,28:293]+top*(1-y)+bottom*y
    # Only replace dark strokes; feather the transition into the existing frame.
    x=np.arange(region.shape[1])[None,:,None]
    blend=np.clip(np.minimum(x,264-x)/6,0,1)*np.clip(np.minimum(y,1-y)*8,0,1)
    region+=np.maximum(0,field-region)*blend
    alpha=max(0,min(1,(n-243)/8,(287-n)/9))
    image[mask]*=1-.96*alpha
    return image.clip(0,255).astype('uint8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg',required=True)
    args=parser.parse_args()
    disc,_=load_disc();files=inventory(disc)
    original_title=payload(disc,*files['GRP/TITLE.BIN'])
    title=localize_title(original_title)
    colors=np.frombuffer(title[0xb60:0xd60],'<u2').astype(int)
    pal=np.stack([(colors>>(5*i)&31)*255/31 for i in range(3)],axis=1)
    title_rgb=pal[np.frombuffer(title[0xd60:],'u1').reshape(240,320)].astype('uint8')
    sky=pal[np.frombuffer(localize_title(original_title,sky_only=True),'u1').reshape(240,320)]
    xaxis=np.arange(320)[None,:]
    yaxis=np.arange(240)[:,None]
    ending=np.frombuffer((SEGA/'assets/ending-caption-pixels.bin').read_bytes(),'u1').reshape(16,80).repeat(3,0).repeat(3,1)
    mask=caption_mask('Историческая стратегия',108)
    credit=caption_mask('Ко Сибусава представляет',105)
    publisher=np.zeros((240,320),bool)
    pw,pp=small_caption('ПРЕДСТАВЛЯЕТ')
    for x,y in pp:
        px=160-pw+2*x+(9-y)//3
        publisher[144+2*y:146+2*y,px:px+2]=True
    raw=bytearray()
    ranges_by_movie=([(52,112),(243,287),(525,597)],[(1486,1519)],[(83,161)])
    for movie,(key,ranges) in enumerate(zip(MOVIES,ranges_by_movie)):
        lba,size=files[key]; stream=disc[lba*SECTOR:(lba+(size+2047)//2048)*SECTOR]
        caps={struct.unpack_from('<I',stream,i+32)[0]:2016*struct.unpack_from('<H',stream,i+30)[0] for i in range(0,len(stream),SECTOR) if stream[i+24:i+28]==MAGIC}
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'movie.str';src.write_bytes(stream)
            for lo,hi in ranges:
                cmd=[args.ffmpeg,'-loglevel','error','-f','psxstr','-i',str(src),'-map','0:v:0','-vf',f"select='between(n,{lo-1},{hi-1})'",'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
                buf=subprocess.run(cmd,capture_output=True,check=True).stdout
                frames=np.frombuffer(buf,np.uint8).reshape(-1,240,320,3)
                if len(frames)!=hi-lo+1:
                    raise ValueError('Unexpected decoded frame count')
                if lo==243:
                    clean_cmd=cmd.copy()
                    clean_cmd[clean_cmd.index('-vf')+1]="select='eq(n,205)'"
                    clean=np.frombuffer(subprocess.run(clean_cmd,capture_output=True,check=True).stdout,np.uint8).reshape(240,320,3)
                cache={}
                for j,source in enumerate(frames):
                    n=lo+j; im=source.copy()
                    if movie==2:
                        # The rotating KOEI logo remains above the caption.
                        # Reconstruct the black field and retain the moving
                        # light below the lettering during its reveal.
                        band=source[142:167].astype(float)
                        yy=np.linspace(0,1,len(band))[:,None,None]
                        background=source[141]*(1-yy)+source[167]*yy
                        im[142:167]=background.astype('uint8')
                        brightness=source[146:161].mean(2).max(0)
                        if n>=105:
                            alpha=np.full(320,np.percentile(brightness[83:237],85)/245)
                        else:
                            alpha=np.convolve(brightness,np.ones(15)/15,'same')/210
                        weights=np.broadcast_to(np.minimum(1,alpha)[None,:],publisher.shape)[publisher,None]
                        im[publisher]=im[publisher]*(1-weights)+246*weights
                    elif movie==1:
                        progress=min(1,(n-lo)/18)
                        background=round(246*(1-progress)**1.4)
                        im[:]=background
                        area=im[96:144,40:280]
                        area[ending==7]=round(background+(246-background)*progress)
                        area[ending==1]=round(background+(83-background)*progress)
                    elif lo==52:
                        # Keep the moving clouds, interpolate only the caption band.
                        edge=np.clip(np.minimum(xaxis-20,296-xaxis)/16,0,1).T
                        for y in range(94,134):
                            weight=(y-93)/41
                            smooth=(1-weight)*source[93]+weight*source[134]
                            mix=edge*np.clip((source[y].astype(float).mean(1)-smooth.mean(1))/36,0,1)[:,None]
                            im[y]=source[y]*(1-mix)+smooth*mix
                        alpha=max(0,min(1,(n-56)/11,(111-n)/12))
                        shadow=np.roll(mask,(2,2),(0,1))
                        im[shadow]=im[shadow]*(1-alpha*.75)
                        im[mask]=im[mask]*(1-alpha)+242*alpha
                    elif lo==243:
                        im=producer_credit(source,clean,credit,n)
                    else:
                        # The final native still uses the same composition as the movie.
                        # A feathered reveal follows the spark from the left to the right.
                        front=np.clip(((n-524)*7-xaxis)/18,0,1)
                        sky_mask=(np.clip(np.minimum(xaxis-17,302-xaxis)/12,0,1)*
                                  np.clip(np.minimum(yaxis-47,120-yaxis)/9,0,1))
                        sky_mask*=min(1,(n-524)/6)
                        glow=np.clip((source[:,:,2].astype(float)-source[:,:,0]-12)/70,0,1)
                        composite=sky*(1-front[:,:,None])+title_rgb*front[:,:,None]
                        mix=(sky_mask*(1-glow))[:,:,None]
                        im=source*(1-mix)+composite*mix
                        if n>=572:
                            full=np.clip(np.minimum(yaxis-29,149-yaxis)/8,0,1)*min(1,(n-571)/6)
                            im=im*(1-full[:,:,None])+title_rgb*full[:,:,None]
                        im=im.astype('uint8')
                    token=im.tobytes()
                    if token not in cache:
                        cache[token]=encode(im,caps[n])
                    coded=cache[token]
                    if len(coded)>caps[n]:
                        coded=encode(im,caps[n])
                    raw.extend(struct.pack('<BHI',movie,n,len(coded)));raw.extend(coded)
                print(key,lo,hi,flush=True)
    ASSET.write_bytes(zlib.compress(raw,9))

if __name__=='__main__':
    main()
