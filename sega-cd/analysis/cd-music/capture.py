"""Record the native FM map/battle themes without modifying the disc."""
from pathlib import Path
import json, os, struct, subprocess, sys
R=Path(__file__).resolve().parents[2]
O=Path(__file__).resolve().parent
def wr(s,a,b):
    if len(b)%2: b+=b'\0'
    z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2]
    s[229614+a:229614+a+len(z)]=z
if __name__=='__main__':
    for n in range(1,14):
        dest=O/f'fm-{n:02}.wav'
        if dest.exists(): continue
        seed=O/'cold.state'
        if not seed.exists():seed=R/'analysis/qa-bugs/cold.state'
        s=bytearray(seed.read_bytes())
        # Reproduce native FM even after the production disc gained CD routing.
        sys.path.insert(0,str(R/'tools'))
        from cd_music import patches
        manifest=json.loads((R/'build/manifest.json').read_text('utf8'))
        for _,off,old,_ in patches(manifest['text_compositor']['cd_music']):
            wr(s,0xc000+off,bytes.fromhex(old))
        code=bytes.fromhex('4878')+n.to_bytes(2,'big')+bytes.fromhex('4eb9000152ae588f60fe')
        wr(s,0x7d000,code);struct.pack_into('<I',s,1016136,0x7d000)
        (O/'capture.state').write_bytes(s)
        env=os.environ.copy();env.update(STATE_IN=str(O/'capture.state'),AUDIO_OUT=str(dest),
            CORE_OPTIONS=json.dumps({'genesis_plus_gx_cart_size':'none','genesis_plus_gx_cdda_volume':'0'}))
        subprocess.run([sys.executable,str(R/'tools/emulate.py'),str(R/'build/playable-dub/game.cue'),'3600','[]'],env=env,check=True,stdout=subprocess.DEVNULL)
        print('Recorded FM',n,flush=True)
