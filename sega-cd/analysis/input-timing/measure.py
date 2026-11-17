from pathlib import Path
import subprocess,sys,json
r=Path(__file__).resolve().parents[2];o=r/'analysis/input-timing'
report=json.loads((o/'report.json').read_text());report['movement']={}
for version,base in [('original','tactical-move'),('patched','patched-move')]:
 s=bytearray((o/(base+'.state')).read_bytes())
 s[229614+0x65c20:229614+0x65c20+280]=bytes([1])*280
 (o/'timing-open.state').write_bytes(s)
 for direction,button in [('right',7),('up',4)]:
  tag=version+'-'+direction
  subprocess.run([sys.executable,str(r/'analysis/probe-input.py'),tag,'input-timing/timing-open.state','80',json.dumps([[10,65,button]])],check=True,stdout=subprocess.DEVNULL)
  trace=json.loads((o/(tag+'.json')).read_text());last=None;changes=[]
  for i,x in enumerate(trace):
   raw=bytes.fromhex(x['stack']);b=bytearray(raw);b[::2],b[1::2]=raw[1::2],raw[::2]
   xy=list(b[0x30:0x32])
   if xy!=last:changes.append([i,xy]);last=xy
  intervals=[b[0]-a[0] for a,b in zip(changes[1:],changes[2:])]
  report['movement'][tag]=dict(changes=changes,intervals=intervals)
  print(tag,intervals)
  if version=='patched':assert all((7<=n<=9 if direction=='right' else 4<=n<=6) for n in intervals),intervals
report['smd_reference']={'movement_routine':'0x1EFDC','horizontal_steps':8,'vertical_steps':4,'wait_frames_per_step':1,'confirmation_poll':'0x1F19A'}
report['movement_fixture']='Open passability grid only for timing both axes without collisions; production terrain/costs unchanged.'
report['input_limit']='A one-frame pulse wholly inside an interrupt-masked native VRAM DMA can evade the original hardware sampler; 3-frame presses passed all 42 phases.'
report['hud_days']=[1,9,10,30]
(o/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
