"""Native screenshots and pixel checks for the user's lower-nameplate report."""
from pathlib import Path
import json, os, struct, subprocess, sys
r=Path(__file__).resolve().parents[1];o=r/'analysis/qa-bottom-nameplate';o.mkdir(exist_ok=True)
sys.path.insert(0,str(r/'tools'))
sys.path.insert(0,str(r.parent/'mega-drive/tools'))
from find_title import read_png
from text_encoding import encode
from single_letters import code
m=json.loads((r/'build/manifest.json').read_text('utf8'))
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
assert (r/'analysis/qa-bugs/cold-iso-sha256.txt').read_text().strip()==m['iso_sha256']
base=(r/'analysis/qa-bugs/cold.state').read_bytes()
def invoke(addr,args=()):
 return b''.join(bytes.fromhex('4879')+struct.pack('>I',x) for x in reversed(args))+bytes.fromhex('4eb9')+struct.pack('>I',addr)+bytes.fromhex('4fef')+struct.pack('>H',len(args)*4)
def run(tag,program,extras=()):
 s=bytearray(base)
 def write(a,b):
  if len(b)%2:b+=b'\0'
  z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];s[229614+a:229614+a+len(b)]=z
 write(0x7d000,program+bytes.fromhex('60fe'))
 for a,b in extras:write(a,b)
 struct.pack_into('<I',s,1016136,0x7d000)
 state=o/'fixture.state';state.write_bytes(s)
 env=os.environ.copy();env.update(STATE_IN=str(state),STATE_OUT=str(o/(tag+'.state')),CORE_OPTIONS='{"genesis_plus_gx_cart_size":"none"}')
 env.pop('TRACE_FIELDS',None);env.pop('TRACE_OUT',None)
 subprocess.run([sys.executable,str(r/'tools/emulate.py'),str(r/'build/playable-dub/game.cue'),'800','[]'],env=env,check=True,stdout=subprocess.DEVNULL)
 (o/(tag+'.png')).write_bytes((r/'analysis/screen-latest.png').read_bytes())
 print('render',tag,flush=True)

start=invoke(0x12e7a,[0])+invoke(0x14ea4)+invoke(0x131c4,[2])
start+=invoke(0x1348a,[2,0x7e002])+invoke(0x18e66,[0x7e002,2,0])
short=encode('Камэяма',pairs)+b'\0';long=encode('Ваньянь Фусин',pairs)+b'\0'
extras=[(0x7d900,short),(0x7d940,long)]
draw_short=invoke(0x13246,[2,0x7d900]);draw_long=invoke(0x13246,[2,0x7d940])
run('statistics-short',start+draw_short,extras)
run('statistics-wrapped',start+draw_short+draw_long,extras)
run('statistics-shrink',start+draw_short+draw_long+draw_short,extras)
run('statistics-return',start+draw_short+draw_long+invoke(0x131c4,[2])+invoke(0x1348a,[2,0x7e002])+draw_short,extras)
speech=encode('Хидэхира',pairs)+b',\n'+encode('Позвольте обратиться.',pairs)+b'\0'
run('request',invoke(0x130aa,[0x7d900]),[(0x7d900,speech),(0xfc16,bytes.fromhex('60fe'))])
full=code('Я')*22+b'\n'+code('Я')*22+b'\0'
run('speech-pool-boundary',start+draw_short+draw_long+invoke(0x130aa,[0x7d980]),extras+[(0x7d980,full),(0xfc16,bytes.fromhex('60fe'))])

def pixels(tag,box=None):
 w,h,b=read_png(o/(tag+'.png'))
 if box is None:return b
 x0,y0,x1,y1=box
 return b''.join(b[(y*w+x0)*3:(y*w+x1)*3] for y in range(y0,y1))
area=(14*8,17*8,30*8,27*8)
assert pixels('statistics-short',area)==pixels('statistics-wrapped',area), 'Nameplate changed statistics'
assert pixels('statistics-short')==pixels('statistics-shrink'), 'Shorter name left trailing text'
assert pixels('statistics-short')==pixels('statistics-return'), 'Wrapped name did not restore its background'
name_area=(4*8,23*8,14*8,27*8)
assert pixels('statistics-wrapped',name_area)==pixels('speech-pool-boundary',name_area), 'Speech glyphs overwrote lower name'
report=dict(iso_sha256=m['iso_sha256'],name_columns=10,name_lines=2,right_edge_tile=14,
            checks=['statistics remain pixel-identical','long-to-short and close/reopen restore every pixel','44-column speech retains both name rows'],
            request='Позвольте обратиться.',original_fragment='この私めに',
            scope='Native rendering on a cold-booted current build; prepared scene, not a complete event playthrough.')
(o/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS: lower nameplate never crosses into statistics; complete background restored')
