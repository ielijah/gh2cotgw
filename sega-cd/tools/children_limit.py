"""Sixteen live children per human family, with paged lists and BRAM persistence.

The native 338-byte family layout stays intact. Independent resident child
arrays prevent the eleventh extra record from overwriting wives or provinces.
Save files retain their original payload/checksum and append a checked 468-byte
extension. Byte 15 of a child's name is the string terminator/padding; omitting
that byte in the 22 extra records keeps a complete save within 125 BRAM blocks.
"""
import struct
from text_encoding import encode_stream

LOAD=0xc000
COUNT=16
STRIDE=22
FAMILY_BYTES=COUNT*STRIDE
POOL_BYTES=2*FAMILY_BYTES
MAGIC=0x43483136
EXT=0x8dd62
EXT_SIZE=468
BLOCKS=125
TEXTS=[dict(ru='Дети')]


def allocate(reserve,put,pairs,Code,roster,main):
    d=dict(count=COUNT,record_bytes=STRIDE,families=2,save_blocks=BLOCKS,
           extension_offset=0x1d62,extension_bytes=EXT_SIZE,rows_per_page=5)
    for key,size in (('pool0',352),('pool1',352),('backup0',352),('backup1',352),('state',32)):
        d[key]=reserve(size,'children_'+key)
    pools=[LOAD+d['pool0'],LOAD+d['pool1']];backups=[LOAD+d['backup0'],LOAD+d['backup1']];state=LOAD+d['state']
    def a(key):return LOAD+d[key]
    def call(c,fn,*args):
        for arg in reversed(args):c.emit('2f3c'+f'{arg&0xffffffff:08x}')
        c.emit('4eb9'+f'{fn:08x}')
        if args:c.emit('4fef'+f'{len(args)*4:04x}')
    def save(key,c):
        import capstone
        raw=c.finish()
        cs=capstone.Cs(capstone.CS_ARCH_M68K,capstone.CS_MODE_BIG_ENDIAN|capstone.CS_MODE_M68K_000)
        ins=list(cs.disasm(raw,0));assert sum(i.size for i in ins)==len(raw),(key,'invalid code')
        cuts=[0]
        for i in ins:
            if i.address+i.size-cuts[-1]>216:cuts.append(i.address)
        cuts.append(len(raw))
        spans=[reserve(hi-lo+6,'children_'+key) for lo,hi in zip(cuts,cuts[1:])]
        def mapped(offset):
            for j,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
                if lo<=offset<hi:return spans[j]+offset-lo
            raise AssertionError((key,offset))
        for pos,label in c.refs:
            struct.pack_into('>h',c.data,pos,mapped(c.labels[label])-mapped(pos))
        for j,(lo,hi) in enumerate(zip(cuts,cuts[1:])):
            tail=bytes.fromhex('4ef9')+struct.pack('>I',LOAD+spans[j+1]) if j+1<len(spans) else b''
            put(spans[j],bytes(c.data[lo:hi])+tail)
        d[key]=spans[0];d[key+'_segments']=spans;d[key+'_size']=len(raw);return a(key)
    def dbra(c,reg,label):
        pos=len(c.data);c.emit(f'{0x51c8+reg:04x}0000')
        c.refs.append((pos+2,label))
    def copy(c,src,dst,n):call(c,0xfda0,src,dst,n)
    # Native saves hold actual name bytes. Match complete old names, even
    # after promotion or transfer, and copy the corrected scenario spelling.
    from scenario_names import LEGACY_FAMILY_NAMES
    table = reserve(20*len(LEGACY_FAMILY_NAMES),'legacy_family_names')
    put(table,b''.join(main[o:o+16]+struct.pack('>I',LOAD+o) for o in LEGACY_FAMILY_NAMES))
    c=Code()
    for base,count,stride in [(0x7e002,109,26),(0x7f564,8,26),(0x7f6b6,8,26),
                              (pools[0],COUNT,22),(pools[1],COUNT,22)]:
        c.emit('47f9'+f'{base:08x}'+f'7a{count-1:02x}7c{stride:02x}')
        c.branch('61','records')
    c.emit('4e75')
    c.label('records');c.emit('45f9'+f'{LOAD+table:08x}'+f'78{len(LEGACY_FAMILY_NAMES)-1:02x}')
    c.label('candidate');c.emit('204b224a')
    c.label('compare');c.emit('1018b019');c.branch('66','next')
    c.emit('4a00');c.branch('66','compare')
    # Leave name[15] and the following age, flags and portrait intact.
    c.emit('226a0010204b20d920d920d930d94210');c.branch('60','advance')
    c.label('next');c.emit('45ea0014');dbra(c,4,'candidate')
    c.label('advance');c.emit('d6c6');dbra(c,5,'records');c.emit('4e75')
    save('translate_loaded_names',c)
    # Reconstruct the original five records and explicitly empty eleven more.
    c=Code();c.emit('48e7fffe')
    for family in range(2):
        copy(c,0x7f634+family*0x152,pools[family],110)
        call(c,0xfe2e,pools[family]+110,242,0)
        c.emit('41f9'+f'{pools[family]+110+19:08x}'+'700a')
        c.label('empty'+str(family));c.emit('10bc008041e80016');dbra(c,0,'empty'+str(family))
    c.emit('23fc'+f'{MAGIC:08x}{state:08x}'+'4cdf7fff4e75');save('reset',c)
    c=Code();c.emit('0cb9'+f'{MAGIC:08x}{state:08x}');c.branch('67','done')
    call(c,a('reset'));c.label('done');c.emit('4e75');save('ensure',c)
    # Native family base in D0 -> new contiguous child array in D0.
    c=Code();call(c,a('ensure'));c.emit('0c800007f564');c.branch('66','second')
    c.emit('203c'+f'{pools[0]:08x}'+'4e75');c.label('second')
    c.emit('203c'+f'{pools[1]:08x}'+'4e75');save('from_family',c)
    c=Code();c.emit('2f2f0004');call(c,0x13a8e);c.emit('588f4a80');c.branch('67','done')
    call(c,a('from_family'));c.label('done');c.emit('4e75');save('get',c)
    for key,opcode in (('name_scan','200c'),('face_scan','200b'),('transition_scan','200a')):
        c=Code();c.emit(opcode);call(c,a('from_family'));c.emit('244042024e75');save(key,c)
    c=Code();c.emit('45ea001652020c0200104e75');save('face_next',c)
    c=Code();c.emit('48e7fffe');call(c,a('ensure'))
    for family in range(2):copy(c,pools[family],0x7f634+family*0x152,110)
    c.emit('4cdf7fff4e75');save('sync',c)
    # INIT's scenario selection copies one native family; reset only that pool.
    c=Code();c.emit('4e56000048e7fffe2f2e00102f2e000c2f2e0008')
    call(c,0xfda0);c.emit('4fef000c202e000c');call(c,a('from_family'))
    c.emit('24404878006e2f0a202e000c0680000000d02f00');call(c,0xfda0)
    c.emit('4fef000c42a7487800f2486a006e');call(c,0xfe2e);c.emit('4fef000c41ea0081700a')
    c.label('empty');c.emit('10bc008041e80016');dbra(c,0,'empty')
    c.emit('4cdf7fff4e5e4e75');save('scenario_family',c)
    # Original clear-family memcpy has already pushed destination and length.
    c=Code();c.emit('2f2f00082f2f000848790003a758');call(c,0xfda0)
    c.emit('4fef000c');call(c,a('reset'));c.emit('4e75');save('scenario_empty',c)
    # The winning player's family can move from slot 1 to slot 0.
    c=Code();c.emit('48e7fffe');copy(c,pools[1],pools[0],FAMILY_BYTES)
    c.emit('4cdf7fff2f2f000c2f2f000c2f2f000c');call(c,0xfda0)
    c.emit('4fef000c4e75');save('move_family',c)
    c=Code();call(c,a('sync'));c.emit('4ef900067c1a');save('init_entry',c)
    # Backing out of a load preview restores the expanded family as well.
    c=Code();c.emit('48e7fffe');call(c,a('ensure'));
    for src,dst in zip(pools,backups):copy(c,src,dst,FAMILY_BYTES)
    c.emit('4cdf7fff42a748781da84ef9000314f0');save('backup_entry',c)
    c=Code();c.emit('2f2f000c2f2f000c2f2f000c');call(c,0xfda0)
    c.emit('4fef000c48e7fffe');
    for src,dst in zip(backups,pools):copy(c,src,dst,FAMILY_BYTES)
    c.emit('4cdf7fff4e75');save('restore',c)
    c=Code();call(c,a('sync'));c.emit('2f2f00082f2f0008');call(c,0xf7c4)
    c.emit('508f4e75');save('save_checksum',c)
    # Packed data: 15 name bytes, six native fields; name[15] is restored to NUL.
    c=Code();c.emit('48e7fffe41f9'+f'{EXT+6:08x}'+'7400')
    for family in range(2):
        c.emit('43f9'+f'{pools[family]+110:08x}'+'760a')
        c.label('record'+str(family));c.emit('700e')
        c.label('name'+str(family));c.emit('7200121910c1d441');dbra(c,0,'name'+str(family))
        c.emit('52897005');c.label('fields'+str(family));c.emit('7200121910c1d441');dbra(c,0,'fields'+str(family))
        dbra(c,3,'record'+str(family))
    c.emit('23fc'+f'{MAGIC:08x}{EXT:08x}'+'33c2'+f'{EXT+4:08x}'+'4cdf7fff4e75');save('pack',c)
    # Zero-filled tail identifies the old 118-block format. A partial/corrupt
    # extension makes the native checksum check fail instead of dropping kids.
    c=Code();c.emit('48e760c041f9'+f'{EXT:08x}'+'2018')
    c.branch('67','legacy');c.emit('0c80'+f'{MAGIC:08x}');c.branch('66','bad')
    c.emit('548870007400323c01cd');c.label('sum');c.emit('1418d042');dbra(c,1,'sum')
    c.emit('b079'+f'{EXT+4:08x}');c.branch('66','bad');c.emit('7001');c.branch('60','done')
    c.label('legacy');c.emit('323c01cf') # remaining 464 bytes after marker
    c.label('zero');c.emit('4a18');c.branch('66','bad');dbra(c,1,'zero')
    c.emit('7001');c.branch('60','done')
    c.label('bad');c.emit('7000');c.label('done');c.emit('4cdf03064e75');save('validate',c)
    c=Code();c.emit('48e7fffe');call(c,a('reset'))
    c.emit('0cb9'+f'{MAGIC:08x}{EXT:08x}');c.branch('66','done')
    call(c,a('validate'));c.emit('4a80');c.branch('67','done')
    c.emit('41f9'+f'{EXT+6:08x}')
    for family in range(2):
        c.emit('43f9'+f'{pools[family]+110:08x}'+'760a')
        c.label('record'+str(family));c.emit('700e')
        c.label('name'+str(family));c.emit('12d8');dbra(c,0,'name'+str(family))
        c.emit('42197005');c.label('fields'+str(family));c.emit('12d8');dbra(c,0,'fields'+str(family))
        dbra(c,3,'record'+str(family))
    c.label('done');call(c,a('translate_loaded_names'));call(c,a('sync'))
    c.emit('4cdf7fff4e75');save('unpack',c)
    c=Code();c.emit('2f2f000c2f2f000c2f2f000c');call(c,0xf724)
    c.emit('4fef000c');call(c,a('pack'));c.emit('4e75');save('save_tail',c)
    c=Code();c.emit('2f2f000c2f2f000c2f2f000c');call(c,0xf75c);c.emit('4fef000c')
    c.emit('0caf0007e0000004');c.branch('66','done')
    c.emit('2f00');call(c,a('unpack'));c.emit('201f');c.label('done');c.emit('4e75');save('load',c)
    c=Code();c.emit('2f2f00082f2f0008');call(c,0xf794);c.emit('508f2f00')
    call(c,a('validate'));c.emit('4a80');c.branch('66','good');c.emit('0a6f00010002')
    c.label('good');c.emit('201f4e75');save('load_checksum',c)
    from mouse_menu import PAGE_PRESS
    d['selector']=reserve(408,'children_selector')
    title=reserve(8,'children_title');put(title,encode_stream('Дети',pairs)+b'\0')
    fmt=reserve(32,'children_format');put(fmt,b'%s %d\0%d/%d\0');fmt+=LOAD
    # The roster helpers save both planes in the caller's stack frame, draw
    # the native shadow sprites once, and restore the map on either exit.
    x,y,w,h=roster['roster_frame']
    locals_size=roster['roster_local_bytes']
    c=Code();c.emit('4e56'+f'{-locals_size&0xffff:04x}'+'48e73f3c2c2e00080286000000ff286e000c7400')
    c.emit('4a46');c.branch('66','open');c.emit('70ff');c.branch('60','return')
    c.label('open');c.emit('4239'+f'{PAGE_PRESS:08x}')
    call(c,0x12e7a,0);call(c,LOAD+roster['roster_save'])
    call(c,LOAD+roster['roster_frame_draw'])
    c.label('page')
    call(c,0x12058,x+1,y+1,w-2,h-2)
    call(c,0x106e2,60,175)
    call(c,0x1047c,x+1,y+1);call(c,0x10af8,LOAD+title)
    call(c,0x1047c,x+w-5,y+1)
    c.emit('20065380720580c102800000ffff52802f00200280c102800000ffff52802f00')
    call(c,0x11034,fmt+6);c.emit('508f')
    c.emit('360696420c430005');c.branch('63','count');c.emit('7605')
    c.label('count');c.emit('7800')
    c.label('row');c.emit('2004d0400640'+f'{y+3:04x}'+'2f004878'+f'{x+1:04x}');call(c,0x1047c);c.emit('508f')
    c.emit('2002d044e548267400007000102b00102f002f0b')
    call(c,0x11034,fmt);c.emit('508f5244b843');c.branch('65','row')
    # Flag 1 allows B. Flag 2 also enables A when another page exists.
    c.emit('70010c460005');c.branch('63','select');c.emit('7002')
    c.label('select');c.emit('2f002f034878'+f'{w-2:04x}'+'4878'+f'{y+3:04x}'+'4878'+f'{x+1:04x}')
    call(c,a('selector'));c.emit('4fef00140280000000ff0c4000ff');c.branch('67','finish')
    c.emit('0c4000fe');c.branch('66','chosen')
    c.emit('5a42b446');c.branch('65','page');c.emit('7400');c.branch('60','page')
    c.label('chosen');c.emit('d042')
    c.label('finish');c.emit('2a00');call(c,LOAD+roster['roster_restore']);c.emit('2005')
    c.label('return');c.emit('4cee3cfc'+f'{(-locals_size-40)&0xffff:04x}'+'4e5e4e75');save('picker',c)
    c=Code();c.emit('42a7486effc0700010032f00');call(c,a('picker'))
    c.emit('4fef000c4ef90002789c');save('info',c)
    return d


