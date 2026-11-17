"""Expanded city/season tables used by unification chronicles and scenario summaries."""
import struct
BANKS=[
 ('missions',12,['Поход','Переход','Доставка']),
 ('cities',16,['Хираидзуми','Кисо','Фукухара','Камакура']),
 ('seasons',12,['Весна','Лето','Осень','Зима']),
 ('shogunates',24,['Сёгунат Камакура','Сёгунат Фукухара','Сёгунат Кисо','Сёгунат Хираидзуми']),
]
TEXTS=[dict(ru=s) for _,_,rows in BANKS for s in rows]

def allocate(reserve,put,pairs):
 from text_encoding import encode
 result={'banks':[]}
 for name,stride,rows in BANKS:
  address=reserve(stride*len(rows),'chronicle_'+name)
  data=b''
  for text in rows:
   raw=encode(text,pairs)+b'\0';assert len(raw)<=stride
   data+=raw+bytes(stride-len(raw))
  put(address,data);result['banks'].append(dict(name=name,offset=address,stride=stride,ru=rows))
 # Keep the old storage reservation so this fix does not move later tables.
 # INIT now copies inline: an overlay freshly loaded from CD must not execute
 # an address in SMAIN whose allocation may differ in a restored save state.
 helper=reserve(16,'init_city_copy');put(helper,bytes.fromhex('224d12d866fc4e75'))
 result['copy_helper']=helper
 # Six Mongolia lines need a higher first baseline than Japan's four lines.
 cursor=reserve(32,'chronicle_cursor')
 put(cursor,bytes.fromhex('4a4366082f7c0000000c00084ef90001047c'))
 result['cursor_helper']=cursor
 return result

def patches(data):
 banks={x['name']:x['offset']+0xc000 for x in data['banks']}
 def ptr(value):return struct.pack('>I',value).hex()
 result=[('SMAIN.PRG;1',0x199d4,'c0fc0005','c0fc000c'),
 ('SMAIN.PRG;1',0x154e8,'4878000c','48780010'),
 ('SMAIN.PRG;1',0x154f0,'4878000e','4878000a'),
 ('SMAIN.PRG;1',0x1551a,'4eb90001047c','4eb9'+ptr(data['cursor_helper']+0xc000)),
 ('SMAIN.PRG;1',0x199da,'00058e4a',ptr(banks['missions'])),
 ('SMAIN.PRG;1',0x15564,'c0fc0003','c0fc000c'),
 ('SMAIN.PRG;1',0x1556a,'0005832a',ptr(banks['seasons'])),
 ('SMAIN.PRG;1',0x155b0,'c0fc0005','c0fc0010'),
 ('SMAIN.PRG;1',0x155b6,'00058316',ptr(banks['cities'])),
 ('SMAIN.PRG;1',0x155ce,'c0fc0003','c0fc000c'),
 ('SMAIN.PRG;1',0x155d4,'0005832a',ptr(banks['seasons'])),
 # The complete NUL-terminated copy fits the original six instruction bytes.
 ('INIT.PRG;1',0x29c,'224d22d812d8','224d12d866fc'),
 # Five text lines occupy ten tile rows: start one row below the frame's
 # top (12), so the last line ends before its bottom border (23).
 ('INIT.PRG;1',0x79e,'4878000e','4878000d'),
 # Russian country names already contain their title where applicable.
 ('INIT.PRG;1',0x24c,'422bfffc','4e714e71')]
 for i,(p,old) in enumerate(((0x298,0x6ab9a),(0x290,0x6aba0),(0x288,0x6aba6),(0x280,0x6abac))):
  result.append(('INIT.PRG;1',p,ptr(old),ptr(banks['shogunates']+i*24)))
 return result

def apply(image,source,files,data):
 for file,off,old,new in patches(data):
  a=files[file]['lba']*2048+off;before=bytes.fromhex(old);after=bytes.fromhex(new)
  assert len(before)==len(after) and source[a:a+len(before)]==before,(file,hex(off))
  image[a:a+len(after)]=after
