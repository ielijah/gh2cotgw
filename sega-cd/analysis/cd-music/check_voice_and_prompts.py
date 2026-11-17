from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from qa import *

report={}
assert (O/'cold-hash.txt').read_text()==m['iso_sha256'],'Run qa.py to refresh the cold state for this build'
# Use the exact native voice-start handler used by XXX.PRG, then return to BGM.
program=call(0x152ae,14)+call(0x1544c,0)+call(0xc0f4,14,900)+call(0x152ae,1)+waitloop
report['voice']=run('voice-return',O/'cold.state',1600,code=program,trace=True)
seen=set()
for x in json.loads((O/'voice-return-trace.json').read_text()):
 b=bytes.fromhex(x['cd']);b=b''.join(b[i:i+2][::-1] for i in range(0,16,2))
 s=bytes.fromhex(x['managed']);s=b''.join(s[i:i+2][::-1] for i in range(0,16,2))
 if b[:2]==b'\x01\x00' and 2<=b[7]<=79:
  seen.add(b[7]);assert s[:2]==b'\0\0','BGM took ownership during voice'
assert seen=={2} and int(report['voice']['cd'][14:16],16)==81
report['voice']['voice_tracks']=sorted(seen)
report['silent-fm']=run('silent-fm',O/'route-01.state',300,code=waitloop,fm_only=True)
# The restored emulator state contains a short audio/filter tail from CDDA.
# Require silence throughout the capture after its first quarter-second.
with wave.open(str(O/'silent-fm.wav')) as w:
 samples=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.int32)
 settled=int(np.max(np.abs(samples[w.getframerate()*w.getnchannels()//4:])))
report['silent-fm']['settled_peak']=settled
assert settled==0,report['silent-fm']
report['effect']=run('effect',O/'route-01.state',300,code=call(0xfce2,0)+waitloop,fm_only=True)
with wave.open(str(O/'effect.wav')) as w:
 effect_samples=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.int32)
assert len(effect_samples)==len(samples)
report['effect']['difference_from_silent_peak']=int(np.max(np.abs(effect_samples-samples)))
assert report['effect']['difference_from_silent_peak']>100
# Render the two user-reported menus through their real entry points.
report['workers']=run('workers-fixed',O/'cold.state',900,code=call(0x21df6,1)+waitloop)
report['recruit']=run('recruit-fixed',O/'cold.state',900,code=call(0x25524)+waitloop)
(O/'voice-and-prompts.json').write_text(json.dumps(dict(iso_sha256=m['iso_sha256'],checks=report,voice_scope='Native XXX.PRG voice handler and BGM return; not a complete harem conversation'),indent=2)+'\n')
print('PASS voice ownership/return, FM music mute, native effect, two prompt screenshots')
