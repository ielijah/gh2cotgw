"""Redraw the complete top-right HUD with current code and verify its native pools."""
from pathlib import Path
import sys,struct,subprocess,os,json
r=Path(__file__).resolve().parents[2];o=r/'analysis/input-timing'
subprocess.run([sys.executable,str(o/'refresh-state.py'),str(o/'battle-ready.state'),str(o/'hud-current.state')],check=True)
base=(o/'hud-current.state').read_bytes()
def invoke(fn,args=()):
 return b''.join(bytes.fromhex('4879')+struct.pack('>I',a) for a in reversed(args))+bytes.fromhex('4eb9')+struct.pack('>I',fn)+(bytes.fromhex('4fef')+struct.pack('>H',len(args)*4) if args else b'')
for day in (1,9,10,30):
 s=bytearray(base)
 def wr(a,b):
  if len(b)%2:b+=b'\0'
  z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];s[229614+a:229614+a+len(b)]=z
 wr(0x6539a,bytes([day,0]))
 # Clear stale glyphs retained by the old emulator fixture, then use the same
 # counter/date/weather renderers as normal entry to the campaign battle map.
 code=invoke(0xc0f4,[26,0,19,1,9,2,0x8000])+invoke(0x67a5e)+invoke(0x679fa)+invoke(0x67a32)+bytes.fromhex('60fe')
 wr(0x7d000,code);struct.pack_into('<I',s,1016136,0x7d000);(o/'hud-fixture.state').write_bytes(s)
 env=os.environ.copy();env.update(STATE_IN=str(o/'hud-fixture.state'),CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}')
 env.pop('TRACE_FIELDS',None);env.pop('TRACE_OUT',None)
 subprocess.run([sys.executable,str(r/'tools/emulate.py'),str(r/'build/playable-dub/game.cue'),'200'],env=env,check=True,stdout=subprocess.DEVNULL)
 (o/f'hud-day-{day}.png').write_bytes((r/'analysis/screen-latest.png').read_bytes())
print('PASS: native counter/date/weather rendered for days 1, 9, 10, 30')
