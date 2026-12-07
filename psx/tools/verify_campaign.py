"""Check all campaign starts, market dialogue and the native world victory sequence."""
import argparse
import ctypes
import hashlib
import json
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from disc import BUILD
from analyze import read_json
from letters import Letters
from playtest import Session
from verify_play import BOOT
from verify_campaign_windows import check_windows


def check(args):
    cue=args.cue.resolve()
    first=re.search(r'^FILE "([^"]+)"',cue.read_text('ascii'),re.M)[1]
    result=dict(track1_sha1=hashlib.sha1((cue.parent/first).read_bytes()).hexdigest(),starts={})
    s=Session(cue,args.output,args.core,args.system)
    def byte(at):return ctypes.c_ubyte.from_address(s.ram+at)
    try:
        s.advance(2590,BOOT[:6],{2530:'scenarios.png'});menu=s.state()
        result['windows']=check_windows(s,menu)
        for i,year in enumerate((1184,1180,1206,1271,1185)):
            s.restore(menu)
            keys=[(12+j*32,'down') for j in range(i)]+[(190,'circle')]
            keys.extend((t,'circle') for t in (470,760,1050,1340,1630,1920,2210))
            s.advance(2470,keys,{165:f'scenario-{i+1}.png',2440:f'campaign-{i+1}.png'})
            actual=int.from_bytes(ctypes.string_at(s.ram+0x172b92,2),'little')
            if byte(0x172b58).value!=i or actual!=year:raise ValueError(f'Scenario {i+1}: {actual}')
            result['starts'][i+1]=actual
            if i==2:world=s.state()
            s.advance(910,[(30,'circle'),(320,'circle'),(610,'circle')],{900:f'field-{i+1}.png'})
        # The world-conquest predicate checks the owner byte in each province.
        # Only the isolated core's 33 owner bytes are changed. The retail game
        # decides the ending and runs its original dialogue and movie player.
        s.restore(world)
        count=byte(0x172be9).value
        if count!=33:raise ValueError('Not a world scenario')
        owners=[byte(0x171628+i*52) for i in range(count)]
        if len({v.value for v in owners})<2:raise ValueError('Expected competing powers')
        for v in owners:v.value=owners[0].value
        s.advance(8150,[(12,'cross'),(140,'circle'),(815,'circle'),(1615,'circle'),(2415,'circle')],
                  {610:'victory.png',740:'victory-people.png',1020:'victory-reply.png',7410:'ending.png',8030:'publisher.png'})
        if byte(0x172b90).value!=5:raise ValueError('The game did not select the world victory')
        result['victory']={'modified_test_province_owners':count,'retail_ending_code':5}
        # Return to the ordinary command menu in the first scenario. The
        # extra confirmations in the scenario tour can already start a battle.
        s.restore(menu)
        s.advance(2710,[(t-2590,k) for t,k in BOOT if t>=2590],{2700:'home.png'})
        home=s.state()
        for name,keys,col,row in [('merchant',['right','down','down','down'],1,1),('expedition',['down'],1,3)]:
            s.restore(home)
            s.advance(380,[(15+40*i,k) for i,k in enumerate(keys)]+[(190,'circle')])
            moves=(['right'] if col else [])+['down']*row
            s.advance(510,[(15+36*i,k) for i,k in enumerate(moves)]+[(160,'circle'),(335,'circle')],{491:name+'.png'})
        s.restore(home)
        letters=Letters(ctypes.string_at(s.ram+0xf800,0xc2600))
        letters.pairs=dict(read_json(cue.parent/'manifest.json')['glyph_pairs'])
        addr=int.from_bytes(ctypes.string_at(s.ram+0x172b84,4),'little')&0x1fffff
        # Local merchant availability is a seasonal random event. Exercise both
        # price builders without changing the sale, money or rendering routines.
        flag=byte(addr+0x2c);flag.value|=0x10
        s.advance(460,[(15,'right'),(55,'down'),(95,'down'),(190,'circle')])
        market=s.state()
        for index,name in enumerate(('sell','buy')):
            s.restore(market)
            s.advance(500,([(15,'down')] if index else [])+[(175,'circle'),(354,'circle')])
            s.advance(800,[(40,'circle'),(160,'circle')],{620:name+'-quantity.png'})
            s.advance(600,[(15,'right'),(75,'right'),(135,'right'),(205,'up'),(320,'circle')],
                      {285:name+'-one.png',535:name+'-price.png'})
            head=letters.encode('Цена в золоте: ')
            tail=letters.encode('.\n'+('Купить?' if index else 'Продать?'))
            if not re.search(re.escape(head)+rb'[ 0-9]{1,8}'+re.escape(tail),ctypes.string_at(s.ram,0x200000)):
                raise ValueError(f'The retail {name} confirmation did not contain its price and action')
        result['trade']={'merchant_availability_set_in_test':True,'price_questions_checked':['sell','buy']}
    finally:s.close()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cue',type=Path,default=BUILD/'ru/Genchou-Hishi-RU.cue')
    p.add_argument('--output',type=Path,default=BUILD/'qa/campaign-final');p.add_argument('--core',type=Path);p.add_argument('--system',type=Path)
    a=p.parse_args();report=check(a)
    (a.output/'campaign-check.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(report)
