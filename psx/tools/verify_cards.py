"""Check every biography against the pixels produced by the Beetle PSX core."""
import argparse
import ctypes as C
import json
import os
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import BASE
from disc import BUILD
from localize import BIO_TABLE
from letters import Letters, jump

# Frame numbers after cold boot. Confirm the directory, generals and first group.
NAVIGATION = [(850,3),(1200,3),(1500,3),(1800,3),(2100,8),(2400,5),
              (2460,5),(2550,8),(2850,8),(3000,8),(3250,8)]


def save_png(path,w,h,pitch,frame):
    def chunk(tag,body):
        return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body))
    pixels=bytearray()
    for y in range(h):
        pixels.append(0)
        for x in range(w):
            p=y*pitch+x*4
            pixels.extend(frame[p:p+3][::-1])
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))


def run(args):
    cue=args.cue.resolve()
    manifest=json.loads((cue.parent/'manifest.json').read_text('utf8'))
    args.output.mkdir(parents=True,exist_ok=True)
    lib=C.CDLL(str(args.core.resolve()))
    key=-1
    video=None
    capture=False
    fmt=0
    system=os.fsencode(args.system.resolve())
    saves=os.fsencode(args.output.resolve())
    def environment(cmd,pointer):
        nonlocal fmt
        if cmd in (9,30,31):
            C.cast(pointer,C.POINTER(C.c_char_p))[0]=saves if cmd==31 else system
            return True
        if cmd==10:
            fmt=C.cast(pointer,C.POINTER(C.c_int))[0]
            return True
        if cmd in (17,18):
            C.cast(pointer,C.POINTER(C.c_bool))[0]=(cmd==18)
            return True
        return cmd in (16,35,36,37)
    def refresh(pointer,w,h,pitch):
        nonlocal video
        if capture and pointer:
            video=(w,h,pitch,C.string_at(pointer,pitch*h))
    callbacks = [
        ('environment',C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p)(environment)),
        ('video_refresh',C.CFUNCTYPE(None,C.c_void_p,C.c_uint,C.c_uint,C.c_size_t)(refresh)),
        ('audio_sample',C.CFUNCTYPE(None,C.c_int16,C.c_int16)(lambda l,r:None)),
        ('audio_sample_batch',C.CFUNCTYPE(C.c_size_t,C.c_void_p,C.c_size_t)(lambda ptr,n:n)),
        ('input_poll',C.CFUNCTYPE(None)(lambda:None)),
        ('input_state',C.CFUNCTYPE(C.c_int16,*([C.c_uint]*4))(lambda p,d,i,k:int(p==0 and d==1 and k==key)))
    ]
    for name,callback in callbacks:
        getattr(lib,'retro_set_'+name)(callback)
    lib.retro_init()
    class Game(C.Structure):
        _fields_=[('path',C.c_char_p),('data',C.c_void_p),('size',C.c_size_t),('meta',C.c_char_p)]
    content=cue.read_bytes()
    buf=C.create_string_buffer(content)
    game=Game(os.fsencode(cue),C.cast(buf,C.c_void_p),len(content),None)
    lib.retro_load_game.argtypes=[C.POINTER(Game)]
    lib.retro_load_game.restype=C.c_bool
    if not lib.retro_load_game(C.byref(game)):
        raise ValueError(f'Cannot load {cue}')
    lib.retro_get_memory_data.argtypes=[C.c_uint]
    lib.retro_get_memory_data.restype=C.c_void_p
    lib.retro_serialize_size.restype=C.c_size_t
    for func in (lib.retro_serialize,lib.retro_unserialize):
        func.argtypes=[C.c_void_p,C.c_size_t]
        func.restype=C.c_bool
    for frame in range(3400):
        key=next((k for t,k in NAVIGATION if 0<=frame-t<5),-1)
        lib.retro_run()
    if fmt!=1:
        raise ValueError(f'Expected XRGB8888 video, got {fmt}')
    size=lib.retro_serialize_size()
    state=C.create_string_buffer(size)
    if not lib.retro_serialize(state,size):
        raise ValueError('Cannot save directory state')
    ram=lib.retro_get_memory_data(2)
    original=C.string_at(ram+0xf800,0xc2600)
    tiles=Letters(original).tiles
    table=ram+((BASE+BIO_TABLE)&0x1fffff)
    if args.names:
        from check_names import verify
        def advance():
            nonlocal key,capture
            capture=True
            for frame_no in range(60):
                key=8 if 3<=frame_no<8 else -1
                lib.retro_run()
            return video
        names=verify(lib,state,size,ram,manifest,advance,tiles)
        (args.output/'name-check.json').write_text(json.dumps(names,ensure_ascii=False,indent=2),'utf8')
        if any(case['actual']!=case['expected'] for case in names):
            raise ValueError(f'Generated name mismatch: {names}')
    checks=[]
    rows=manifest['biographies']
    for row in rows[:args.limit]:
        if not lib.retro_unserialize(state,size):
            raise ValueError('Cannot restore directory state')
        # Select the actual record in its own retail directory (generals,
        # wives or the third directory). Keep all portrait, title, statistics
        # and biography tables intact so mismatched records are detectable.
        index=row['index']
        ptr=C.c_uint32.from_address(table+4*index).value
        if ptr!=BASE+int(row['offset'],16):
            raise ValueError(f'Biography {index} differs from the disc manifest')
        target,local_index=(0x72034,index) if index<342 else (0x7223c,index-342) if index<426 else (0x72148,index-426)
        chooser=ram+((BASE+0x729e4)&0x1fffff)
        if C.c_uint32.from_address(chooser+12).value!=jump(3,0x72034):
            raise ValueError('Unexpected directory entry point')
        C.memmove(chooser,struct.pack('<5I',0x24050000,0x24060000,0,jump(3,target),0x24040000|local_index),20)
        for frame in range(60):
            key=8 if 3<=frame<8 else -1
            capture=frame>=58
            lib.retro_run()
        if video is None:
            raise ValueError('No video output')
        w,h,pitch,frame=video
        lines=row['text'].splitlines()
        errors=[]
        # All body ink is palette grey C0. Check the right and bottom padding
        # as well as each letter, so shifts, clipping and extra rows are visible.
        for line_num in range(7):
            line=lines[line_num] if line_num<len(lines) else ''
            for y in range(16):
                offset=(104+16*line_num+y)*pitch+28*4
                actual=frame[offset:offset+224*4:4]
                expected=b''.join(bytes(192 if tiles[c][y] & (128>>x) else 0 for x in range(8)) for c in line)
                expected=expected.ljust(224,b'\0')
                if bytes(192 if x==192 else 0 for x in actual)!=expected:
                    errors.append([line_num,y])
        for y in range(16):
            actual=frame[(32+y)*pitch+100*4:(32+y)*pitch+(100+8*len(row['name']))*4:4]
            expected=b''.join(bytes(192 if tiles[c][y] & (128>>x) else 0 for x in range(8)) for c in row['name'])
            if bytes(192 if x==192 else 0 for x in actual)!=expected:
                errors.append(['name',y])
        if index==0 or row['source_index'] in (155,407,414) or len(lines)>=7 and not any(x['lines']==7 for x in checks):
            save_png(args.output/f'card-{index:03d}.png',w,h,pitch,frame)
        if errors and not any(x['errors'] for x in checks):
            save_png(args.output/f'mismatch-{index:03d}.png',w,h,pitch,frame)
        checks.append(dict(index=index,name=row['name'],source_index=row['source_index'],lines=len(lines),width=max(map(len,lines)),errors=errors))
    lib.retro_unload_game()
    lib.retro_deinit()
    report=dict(track1_sha1=manifest['track1_sha1'],checked=len(checks),
                passed=sum(not row['errors'] for row in checks),cards=checks)
    (args.output/'card-check.json').write_text(json.dumps(report,indent=2),'utf8')
    print(f"{report['passed']}/{report['checked']} cards matched the native framebuffer")
    return report['passed']==report['checked']


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    parser.add_argument('--core',type=Path,default=Path(r'C:\RetroArch-Win64\cores\mednafen_psx_libretro.dll'))
    parser.add_argument('--system',type=Path,default=Path(r'C:\RetroArch-Win64\system'))
    parser.add_argument('--output',type=Path,default=BUILD/'qa'/'all-cards')
    parser.add_argument('--limit',type=int,default=453)
    parser.add_argument('--names',action='store_true')
    sys.exit(0 if run(parser.parse_args()) else 1)
