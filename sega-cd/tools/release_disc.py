"""Build and verify a release before replacing its downloadable patch."""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_edition import ROOT, output_dir, read_edition
from package_disc import atomic_write, write_if_changed


def prepare_audio():
    dub = ROOT / 'dub'
    audio = ROOT / 'build/audio-ru'
    audio.mkdir(parents=True, exist_ok=True)
    for row in json.loads((dub / 'tracks.json').read_text('utf8')):
        if row['translated']:
            filename = row['file']
            target = audio / filename.replace('.wav', '-ru.wav')
            if not target.is_file():
                data = (dub / filename).read_bytes()
                if hashlib.sha256(data).hexdigest() != row['sha256']:
                    raise ValueError(f'Unexpected audio checksum: {filename}')
                atomic_write(target, data)
    intro = audio / 'intro-manifest.json'
    if not intro.is_file():
        atomic_write(intro, (ROOT / 'translation/intro-audio.json').read_bytes())


def release(edition):
    prepare_audio()
    env = os.environ.copy()
    env.pop('GH2_SKIP_PACKAGES', None)
    for script in ('build.py', 'verify.py'):
        subprocess.run([sys.executable, '-X', 'utf8', ROOT/'tools'/script, '--edition', edition],
                       env=env, check=True)
    build = output_dir(edition)
    manifest = json.loads((build/'manifest.json').read_text('utf8'))
    if manifest['edition'] != edition or not (build/'playable-dub/game.cue').is_file():
        raise ValueError('The selected edition has no verified dubbed disc')
    suffix = '.ips32' if manifest['iso_size'] > 1 << 24 else '.ips'
    data = (build/('genchou-hishi-ru-experimental' + suffix)).read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest['ips_sha256']:
        raise ValueError('Patch changed after verification')
    if edition == 'classic':
        if suffix != '.ips' or manifest['harem_success']['resource'] is not None:
            raise ValueError('Unexpected public patch format or extra disc resource')
        target = ROOT/'patches/Genghis-Khan-II-RU-Public.ips'
        doc = target.parent/'README.md'
        text = doc.read_text('utf8')
        for label, digest in [('IPS-патч',manifest['ips_sha256']), ('Готовый',manifest['iso_sha256'])]:
            text, count = re.subn(r'(?m)^(\| '+label+r'[^|]*\| `)[a-f0-9]{64}(` \|)$',
                                  lambda m: m[1]+digest+m[2], text)
            if count != 1:
                raise ValueError(f'Missing checksum row: {label}')
        write_if_changed(target, data)
        write_if_changed(doc, text.encode('utf8'))
    else:
        target = build/('Genghis-Khan-II-RU-Boosty' + suffix)
        write_if_changed(target, data)
        from package_universal import package
        package(edition)
    print(target)
    print(build/'playable-dub/game.cue')


if __name__ == '__main__':
    release(read_edition())
