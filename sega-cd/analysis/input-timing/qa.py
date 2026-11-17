"""Emulator checks of troop movement and short confirmation/cancellation presses."""
from pathlib import Path
import subprocess,sys,json,os,struct,hashlib
r=Path(__file__).resolve().parents[2];o=r/'analysis/input-timing'
m=json.loads((r/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['tactical_input']
def run(base,tag,inputs,frames=120):
 env=os.environ.copy();env.update(STATE_IN=str(o/(base+'.state')),STATE_OUT=str(o/(tag+'.state')),CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}')
 env.pop('TRACE_FIELDS',None);env.pop('TRACE_OUT',None)
 subprocess.run([sys.executable,str(r/'tools/emulate.py'),str(r/'build/playable-dub/game.cue'),str(frames),json.dumps(inputs)],env=env,check=True,stdout=subprocess.DEVNULL)
 s=(o/(tag+'.state')).read_bytes();raw=s[229614:229614+0x80000];b=bytearray(raw);b[::2],b[1::2]=raw[1::2],raw[::2]
 return b
subprocess.run([sys.executable,str(o/'refresh-state.py'),str(o/'tactical-auto.state'),str(o/'patched-auto.state')],check=True)
run('patched-auto','patched-move',[[30,40,8]],240)
cases=[]
for button in (8,0):
 for phase in range(12,33):
  b=run('patched-move','phase',[[10,35,7],[phase,phase+3,button]])
  active=b[0xc000+d['state']];pos=list(b[0x657c8:0x657ca])
  assert active==0,(button,phase,'did not leave movement')
  if button==8:assert pos!=[12,12],(button,phase,pos)
  else:assert pos==[12,12],(button,phase,pos)
  cases.append(dict(button='C' if button==8 else 'B',phase=phase,duration_frames=3,position=pos))
  print('PASS',cases[-1],flush=True)
for tag,inputs in [('confirm',[[10,35,7],[14,15,8]]),('cancel',[[10,35,7],[14,15,0]]),('held-confirm',[[10,35,7],[14,75,8]])]:
 b=run('patched-move',tag,inputs,180)
 assert b[0xc000+d['state']]==0
 (o/(tag+'.png')).write_bytes((r/'analysis/screen-latest.png').read_bytes())
report=dict(iso_sha256=m['iso_sha256'],emulator='Genesis Plus GX',cases=cases,
 scope='Native tactical encounter initialized with existing armies; current SMAIN and HEX loaded. Original battle setup state, not a full campaign replay.')
(o/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print('PASS: 42 three-frame C/B phases and held-confirm regression')
