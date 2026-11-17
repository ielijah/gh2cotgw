"""Route verified FM themes to their on-disc arrangements; keep other cues native.

Foreground servicing only: never issue synchronous CD BIOS commands from IRQ.
Resume absolute MSF after data reads. A 2-second INDEX 00 gap protects the next
track while the service returns a resumed MSCPLAYT stream to its own loop.
"""
LOAD=0xc000
MATCHES={1:81,2:82,3:83,5:84,6:84,7:82,8:82}

def allocate(reserve,put,Code):
    state=reserve(16,'cd_music_state')
    # track.w, guard.w, last_service_tick.w, reserved.w, absolute BCD position.l
    a=LOAD+state;d=dict(state=state,matches=MATCHES)
    def save(name,c):
        b=c.finish();p=reserve(len(b),'cd_music_'+name);put(p,b)
        d[name]=p;d[name+'_size']=len(b);return LOAD+p
    def jsr(c,p):c.emit('4eb9'+f'{p:08x}')
    def addr(n):return f'{a+n:08x}'
    # Original CD entry prologues, available to managed calls without cancelling
    # ownership. External/native calls relinquish ownership in their hooks.
    c=Code();c.emit('4e56ffec70024ef900016180');stop=save('native_cd_stop',c)
    c=Code();c.emit('4e56ffec2f0a4ef90001624c');play=save('native_cd_play',c)
    # Internal FM stop: use the native command, preserving effects/PCM channels.
    c=Code();c.emit('42a7487800134eb90000c0f4508f4e75');fmstop=save('native_fm_stop',c)
    c=Code();c.emit('4a79'+addr(0));c.branch('67','done')
    c.emit('4279'+addr(0)+'42b9'+addr(8));jsr(c,stop)
    c.label('done');c.emit('4e75');cancel=save('cancel',c)
    # Start/restart this track, in repeat mode, at native intro/music volume.
    c=Code();jsr(c,stop);c.emit('487803004eb900016384588f')
    c.emit('4878000170003039'+addr(0)+'2f00');jsr(c,play)
    c.emit('508f42b9'+addr(8)+'4e75');start=save('start',c)
    c=Code();c.emit('4a79'+addr(0));c.branch('67','done')
    c.emit('4a79'+addr(2));c.branch('66','done')
    c.emit('3039000073809079'+addr(4)+'0c400008');c.branch('65','done')
    c.emit('33f900007380'+addr(4)+'33fc0001'+addr(2))
    c.emit('4eb900015fac2040301002408000');c.branch('66','unlock')
    # BIOS briefly reports PLAY with unknown track FF while a seek completes.
    # Its low status byte is nonzero during data transfer/drive commands.
    c.emit('4a280001');c.branch('66','unlock')
    c.emit('301002400f000c400800');c.branch('67','unlock')
    c.emit('0c400100');c.branch('66','resume')
    c.emit('102800070c0000ff');c.branch('67','unlock')
    c.emit('4a00');c.branch('67','unlock')
    c.emit('b039'+addr(1));c.branch('66','restart')
    c.emit('202800080280ffffff0023c0'+addr(8));c.branch('60','unlock')
    c.label('resume');c.emit('4ab9'+addr(8));c.branch('67','restart')
    c.emit('2f39'+addr(8)+'4eb900016284588f');c.branch('60','unlock')
    c.label('restart');jsr(c,start)
    c.label('unlock');c.emit('4279'+addr(2))
    c.label('done');c.emit('4e75');service=save('service',c)
    # C0F4's synchronization already finished. Preserve its result and replay
    # its exact epilogue, including the saved SR; nested calls see guard != 0.
    c=Code();c.emit('48e7c0c0');jsr(c,service)
    c.emit('4cdf03034cdf3cfc4e5e4e77');save('epilogue',c)
    # BGM selection: D2 is callee-saved in the native function.
    table=reserve(32,'cd_music_mapping');put(table,bytes(MATCHES.get(i,0) for i in range(29)))
    c=Code();c.emit('2f02242f00080c02001d');c.branch('64','return')
    c.emit('70001002207c'+f'{LOAD+table:08x}'+'720012300000');c.branch('67','fallback')
    c.emit('13c20005d82e')
    c.emit('b279'+addr(0));c.branch('67','return')
    c.emit('33fc0001'+addr(2)+'33c1'+addr(0))
    jsr(c,fmstop);jsr(c,start);c.emit('4279'+addr(2))
    c.label('return');c.emit('241f4e75')
    c.label('fallback');jsr(c,cancel);c.emit('4ef9000152b4')
    save('select',c)
    # Stop/fade/disable BGM must also stop managed CD playback. Reproduce entry
    # instructions only after restoring the caller's argument/register state.
    for name,replay,target in [('stop','42a748780013',0x1525c),('fade','222f00047000',0x1526c)]:
        c=Code();c.emit('48e7c0c0');jsr(c,cancel);c.emit('4cdf0303'+replay+'4ef9'+f'{target:08x}');save(name,c)
    for name,target in [('external_stop',stop),('external_play',play)]:
        c=Code();c.emit('4a79'+addr(2));c.branch('66','native')
        c.emit('4279'+addr(0)+'42b9'+addr(8))
        c.label('native');c.emit('4ef9'+f'{target:08x}');save(name,c)
    return d

def patches(d):
    return [('SMAIN.PRG;1',off,old,'4ef9'+f'{LOAD+d[name]:08x}'+('4e71' if len(old)==16 else '')) for off,old,name in [
        (0x92ae,'2f02242f0008','select'),(0x9256,'42a748780013','stop'),
        (0x9266,'222f00047000','fade'),(0x122,'4cdf3cfc4e5e4e77','epilogue'),
        (0xa17a,'4e56ffec7002','external_stop'),(0xa246,'4e56ffec2f0a','external_play')]]

def apply(image,source,files,d):
    for f,off,old,new in patches(d):
        p=files[f]['lba']*2048+off;b=bytes.fromhex(old);n=bytes.fromhex(new)
        assert len(b)==len(n) and source[p:p+len(b)]==b,(f,hex(off))
        image[p:p+len(n)]=n
