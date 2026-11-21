from pathlib import Path
import sys,json,struct,traceback
O=Path(__file__).resolve().parent;R=O.parents[1]
p=O/'capture_ui.py';src=p.read_text('utf8').split("names=['text-details")[0];g={'__file__':str(p),'__name__':'__main__'};exec(compile(src,str(p),'exec'),g)
qa=g['qa'];checks=[]
cases=[('settings',"# Only this isolated emulator fixture"),('children-limit',"    # Actual BRAM file creation"),('turn-deployment',"# Continue the exact user's placement")]
for name,stop in cases:
 p=R/'sega-cd/analysis'/name/'check.py';dest=O/'ui'/name;dest.mkdir(parents=True,exist_ok=True)
 (dest/'cold.state').write_bytes((O/'cd-cold.state').read_bytes());(dest/'cold-hash.txt').write_text(qa.m['iso_sha256'])
 src=p.read_text('utf8').split(stop)[0]
 src=src.replace("qa.O=Path(__file__).resolve().parent/'final';O=qa.O",f'qa.O=Path({str(dest)!r});O=qa.O')
 src=src.replace('qa.O=Path(__file__).resolve().parent;O=qa.O',f'qa.O=Path({str(dest)!r});O=qa.O')
 src=src.replace('O=Path(__file__).resolve().parent\n',f'O=Path({str(dest)!r})\n')
 src=src.replace("sys.path.insert(0,str(O.parent/'cd-music'))",f"sys.path.insert(0,{str(R/'sega-cd/analysis/cd-music')!r})")
 try:
  exec(compile(src,str(p),'exec'),{'__file__':str(p),'__name__':'__main__'});checks.append(dict(script=name,status='pass',scope='text/UI portion only'))
 except Exception as ex:
  print(traceback.format_exc());checks.append(dict(script=name,status='failed',error=str(ex)))
g['e'].close()
(O/'additional-ui-captures.json').write_text(json.dumps(g['captures'],ensure_ascii=False,indent=2),'utf8')
(O/'additional-ui-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),'utf8')
print('ADDITIONAL',len(g['captures']),checks)
