"""Reproduce victory -> eight selected generals -> responsive world campaign.

The fixture is a prepared unification, not a complete playthrough or user save.
"""
from pathlib import Path
import sys,json,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import qa,O,refresh,entry,wr
sys.path.insert(0,str(qa.R/'tools'))
from text_encoding import encode

cold=O/'cold.state'
if not cold.exists() or not (O/'cold-hash.txt').exists() or (O/'cold-hash.txt').read_text()!=qa.m['iso_sha256']:
 qa.run('cold',None,38000,json.loads((qa.R/'analysis/qa-bugs/cold-route.json').read_text()))
 (O/'cold-hash.txt').write_text(qa.m['iso_sha256'])
s=refresh(cold);entry(s,qa.call(0x66c5e,1)+qa.call(0x106e2,0,175)+qa.waitloop)
(O/'japan-input.state').write_bytes(s);qa.run('japan-init',O/'japan-input.state',60)
s=bytearray((O/'japan-init.state').read_bytes());b=bytearray(qa.rd(s,0,0x80000))
pairs={k:bytes.fromhex(v) for k,v in qa.m['paired_glyphs'].items()}
names=['Нитта Харутакэ','Нитта Ёситака','Киёхира','Ясухира','Такахира','Тадахира','Кунихира','Ёити']
base=bytearray(b[0x7f564:0x7f57e]);base[23]=0
for i,a in enumerate([0x7f564+26*i for i in range(8)]+[0x7e002+26*i for i in range(28)]):
 p=bytearray(base);raw=encode(names[i%8],pairs);assert len(raw)<=14
 p[:16]=raw+bytes(16-len(raw));p[16]=0;p[17]=max(0,(i-8)//2);b[a:a+26]=p
b[0x7e002+23]=3 # ruler is not a candidate: 8 army + 27 provincial officers
b[0x7f1c8+26]=0x43
for i in range(14):b[0x7eb14+52*i+4]=0
b[0x7eb18]=0;b[0x7fd54]=4;b[0x7fd56:0x7fd58]=(1188).to_bytes(2,'big')
# Hide foreign battles in this fixture so QA reaches the player's first turn.
b[0x7fd58]&=0xe7
wr(s,0x7e000,bytes(b[0x7e000:]))
entry(s,qa.call(0x14bba)+qa.call(0x21bac)+bytes.fromhex('4ef90000fb52'))
(O/'clean-victory-input.state').write_bytes(s)
qa.run('clean-question',O/'clean-victory-input.state',4800)
qa.run('clean-advisor',O/'clean-question.state',180,[(20,32,8)])
qa.run('final-name-confirm',O/'clean-advisor.state',120,[(20,32,8)])
qa.run('final-general0',O/'final-name-confirm.state',120,[(20,32,8)])
for i in range(1,9):
 moves=[(20,32,1)] if i in (4,8) else [(20,23,5)]
 qa.run(f'final-general{i}',O/f'final-general{i-1}.state',260,moves+[(80,92,8),(180,192,8)])
qa.run('final-continued',O/'final-general8.state',3600,[(20,32,8)])
qa.run('final-responsive',O/'final-continued.state',160,[(20,32,8)])
qa.run('final-command-menu',O/'final-responsive.state',160,[(20,32,8)])
s=(O/'final-command-menu.state').read_bytes()
assert qa.rd(s,0x7fd1e,2)==bytes.fromhex('0400')
assert qa.rd(s,0x7fd54,4)==bytes.fromhex('000004a5')
assert qa.rd(s,0x7fd48,4)==bytes.fromhex('0007ed1c')
qa.run('last-page',O/'clean-advisor.state',760,[(20+80*i,32+80*i,1) for i in range(8)])
qa.run('cancel-name',O/'final-name-confirm.state',160,[(20,23,5),(70,82,8)])
for mode in (0,1):
 s=refresh(O/'clean-victory-input.state');entry(s,qa.call(0x14bba)+qa.call(0x21458,mode)+qa.waitloop)
 # Pause only the completed chronicle for the screenshot. Main flow above
 # has no pause or function replacement after the prepared victory entry.
 wr(s,0x215f4,bytes.fromhex('4ef90007da80'));wr(s,0x7da80,qa.waitloop)
 (O/f'chronicle-{mode}-input.state').write_bytes(s)
 qa.run(f'chronicle-{mode}',O/f'chronicle-{mode}-input.state',1800)
print('PASS: full selection, native handoff, Japan player turn, command menu, last page, cancellation and chronicle captures')
