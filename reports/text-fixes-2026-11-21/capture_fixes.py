"""Fresh builds, native renderers and an isolated emulator with no user saves."""
from pathlib import Path
import sys,json,struct
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;A=R/'reports/text-audit-2026-11-21'
sys.path.insert(0,str(A));from emulator import *
sys.path.insert(0,str(R/'sega-cd/tools'));from text_encoding import encode as cd_encode
sys.path.insert(0,str(R/'mega-drive/tools'));from build import encode as md_encode
def read(p):return json.loads(p.read_text('utf8'))
out=[]
def shot(e,name,platform,method):
 e.shot(O/(name+'.png'));out.append(dict(image=name+'.png',platform=platform,method=method))
m=read(R/'sega-cd/build/manifest.json');v=read(R/'sega-cd/analysis/disc-inventory.json')
im=(R/'sega-cd/build/genchou-hishi-ru-experimental.iso').read_bytes()
files={f['path']:im[f['lba']*2048:][:m['harem_success']['resized_files'].get(f['path'],f['size'])] for f in v['files']}
pairs={k:bytes.fromhex(v) for k,v in m['paired_glyphs'].items()}
e=Emulator(R/'sega-cd/build/playable-dub/game.cue')
e.run(38000,read(R/'sega-cd/analysis/qa-bugs/cold-route.json'))
shot(e,'cd-cold-route','CD','cold_controller_route');(O/'cd-cold.state').write_bytes(e.state());base=e.state()
def cd_run(name,code,extra=(),state=None):
 s=bytearray(state or base)
 wr_cd(s,0xc000,files['SMAIN.PRG;1'])
 for a,b in extra:wr_cd(s,a,b)
 wr_cd(s,0x7da00,code+WAIT);struct.pack_into('<I',s,1016136,0x7da00)
 e.load(s);e.run(420);shot(e,name,'CD','native_fixture_current_code')
main=files['SMAIN.PRG;1'];clear=call(0x12e7a,0)+call(0x14ea4)
love=bytes.fromhex('267c0007d800')+main[0x23612:0x2361c]+main[0x2361c:0x23622]+main[0x235fc:0x23604]
for n,t in [('short','Темучин'),('long','Ваньянь Фусин')]:
 cd_run('cd-love-'+n,clear+love+call(0x130aa,0x59ec8),[(0x7d800,cd_encode(t,pairs)+b'\0')])
province=next(x for x in m['applied'] if x['file']=='SMAIN.PRG;1' and x['offset']=='49D3A')
cd_run('cd-inner-mongolia',clear+call(0x130aa,0xc000+int(province['offset'],16)))
e.close();e=Emulator(R/'sega-cd/build/playable-dub/game.cue')
route=read(R/'sega-cd/analysis/bulk-review-inputs.json')
e.run(route['frames'],route['inputs']);catalog=e.state()
shot(e,'cd-catalog-route','CD','cold_controller_route')
(O/'cd-catalog.state').write_bytes(catalog)
for i in range(84):
 cd_run(f'cd-wife-{i:03}',call(0x690d2,i,0,0,0),[(0x66000,files['INIT.PRG;1'])],catalog)
 if i%28==0:print('CD wives',i,flush=True)
e.close()
# Build a fresh SMD fixture by entering the current cartridge normally.
rom=(R/'mega-drive/build/genghis2-ru-experimental.gen').read_bytes();r=bytearray(rom);at=len(r)
driver=call(0x7df0,0x394c6)+bytes.fromhex('60fe')
seed=bytes.fromhex('4eb900009c0041f9')+struct.pack('>I',at+34)+bytes.fromhex('43f900ff9000303c')+struct.pack('>H',len(driver)-1)+bytes.fromhex('12d851c8fffc4ef900ff9000')
r.extend(seed+driver);r[0xa436:0xa43c]=bytes.fromhex('4eb9')+struct.pack('>I',at);r[0x1a4:0x1a8]=struct.pack('>I',len(r)-1)
p=O/'smd-diagnostic.gen';p.write_bytes(r)
route=[[1900,1910,3],[3000,3010,3],[4100,4110,8],[5100,5110,8],[5500,5510,8],[6400,6410,8],[7200,7210,8]]+[[t,t+10,8] for t in range(8100,15001,600)]
e=Emulator(p);e.run(12000,route);base=e.state()
def md_run(name,code,extra=(),frames=220):
 s=bytearray(base)
 for a,b in extra:wr_md(s,a,b)
 wr_md(s,0xff9000,call(0x9c00)+code+bytes.fromhex('60fe'));struct.pack_into('<I',s,144468,0xff9000)
 e.load(s);e.run(frames);shot(e,name,'SMD','native_fixture_current_code')
applied=read(R/'mega-drive/build/applied.json')
for source,tag in [('Fur','fur'),('shy','shy'),('sandstorm','sandstorm'),('Inner Mongolia','inner-mongolia')]:
 entry=next(x for x in applied if x['en']==source)
 md_run('smd-'+tag,call(0x7df0,int(entry['offset'],16)))
md_run('smd-ordo',call(0x369c4),frames=500)
md_run('smd-keyboard',call(0x22872,0)+call(0x22af2),frames=400)
shy=int.from_bytes(rom[0x4c2fe:0x4c302],'big')
code=call(0x6c22,0xff9400)+call(0x6c3a,0x3bc6c)+call(0x6c3a,shy)+call(0x6c3a,0x3bc66)+call(0x7df0,0xff2ce8)
md_run('smd-shy-composed',code,[(0xff9400,md_encode('Темучин')+b'\0')])
f04=next(f for f in read(A/'audit-data.json')['findings'] if f['id']=='F04')
old={e['id']:e for e in read(A/'audit-data.json')['catalog']}
for fid in f04['fields']:
 entry=next(x for x in applied if x.get('source_offset',x['offset'])==old[fid]['source_offset'])
 md_run('smd-'+fid,call(0x7df0,int(entry['offset'],16)))
e.close();(O/'captures.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('Captured',len(out),flush=True)