def patches(d):
    jsr=lambda key:'4eb9'+f'{LOAD+d[key]:08x}'
    jmp=lambda key:'4ef9'+f'{LOAD+d[key]:08x}'
    p=[]
    def patch(cpu,old,new,file='SMAIN.PRG;1',base=LOAD):p.append((file,cpu-base,old,new))
    patch(0x13ae2,'2f0a246f0008',jmp('get'))
    for pc,reg in ((0x17790,2),(0x19cc0,2),(0x1a05a,3),(0x1ca0c,2),(0x1ddec,2),(0x1f6a4,2),(0x23aa8,2),(0x23c52,2),(0x277c2,2)):
        patch(pc,f'0c0{reg}0005',f'0c0{reg}0010')
    patch(0x17768,'244c45ea00d04202',jsr('name_scan')+'4e71')
    patch(0x18216,'244b45ea00d04202',jsr('face_scan')+'4e71')
    patch(0x1823c,'52020c020005',jsr('face_next'))
    # Pointer arrays and their callee-saved registers move together.
    for start,end,epilogue,mask in ((0x23a4e,0x23bd8,0x23bce,'3c0c'),(0x23bd8,0x23ea4,0x23e9c,'3c1c'),(0x27786,0x278a8,0x2789e,'040c')):
        patch(start,'4e56ffec','4e56ffc0')
        old=-20-(24 if mask=='3c0c' else 28 if mask=='3c1c' else 12)
        patch(epilogue,'4cee'+mask+f'{old&0xffff:04x}','4cee'+mask+f'{(old-44)&0xffff:04x}')
    for pc,old,new in ((0x23a62,'4beeffec','4beeffc0'),(0x23c46,'2d8a00ec','2d8a00c0'),(0x23c6a,'486effec','486effc0'),(0x23c88,'247600ec','247600c0'),(0x277b6,'2d8a00ec','2d8a00c0')):patch(pc,old,new)
    patch(0x23982,'4e56000048e7',jmp('picker'))
    patch(0x27810,'4878000b4878',jmp('info'))
    # Larger succession arrays. Converted preview records use their own pool.
    patch(0x19fd8,'4e56ff2c','4e56fd34')
    patch(0x19ff4,'267c0007ea2a','47eefd344e71')
    patch(0x19fac,'247c0007ea2a','45eefd344e71')
    patch(0x1a384,'4cee3cfcff04','4cee3cfcfd0c')
    # Scenario initialization, winning-family transfer, transition aging.
    for pc,old,new in ((0x66000,'4eba1c184e71',jmp('init_entry')),
                       (0x6620a,'4eb90000fda0',jsr('move_family')),
                       (0x6640e,'420245ea00d0',jsr('transition_scan')),
                       (0x66436,'0c020005','0c020010'),
                       (0x66c54,'4eb90000fda0',jsr('scenario_family')),
                       (0x66cf0,'48790003a7584e92',jsr('scenario_empty')+'4e71'),
                       (0x66cf8,'4fef0018','4fef0014')):
        patch(pc,old,new,'INIT.PRG;1',0x66000)
    patch(0x685f0,'0c020005','0c020010','XXX.PRG;1',0x66000)
    # Save/load hooks keep old file names and payload addresses compatible.
    for pc,old,new in ((0x314ea,'42a748781da8',jmp('backup_entry')),
                       (0x31528,'4eb90000fda0',jsr('restore')),
                       (0x32100,'4eb90000f7c4',jsr('save_checksum')),
                       (0x32162,'4eb90000f724',jsr('save_tail')),
                       (0x32070,'4eb90000f75c',jsr('load')),
                       (0x3167e,'48781da8','48781f40'),
                       (0x31402,'7476','747d'),(0x315e0,'7476','747d'),(0x30ab0,'7276','727d')):patch(pc,old,new)
    for pc in (0x6737a,0x67480):patch(pc,'4eb90000f75c',jsr('load'),'INIT.PRG;1',0x66000)
    patch(0x67410,'4eb90000f794',jsr('load_checksum'),'INIT.PRG;1',0x66000)
    return p


