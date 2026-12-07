"""Adapt the project's brush title and blinking START prompt to the PS1 palette."""
import struct
import hashlib
from analyze import SEGA,read_json


def small_caption(text,compact=False):
    family='menu-font.json' if compact else 'intro-italic-font.json'
    font=read_json(SEGA.parent/'mega-drive/translation'/family)
    if compact:
        font['Я']=['01111','10001','10001','10001','01111','00101','01001','10001','10001']
    width=sum(4 if c==' ' else len(font[c][0])+1 for c in text)-1
    result=set();left=0
    for ch in text:
        if ch==' ':
            left+=4
            continue
        glyph=font[ch]
        for y,row in enumerate(glyph):
            for x,bit in enumerate(row):
                if bit=='1':
                    result.add((left+x,y+(9 if compact else 10)-len(glyph)))
        left+=len(glyph[0])+1
    return width,result


def localize_publisher_still(original):
    # The game's ending swaps every 16-bit pixel before sending it to VRAM.
    # Keep the original copyright holder and the logo above this line.
    if len(original)!=320*240*2:
        raise ValueError('Unexpected publisher ending card')
    out=bytearray(original)
    for y in range(170,190):
        begin=2*(y*320+70)
        out[begin:begin+360]=bytes(360)
    width,pixels=small_caption('СДЕЛАНО В ЯПОНИИ')
    scale=1.6
    left=round((320-scale*width)/2)
    for y in range(17):
        for x in range(round(width*scale)+4):
            samples=sum((int((x+sx-(16-y)*.16)//scale),int((y+sy)//scale)) in pixels
                        for sx in (.125,.375,.625,.875) for sy in (.125,.375,.625,.875))
            if samples:
                shade=round(31*samples/16)
                struct.pack_into('>H',out,2*((171+y)*320+left+x),shade*0x421)
    return out


def localize_alternate(original):
    """Translate the smaller title and its 80×16 PUSH START texture in OPEN.BIN."""
    if hashlib.sha256(original).hexdigest()!='0d249bc7b13a242912d88cf59337e6eb43b926b031ba20b1c22016c6e5d8fa4f':
        raise ValueError('Unexpected alternate PS1 title sheet')
    art=(SEGA/'assets/title-russian-pixels.bin').read_bytes()
    prompt=(SEGA/'assets/title-prompt-russian-pixels.bin').read_bytes()
    image=bytearray(256*240)
    for y in range(88):
        for x in range(192):
            v=art[y*192+x]
            if v:
                # The two original lettering tones and the subtitle plaque
                # use the limited gold/olive palette of this alternate sheet.
                image[(y+72)*256+x+32]={1:7,2:2,3:4,4:6}[v]
    # Keep the physical START button name and use the project's Russian
    # bitmap for НАЖМИ. Both words fit the native 80-pixel sprite.
    font=read_json(SEGA.parent/'mega-drive/translation/menu-font.json')
    tex=bytearray(80*16)
    label='Нажми'
    left=2
    for ch in label:
        rows=font[ch]
        for y,row in enumerate(rows):
            for x,v in enumerate(row):
                if v=='1':tex[(4+y)*80+left+x]=14
        left+=len(rows[0])+1
    for y in range(16):
        for x in range(40):
            p=prompt[y*144+80+x]
            if p:tex[y*80+x+38]=14 if p==13 else 13
    return original[:512]+tex+original[0x700:0x900]+image


def localize_title(original, sky_only=False):
    out=bytearray(original)
    if len(out)!=0xd60+320*240:
        raise ValueError('Unexpected PS1 title screen dimensions')
    image=bytearray(out[0xd60:])
    colors=[(v&31,v>>5&31,v>>10&31) for (v,) in struct.iter_unpack('<H',out[0xb60:0xd60])]
    # The PS1 has a single flattened sky and logo. The lettering is white
    # and violet, colours absent from the olive sky around these two regions.
    # Sample nearby sky on both sides of each stroke, retaining the native CLUT.
    mask=set()
    for top,bottom,left,right in [(44,59,30,138),(63,118,32,279)]:
        for y in range(top,bottom):
            for x in range(left,right):
                r,g,b=colors[image[y*320+x]]
                if b>g+2 or min(r,g,b)>23:
                    for yy in range(max(top,y-2),min(bottom,y+3)):
                        for xx in range(max(left,x-2),min(right,x+3)):
                            mask.add((xx,yy))
    near={}
    for x,y in mask:
        weights=[]
        for dx,dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]:
            n=1
            while (x+dx*n,y+dy*n) in mask:
                n+=1
            color=colors[image[(y+dy*n)*320+x+dx*n]]
            weights.append((1/(n*n*(dx*dx+dy*dy)),color))
        total=sum(v for v,_ in weights)
        key=tuple(round(sum(w*c[k] for w,c in weights)/total) for k in range(3))
        if key not in near:
            near[key]=min(range(1,256),key=lambda j:sum((a-b)**2 for a,b in zip(key,colors[j])))
        image[y*320+x]=near[key]
    if sky_only:
        return bytes(image)
    # Remove the country-of-manufacture letters from the hill, retaining the
    # neighbouring native texture and the copyright owner on the same line.
    baseline=bytes(image)
    for y in range(191,203):
        for x in range(170,244):
            near_ink=any(min(colors[baseline[yy*320+xx]])>12 for yy in range(y-1,y+2) for xx in range(x-1,x+2))
            if near_ink:image[y*320+x]=baseline[(y+12)*320+x]
    _,notice=small_caption('Сделано в Японии',compact=True)
    for x,y in notice:
        pos=(191+y)*320+172+x
        image[pos+321]=1
    for x,y in notice:
        image[(191+y)*320+172+x]=255
    art=(SEGA/'assets/title-russian-pixels.bin').read_bytes()
    if len(art)!=192*88 or set(art)!=set(range(5)):
        raise ValueError('Unexpected Russian title artwork')
    for y in range(70):
        for x in range(192):
            ink=art[y*192+x]
            if ink:
                image[(y+50)*320+64+x]={3:112,4:255}[ink]
    # The original plaque keeps its bevel and the copyright at its foot.
    for y in range(120,137):
        image[y*320+69:y*320+249]=bytes([68])*180
    for y in range(18):
        for x in range(192):
            if art[(70+y)*192+x]==1:
                image[(120+y)*320+64+x]=250
    font=read_json(SEGA.parent/'mega-drive/translation/menu-font.json')
    left=34
    for c in 'Историческая стратегия':
        if c==' ':
            left+=4
            continue
        rows=font[c]
        for y,row in enumerate(rows):
            for x,bit in enumerate(row):
                if bit=='1':
                    image[(40+y)*320+left+x+1]=30
        for y,row in enumerate(rows):
            for x,bit in enumerate(row):
                if bit=='1':
                    image[(39+y)*320+left+x]=144
        left+=len(rows[0])+1
    out[0xd60:]=image
    # The PS1 sprite is 60x40. Reflow the existing Sega artwork into two rows.
    prompt=(SEGA/'assets/title-prompt-russian-pixels.bin').read_bytes()
    tex=bytearray(60*40)
    for begin,end,top in [(24,72,3),(80,120,21)]:
        for y in range(16):
            for x in range(begin,end):
                ink=prompt[y*144+x]
                if ink:
                    tex[(top+y)*60+(60-(end-begin))//2+x-begin]=20 if ink==13 else 9
    out[512:0xb60]=tex
    return out
