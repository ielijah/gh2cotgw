from pathlib import Path
import sys,json
sys.path.insert(0,str(Path('sega-cd/analysis/cd-music').resolve()))
import qa
qa.O=Path('sega-cd/analysis/settings').resolve();O=qa.O
qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
(O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
qa.run('menu',O/'cold.state',400,code=qa.call(0x32384)+qa.waitloop)
qa.run('menu-other-battles',O/'menu.state',600,inputs=[[30,40,5],[100,110,5],[170,180,8]])
qa.run('speed',O/'cold.state',400,code=qa.call(0x31e14)+qa.waitloop)
qa.run('caption',O/'cold.state',400,code=qa.call(0x31ed8,0x7d800)+qa.call(0x11ac6,0x7d803)+qa.call(0x130aa,0x59ec8)+qa.waitloop)
qa.run('save-start',O/'cold.state',600,code=qa.call(0x31fc6)+qa.waitloop)
