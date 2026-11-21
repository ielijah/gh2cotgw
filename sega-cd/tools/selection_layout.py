"""Fit the setup review menu and full character names in their native selectors."""
LOAD = 0xc000


def allocate(reserve, put, Code):
    out = dict(review_frame=[21,7,10,12], roster_frame=[10,7,20,20],
               roster_name_x=15, roster_name_columns=14, roster_local_bytes=1608)
    def save(key,c):
        raw=c.finish();off=reserve(len(raw),'selection_'+key);put(off,raw)
        out[key]=off;out[key+'_size']=len(raw)
    def call(c,fn,*args):
        for arg in reversed(args):c.emit('2f3c'+f'{arg:08x}')
        c.emit('4eb9'+f'{fn:08x}')
        if args:c.emit('4fef'+f'{4*len(args):04x}')
    def review_width(c,width):
        c.emit('33fc'+f'{width:04x}'+'000559cc')
        for addr in (0x55a38,0x55a54):c.emit('13fc'+f'{width:04x}{addr:08x}')
    # Only this menu temporarily uses a ten-column variant of descriptor 6.
    # Keep the descriptor until its native background restore has finished.
    c=Code();review_width(c,10);c.emit('4ef900014d18');save('review_open',c)
    c=Code();c.emit('2f2f0004');call(c,0x14da0);c.emit('588f')
    review_width(c,8);c.emit('4e75');save('review_close',c)
    # The original 16x20 window saves 640 bytes per plane. A 20x20 frame
    # needs private 800-byte buffers, inside the selector's expanded stack.
    c=Code();c.emit('48e7fffe');call(c,0x14ea4)
    for plane,offset in ((0,-1608),(1,-808)):
        c.emit('486e'+f'{offset&0xffff:04x}')
        for value in (20,20,7,10,plane,0x1c):c.emit('2f3c'+f'{value:08x}')
        call(c,0xc0f4);c.emit('4fef001c')
    c.emit('4cdf7fff4e75');save('roster_save',c)
    c=Code();c.emit('48e7fffe');call(c,0x12058,10,7,20,20)
    c.emit('33fc0014000559bc');call(c,0x14aa2,10,7,2)
    c.emit('33fc0010000559bc')
    # Leave the map on plane 1 visible behind the transparent native border.
    c.emit('4cdf7fff4e75');save('roster_frame_draw',c)
    c=Code();c.emit('48e7fffe')
    for plane,offset in ((0,-1608),(1,-808)):
        c.emit('486e'+f'{offset&0xffff:04x}')
        for value in (20,20,7,10,plane,0x1b):c.emit('2f3c'+f'{value:08x}')
        call(c,0xc0f4);c.emit('4fef001c')
    c.emit('4cdf7fff4e75');save('roster_restore',c)
    return out


def patches(d):
    jsr=lambda key:'4eb9'+f'{LOAD+d[key]:08x}'
    return [
        # The native border builder now has room for 20x20 tiles. Other frame
        # descriptors retain their dimensions and use the same drawing path.
        ('SMAIN.PRG;1',0x8aa2,'4e56fd7c','4e56fcdc'),
        ('SMAIN.PRG;1',0x8aae,'45eefd7e','45eefcde'),
        ('SMAIN.PRG;1',0x8b6a,'41eefd80','41eefce0'),
        ('SMAIN.PRG;1',0x8b84,'486efd80','486efce0'),
        ('SMAIN.PRG;1',0x8bb0,'4cee04fcfd60','4cee04fcfcc0'),
        ('INIT.PRG;1',0x113a,'48780016','48780015'),
        ('INIT.PRG;1',0x1140,'4eb900014d18',jsr('review_open')),
        ('INIT.PRG;1',0x1158,'48780018','48780016'),
        ('INIT.PRG;1',0x1166,'48780018','48780016'),
        ('INIT.PRG;1',0x11ac,'48780005','48780008'),
        ('INIT.PRG;1',0x11b4,'48780018','48780016'),
        ('INIT.PRG;1',0x11ca,'4eb900014da0',jsr('review_close')),
        ('INIT.PRG;1',0x11dc,'4eb900014da0',jsr('review_close')),
        ('SMAIN.PRG;1',0xb06a,'4e56fff8','4e56f9b8'),
        ('SMAIN.PRG;1',0xb2be,'4cee3cfcffd0','4cee3cfcf990'),
        ('SMAIN.PRG;1',0xb0b2,'4eb900014ea4',jsr('roster_save')),
        ('SMAIN.PRG;1',0xb0c6,'4eb900014d18',jsr('roster_frame_draw')),
        ('SMAIN.PRG;1',0xb250,'4eb900014da0',jsr('roster_restore')),
        ('SMAIN.PRG;1',0xb27a,'4eb900014da0',jsr('roster_restore')),
        ('SMAIN.PRG;1',0xaf9c,'487800a5','487800c9'),
        ('SMAIN.PRG;1',0xafb8,'4878000f','4878000b'),
        ('SMAIN.PRG;1',0xaff0,'48780011','4878000d'),
        ('SMAIN.PRG;1',0xb002,'48780013','4878000f'),
        ('SMAIN.PRG;1',0xb04a,'4878000e','48780012'),
        ('SMAIN.PRG;1',0xb056,'4878000f','4878000b'),
        ('SMAIN.PRG;1',0xb112,'4878000a','4878000e'),
        ('SMAIN.PRG;1',0xb11a,'48780013','4878000f'),
        ('SMAIN.PRG;1',0xb140,'4878000a','4878000e'),
        ('SMAIN.PRG;1',0xb148,'48780013','4878000f'),
        ('SMAIN.PRG;1',0xb156,'4878000a','4878000e'),
        ('SMAIN.PRG;1',0xb15e,'48780013','4878000f'),
        ('SMAIN.PRG;1',0x268b2,'25326400','25640000'),
    ]


def apply(image,source,files,d):
    for file,off,old,new in patches(d):
        p=files[file]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(file,hex(off))
        image[p:p+len(n)]=n
