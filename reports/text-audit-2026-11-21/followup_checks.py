from pathlib import Path
import sys,runpy,json,re,traceback
O=Path(__file__).resolve().parent;R=O.parents[1];sys.path.insert(0,str(R/'sega-cd/tools'))
try:
 runpy.run_path(str(R/'sega-cd/tools/test_text_compositor.py'),run_name='__main__')
 (O/'logs/compositor-rerun.txt').write_text('PASS: same original test, with sega-cd/tools added to import path.\n','utf8')
except Exception:
 (O/'logs/compositor-rerun.txt').write_text(traceback.format_exc(),'utf8')
from text_encoding import decimal_tokens
m=json.loads((R/'sega-cd/build/manifest.json').read_text('utf8'));out=[]
for e in m['applied']:
 if e.get('native_decimal_format') and not e.get('native_stream') and decimal_tokens(e['ru'])!=decimal_tokens(e['ja']):
  out.append({k:e[k] for k in ('file','offset','ru','ja')})
(O/'format-width-differences.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print('Expected field width changes',len(out))
