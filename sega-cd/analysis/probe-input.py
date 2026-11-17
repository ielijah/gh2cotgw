"""Frame-by-frame observation of native tactical input, without altering game code."""
from pathlib import Path
import os,sys,json,subprocess,struct
r=Path(__file__).resolve().parents[1];o=r/'analysis/input-timing';o.mkdir(exist_ok=True)
tag=sys.argv[1];state=r/'analysis'/sys.argv[2];frames=sys.argv[3];script=sys.argv[4] if len(sys.argv)>4 else '[]'
fields={'pc':(1016136,4),'regs':(1016072,64)}
timing=json.loads((r/'build/manifest.json').read_text('utf8'))['text_compositor'].get('tactical_input')
if timing:fields['latch']=(229614+0xc000+timing['state'],6)
for name,a,n in [('x',0x65e9c,2),('y',0x65c1e,2),('pad',0x738a,4),('tick',0x7380,2),('repeat',0x5e96c,2),('unit',0x6571c,16),('sprites',0x6550c,128),('troops',0x657c4,112),('stack',0xad00,768)]:fields[name]=(229614+a,n)
env=os.environ.copy();env.update(STATE_IN=str(state),STATE_OUT=str(o/(tag+'.state')),CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}',TRACE_FIELDS=json.dumps(fields),TRACE_OUT=str(o/(tag+'.json')))
subprocess.run([sys.executable,str(r/'tools/emulate.py'),str(r/'build/playable-dub/game.cue'),frames,script],env=env,check=True,stdout=subprocess.DEVNULL)
(o/(tag+'.png')).write_bytes((r/'analysis/screen-latest.png').read_bytes())
t=json.loads((o/(tag+'.json')).read_text());last=None
for i,x in enumerate(t):
 v=tuple(x[k] for k in ('x','y','pad','repeat','unit'))
 if v!=last:print(i,*v);last=v
print('saved',o/(tag+'.png'))
