from pathlib import Path
import json,struct,sys,os,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import wr,R,O
s=bytearray((R/'analysis/qa-bugs/cold.state').read_bytes())
v=json.loads((R/'analysis/disc-inventory.json').read_text('utf8'));im=(R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
f=next(f for f in v['files'] if f['path']=='SMAIN.PRG;1');base=f['lba']*2048
old=(R/'build/playable-dub/track01.iso').read_bytes()
for off in range(0,f['size'],2):
 if im[base+off:base+off+2]!=old[base+off:base+off+2]:wr(s,0xc000+off,im[base+off:base+off+2])
m=json.loads((R/'build/manifest.json').read_text('utf8'))
for region in m['text_compositor']['storage']:
 off=region['offset'];wr(s,0xc000+off,im[base+off:base+off+region['length']])
code=bytearray.fromhex('487800014eb9000152ae588f')
code+=bytes.fromhex('487800b44878000e4eb90000c0f4508f4eb90001602833c00007cf00')
code+=bytes.fromhex('4eb900015fac2040221823c10007ce00221823c10007ce04221823c10007ce08221823c10007ce0c')
code+=bytes.fromhex('4eb900015540')
code+=bytes.fromhex('487800014878000e4eb90000c0f4508f')
code+=bytes.fromhex('487800b44878000e4eb90000c0f4508f4eb90001602833c00007cf02')
code+=bytes.fromhex('4eb90001600023c00007cf0460fe')
wr(s,0x7d000,code);struct.pack_into('<I',s,1016136,0x7d000);(O/'probe.state').write_bytes(s)
env=os.environ.copy();env.update(STATE_IN=str(O/'probe.state'),STATE_OUT=str(O/'probe-after.state'),AUDIO_OUT=str(O/'probe.wav'),CORE_OPTIONS=json.dumps({'genesis_plus_gx_cart_size':'none','genesis_plus_gx_fm_preamp':'0','genesis_plus_gx_psg_preamp':'0','genesis_plus_gx_pcm_volume':'0','genesis_plus_gx_cdda_volume':'100'}))
subprocess.run([sys.executable,str(R/'tools/emulate.py'),str(R/'build/playable-dub/game.cue'),'900','[]'],env=env,check=True)
s=(O/'probe-after.state').read_bytes();x=s[229614+0x7cf00:229614+0x7cf08];print('CD status before/after/read MSF:',b''.join(x[i:i+2][::-1] for i in range(0,8,2)).hex())
x=s[229614+0x7ce00:229614+0x7ce10];print('First CD status structure:',b''.join(x[i:i+2][::-1] for i in range(0,16,2)).hex())
m=json.loads((R/'build/manifest.json').read_text('utf8'));a=0xc000+m['text_compositor']['cd_music']['state'];x=s[229614+a:229614+a+16];print('State:',b''.join(x[i:i+2][::-1] for i in range(0,16,2)).hex(), 'PC:',hex(struct.unpack_from('<I',s,1016136)[0]))
