"""Production CUE cold boot and native map/CD/voice/battle regression probes."""
from pathlib import Path
import json,struct,sys,os,subprocess,shutil,wave
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import wr,R,O
m=json.loads((R/'build/manifest.json').read_text('utf8'));d=m['text_compositor']['cd_music'];A=0xc000+d['state']
def rd(s,a,n):
 b=s[229614+a:229614+a+n];return b''.join(b[i:i+2][::-1] for i in range(0,n,2))
def run(tag,state,frames,inputs=(),code=None,extra=(),trace=False,fm_only=False,cart_size="none"):
 env=os.environ.copy()
 for k in ('STATE_IN','STATE_OUT','AUDIO_OUT','TRACE_OUT','TRACE_FIELDS'):env.pop(k,None)
 if state:
  s=bytearray(Path(state).read_bytes())
  if code:
   wr(s,0x7d000,code);struct.pack_into('<I',s,1016136,0x7d000)
  for a,b in extra:wr(s,a,b)
  path=O/(tag+'-input.state');path.write_bytes(s);env['STATE_IN']=str(path)
 env.update(STATE_OUT=str(O/(tag+'.state')),AUDIO_OUT=str(O/(tag+'.wav')),CORE_OPTIONS=json.dumps({'genesis_plus_gx_cart_size':cart_size,'genesis_plus_gx_fm_preamp':'0','genesis_plus_gx_psg_preamp':'0','genesis_plus_gx_pcm_volume':'0','genesis_plus_gx_cdda_volume':'100'}))
 if fm_only:env['CORE_OPTIONS']=json.dumps({'genesis_plus_gx_cart_size':cart_size,'genesis_plus_gx_cdda_volume':'0'})
 if trace:env.update(TRACE_OUT=str(O/(tag+'-trace.json')),TRACE_FIELDS=json.dumps({'managed':[229614+A,16],'cd':[229614+0x5e80,16]}))
 subprocess.run([sys.executable,str(R/'tools/emulate.py'),str(R/'build/playable-dub/game.cue'),str(frames),json.dumps(inputs)],env=env,check=True,stdout=subprocess.DEVNULL)
 shutil.copyfile(R/'analysis/screen-latest.png',O/(tag+'.png'))
 with wave.open(str(O/(tag+'.wav'))) as w:x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.int32)
 s=(O/(tag+'.state')).read_bytes();info=dict(state=rd(s,A,16).hex(),cd=rd(s,0x5e80,16).hex(),peak=int(np.max(np.abs(x))),tail_peak=int(np.max(np.abs(x[-44100*4:]))))
 print(tag,info,flush=True);return info
def call(pc,*args):return b''.join(bytes.fromhex('2f3c')+x.to_bytes(4,'big') for x in reversed(args))+bytes.fromhex('4eb9')+pc.to_bytes(4,'big')+(bytes.fromhex('4fef')+(len(args)*4).to_bytes(2,'big') if args else b'')
waitloop=call(0xc0f4,14,1)+bytes.fromhex('6000')+(-(len(call(0xc0f4,14,1))+2)).to_bytes(2,'big',signed=True)
if __name__=='__main__':
 route=json.loads((R/'analysis/qa-bugs/cold-route.json').read_text())
 report={}
 cold=O/'cold.state'
 if not cold.exists() or not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=m['iso_sha256']:
  report['cold']=run('cold',None,38000,route);(O/'cold-hash.txt').write_text(m['iso_sha256'])
 for n in (1,2,3,4,5,6,7,8,9,10,11,12,13):
  info=run(f'route-{n:02}',cold,900,code=call(0x152ae,n)+waitloop)
  target=d['matches'].get(str(n),0)
  assert int(info['state'][:4],16)==target
  if target:assert int(info['cd'][14:16],16)==target and info['tail_peak']>100
  else:assert info['tail_peak']==0
  report[str(n)]=info
 # Read an actual native file while music is active; the resumed MSF must advance.
 info=run('data-resume',O/'route-01.state',1200,code=call(0x15540)+waitloop,trace=True)
 assert info['tail_peak']>100 and int(info['cd'][14:16],16)==81
 before=int(rd((O/'route-01.state').read_bytes(),A+8,4).hex(),16)
 after=int(info['state'][16:24],16)
 assert after>before,(hex(before),hex(after),'music restarted after data read')
 report['data-resume']=info
 info=run('stop',O/'route-01.state',300,code=call(0x15256)+waitloop)
 assert info['tail_peak']==0 and int(info['state'][:4],16)==0;report['stop']=info
 info=run('repeat',O/'data-resume.state',18000,code=waitloop,trace=True)
 assert int(info['cd'][14:16],16)==81 and info['tail_peak']>100;report['repeat']=info
 (O/'qa.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],checks=report),indent=2)+'\n')
