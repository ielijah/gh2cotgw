"""Exercise campaign menus, voice playback and a memory-card save from a cold boot."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from disc import BUILD
from playtest import Session

BOOT=[(850,'start'),(1200,'start'),(1500,'start'),(1800,'start'),(2100,'circle'),
      (2400,'circle'),(2670,'circle'),(2970,'circle'),(3260,'circle'),(3550,'circle'),
      (3850,'circle'),(4150,'circle'),(4450,'circle'),(4750,'circle')]


def card_title(card):
    blocks=[i for i in range(1,len(card)//8192) if card[i*8192:i*8192+2]==b'SC']
    if not blocks:
        raise ValueError('No saved game on the test card')
    raw=card[blocks[0]*8192+4:blocks[0]*8192+68].rstrip(b'\0')
    return unicodedata.normalize('NFKC',raw.decode('cp932'))


def run(args):
    cue=args.cue.resolve()
    s=Session(cue,args.output,args.core,args.system)
    out=s.out
    try:
        # A fresh memory card is local to this run and never shares the
        # user's RetroArch saves. Branches restore a copy of the running game.
        s.advance(5300,BOOT,{2600:'scenarios.png',5290:'campaign.png'})
        base=s.state()
        (out/'campaign.state').write_bytes(base)
        s.advance(1010,[(12,'triangle'),(120,'down'),(175,'down'),(235,'down'),(300,'down'),
                        (370,'circle')],{345:'music-command.png',680:'music-options.png'})
        s.restore(base)
        s.advance(1330,[(12,'triangle'),(105,'circle'),(325,'circle'),(560,'circle'),
                        (800,'circle'),(1020,'circle')],{510:'empty-slots.png',1320:'saved.png'})
        card=s.card(); title=card_title(card)
        if title!='Чингисхан II 1/1, 1184, весна':
            raise ValueError(f'Unexpected standard memory-card title: {title}')
        (out/'campaign.mcr').write_bytes(card)
        (out/'saved.state').write_bytes(s.state())
        s.restore(base)
        s.advance(460,[(20,'down'),(85,'down'),(155,'circle')])
        s.record=True;s.pcm.clear()
        s.advance(1050,[(15,'right'),(65,'down'),(115,'down'),(185,'circle'),(355,'circle'),
                        (570,'circle'),(798,'circle')],{155:'ordo-command.png',1030:'ordo-greeting.png'})
        s.save_audio('ordo-greeting.wav');s.pcm.clear()
        s.advance(940,[(12,'circle'),(185,'circle'),(355,'circle'),(530,'circle'),(715,'circle')],
                  {95:'ordo-answer.png',400:'ordo-menu.png',925:'ordo-compliment.png'})
        s.record=False;s.save_audio('ordo-answer.wav')
        (out/'ordo.state').write_bytes(s.state())
        first=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
        return dict(track1_sha1=hashlib.sha1((cue.parent/first).read_bytes()).hexdigest(),
                    card_title=title,card_sha256=hashlib.sha256(card).hexdigest(),
                    bios='SCPH-5500',game='SLPS-01579')
    finally:
        s.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    parser.add_argument('--output',type=Path,default=BUILD/'qa/play')
    parser.add_argument('--core',type=Path)
    parser.add_argument('--system',type=Path)
    args=parser.parse_args()
    report=run(args)
    (args.output/'play-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print(report['card_title'])
