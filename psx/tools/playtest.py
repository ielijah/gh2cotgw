"""Drive the actual Beetle PSX core with isolated state, save card, video and audio."""
import ctypes as C
import os
import wave
from pathlib import Path

from verify_cards import save_png

BUTTONS={'circle':8,'cross':0,'triangle':9,'square':1,'start':3,'select':2,
         'up':4,'down':5,'left':6,'right':7,'l1':10,'r1':11}


class Game(C.Structure):
    _fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]


class Session:
    def __init__(self,cue,output,core=None,system=None):
        self.cue=Path(cue).resolve();self.out=Path(output).resolve()
        self.out.mkdir(parents=True,exist_ok=True)
        core=core or Path(r'C:\RetroArch-Win64\cores\mednafen_psx_libretro.dll')
        system=system or Path(r'C:\RetroArch-Win64\system')
        self.system=os.fsencode(Path(system).resolve());self.saves=os.fsencode(self.out)
        self.lib=C.CDLL(str(core));self.key=-1;self.capture=False;self.record=False
        self.video=None;self.pcm=bytearray();self.pixel_format=None;self.eject_callback=None
        i16=C.c_int16;u32=C.c_uint;ptr=C.c_void_p
        self.callbacks=[
            ('environment',C.CFUNCTYPE(C.c_bool,u32,ptr)(self._environment)),
            ('video_refresh',C.CFUNCTYPE(None,ptr,u32,u32,C.c_size_t)(self._video)),
            ('audio_sample',C.CFUNCTYPE(None,i16,i16)(self._audio)),
            ('audio_sample_batch',C.CFUNCTYPE(C.c_size_t,ptr,C.c_size_t)(self._batch)),
            ('input_poll',C.CFUNCTYPE(None)(lambda:None)),
            ('input_state',C.CFUNCTYPE(i16,u32,u32,u32,u32)(lambda p,d,i,k:int(p==0 and d==1 and k==self.key)))]
        for name,cb in self.callbacks:
            getattr(self.lib,'retro_set_'+name)(cb)
        self.lib.retro_init()
        buf=self.cue.read_bytes();self.buf=C.create_string_buffer(buf)
        self.game=Game(os.fsencode(self.cue),C.cast(self.buf,ptr),len(buf),None)
        self.lib.retro_load_game.argtypes=[C.POINTER(Game)];self.lib.retro_load_game.restype=C.c_bool
        if not self.lib.retro_load_game(C.byref(self.game)):
            raise ValueError(f'Cannot load {self.cue}')
        self.lib.retro_get_memory_data.argtypes=[u32];self.lib.retro_get_memory_data.restype=ptr
        self.lib.retro_get_memory_size.argtypes=[u32];self.lib.retro_get_memory_size.restype=C.c_size_t
        self.lib.retro_serialize_size.restype=C.c_size_t
        for f in (self.lib.retro_serialize,self.lib.retro_unserialize):
            f.argtypes=[ptr,C.c_size_t];f.restype=C.c_bool
        self.ram=self.lib.retro_get_memory_data(2)

    def _environment(self,cmd,p):
        if cmd in (9,30,31):
            C.cast(p,C.POINTER(C.c_char_p))[0]=self.saves if cmd==31 else self.system
            return True
        if cmd==10:
            self.pixel_format=C.cast(p,C.POINTER(C.c_int))[0]
            return True
        if cmd in (17,18):
            C.cast(p,C.POINTER(C.c_bool))[0]=(cmd==18)
            return True
        if cmd in (13,58):
            addr=C.cast(p,C.POINTER(C.c_void_p))[0]
            if addr:self.eject_callback=C.CFUNCTYPE(C.c_bool,C.c_bool)(addr)
            return True
        return cmd in (16,35,36,37)

    def _video(self,ptr,w,h,pitch):
        if self.capture and ptr:
            self.video=(w,h,pitch,C.string_at(ptr,h*pitch))

    def _audio(self,l,r):
        if self.record:
            import struct
            self.pcm.extend(struct.pack('<hh',l,r))

    def _batch(self,ptr,n):
        if self.record:self.pcm.extend(C.string_at(ptr,n*4))
        return n

    def advance(self,frames,presses=(),screens=None):
        buttons={t+j:BUTTONS[key] for t,key in presses for j in range(5)}
        screens=screens or {}
        for n in range(frames):
            self.key=buttons.get(n,-1)
            self.capture=n in screens
            self.lib.retro_run()
            if self.capture:
                if self.video is None or self.pixel_format!=1:
                    raise RuntimeError('No XRGB8888 video frame')
                save_png(self.out/screens[n],*self.video)
        self.key=-1

    def state(self):
        size=self.lib.retro_serialize_size();buf=C.create_string_buffer(size)
        if not self.lib.retro_serialize(buf,size):
            raise ValueError('Cannot save emulator state')
        return buf.raw

    def restore(self,data):
        if not self.lib.retro_unserialize(data,len(data)):
            raise ValueError('Cannot restore emulator state')

    def card(self):
        return C.string_at(self.lib.retro_get_memory_data(0),self.lib.retro_get_memory_size(0))

    def insert_card(self,card):
        if len(card)!=self.lib.retro_get_memory_size(0):
            raise ValueError('Invalid memory card size')
        C.memmove(self.lib.retro_get_memory_data(0),card,len(card))

    def save_audio(self,name):
        with wave.open(str(self.out/name),'wb') as stream:
            stream.setparams((2,2,44100,0,'NONE','not compressed'));stream.writeframes(self.pcm)

    def close(self):
        self.lib.retro_unload_game();self.lib.retro_deinit()
