"""Rerun existing native UI probes in an isolated report folder and emulator."""
from pathlib import Path
import sys,struct,json,traceback,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from emulator import Emulator,wr_cd
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(R/'sega-cd/analysis/cd-music'));import qa
e=Emulator(R/'sega-cd/build/playable-dub/game.cue')
captures=[];checks=[]
def run(tag,state,frames,inputs=(),code=None,extra=(),trace=False,**kw):
 if state:
  s=bytearray(Path(state).read_bytes())
 else:s=bytearray((O/'cd-cold.state').read_bytes());frames=1;inputs=[]
 if code:wr_cd(s,0x7d000,code);struct.pack_into('<I',s,1016136,0x7d000)
 for a,b in extra:wr_cd(s,a,b)
 e.load(s);e.run(frames,inputs)
 p=qa.O/(tag+'.png');e.shot(p);(qa.O/(tag+'.state')).write_bytes(e.state())
 captures.append(dict(platform='CD',image=str(p.relative_to(O)).replace('\\','/'),group=qa.O.name,title=tag,method='native_fixture',frames=frames,hash=qa.m['iso_sha256']))
 return {}
qa.run=run
names=['text-details/check.py','selection-layout/check.py','campaign-text/check.py','campaign-prompts/check.py','battle-dialogs/check.py','changchun-invitation/check.py','recruitment/check_merchant.py']
for name in names:
 p=R/'sega-cd/analysis'/name;dest=O/'ui'/p.parent.name;dest.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(O/'cd-cold.state',dest/'cold.state');(dest/'cold-hash.txt').write_text(qa.m['iso_sha256'])
 src=p.read_text('utf8')
 src=src.replace('qa.O=Path(__file__).resolve().parent;O=qa.O',f'qa.O=Path({str(dest)!r});O=qa.O')
 if name.startswith('changchun'):
  src=src.replace('O=Path(__file__).resolve().parent;R=O.parents[1]',f'O=Path({str(dest)!r});R=Path({str(R/"sega-cd")!r})')
 if name.startswith('recruitment'):
  src=src.replace("O=Path(__file__).resolve().parent/'merchant'",f'O=Path({str(dest)!r})')
  src=src.replace("cold=qa.R/'analysis/portrait-music/cold.state'","cold=O/'cold.state'")
 print('RUN',name,flush=True)
 try:
  exec(compile(src,str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})
  checks.append(dict(script=name,status='pass'))
 except Exception as exc:
  err=traceback.format_exc();(dest/'failure.txt').write_text(err,'utf8');checks.append(dict(script=name,status='failed',error=str(exc)));print(err,flush=True)
 (O/'ui-captures.json').write_text(json.dumps(captures,ensure_ascii=False,indent=2),'utf8')
 (O/'ui-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
e.close()
print('CAPTURED',len(captures),flush=True)
