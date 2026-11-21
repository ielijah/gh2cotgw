"""Run the existing localization checks without changing either production image."""
from pathlib import Path
import subprocess,sys,json,time
O=Path(__file__).resolve().parent;R=O.parents[1]
(O/'logs').mkdir(exist_ok=True)
jobs=[R/'sega-cd/tools/verify.py',R/'mega-drive/tools/verify.py']
jobs += sorted((R/'sega-cd/tools').glob('test_*cpu.py'))
jobs += [R/'sega-cd/tools'/n for n in ['test_biographies.py','test_text_encoding.py','test_text_compositor.py','test_event_composition.py','test_chronicle_composition.py','test_calendar_text.py','test_late_fields.py','test_personnel_hints.py','test_menu_buffer.py']]
results=[]
for p in jobs:
 t=time.monotonic();q=subprocess.run([sys.executable,'-X','utf8',str(p)],cwd=p.parents[1],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=180)
 name=p.parents[1].name+'-'+p.stem
 (O/'logs'/(name+'.txt')).write_text(q.stdout+'\n'+q.stderr,'utf8')
 results.append(dict(name=name,script=str(p.relative_to(R)),returncode=q.returncode,seconds=round(time.monotonic()-t,2),log='logs/'+name+'.txt',summary=(q.stdout+q.stderr)[-1600:]))
 (O/'checks.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8')
 print(name, 'PASS' if q.returncode==0 else 'FAIL',flush=True)
