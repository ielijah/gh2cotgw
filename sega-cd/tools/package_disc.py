"""Build flat CUE packages: every FILE resolves independently in Genesis Plus GX."""
from pathlib import Path
import argparse, hashlib, json, re, shutil, tempfile, wave
ROOT=Path(__file__).resolve().parents[1]

def atomic_write(path, data):
    temp = tempfile.NamedTemporaryFile(dir=path.parent, prefix='.gh2-', delete=False)
    stage = Path(temp.name)
    try:
        with temp:
            temp.write(data)
        stage.replace(path)
    finally:
        stage.unlink(missing_ok=True)

def write_if_changed(path, data):
    if not path.is_file() or path.read_bytes() != data:
        atomic_write(path, data)

def install_track(source, target, digest):
    pending = target.with_name('.gh2-next-' + target.name)
    if not pending.exists() and target.is_file():
        try:
            with target.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() == digest:
                    return
        except PermissionError as exc:
            if getattr(exc, 'winerror', None) not in (32, 33):
                raise
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Track changed during packaging: {source}')
    atomic_write(pending, data)
    try:
        pending.replace(target)
    except FileNotFoundError:
        if not target.is_file():  # The launcher can install the same pending track first.
            raise
    except PermissionError as exc:
        if getattr(exc, 'winerror', None) not in (5, 32, 33) or not target.is_file():
            raise
        print(f'{target.name} is in use. The launcher will install the update before play.')

def write_mouse_launcher(path):
    tools = ROOT/'tools'
    script = (tools/'play-with-mouse.template.cmd').read_text('utf8')
    for marker, filename in [('# EMBED MOUSE SYSTEM', 'mouse-system.ps1'),
                             ('# EMBED MOUSE CONFIG', 'retroarch-mouse.cfg')]:
        assert script.count(marker) == 1
        script = script.replace(marker, (tools/filename).read_text('utf8').rstrip())
    shader_dir = tools/'shaders'
    fragment = (shader_dir/'dedither.inc').read_text('ascii').rstrip()
    for fmt in ('slang','glsl'):
        marker = '# EMBED DEDITHER ' + fmt.upper()
        shader = (shader_dir/f'dedither.{fmt}').read_text('ascii').rstrip()
        include = '#include "dedither.inc"'
        assert shader.count(include) == 1 and script.count(marker) == 1
        script = script.replace(marker, shader.replace(include, fragment))
    write_if_changed(path, script.replace('\n', '\r\n').encode('ascii'))
    for filename in ('play-with-touch.cmd', 'touch-contact.cfg'):
        content = (tools/filename).read_text('ascii').replace('\n', '\r\n')
        write_if_changed(path.parent/filename, content.encode('ascii'))
    write_if_changed(path.parent/'touch-contact.png', (tools/'touch-contact.png').read_bytes())

def sync_dub_image(source, digest):
    dub = ROOT/'dub'
    write_mouse_launcher(dub/'play-with-mouse.cmd')
    install_track(source, dub/'track01.iso', digest)

def package(mode, build=ROOT/'build'):
    inventory=json.loads((ROOT/'analysis/disc-inventory.json').read_text('utf8'))
    source_cue=next((ROOT/'disc').glob('*.cue')).read_text('utf-8-sig')
    output=build/('playable-'+mode)
    output.mkdir(exist_ok=True)
    records=[]; number=0
    def replace(match):
        nonlocal number
        number+=1
        original=ROOT/'disc'/match[1]
        source=original
        if number==1 and mode!='original': source=build/'genchou-hishi-ru-experimental.iso'
        if (2<=number<=79 or number==90) and mode=='dub': source=ROOT/f'build/audio-ru/track{number:02}-ru.wav'
        target=output/f'track{number:02}{source.suffix.lower()}'
        assert source.is_file(),source
        shutil.copyfile(source,target)
        if number>1:
            with wave.open(str(target)) as audio:
                assert (audio.getnchannels(),audio.getsampwidth(),audio.getframerate())==(2,2,44100)
                assert audio.getnframes()%588==0
        with target.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        records.append(dict(track=number,file=target.name,sha256=digest))
        return f'FILE "{target.name}" {match[2]}'
    cue=re.sub(r'FILE "([^"]+)" (\w+)',replace,source_cue)
    assert number==90
    cue_path=output/'game.cue';cue_path.write_text(cue,encoding='ascii')
    # Model the emulator's FILE path handling, which reuses the previous directory.
    previous=cue_path
    for filename in re.findall(r'FILE "([^"]+)"',cue):
        previous=previous.parent/filename
        assert previous.is_file(),previous
        assert previous.parent==output
        assert len(str(previous).encode())<255, 'Move repository to a shorter path'
    (output/'tracks.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf8')
    if mode == 'dub':
        write_mouse_launcher(output/'play-with-mouse.cmd')
    if mode == 'dub' and build == ROOT/'build':
        dub = ROOT/'dub'
        sync_dub_image(output/'track01.iso', records[0]['sha256'])
        audio_records = []
        for record in records[1:]:
            track = output/record['file']
            install_track(track, dub/track.name, record['sha256'])
            number = record['track']
            audio_records.append(dict(file=track.name, bytes=track.stat().st_size,
                                      sha256=record['sha256'], translated=number <= 79 or number == 90))
        write_if_changed(dub/'game.cue', cue_path.read_bytes())
        write_if_changed(dub/'tracks.json', (json.dumps(audio_records, indent=2)+'\n').encode('utf8'))
    print(f'PASS: {mode}, all 90 tracks resolve: {cue_path}')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['original','japanese-audio','dub'])
    package(parser.parse_args().mode)
