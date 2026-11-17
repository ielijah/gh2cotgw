"""Native-renderer screenshot fixtures, plus a cold boot of the production disc."""
from pathlib import Path
import json,struct,subprocess,os,sys,shutil
r=Path(__file__).resolve().parents[1];o=r/'analysis/qa-bugs';o.mkdir(exist_ok=True)
sys.path.insert(0,str(r/'tools'))
from text_encoding import encode
v=json.loads((r/'analysis/disc-inventory.json').read_text('utf8'));m=json.loads((r/'build/manifest.json').read_text('utf8'))
im=(r/'build/genchou-hishi-ru-experimental.iso').read_bytes();pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
entries={(e['file'],int(e['offset'],16)):e for e in m['applied']+m['text_compositor']['relocated_texts']}
files={f['path']:im[f['lba']*2048:f['lba']*2048+f['size']] for f in v['files']}
def raw(off,file='SMAIN.PRG;1'):
 e=entries[file,off];return (files['SMAIN.PRG;1'][e['storage_offset']:] if 'storage_offset' in e else files[file][off:]).split(b'\0')[0]
def pea(a):return bytes.fromhex('4879')+struct.pack('>I',a)
def jsr(a):return bytes.fromhex('4eb9')+struct.pack('>I',a)
def clean(n):return bytes.fromhex('4fef')+struct.pack('>H',n)
def invoke(a,args):return b''.join(pea(x) for x in reversed(args))+jsr(a)+clean(4*len(args))
env=os.environ.copy();env.pop('STATE_IN',None);env['CORE_OPTIONS']='{"genesis_plus_gx_cart_size":"none"}'
def emulate(state,frames,inputs,target):
 local=env.copy()
 if state:local['STATE_IN']=str(state)
 local['STATE_OUT']=str(o/(target+'.state'))
 subprocess.run([sys.executable,str(r/'tools/emulate.py'),str(r/'build/playable-dub/game.cue'),str(frames),json.dumps(inputs)],cwd=r,env=local,check=True,stdout=subprocess.DEVNULL)
 shutil.copyfile(r/'analysis/screen-latest.png',o/(target+'.png'))
 print('render',target,flush=True)
if not (o/'cold.state').exists() or '--cold' in sys.argv or not (o/'cold-iso-sha256.txt').exists() or (o/'cold-iso-sha256.txt').read_text().strip()!=m['iso_sha256']:
 route=[x for x in json.loads((r/'tools/harem-regression-inputs.json').read_text())['inputs'] if x[0]<25000]
 route += [[25010,25020,0],[26060,26070,8]]+[[t,t+10,8] for t in [26610,27210,27810,28410,29010,29610]]+[[28310,28320,7],[28910,28920,7]]
 emulate(None,38000,route,'cold');(o/'cold-route.json').write_text(json.dumps(route),'utf8')
 (o/'cold-iso-sha256.txt').write_text(m['iso_sha256']+'\n','ascii')
cases=[]
def run(name,program,extra=(),battle=False,inputs=(),frames=900):
 if '--menu-only' in sys.argv and not name.startswith(('prisoner-', 'market-', 'captives-', 'roster-')):return
 if '--battle-only' in sys.argv and not battle:return
 s=bytearray((r/'analysis/qa-battle-wave-final.state' if battle else o/'cold.state').read_bytes())
 def wr(a,b):
  if len(b)%2:b+=b'\0'
  z=bytearray(b);z[::2],z[1::2]=b[1::2],b[::2];s[229614+a:229614+a+len(b)]=z
 for file,a in [('SMAIN.PRG;1',0xc000),('HEX.PRG;1',0x66000)]:wr(a,files[file])
 # Freshly loaded font-storage backing buffers need fresh saves. Restore
 # existing cold-state plate buffers, which were produced by this build.
 if not battle:
  cold=(o/'cold.state').read_bytes();bg=0xc000+m['text_compositor']['dialogue_layout']['backgrounds'];s[229614+bg:229614+bg+168]=cold[229614+bg:229614+bg+168]
 for a,b in extra:wr(a,b)
 wr(0x7d000,program+bytes.fromhex('60fe'));struct.pack_into('<I',s,1016136,0x7d000)
 state=o/'fixture.state';state.write_bytes(s);emulate(state,frames,inputs,name);cases.append(name)
def speech(name,value,first=False,after=None):
 program=invoke(0x130aa,[0x7d900]);extra=[(0x7d900,value+b'\0')]
 if first:extra.append((0xfc16,bytes.fromhex('60fe')))
 if after is not None:
  program+=invoke(0x12e7a,[0])+invoke(0x17436,[0x7da00]);extra.append((0x7da00,after+b'\0'))
 run(name,program,extra)
