from pathlib import Path
import sys,struct
sys.path.insert(0,str(Path('sega-cd/analysis/cd-music').resolve()));import qa
qa.O=Path('sega-cd/analysis/settings').resolve();O=qa.O
qa.run('stored-date',O/'save-follow.state',700,code=qa.call(0x31fc6)+qa.waitloop,extra=[(0x7fd56,struct.pack('>H',1229)),(0x7fd1e,b'\0\1')],cart_size='128k')
qa.run('overwrite-pick',O/'stored-date.state',500,inputs=[[30,50,8]],cart_size='128k')
qa.run('overwrite-caption',O/'overwrite-pick.state',500,inputs=[[30,50,8]],cart_size='128k')
qa.run('load-list',O/'save-follow.state',700,code=qa.call(0x30b82,0)+qa.waitloop,cart_size='128k')
# Actual BRAM read, copy into a private test buffer, preserve live game.
code=qa.call(0x31642,0,0)+bytes.fromhex('23c00007d900')+qa.call(0xf75c,0x7a000,0,0x1d60)+qa.waitloop
qa.run('readback',O/'save-follow.state',400,code=code,cart_size='128k')
s=(O/'readback.state').read_bytes();print('loaded',qa.rd(s,0x7d900,4).hex(),'year',qa.rd(s,0x7bd56,2).hex(),'name',qa.rd(s,0x7a002,16).hex())
