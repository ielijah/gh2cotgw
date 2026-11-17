from pathlib import Path
import sys,json
sys.path.insert(0,str(Path('sega-cd/analysis/cd-music').resolve()));import qa
qa.O=Path('sega-cd/analysis/settings').resolve();O=qa.O
qa.run('save-cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()),cart_size='128k')
code=qa.call(0xc0f4,0x28)+bytes.fromhex('23c00007d900')+qa.call(0xc0f4,0x29)+bytes.fromhex('23c00007d904')+qa.call(0x31fc6)+qa.waitloop
qa.run('save-cart',O/'save-cold.state',700,code=code,extra=[(0x63498,b'\0\0')],cart_size='128k')
s=(O/'save-cart.state').read_bytes();print('bram',qa.rd(s,0x7d900,8).hex())
