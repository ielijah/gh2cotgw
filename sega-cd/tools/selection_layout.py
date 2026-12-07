"""Fit the setup review menu and full character names in their native selectors."""
from struct import pack
from text_compositor import Code

LOAD = 0xc000
INIT_LOAD = 0x66000
INIT_END = 0x178de
REVIEW_FRAME = (21,7,10,12)
SCENARIO_FRAME = (12,15,17,12)  # Keep the original right edge at tile 29.


def init_menu_program():
    # Each widened window borrows its native descriptor until the menu closes.
    data = bytearray()
    layout = {}
    def descriptor(c,slot,width,sprites,count):
        c.emit('33fc'+f'{width:04x}{0x559b4+4*slot:08x}')
        for addr in (0x55a32,0x55a4e):c.emit('13fc'+f'{width:04x}{addr+slot:08x}')
        c.emit('23fc'+f'{sprites:08x}{0x559ec+4*slot:08x}')
        c.emit('13fc'+f'{count:04x}{0x55a24+slot:08x}')
    for name,frame,slot,original in (
        ('review',REVIEW_FRAME,6,(8,0x557d4,6)),
        ('scenario',SCENARIO_FRAME,3,(16,0x556f4,12)),
    ):
        _, _, width, height = frame
        table = len(data)
        for y in range(0,height,4):
            for x in range(0,width,4):
                size = (min(4,width-x)-1)<<10 | (min(4,height-y)-1)<<8
                data.extend(pack('>4H',8*y,size,0x6010,8*x))
        layout[name+'_open'] = INIT_END+len(data)
        c=Code();descriptor(c,slot,width,INIT_LOAD+INIT_END+table,(len(data)-table)//8)
        c.emit('4ef900014d18');data.extend(c.finish())
        layout[name+'_close'] = INIT_END+len(data)
        c=Code();c.emit('2f2f00044eb900014da0588f')
        descriptor(c,slot,*original);c.emit('4e75');data.extend(c.finish())
    assert INIT_END+len(data) <= (INIT_END+2047)//2048*2048
    layout['init_size'] = INIT_END+len(data)
    return bytes(data), layout


def allocate(reserve, put, Code):
    out = dict(review_frame=list(REVIEW_FRAME), roster_frame=[10,7,20,20],
               roster_name_x=15, roster_name_columns=14, roster_local_bytes=1608)
    def save(key,c):
        raw=c.finish();off=reserve(len(raw),'selection_'+key);put(off,raw)
        out[key]=off;out[key+'_size']=len(raw)
    def call(c,fn,*args):
        for arg in reversed(args):
            c.emit('4878'+f'{arg:04x}' if 0<=arg<=0x7fff else '2f3c'+f'{arg:08x}')
        c.emit('4eb9'+f'{fn:08x}')
        if args:c.emit('4fef'+f'{4*len(args):04x}')
    # Match the native window's shadow sprites (pattern $6010). The wider
    # 20x20 frame needs 5x5 sprites, not the original descriptor's 4x5.
    # Both ordinary windows are closed before this modal selector opens, so
    # slots 22..46 are free. Hide all 25 again on either exit path.
    out['roster_shadow_count'] = 25
    out['roster_shadow_first'] = 22
    out['roster_shadow_stack_bytes'] = 200
    out.update(init_menu_program()[1])
    # The original 16x20 window saves 640 bytes per plane. A 20x20 frame
    # needs private 800-byte buffers, inside the selector's expanded stack.
    c=Code();c.emit('48e7fffe');call(c,0x14ea4)
    for plane,offset in ((0,-1608),(1,-808)):
        c.emit('486e'+f'{offset&0xffff:04x}')
        for value in (20,20,7,10,plane,0x1c):c.emit('4878'+f'{value:04x}')
        call(c,0xc0f4);c.emit('4fef001c')
    c.emit('4cdf7fff4e75');save('roster_save',c)
    c=Code();c.emit('48e7fffe');call(c,0x12058,10,7,20,20)
    c.emit('33fc0014000559bc');call(c,0x14aa2,10,7,2)
    c.emit('33fc0010000559bc')
    # Generate the native 8-byte sprite records on the stack: resident font
    # storage is scarce, and the command copies this table synchronously.
    c.emit('4fefff38204f7000')  # 200 private bytes; A0=table; D0=y
    c.label('shadow_row');c.emit('7200')
    c.label('shadow_column');c.emit('30c020fc0f00601030c1')
    c.emit('064100200c4100a0');c.branch('65','shadow_column')
    c.emit('064000200c4000a0');c.branch('65','shadow_row')
    c.emit('224f487800b8487800d02f0948780019487800164878000f')
    call(c,0xc0f4);c.emit('4fef00184fef00c8')
    call(c,0xc0f4,0x0e,1)
    c.emit('4cdf7fff4e75');save('roster_frame_draw',c)
    c=Code();c.emit('48e7fffe')
    call(c,0xc0f4,0x10,22,25)
    for plane,offset in ((0,-1608),(1,-808)):
        c.emit('486e'+f'{offset&0xffff:04x}')
        for value in (20,20,7,10,plane,0x1b):c.emit('4878'+f'{value:04x}')
        call(c,0xc0f4);c.emit('4fef001c')
    c.emit('4cdf7fff4e75');save('roster_restore',c)
    # Clear the complete previous page, including the second digit and all
    # fourteen name columns, before drawing shorter entries on the new page.
    c=Code();c.emit('4e56000048e73820')
    call(c,0x12058,11,8,18,18)
    c.emit('4ef900016f84');save('roster_rows',c)
    return out


def patches(d):
    jsr=lambda key:'4eb9'+f'{LOAD+d[key]:08x}'
    menus,layout=init_menu_program()
    assert all(d[k]==v for k,v in layout.items())
    init_jsr=lambda key:'4eb9'+f'{INIT_LOAD+d[key]:08x}'
    scenario_x, _, scenario_width, _ = SCENARIO_FRAME
    scenario_text_x = f'4878{scenario_x+1:04x}'
    return [
        ('INIT.PRG;1',INIT_END,bytes(len(menus)).hex(),menus.hex()),
        # Scenario list, newline origin, native highlight and mouse hit area.
        # The five rows share one glyph pattern ring. The stock
        # 60-column pattern ring wraps the last row onto the first.
        ('INIT.PRG;1',0xe82,'487800a3','487800af'),
        ('INIT.PRG;1',0xe86,'48780068','48780060'),
        ('INIT.PRG;1',0xe90,'4878000e',scenario_text_x),
        ('INIT.PRG;1',0xe9e,'4878000e',scenario_text_x),
        ('INIT.PRG;1',0xeba,'4878000d',f'4878{scenario_x:04x}'),
        ('INIT.PRG;1',0xec0,'4eb900014d18',init_jsr('scenario_open')),
        ('INIT.PRG;1',0xefa,'4878000e',f'4878{scenario_width-2:04x}'),
        ('INIT.PRG;1',0xf02,'4878000e',scenario_text_x),
        ('INIT.PRG;1',0xf10,'4eb900014da0',init_jsr('scenario_close')),
        # The native border builder now has room for 20x20 tiles. Other frame
        # descriptors retain their dimensions and use the same drawing path.
        ('SMAIN.PRG;1',0x8aa2,'4e56fd7c','4e56fcdc'),
        ('SMAIN.PRG;1',0x8aae,'45eefd7e','45eefcde'),
        ('SMAIN.PRG;1',0x8b6a,'41eefd80','41eefce0'),
        ('SMAIN.PRG;1',0x8b84,'486efd80','486efce0'),
        ('SMAIN.PRG;1',0x8bb0,'4cee04fcfd60','4cee04fcfcc0'),
        ('INIT.PRG;1',0x113a,'48780016','48780015'),
        ('INIT.PRG;1',0x1140,'4eb900014d18',init_jsr('review_open')),
        ('INIT.PRG;1',0x1158,'48780018','48780016'),
        ('INIT.PRG;1',0x1166,'48780018','48780016'),
        ('INIT.PRG;1',0x11ac,'48780005','48780008'),
        ('INIT.PRG;1',0x11b4,'48780018','48780016'),
        ('INIT.PRG;1',0x11ca,'4eb900014da0',init_jsr('review_close')),
        ('INIT.PRG;1',0x11dc,'4eb900014da0',init_jsr('review_close')),
        ('SMAIN.PRG;1',0xb06a,'4e56fff8','4e56f9b8'),
        ('SMAIN.PRG;1',0xb2be,'4cee3cfcffd0','4cee3cfcf990'),
        ('SMAIN.PRG;1',0xb0b2,'4eb900014ea4',jsr('roster_save')),
        ('SMAIN.PRG;1',0xb0c6,'4eb900014d18',jsr('roster_frame_draw')),
        ('SMAIN.PRG;1',0xb250,'4eb900014da0',jsr('roster_restore')),
        ('SMAIN.PRG;1',0xb27a,'4eb900014da0',jsr('roster_restore')),
        ('SMAIN.PRG;1',0xaf7c,'4e56000048e73820',
         '4ef9'+f'{LOAD+d["roster_rows"]:08x}'+'4e71'),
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
    assert files['INIT.PRG;1']['size']==INIT_END
    for file,off,old,new in patches(d):
        p=files[file]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(file,hex(off))
        image[p:p+len(n)]=n
