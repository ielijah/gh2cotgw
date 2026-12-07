"""Preload active map portraits before CD-DA starts, using the idle overlay bank.

The bank is never used while an overlay executes. Its magic is overwritten by
every native overlay load, and marking the native overlay ID unknown forces a
reload before the next invocation. No game records or Word RAM music are kept
in this cache. Native portrait reads remain available for misses and overlays.
"""
LOAD=0xc000
HEADER=0x66000
TABLE=0x66010
DATA=0x66200
CAPACITY=96
STRIDE=960
MAGIC=0x504f5254

def allocate(reserve,put,Code,music,children):
    state=reserve(32,'portrait_cache_state')
    depth=LOAD+state
    ms=LOAD+music['state']
    d=dict(state=state,header=HEADER,table=TABLE,data=DATA,capacity=CAPACITY,stride=STRIDE)
    def save(name,c):
        b=c.finish();p=reserve(len(b),'portrait_cache_'+name);put(p,b)
        d[name]=p;d[name+'_size']=len(b);return LOAD+p
    def call(c,address):c.emit('4eb9'+f'{address:08x}')
    # Cache hits replay the native copy and graphics-dirty flag, without IO.
    c=Code();c.emit('0cb9504f525400066000');c.branch('66','miss')
    c.emit('7000302f00060c400776');c.branch('65','index');c.emit('7000')
    c.label('index');c.emit('72003239000660040c410060');c.branch('62','miss')
    c.emit('41f90006601043f900066200')
    c.label('scan');c.emit('4a41');c.branch('67','miss')
    c.emit('b058');c.branch('67','hit')
    c.emit('43e903c05341');c.branch('60','scan')
    c.label('hit');c.emit('33fc00010005a122487801e048790005db542f09')
    call(c,0xfdd4);c.emit('4fef000c4e75')
    c.label('miss');c.emit('48e73000262f000c4ef900015564')
    save('load',c)
    # Preserve the original overlay call/return and its result; do not modify
    # the bank here, because it already contains executable overlay code.
    c=Code();c.emit('5279'+f'{depth:08x}'+'206f00044e905379'+f'{depth:08x}'+'4e75')
    save('overlay',c)
    c=Code();c.emit('4a79'+f'{depth:08x}');c.branch('66','return')
    c.emit('48e73f3e0cb9504f525400066000');c.branch('67','existing')
    c.emit('23fc504f52540006600042790006600433fcffff00059f50')
    # Build a bounded list in the unused part of the cache header. The two
    # armies start 338 bytes apart; the children between them are 22-byte
    # records. Treating this area as one army misreads names and statistics.
    desired=TABLE+2*CAPACITY
    assert desired+2*CAPACITY <= DATA
    c.label('existing');call(c,LOAD+children['ensure'])
    c.emit('76004df9'+f'{desired:08x}')
    def scan(label,base,count,stride,flags,face,portrait_type='officer'):
        c.emit('2a7c'+f'{base:08x}')
        if count is not None:c.emit(f'7a{count:02x}')
        c.label(label);c.emit('082d0007'+f'{flags:04x}');c.branch('66',label+'_next')
        c.emit('7000302d'+f'{face:04x}')
        if portrait_type in ('child','wife'):
            if portrait_type=='child':
                c.emit('082d0005'+f'{flags:04x}');c.branch('67',label+'_add')
            # Female preset faces start 74 images after the male bank.
            c.emit('4a40');c.branch('6b',label+'_add');c.emit('0640004a')
            c.branch('61','bounded');c.branch('60',label+'_next')
        c.label(label+'_add');c.branch('61','add')
        c.label(label+'_next');c.emit('4bed'+f'{stride:04x}'+'5345');c.branch('66',label)
    for n in range(2):
        scan('army'+str(n),0x7f564+n*338,8,26,23,24)
        scan('children'+str(n),LOAD+children['pool'+str(n)],children['count'],22,19,20,'child')
    # 109 records are inspected by the game's own portrait search at $18182.
    scan('province',0x7e002,109,26,23,24)
    c.emit('7a001a390007fda6');c.branch('67','collected')
    c.emit('0c45003b');c.branch('63','wives_start');c.emit('7a3b')
    c.label('wives_start');scan('wives',0x7f808,None,22,17,20,'wife')
    c.label('collected');c.emit('3e034df90006601074003439000660040c420060')
    c.branch('63','merge');c.emit('7400427900066004')
    # Keep previously loaded faces if the new ones fit. If capacity is
    # exceeded, rebuild once from the current priority list (at most 96).
    c.label('merge');c.emit('36022a7c'+f'{desired:08x}'+'3a07')
    c.label('merge_next');c.emit('4a45');c.branch('67','gathered')
    c.emit('301d204e3203')
    c.label('lookup');c.emit('4a41');c.branch('67','missing')
    c.emit('b058');c.branch('67','merged');c.emit('5341');c.branch('60','lookup')
    c.label('missing');c.emit('0c430060');c.branch('65','insert')
    c.emit('7400427900066004');c.branch('60','merge')
    c.label('insert');c.emit('30805243')
    c.label('merged');c.emit('5345');c.branch('60','merge_next')
    c.label('gathered')
    c.emit('b642');c.branch('67','done')
    # Sort only new IDs; existing images retain their table/slot association.
    c.emit('3a039a42')
    c.label('sort_outer');c.emit('3002d04041f60000320392425341')
    c.label('sort_inner');c.emit('4a41');c.branch('67','sort_next')
    c.emit('3010b0680002');c.branch('63','ordered')
    c.emit('30a8000231400002')
    c.label('ordered');c.emit('54885341');c.branch('60','sort_inner')
    c.label('sort_next');c.emit('5345');c.branch('66','sort_outer')
    # One open file, ascending reads of at most seven sectors. The native
    # transfer staging area BC000..BF7FF stays below its BFF00 mailbox.
    call(c,LOAD+music['service']);c.emit('33fc0001'+f'{ms+2:08x}'+'4a79'+f'{ms:08x}')
    c.branch('67','open');call(c,LOAD+music['native_cd_stop'])
    c.label('open');c.emit('48790003253e4878000b');call(c,0xc1ee);c.emit('508f2800')
    c.branch('6b','unlock');c.emit('3a02')
    c.label('group');c.emit('ba43');c.branch('64','close')
    c.emit('3005d0407c003c360000e24e3e055247')
    c.label('extend');c.emit('be43');c.branch('64','read')
    c.emit('3007d04030360000e24890460c400007');c.branch('64','read')
    c.emit('5247');c.branch('60','extend')
    c.label('read');c.emit('70003006068000000235720be3a842a72f002f044878000f')
    call(c,0xc1ee);c.emit('4fef00104a80');c.branch('6b','close')
    c.emit('7464')
    c.label('retry');c.emit('700030075340d04030360000e24890465240720be3a8')
    c.emit('2f042f004879000bc0004878000e');call(c,0xc1ee);c.emit('4fef00104a80')
    c.branch('6a','copy');c.emit('5342');c.branch('66','retry');c.branch('60','close')
    c.label('copy');c.emit('70003005d040303600003206d2419041720ae3a80680000bc000')
    c.emit('72003205c2fc03c0068100066200487801e02f012f00');call(c,0xfdd4)
    c.emit('4fef000c524533c500066004ba47');c.branch('65','copy');c.branch('60','group')
    c.label('close');c.emit('2f044878000c');call(c,0xc1ee);c.emit('508f')
    c.label('unlock');c.emit('4279'+f'{ms+2:08x}');call(c,LOAD+music['service'])
    c.label('done');c.emit('4cdf7cfc')
    c.label('return');c.emit('4e75')
    # Add an active record's actual image index, respecting the native
    # generated-face decomposition (culture, face modulo seven, hairstyle).
    c.label('add');c.emit('0c400078');c.branch('65','find')
    c.emit('3c002200e049e84902410007c2fc00e0e048e248024000070c400007')
    c.branch('66','face');c.emit('7000')
    c.label('face');c.emit('c0fc0020d2403006e8480240001fd04106400076')
    c.label('bounded');c.emit('0c400776')
    c.branch('65','find');c.emit('7000')
    c.label('find');c.emit('204e3203')
    c.label('find_next');c.emit('4a41');c.branch('67','append')
    c.emit('b058');c.branch('67','added');c.emit('5341');c.branch('60','find_next')
    c.label('append');c.emit('0c430060');c.branch('64','added')
    c.emit('30805243')
    c.label('added');c.emit('4e75')
    # Reclaimed font cells are fragmented. Split only at instruction/label
    # boundaries and relocate every word branch to the actual cell address.
    import struct
    cuts=[0,c.labels['army1'],c.labels['collected'],c.labels['sort_outer'],c.labels['read'],c.labels['close'],c.labels['add'],len(c.data)]
    chunks=[(lo,hi,reserve(hi-lo+6,'portrait_cache_warm')) for lo,hi in zip(cuts,cuts[1:])]
    def location(pos):
        return next(LOAD+p+pos-lo for lo,hi,p in chunks if lo<=pos<hi)
    for pos,label in c.refs:
        struct.pack_into('>h',c.data,pos,location(c.labels[label])-location(pos))
    for i,(lo,hi,p) in enumerate(chunks):
        tail=bytes.fromhex('4ef9')+location(hi).to_bytes(4,'big') if i+1<len(chunks) else b''
        put(p,c.data[lo:hi]+tail)
    d['warm']=chunks[0][2];d['warm_regions']=[dict(offset=p,length=hi-lo+6) for lo,hi,p in chunks]
    warm=LOAD+d['warm']
    # Culture 6 uses FM theme 4, for which the disc has no matching theme.
    # It needs no CD portrait preload. Replay the native selector afterwards.
    c=Code();c.emit('2f2f0004');call(c,0x13a0a);c.emit('588f0c000006')
    c.branch('67','native');call(c,warm)
    c.label('native');c.emit('4e5600002f2e00084ef900016684');save('map_music',c)
    return d

def patches(d):
    return [('SMAIN.PRG;1',off,old,'4ef9'+f'{LOAD+d[name]:08x}'+('4e71' if len(old)==16 else ''))
            for off,old,name in [(0x955c,'48e73000262f000c','load'),
                                 (0x1ec0,'206f00044e90','overlay'),
                                 (0xa67c,'4e5600002f2e0008','map_music')]]

def apply(image,source,files,d):
    for file,off,old,new in patches(d):
        p=files[file]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(file,hex(off))
        image[p:p+len(n)]=n
