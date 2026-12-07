"""Collect verified results for a single BPS and disc revision."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import read_json
from disc import BUILD,PSX
from verify_patch import check
from sources import display_text


def collect(args):
    verify=check();sha=verify['target_sha1']
    manifest=read_json(BUILD/'ru/manifest.json')
    def current(path):
        result=read_json(path)
        if result['track1_sha1']!=sha:raise ValueError(f'Stale verification for {path}')
        return {k:v for k,v in result.items() if k!='track1_sha1'}
    cards=current(args.cards/'card-check.json')
    names=read_json(args.cards/'name-check.json')
    if cards['checked']!=453 or cards['passed']!=453 or len(names)!=13 or any(x['expected']!=x['actual'] for x in names):
        raise ValueError('Directory or name check failed')
    if any('name' not in card or card['name']!=row['name'] for card,row in zip(cards['cards'],manifest['biographies'])):
        raise ValueError('Missing rendered name verification')
    voices=current(args.qa/'voice-check.json');voices.pop('voices')
    bios=manifest['biographies']
    matched=[r for r in bios if r['source_match'] and not r['traits_only']]
    sources=read_json(BUILD/'analysis/biographies.json')
    if len(matched)!=428 or any(r['text']!=display_text(sources[r['source_index']]['ru_sega_cd']) for r in matched):
        raise ValueError('The 428 matching biographies differ from the Sega CD source')
    verify.update(core='Beetle PSX',bios='SCPH-5500',bios_sha1=hashlib.sha1(args.bios.read_bytes()).hexdigest(),
                  game='SLPS-01579',strings=len(manifest['strings'])+len(manifest['texts']),name_fields=len(manifest['records']),
                  biography_frames_checked=cards['checked'],biography_frames_matched=cards['passed'],biography_nameplates_matched=cards['passed'],
                  sega_cd_biographies=len(matched),exact_sega_cd_biographies=sum(r['text']==sources[r['source_index']]['ru_sega_cd'] for r in matched),
                  ps1_variant_biographies=sum(not r['source_match'] and not r['traits_only'] for r in bios),
                  traits_biographies=sum(r['traits_only'] for r in bios),max_biography_lines=max(r['lines'] for r in cards['cards']),
                  max_biography_line_chars=max(r['width'] for r in cards['cards']),names_verified=names,
                  movie_frames=manifest['movie_captions'],voices=voices,
                  audio_playback=current(args.qa/'play/playback-check.json'),
                  gameplay=current(args.campaign/'campaign-check.json'),portrait_dialogue=current(args.qa/'speech-check.json'),
                  province_hud=current(args.qa/'hud-check.json'),save_compatibility=current(args.qa/'saves/save-check.json'),
                  card_title=current(args.qa/'play/play-check.json')['card_title'],composed_phrases=manifest['composed_phrases'],
                  unit_and_resource_labels=current(args.qa/'terms/check.json'),
                  uninstalled_mapped_strings=len(manifest['pending']),bps_sha256=hashlib.sha256((BUILD/'ru/Genchou-Hishi-RU.bps').read_bytes()).hexdigest())
    args.output.write_text(json.dumps(verify,ensure_ascii=False,indent=2)+'\n','utf8')
    return verify


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--qa',type=Path,default=BUILD/'qa')
    p.add_argument('--cards',type=Path);p.add_argument('--campaign',type=Path)
    p.add_argument('--bios',type=Path,default=Path(r'C:\RetroArch-Win64\system\scph5500.bin'))
    p.add_argument('--output',type=Path,default=PSX/'analysis/verification-ru.json')
    a=p.parse_args();a.cards=a.cards or a.qa/'all-cards';a.campaign=a.campaign or a.qa/'campaign-final'
    print(collect(a)['target_sha1'])