def succession_patches(source,files):
    # All indexed/absolute frame references in the succession routine.
    import capstone
    base=files['SMAIN.PRG;1']['lba']*2048
    cs=capstone.Cs(capstone.CS_ARCH_M68K,capstone.CS_MODE_BIG_ENDIAN|capstone.CS_MODE_M68K_000)
    block=source[base+0xdfd8:base+0xe384];result=[]
    for ins in cs.disasm(block,0x19fd8):
        raw=bytes(ins.bytes)
        for old,new in ((b'\xff\x48',b'\xff\x1c'),(b'\xff\x34',b'\xfe\xdc'),(b'\xff\x33',b'\xfe\xdb'),(b'\xff\x2e',b'\xfe\xd6')):
            if '(a6)' in ins.op_str and raw.endswith(old):
                result.append(('SMAIN.PRG;1',ins.address-LOAD+len(raw)-2,old.hex(),new.hex()))
    assert len(result)==16,len(result)
    return result


def apply(image,source,files,d):
    base=files['SMAIN.PRG;1']['lba']*2048
    # Extend only this copy of the finished mouse-aware selector. Its native
    # key dispatch has already handled B, C and directions before this branch.
    from text_compositor import Code
    from mouse_menu import PAGE_PRESS
    start=0x519a
    c=Code();c.data.extend(image[base+start:base+0x5304])
    other=0x5274-start
    assert c.data[other:other+4]==bytes.fromhex('6000ff7c')
    c.labels.update(idle=0x51f2-start,done=0x52fa-start)
    c.refs.append((other+2,'page_key'));c.label('page_key')
    c.emit('4a39'+f'{PAGE_PRESS:08x}');c.branch('66','pressed')
    c.emit('0c400040');c.branch('66','idle')
    c.label('pressed');c.emit('4239'+f'{PAGE_PRESS:08x}')
    c.emit('0c6e0002001a');c.branch('66','idle')
    c.emit('70fe');c.branch('60','done')
    selector=c.finish()
    assert len(selector)<=408
    image[base+d['selector']:base+d['selector']+len(selector)]=selector
    for file,off,before,after in patches(d)+succession_patches(source,files):
        at=files[file]['lba']*2048+off;old=bytes.fromhex(before);new=bytes.fromhex(after)
        assert len(old)==len(new) and source[at:at+len(old)]==old,(file,hex(off),source[at:at+len(old)].hex(),old.hex())
        image[at:at+len(new)]=new
