"""Russian ordering of surrender reports; both actors retain their original names."""
from text_encoding import encode_stream
TEXTS=[dict(ru='сдался.\nПобедитель:\n')]
AMBUSH_ERROR = 'Здесь нельзя\nустроить засаду.'
TEXTS.append(dict(ru=AMBUSH_ERROR))

def allocate(reserve,put,pairs,Code):
    raw=encode_stream(TEXTS[0]['ru'],pairs)+b'\0'
    text=reserve(len(raw),'battle_surrender_text');put(text,raw)
    helper=reserve(32,'battle_surrender_prefix')
    # Preserve D0/D1/A1, append the predicate, then replay MOVEA of the winner.
    code=bytes.fromhex('48e7c0404879'+f'{0xc000+text:08x}'+'4eb900011ade588f4cdf02032079000655044e75')
    assert len(code)<=32;put(helper,code)
    raw=encode_stream(AMBUSH_ERROR,pairs)+b'\0'
    ambush=reserve(len(raw),'battle_ambush_error')
    put(ambush,raw)
    # HEX's shared error handler inherits the command index from its only
    # caller: 2 for directing troops and 3 for ambush. The first stack
    # argument points at the march message. Draw in the native battle box
    # and keep the destination selector's existing text buffer intact.
    c=Code()
    c.emit('0c030003');c.branch('66','draw')
    c.emit('2ebc'+f'{0xc000+ambush:08x}')
    c.label('draw')
    c.emit('4eb900066f8c4eb900010af8')
    c.emit('487800034eb90000fc16588f4eb900066fd64e5e4e75')
    error=c.finish();dispatch=reserve(len(error),'battle_destination_error')
    put(dispatch,error)
    return dict(helper=helper,text=text,ru=TEXTS[0]['ru'],destination_error=dispatch,ambush_error=ambush)
def patches(d):
    return [('HEX.PRG;1',0x7c50,'207900065504','4eb9'+f'{0xc000+d["helper"]:08x}'),
            ('HEX.PRG;1',0x685e,'4eb900011034','4ef9'+f'{0xc000+d["destination_error"]:08x}'),
            # Province prefix + 14-column name ends at column 19.
            # Keep a blank separator before the defence field at column 20.
            ('HEX.PRG;1',0xd780,'0012','0014')]
def apply(image,source,files,d):
    for file,off,before,after in patches(d):
        a=files[file]['lba']*2048+off;old=bytes.fromhex(before);new=bytes.fromhex(after)
        assert source[a:a+len(old)]==old;image[a:a+len(new)]=new
