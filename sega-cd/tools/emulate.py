"""Headless libretro smoke test with deterministic controller inputs."""
import ctypes as C
from pathlib import Path
import sys, struct, zlib, json, os, wave
PROJECT=Path(__file__).resolve().parents[1]
ROOT=PROJECT.parent
(PROJECT/'analysis').mkdir(exist_ok=True)

def png(path,w,h,rgb):
    def chunk(t,d): return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    data=b''.join(b'\0'+rgb[y*w*3:(y+1)*w*3] for y in range(h))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))

if __name__=='__main__':
    core=C.CDLL(os.getenv('LIBRETRO_CORE', str(ROOT/'.runtime/emulator/genesis_plus_gx_libretro.dll')))
    output = Path(os.getenv('EMULATOR_OUTPUT_DIR', PROJECT/'analysis'))
    output.mkdir(parents=True, exist_ok=True)
    ENV=C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p)
    VIDEO=C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t)
    AUDIO=C.CFUNCTYPE(None,C.c_int16,C.c_int16)
    BATCH=C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t)
    POLL=C.CFUNCTYPE(None)
    INPUT=C.CFUNCTYPE(C.c_int16,C.c_uint,C.c_uint,C.c_uint,C.c_uint)
    fmt=0; frame=0; captures={}; latest=None
    samples=bytearray()
    options={k.encode():str(v).encode() for k,v in json.loads(os.getenv("CORE_OPTIONS", "{}")).items()}
    dirs=os.fsencode(os.getenv('EMULATOR_SYSTEM_DIR', ROOT/'.runtime')); directory=C.c_char_p(dirs)
    saves = os.getenv('EMULATOR_SAVE_DIR', os.fsdecode(dirs)).encode()
    class Var(C.Structure): _fields_=[('key',C.c_char_p),('value',C.c_char_p)]
    @ENV
    def env(cmd,data):
        global fmt
        if cmd in (9,30,31): C.cast(data,C.POINTER(C.c_char_p))[0]=saves if cmd==31 else dirs; return True
        if cmd==10: fmt=C.cast(data,C.POINTER(C.c_int))[0]; return True
        if cmd==15:
            var=C.cast(data,C.POINTER(Var)).contents
            if var.key in options: var.value=options[var.key]; return True
            var.value=None
            return False
        if cmd==17: C.cast(data,C.POINTER(C.c_bool))[0]=False; return True
        if cmd==18: C.cast(data,C.POINTER(C.c_bool))[0]=True; return True
        if cmd in (16,35,36,37): return True
        return False
    @VIDEO
    def video(ptr,w,h,pitch):
        global latest
        if ptr:
            latest=(C.string_at(ptr,pitch*h),w,h,pitch,fmt)
    @AUDIO
    def audio(l,r): samples.extend(struct.pack("<hh",l,r))
    @BATCH
    def batch(ptr,n):
        samples.extend(C.string_at(ptr,n*4)); return n
    @POLL
    def poll(): pass
    script=json.loads(sys.argv[3]) if len(sys.argv)>3 else []
    # Test the same port 2 pointer coordinates and mouse buttons as RetroArch.
    mouse_events = json.loads(os.environ['MOUSE_EVENTS']) if 'MOUSE_EVENTS' in os.environ else None
    wheel_binds = {}
    if mouse_events is not None:
        import re
        profile = (PROJECT/'tools/retroarch-mouse.cfg').read_text()
        for key, direction in re.findall(r'input_player1_([lr])_mbtn\s*=\s*"(wu|wd)"',profile):
            wheel_binds[10 if key=='l' else 11] = 4 if direction=='wu' else 5
    @INPUT
    def inp(port,device,index,key):
        if port==0 and device==1 and key in wheel_binds:
            if any(start<=frame<end and button==wheel_binds[key] for start,end,x,y,button in mouse_events):
                return 1
        if port == 1 and mouse_events is not None:
            if device == 6 and key in (0,1):
                x,y = next(((x,y) for start,end,x,y,button in reversed(mouse_events)
                            if start <= frame), (0,0))
                return round(((x+.5)/256 if key==0 else (y+.5)/224)*65534-32767)
            return int(device == 2 and key in (2,3,6) and
                       any(start<=frame<end and key==button for start,end,x,y,button in mouse_events))
        return int(port==0 and device==1 and any(start<=frame<end and key==button for start,end,button in script))
    for name,cb in [('environment',env),('video_refresh',video),('audio_sample',audio),('audio_sample_batch',batch),('input_poll',poll),('input_state',inp)]:
        getattr(core,'retro_set_'+name)(cb)
    core.retro_init()
    class Game(C.Structure): _fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]
    rompath=Path(sys.argv[1]).resolve(); content=rompath.read_bytes(); buf=C.create_string_buffer(content)
    game=Game(str(rompath).encode(),C.cast(buf,C.c_void_p),len(content),None)
    core.retro_load_game.argtypes=[C.POINTER(Game)]; core.retro_load_game.restype=C.c_bool
    if not core.retro_load_game(C.byref(game)): raise RuntimeError('load failed')
    if mouse_events is not None:
        pad1 = int(os.getenv('EMULATOR_PAD1_DEVICE', '0x201'), 0)
        core.retro_set_controller_port_device(0, pad1)
        core.retro_set_controller_port_device(1, 0x106)  # MS Graphic Board
    core.retro_serialize_size.restype=C.c_size_t
    core.retro_serialize.argtypes=[C.c_void_p,C.c_size_t]; core.retro_serialize.restype=C.c_bool
    core.retro_unserialize.argtypes=[C.c_void_p,C.c_size_t]; core.retro_unserialize.restype=C.c_bool
    if os.getenv('STATE_IN'):
        state=Path(os.environ['STATE_IN']).read_bytes(); sb=C.create_string_buffer(state)
        assert core.retro_unserialize(sb,len(state)), 'state load failed'
    trace_fields=json.loads(os.getenv('TRACE_FIELDS','{}'))
    trace=[]
    for frame in range(int(sys.argv[2])):
        core.retro_run()
        if trace_fields:
            size=core.retro_serialize_size(); tb=C.create_string_buffer(size)
            assert core.retro_serialize(tb,size)
            trace.append({name:tb.raw[offset:offset+length].hex() for name,(offset,length) in trace_fields.items()})
    if os.getenv('TRACE_OUT'):
        Path(os.environ['TRACE_OUT']).write_text(json.dumps(trace),encoding='utf8')
    if os.getenv('STATE_OUT'):
        size=core.retro_serialize_size(); sb=C.create_string_buffer(size)
        assert core.retro_serialize(sb,size), 'state save failed'
        Path(os.environ['STATE_OUT']).write_bytes(sb.raw)
    if os.getenv('AUDIO_OUT'):
        with wave.open(os.environ['AUDIO_OUT'],'wb') as wav:
            wav.setparams((2,2,44100,0,'NONE','not compressed')); wav.writeframes(samples)

    raw,w,h,pitch,fmt=latest; rgb=bytearray()
    for y in range(h):
        for x in range(w):
            if fmt==1:
                v=int.from_bytes(raw[y*pitch+x*4:y*pitch+x*4+4],'little'); rgb.extend(((v>>16)&255,(v>>8)&255,v&255))
            else:
                v=int.from_bytes(raw[y*pitch+x*2:y*pitch+x*2+2],'little')
                if fmt==2: rgb.extend((((v>>11)&31)*255//31,((v>>5)&63)*255//63,(v&31)*255//31))
                else: rgb.extend((((v>>10)&31)*255//31,((v>>5)&31)*255//31,(v&31)*255//31))
    dest=output/'screen-latest.png'; png(dest,w,h,rgb)
    core.retro_get_memory_size.argtypes=[C.c_uint]; core.retro_get_memory_size.restype=C.c_size_t
    core.retro_get_memory_data.argtypes=[C.c_uint]; core.retro_get_memory_data.restype=C.c_void_p
    for memid in (0,2,3):
        size=core.retro_get_memory_size(memid); ptr=core.retro_get_memory_data(memid)
        if ptr and size: (output/f'memory-{memid}.bin').write_bytes(C.string_at(ptr,size))
    print(dest)
    core.retro_unload_game(); core.retro_deinit()
