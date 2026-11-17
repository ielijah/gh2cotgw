from pathlib import Path
import sys
sys.path.insert(0,str(Path('sega-cd/analysis/cd-music').resolve()));import qa
qa.O=Path('sega-cd/analysis/settings').resolve();O=qa.O
code=qa.call(0xc0f4,0x28)+qa.call(0xc0f4,0x2e)+bytes.fromhex('23c00007d900')+qa.call(0xc0f4,0x28)+qa.call(0xc0f4,0x29)+qa.call(0x31fc6)+qa.waitloop
qa.run('save-initialized',O/'cold.state',700,code=code,extra=[(0x63498,b'\0\0')])
s=(O/'save-initialized.state').read_bytes();print('format',qa.rd(s,0x7d900,4).hex(),'pc',hex(int.from_bytes(s[1016136:1016140],'little')))
qa.run('save-pick',O/'save-initialized.state',500,inputs=[[30,33,8]])
