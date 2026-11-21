"""Recover the reported slot without replacing resident SMAIN or game data."""
from pathlib import Path
import hashlib,json,struct,sys,re
O=Path(__file__).resolve().parent
sys.path.insert(0,str(O.parent/'cd-music'));import qa
sys.path.insert(0,str(qa.R/'tools'));from capture import wr
from battle_overlay import START,LIMIT,LOAD
sys.path.insert(0,str(O.parent/'user-transition'));from check import unpack
qa.O=O

def recover():
    original=(O/'original-retroarch.state').read_bytes()
    assert hashlib.sha256(original).hexdigest()=='7bd270e6b5d5ab6e968851d92c5f54faf3caf1a6a0aa3c5fd0f5bb12a17e3f60'
    state=bytearray(unpack(original));before=bytes(state)
    inventory=json.loads((qa.R/'analysis/disc-inventory.json').read_text('utf8'))
    f=next(f for f in inventory['files'] if f['path']=='HEX.PRG;1')
    iso=(qa.R/'build/genchou-hishi-ru-experimental.iso').read_bytes()
    overlay=iso[f['lba']*2048:(f['lba']+43)*2048]
    main_file=next(f for f in inventory['files'] if f['path']=='SMAIN.PRG;1')
    main=iso[main_file['lba']*2048:][:main_file['size']]
    resident=qa.rd(state,0xc000,main_file['size'])
    # The old resident program has a different movable paired dictionary.
    # Preserve its final-letter lookup table; only machine code / fixed FC
    # questions move. The offending hook formerly jumped outside HEX.
    assert qa.rd(state,LOAD+0xa9e8,6)==bytes.fromhex('4eb900045b50')
    tail=qa.m['battle_overlay']['helpers']['tail_table']
    old_table=qa.rd(state,LOAD+START,tail['length'])
    assert old_table[-4:]==bytes(4)
    wr(state,LOAD+START,overlay[START:LIMIT])
    wr(state,LOAD+tail['offset'],old_table)
    ranges=[(0xa9e8,6),(0xbb06,6),(0x19c6,6),(0x694,6),
            (0x424a,4),(0xf1ca,4),(0x954,4),(0x93e,6),(0x962,6)]
    for off,n in ranges:wr(state,LOAD+off,overlay[off:off+n])
    # The saved SMAIN predates the overlay's movable helper addresses too.
    # Resolve its existing helpers by their complete machine-code signatures.
    # No replacement program, new font dictionary, or game records are injected.
    from tactical_input import patches as input_patches
    d=qa.m['text_compositor']['tactical_input'];old={}
    frame=int.from_bytes(qa.rd(state,0xc02e,4),'big')
    assert qa.rd(state,frame,6)==bytes.fromhex('48e7c0004a39')
    old_state=int.from_bytes(qa.rd(state,frame+6,4),'big')
    for key in ('enter','leave','frame','poll','pose_wait','steps','step_begin','step_wait','direction'):
        raw=main[d[key]:d[key]+d[key+'_size']]
        for delta in range(8):
            raw=raw.replace(struct.pack('>I',0xc000+d['state']+delta),struct.pack('>I',old_state+delta))
        assert resident.count(raw)==1,(key,'signature mismatch')
        old[key]=resident.index(raw)
    def patch_hooks(rows):
        for file,off,before,after in rows:
            if file!='HEX.PRG;1':continue
            data=bytes.fromhex(after);wr(state,LOAD+off,data);ranges.append((off,len(data)))
    patch_hooks(input_patches(old))

    from attack_speed import patches as attack_patches
    d=qa.m['text_compositor']['attack_speed'];old={'entries':{}}
    old_clock=None
    for entry,source in d['entries'].items():
        raw=main[source:source+30]
        signature=raw[:14]
        assert resident.count(signature)==1
        found=resident.index(signature)
        clock=int.from_bytes(resident[found+14:found+18],'big')
        assert old_clock in (None,clock)
        old_clock=clock
        for delta in (0,4):raw=raw.replace(struct.pack('>I',0xc000+d['state']+delta),struct.pack('>I',clock+delta))
        assert resident[found:found+len(raw)]==raw
        old['entries'][entry]=found
    raw=main[d['wait']:d['wait']+d['wait_size']]
    for delta in (0,4):raw=raw.replace(struct.pack('>I',0xc000+d['state']+delta),struct.pack('>I',old_clock+delta))
    assert resident.count(raw)==1
    old['wait']=resident.index(raw);patch_hooks(attack_patches(old))

    from battle_text import patches as text_patches
    d=qa.m['text_compositor']['battle_text'];old={}
    for key,operand,length in [('helper',6,30),('destination_error',10,46)]:
        raw=main[d[key]:d[key]+length]
        pattern=re.escape(raw[:operand])+b'.{4}'+re.escape(raw[operand+4:])
        found=list(re.finditer(pattern,resident,re.DOTALL));assert len(found)==1,(key,len(found))
        old[key]=found[0].start()
    patch_hooks(text_patches(old))
    allowed=set()
    for off,n in [(START,LIMIT-START),*ranges]:
        allowed.update(range(229614+LOAD+off,229614+LOAD+off+n))
    assert all(i in allowed for i,(a,b) in enumerate(zip(before,state)) if a!=b)
    assert qa.rd(state,0xc000,0x5a000)==qa.rd(before,0xc000,0x5a000)
    (O/'recovered.state').write_bytes(state)
    # Valid uncompressed RetroArch container; load via Load State From File.
    padded=bytes(state)+bytes((-len(state))%8)
    (O/'SaveState0-fixed.state').write_bytes(b'RASTATE\x01MEM '+struct.pack('<I',len(state))+padded+b'END '+bytes(4))
    return O/'recovered.state'

if __name__=='__main__':
    path=recover()
    qa.run('recovered-start',path,120)
    qa.run('placed',O/'recovered-start.state',300,[(20,32,8)])
    qa.run('placement-finished',O/'placed.state',400,[(20,32,0)])
    qa.run('command',O/'placement-finished.state',300,[(20,32,8)])
    for tag in ('recovered-start','placed','placement-finished','command'):
        s=(O/(tag+'.state')).read_bytes()
        pc=struct.unpack_from('<I',s,1016136)[0]
        assert 0x6000<=pc<0x80000,(tag,hex(pc))
        print(tag,hex(pc))
