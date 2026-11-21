"""Eighth Start-menu item: optional generated portraits, saved in unused bit 6."""
import struct
from text_encoding import encode_stream
TEXTS=[dict(ru='Новые карточки:')]

def portrait_icon():
 """Two framed portrait cards, in the native menu palette and 32x16 tiles."""
 p=[[9]*32 for _ in range(16)]
 def box(x0,y0,x1,y1,color):
  for y in range(y0,y1):
   for x in range(x0,x1):p[y][x]=color
 # Exact surround used by the adjacent native pictorial buttons: palette 9
 # is the brown surround, A the dark inset, F the black recessed border.
 box(0,0,1,16,15);box(0,15,32,16,15)
 box(4,1,29,14,15);box(4,2,28,14,10)
 # Two overlapping portrait cards stay completely inside that inset.
 box(15,4,25,13,15);box(16,5,24,12,3)
 box(8,3,20,13,15);box(9,4,19,12,14)
 box(12,5,16,6,6);box(12,6,16,8,8);box(13,8,15,9,8)
 box(11,9,17,10,2);box(10,10,18,12,2)
 raw=bytearray(256)
 for y in range(16):
  for x in range(0,32,2):raw[(y//8*4+x//8)*32+y%8*4+x%8//2]=(p[y][x]<<4)|p[y][x+1]
 return bytes(raw)

def allocate(reserve,put,pairs,Code):
 text=reserve(32,'harem_option_text');put(text,encode_stream(TEXTS[0]['ru'],pairs)+b'\0')
 label=reserve(256,'harem_option_label')
 put(label,portrait_icon())
 handler=reserve(64,'harem_option_toggle')
 # Native boolean dialog uses positive bits. Invert only our bit around it,
 # so the saved zero/default means generated cards ON, including old saves.
 toggle=bytes.fromhex('0a3900400007fd584879'+f'{0xc000+text:08x}'+'487800404eb900031d16508f0a3900400007fd5870004e75')
 put(handler,toggle)
 table=reserve(32,'harem_option_dispatch')
 put(table,struct.pack('>8I',0x31fc6,0x321fe,0x31dd8,0x31dec,0x31e14,0x31e00,0x322c6,0xc000+handler))
 draw=reserve(192,'harem_option_draw')
 c=Code();c.emit('48e7fffe2f2f00442f2f00444eb90001485a508f')
 c.emit('0caf000550060044');c.branch('66','done')
 c.emit('4fef ffe0 2f0f 48780004 48780008 48780312 4879'+f'{0xc000+label:08x}')
 c.emit('4eb90000e8324fef0014')
 c.emit('2f0f4878000248780004487800154878001942a74878001b4eb90000c0f44fef001c4fef0020')
 c.label('done');c.emit('4cdf7fff4e75')
 raw=c.finish();assert len(raw)<=192;put(draw,raw)
 return dict(text=text,label=label,handler=handler,handler_size=len(toggle),table=table,draw=draw,draw_size=len(raw),icon='portrait_cards',option='Новые карточки',bit=6,default_enabled=True,clear_rows=16)

def patches(d):
 return [('SMAIN.PRG;1',0x4b949,'07','08'),
         # The native close routine still cleared only seven two-row items.
         ('SMAIN.PRG;1',0xf56e,'4878000e','48780010'),
         ('SMAIN.PRG;1',0x26396,'0005990c',f'{0xc000+d["table"]:08x}'),
         ('SMAIN.PRG;1',0xf7d0,'4eb90001485a','4eb9'+f'{0xc000+d["draw"]:08x}')]

def apply(image,source,files,d):
 for file,off,before,after in patches(d):
  a=files[file]['lba']*2048+off;old=bytes.fromhex(before);new=bytes.fromhex(after)
  assert source[a:a+len(old)]==old,(file,hex(off))
  image[a:a+len(new)]=new
