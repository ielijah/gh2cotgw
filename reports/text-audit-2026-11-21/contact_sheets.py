from pathlib import Path
import sys,json,numpy as np
O=Path(__file__).resolve().parent;R=O.parents[1]
sys.path.insert(0,str(O));from emulator import png
sys.path.insert(0,str(R/'mega-drive/tools'));from find_title import read_png
D=O/'sheets';D.mkdir(exist_ok=True)
digits=['111101101101111','010110010010111','111001111100111','111001111001111','101101111001001','111100111001111','111100111101111','111001001001001','111101111101111','111101111001111']
def number(a,n,x,y):
 for k,c in enumerate(str(n)):
  m=np.array(list(map(int,digits[int(c)])),dtype='uint8').reshape(5,3);a[y:y+10,x+k*8:x+k*8+6]=np.repeat(np.repeat(m,2,0),2,1)[:,:,None]*230
index=[]
for name,paths in [('cards',[O/e['image'] for e in json.loads((O/'cards.json').read_text('utf8'))]),('ui',[O/e['image'] for e in json.loads((O/'ui-captures.json').read_text('utf8'))])]:
 for start in range(0,len(paths),16):
  a=np.full((4*244,4*264,3),28,dtype='uint8')
  for k,p in enumerate(paths[start:start+16]):
   w,h,b=read_png(p);x=k%4*264;y=k//4*244;number(a,start+k,x+2,y+2);a[y+16:y+16+h,x:x+w]=np.frombuffer(b,'uint8').reshape(h,w,3)
  p=D/f'{name}-{start//16:02}.png';png(p,a);index.append(dict(image='sheets/'+p.name,items=[str(p.relative_to(O)).replace('\\','/') for p in paths[start:start+16]]))
(O/'sheets.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),'utf8')
print('Created',len(index),'contact sheets')
