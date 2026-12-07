"""Package the same translated data track with Windows and Android controls."""
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mouse_menu import boot_patches
from package_disc import ROOT
from build_edition import output_dir, read_edition


def package(edition='classic'):
    name = 'Genghis-Khan-II-RU'
    build = output_dir(edition)
    disc = build/'playable-dub'
    label = 'Boosty' if edition == 'boosty' else 'Universal'
    destination = build/f'{name}-{label}.zip'
    folder = f'ROMs/segacd/{name}/'
    cue = (disc/'game.cue').read_bytes()
    files = re.findall(r'^FILE "([^"]+)" ', cue.decode('ascii'), re.M)
    if files != ['track01.iso'] + [f'track{i:02}.wav' for i in range(2, 91)]:
        raise ValueError('Unexpected track list')
    iso = (disc/files[0]).read_bytes()
    manifest = json.loads((build/'manifest.json').read_text('utf8'))
    if manifest['edition'] != edition or hashlib.sha256(iso).hexdigest() != manifest['iso_sha256']:
        raise ValueError('Disc and edition manifest differ')
    if any(iso[at:at+len(code)] != code for at, _, code in boot_patches()):
        raise ValueError('Rebuild the disc with shared input support first')
    guide = ROOT/'docs/manuals/manual-ru.md'
    if edition == 'boosty' and (ROOT/'output/pdf/Genchou-Hishi-Mega-CD-Manual-RU.pdf').is_file():
        guide = ROOT/'output/pdf/Genchou-Hishi-Mega-CD-Manual-RU.pdf'
    with tempfile.NamedTemporaryFile(dir=build, suffix='.zip.tmp', delete=False) as tmp:
        stage = Path(tmp.name)
    try:
        with zipfile.ZipFile(stage, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            archive.write(ROOT/'tools/universal-readme-ru.txt', 'README-RU.txt')
            archive.write(guide, 'Download/'+guide.name)
            archive.writestr(folder+name+'.cue', cue)
            for file in files + ['play-with-mouse.cmd', 'play-with-touch.cmd',
                                 'touch-contact.cfg', 'touch-contact.png']:
                archive.write(disc/file, folder+file)
            for path in (f'RetroArch/config/Genesis Plus GX/{name}.cfg',
                         f'RetroArch/config/remaps/Genesis Plus GX/{name}.rmp'):
                archive.write(ROOT/'patches'/path, path)
        with zipfile.ZipFile(stage) as archive:
            if archive.testzip() or archive.read(folder+files[0]) != iso:
                raise ValueError('Archive verification failed')
        stage.replace(destination)
    finally:
        stage.unlink(missing_ok=True)
    print(destination, hashlib.sha256(iso).hexdigest())


if __name__ == '__main__':
    package(read_edition())
