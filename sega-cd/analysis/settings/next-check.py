from pathlib import Path
import sys,struct,json
sys.path.insert(0,str(Path('sega-cd/analysis/cd-music').resolve()));import qa
qa.O=Path('sega-cd/analysis/settings').resolve();O=qa.O
qa.run('save-list-empty',O/'save-start.state',400,inputs=[[30,33,8]])
qa.run('speed-changed',O/'speed.state',300,inputs=[[30,33,5]])
qa.run('menu-cancelled',O/'menu.state',300,inputs=[[30,33,0]])
for tag,fn,mask in [('other',0x31dd8,8),('legion',0x31dec,16),('ordo',0x31e00,32),('cards',0xc000+qa.m['text_compositor']['harem_options']['handler'],64)]:
 for enabled in (False,True):
  s=bytearray((O/'cold.state').read_bytes());flags=qa.rd(s,0x7fd58,2)
  bit=not enabled if tag=='cards' else enabled
  value=(flags[0]&~mask)|(mask if bit else 0)
  qa.run(tag+'-'+('on' if enabled else 'off'),O/'cold.state',300,code=qa.call(fn)+qa.waitloop,extra=[(0x7fd58,bytes([value,flags[1]]))])
qa.run('menu-reopened',O/'menu-cancelled.state',400,code=qa.call(0x32384)+qa.waitloop)