name=encode('Хидэхира',pairs);long=encode('Ваньянь Фусин',pairs);mother=encode('Хангаку',pairs)
speech('captives-love',name+raw(0x29a1a))
run('captives-challenge',invoke(0x2f512,[0x7d900]),[(0x7d900,name+raw(0x29a2e)+b'\0')])
roster_names=['Кунихира','Ясухира','Тадахира','Кагэмуи','Ёсимори','Канэясу','Тосимада']
roster_addresses=[0x7d940+0x40*i for i in range(8)]
roster_data=[(0x7d900,struct.pack('>8I',*roster_addresses))]
roster_data.extend((ptr, (encode(value,pairs)+b'\0').ljust(0x40,b'\0')) for ptr,value in zip(roster_addresses,roster_names))
roster_data.append((roster_addresses[-1],'和田 義久'.encode('shift_jis').ljust(0x40,b'\0')))
convert=0xc000+m['text_compositor']['generated_names']['convert']
run('roster-shortened',invoke(0x12e7a,[0])+jsr(0x14ea4)+invoke(0x14d18,[0,14,7,2])
    +invoke(convert,[roster_addresses[-1],3,16])+invoke(0x16f7c,[0,7,0x7d900]),roster_data)
for command,target in [(2,'march'),(3,'ambush')]:
 run('battle-denied-'+target,bytes([0x76,command])+invoke(0x6c844,[0]),[(0xfc16,bytes.fromhex('60fe'))],battle=True)
for target,entry in [('sell',0x264d2),('buy',0x268b2)]:
 run('market-'+target,invoke(0x12e7a,[0])+jsr(0x14ea4)+invoke(entry,[0]),
     inputs=[[300,310,5],[600,610,5]])
speech('marriage-first',raw(0x29a10)+mother+raw(0x299fe),first=True)
speech('marriage-question',raw(0x29a10)+mother+raw(0x299fe))
speech('recruit-first',raw(0x29cd4)+long+raw(0x29cbc),first=True)
speech('recruit-question',raw(0x29cd4)+long+raw(0x29cbc))
speech('death-first',b'10:'+encode('Кинай',pairs)+raw(0x278fe)+encode('Ёримаса',pairs)+raw(0x278f0),first=True)
speech('death-last',b'10:'+encode('Кинай',pairs)+raw(0x278fe)+encode('Ёримаса',pairs)+raw(0x278f0))
speech('price',raw(0x28954)+b'1071'+raw(0x2894c)+raw(0x268c0))
birth=name+raw(0x270a4)+raw(0x277fc)+raw(0x277f8)+raw(0x277ee)+mother+raw(0x277e0)
speech('birth-greeting',birth,first=True);speech('birth-mother',birth)
speech('birth-next-question',birth,after=raw(0x4bf7b))
speech('name-praise',raw(0x277bc)+encode('Галя',pairs)+raw(0x277a8))
for target,value in [('deployment',name+raw(0x270a4)+raw(0x14304,'HEX.PRG;1')),('retreat',raw(0x13b68,'HEX.PRG;1')+raw(0x13b5c,'HEX.PRG;1')+b'2'+raw(0x13b46,'HEX.PRG;1'))]:
 run(target,jsr(0x66f8c)+invoke(0x10af8,[0x7d900]),[(0x7d900,value+b'\0')],battle=True)
# Use the original opposing lord's portrait/name and production battle bubble.
run('battle-reproach',invoke(0x67b72,[0x7d900,0x7da00,3,0]),[(0x7d900,name+raw(0x13b30,'HEX.PRG;1')+b'\0'),(0x7da00,encode('Нагамоти',pairs)+bytes(50)),(0x7f1c8,encode('Тайра Камму',pairs)+b'\0'),(0xfc16,bytes.fromhex('60fe'))],battle=True)
prisoner_background=invoke(0x12e7a,[0])+jsr(0x14ea4)
prisoner=prisoner_background+bytes.fromhex('7a034ef90002f98a')
run('prisoner-background',prisoner_background,frames=1600)
for target,inputs in [('prisoner-first',[]),('prisoner-last',[[300,310,5],[600,610,5]]),('prisoner-return',[[300,310,5],[600,610,5],[900,910,4],[1200,1210,4]])]:
 run(target,prisoner,inputs=inputs,frames=1600)
run('prisoner-closed',prisoner,[(0x2fa0c,bytes.fromhex('4ef90007d100')),(0x7d100,invoke(0x14da0,[0])+bytes.fromhex('60fe'))],inputs=[[600,610,8]],frames=1600)
clear=b''.join(invoke(0x131c4,[n]) for n in range(3))
names=[encode(s,pairs) for s in ['Хубилай-хан','Вильгельм II','Ваньянь Фусин']]
draw=b''.join(invoke(0x13246,[n,0x7d900+n*32]) for n in range(3))
extras=[(0x7d900+n*32,s+b'\0') for n,s in enumerate(names)]
leaders=b''.join(invoke(0x13246,[n,0x7d900+n*32]) for n in range(2))
run('leaders-with-footer',leaders,extras)
# The third portrait replaces the footer in production. Its glyph pool has
# always shared that hidden panel, so close the panel before this fixture.
run('nameplates-background',prisoner_background+clear)
run('nameplates-long',prisoner_background+clear+draw,extras)
run('nameplates-restored',prisoner_background+clear+draw+clear,extras)
if '--menu-only' not in sys.argv and '--battle-only' not in sys.argv:
 (o/'report.json').write_text(json.dumps({'iso_sha256':m['iso_sha256'],'emulator':'Genesis Plus GX','method':'Cold start, then prepared native rendering fixtures; not complete playthroughs of each event. First-page fixtures freeze the native delay after drawing.','cases':cases},ensure_ascii=False,indent=2)+'\n','utf8')
