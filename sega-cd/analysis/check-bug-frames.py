"""Pixel comparisons for actual emulator restore/highlight operations."""
from pathlib import Path
import json,sys
r=Path(__file__).resolve().parents[1];o=r/'analysis/qa-bugs'
sys.path.insert(0,str(r.parent/'mega-drive/tools'))
from find_title import read_png
def pixels(name):
 w,h,b=read_png(o/(name+'.png'));assert (w,h)==(256,224);return b
def crop(data,x0,y0,x1,y1):return b''.join(data[(y*256+x0)*3:(y*256+x1)*3] for y in range(y0,y1))
assert pixels('prisoner-first')==pixels('prisoner-return')
assert pixels('prisoner-first')!=pixels('prisoner-last')
assert pixels('prisoner-background')==pixels('prisoner-closed'),'Prisoner menu failed to restore both background planes'
assert pixels('nameplates-background')==pixels('nameplates-restored'),'Nameplate glyphs or tiles escaped their area'
assert crop(pixels('cold'),16,136,240,216)==crop(pixels('leaders-with-footer'),16,136,240,216),'Ruler/advisor glyphs corrupted the province footer'
report=json.loads((o/'report.json').read_text('utf8'))
report['pixel_checks']=['prisoner down/down/up/up restores every pixel','prisoner close restores both background planes','all three expanded nameplates restore every pixel','long ruler/advisor names preserve the entire province/resources footer']
report['pixel_checks_passed']=True
(o/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS:', '; '.join(report['pixel_checks']))
