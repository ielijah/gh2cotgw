"""Isolated headless Genesis Plus GX session; every image is a real video frame."""
from pathlib import Path
import ctypes as C,struct,zlib
import numpy as np
R=Path(__file__).resolve().parents[2]
def png(path,a):
 h,w=a.shape[:2]
 def ch(t,d):return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
 data=b''.join(b'\0'+a[y].tobytes() for y in range(h))
 Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+ch(b'IDAT',zlib.compress(data))+ch(b'IEND',b''))
class Emulator:
 def __init__(self,path):
  self.core=C.CDLL(str(R/'.runtime/emulator/genesis_plus_gx_libretro.dll'));self.latest=None;self.frame=0;self.inputs=[];self.fmt=0
  dirs=str(R/'.runtime').encode();options={b'genesis_plus_gx_cart_size':b'none'}
  class Var(C.Structure):_fields_=[('key',C.c_char_p),('value',C.c_char_p)]
  def env(cmd,data):
   if cmd in (9,30,31):C.cast(data,C.POINTER(C.c_char_p))[0]=dirs;return True
   if cmd==10:self.fmt=C.cast(data,C.POINTER(C.c_int))[0];return True
   if cmd==15:
    v=C.cast(data,C.POINTER(Var)).contents;v.value=options.get(v.key);return v.key in options
   if cmd==17:C.cast(data,C.POINTER(C.c_bool))[0]=False;return True
   if cmd==18:C.cast(data,C.POINTER(C.c_bool))[0]=True;return True
   return cmd in (16,35,36,37)
  def video(ptr,w,h,pitch):
   if ptr:self.latest=(C.string_at(ptr,pitch*h),w,h,pitch,self.fmt)
  def inp(port,device,index,key):return int(port==0 and any(a<=self.frame<b and key==k for a,b,k in self.inputs))
  specs=[('environment',C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p),env),('video_refresh',C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t),video),('audio_sample',C.CFUNCTYPE(None,C.c_int16,C.c_int16),lambda l,r:None),('audio_sample_batch',C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t),lambda p,n:n),('input_poll',C.CFUNCTYPE(None),lambda:None),('input_state',C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint),inp)]
  self.callbacks=[]
  for name,typ,fn in specs:
   cb=typ(fn);self.callbacks.append(cb);getattr(self.core,'retro_set_'+name)(cb)
  self.core.retro_init()
  class Game(C.Structure):_fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]
  self.content=Path(path).read_bytes();self.buf=C.create_string_buffer(self.content);self.path=str(Path(path).resolve()).encode()
  game=Game(self.path,C.cast(self.buf,C.c_void_p),len(self.content),None)
  self.core.retro_load_game.argtypes=[C.POINTER(Game)];self.core.retro_load_game.restype=C.c_bool
  assert self.core.retro_load_game(C.byref(game))
  self.core.retro_serialize_size.restype=C.c_size_t
  for n in ('serialize','unserialize'):
   fn=getattr(self.core,'retro_'+n);fn.argtypes=[C.c_void_p,C.c_size_t];fn.restype=C.c_bool
 def run(self,n,inputs=(),captures=None):
  self.inputs=inputs
  for f in range(n):
   self.frame=f;self.core.retro_run()
   if captures and f in captures:self.shot(captures[f])
 def state(self):
  n=self.core.retro_serialize_size();b=C.create_string_buffer(n);assert self.core.retro_serialize(b,n);return b.raw
 def load(self,s):
  b=C.create_string_buffer(bytes(s));assert self.core.retro_unserialize(b,len(s))
 def image(self):
  raw,w,h,pitch,fmt=self.latest
  if fmt==1:
   v=np.frombuffer(raw,'<u4').reshape(h,pitch//4)[:,:w];return np.stack(((v>>16)&255,(v>>8)&255,v&255),2).astype('uint8')
  v=np.frombuffer(raw,'<u2').reshape(h,pitch//2)[:,:w].astype('uint32')
  if fmt==2:return np.stack((((v>>11)&31)*255//31,((v>>5)&63)*255//63,(v&31)*255//31),2).astype('uint8')
  return np.stack((((v>>10)&31)*255//31,((v>>5)&31)*255//31,(v&31)*255//31),2).astype('uint8')
 def shot(self,p):png(p,self.image())
 def close(self):self.core.retro_unload_game();self.core.retro_deinit()
def call(pc,*args):return b''.join(bytes.fromhex('2f3c')+struct.pack('>I',a) for a in reversed(args))+bytes.fromhex('4eb9')+struct.pack('>I',pc)+(bytes.fromhex('4fef')+struct.pack('>H',4*len(args)) if args else b'')
def wr_cd(s,a,b):
 if len(b)%2:b+=b'\0'
 z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];s[229614+a:229614+a+len(b)]=z
def wr_md(s,a,b):
 if len(b)%2:b+=b'\0'
 z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];i=16+(a&65535);s[i:i+len(b)]=z
WAIT=call(0xc0f4,14,1)+bytes.fromhex('6000')+struct.pack('>h',-len(call(0xc0f4,14,1))-2)
