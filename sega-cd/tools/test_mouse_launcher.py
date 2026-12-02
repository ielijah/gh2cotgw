"""Run the distributed CMD in a flat Windows disc folder, without repository tools."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_disc import ROOT, install_track, write_mouse_launcher


def check(work, download=False, download_shader=False):
    disc = work/'Кампания & CD!'
    ra = work/'RetroArch Win64'
    cores = ra/'custom cores'
    cores.mkdir(parents=True)
    disc.mkdir()
    exe = ra/'retroarch.exe'
    # Record the actual Windows argument vector without opening a game window.
    probe = work/'Probe.cs'
    probe.write_text('''using System;
using System.IO;
class Probe {
    static void Main(string[] args) {
        File.WriteAllLines(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "args.txt"), args);
    }
}
''')
    compiler = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/target:winexe','/out:'+str(exe),probe],check=True)
    ra_cfg = ra/'retroarch.cfg'
    base_cfg = 'libretro_directory = ":/custom cores"\nvideo_shader_dir = ":/shader packs"\n'
    ra_cfg.write_text(base_cfg + 'video_driver = "gdi"\n',encoding='ascii')
    env = dict(os.environ, RETROARCH_DIR=str(ra), LOCALAPPDATA=str(work/'Local AppData'))
    session = Path(env['LOCALAPPDATA'])/'GenghisKhanII-CD/mouse'
    launcher = disc/'play-with-mouse.cmd'
    shutil.copyfile(ROOT/'dub'/launcher.name,launcher)
    for filename in ('play-with-touch.cmd', 'touch-contact.cfg', 'touch-contact.png'):
        shutil.copyfile(ROOT/'dub'/filename, disc/filename)
    write_mouse_launcher(work/'expected.cmd')
    assert launcher.read_bytes() == (work/'expected.cmd').read_bytes()
    bios = ROOT.parent/'.runtime/bios_CD_J.bin'
    shutil.copyfile(bios,disc/'bios_CD_J.bin')
    cue = disc/'Русская игра.cue'
    cue.write_text('FILE "track01.iso" BINARY\n  TRACK 01 MODE1/2048\n'
                   'FILE "track02.wav" WAVE\n  TRACK 02 AUDIO\n',encoding='ascii')
    (disc/'track01.iso').touch()
    dll = cores/'genesis_plus_gx_libretro.dll'
    argv = ra/'args.txt'

    def launch(success=True, shader=None, offline=False, touch=False):
        argv.unlink(missing_ok=True)
        cmd = ['cmd.exe','/d','/c','play-with-touch.cmd' if touch else launcher.name]
        if offline:
            # Run the same payload while forcing a deterministic, immediate network failure.
            cmd = ['powershell.exe','-NoProfile','-Command',
                   "function Invoke-WebRequest { throw 'test network offline' }; "
                   "$text = [IO.File]::ReadAllText($env:GH2_MOUSE_CMD); "
                   "& ([scriptblock]::Create(($text -split '(?m)^# POWERSHELL\\r?$', 2)[1]))"]
        result = subprocess.run(cmd,cwd=disc,env=dict(env, GH2_MOUSE_CMD=str(launcher)),
                                input=b'\n',capture_output=True,timeout=180)
        output = result.stdout + result.stderr
        if not success:
            assert result.returncode and not argv.exists(),output
            return output
        assert result.returncode == 0,output
        for _ in range(100):
            if argv.exists() and argv.stat().st_size: break
            time.sleep(.05)
        shader_args = ['--set-shader',str(shader)] if shader else []
        profile_dir = session.with_name('touch') if touch else session
        assert argv.read_text('utf-8-sig').splitlines() == [
            '--appendconfig',str(profile_dir/'mouse.cfg'),*shader_args,'--device','1:513','--device','2:262',
            '-L',str(dll),str(cue)],output.decode(errors='replace')
        return output

    assert b'Missing disc file: track02.wav' in launch(False)
    (disc/'track02.wav').touch()
    if download:
        assert b'Downloading Genesis Plus GX' in launch()
        assert dll.read_bytes()[:2] == b'MZ'
    else:
        dll.write_bytes(b'existing core')
    before = dll.stat().st_mtime_ns
    # Windows denies replacing an open disc. Multiple builds during play must
    # leave the most recent complete track ready for the next launch.
    image = disc/'track01.iso'
    update = work/'build.iso'
    with image.open('rb') as playing:
        for content in (b'first build', b'latest build'):
            update.write_bytes(content)
            install_track(update, image, hashlib.sha256(content).hexdigest())
        assert playing.read() == b''
        assert (disc/'.gh2-next-track01.iso').read_bytes() == b'latest build'
        launch(False)
    assert b'Downloading' not in launch()
    assert image.read_bytes() == b'latest build'
    assert not (disc/'.gh2-next-track01.iso').exists()
    assert dll.stat().st_mtime_ns == before
    assert (disc/'bios_CD_J.bin').read_bytes() == bios.read_bytes()
    cfg = (session/'mouse.cfg').read_text('utf8')
    assert 'input_player1_l_mbtn = "wu"' in cfg and 'input_player1_r_mbtn = "wd"' in cfg
    assert (session/'system/bios_CD_J.bin').is_file()
    launch(touch=True)
    touch_config = (session.with_name('touch')/'mouse.cfg').read_text('utf8')
    assert f'input_overlay = "{(disc/"touch-contact.cfg").as_posix()}"' in touch_config
    assert 'input_overlay_pointer_enable = "false"' in touch_config
    # The normal RetroArch BIOS location also works without a game-local copy.
    (ra/'system').mkdir()
    (disc/'bios_CD_J.bin').rename(ra/'system/bios_CD_J.bin')
    launch()
    cache = session.parent/'shaders'
    for driver, fmt in [('d3d11','slang'), ('gl','glsl')]:
        ra_cfg.write_text(base_cfg + f'video_driver = "{driver}"\n',encoding='ascii')
        preset = cache/f'sega-cd-smooth.{fmt}p'
        category = 'edge-smoothing/xbrz' if fmt == 'slang' else 'xbrz'
        source = ra/'shader packs'/f'shaders_{fmt}/{category}/shaders'/f'xbrz-freescale.{fmt}'
        cached_source = cache/source.name
        # A leftover preset by itself cannot supply the effect.
        source.parent.mkdir(parents=True)
        (source.parent.parent/f'xbrz-freescale.{fmt}p').write_text('shaders = "1"')
        assert b'test network offline' in launch(shader=preset,offline=True)
        assert 'shaders = "1"' in preset.read_text('utf8')
        assert f'shader0 = "dedither.{fmt}"' in preset.read_text('utf8')
        assert 'stripePair' in (cache/f'dedither.{fmt}').read_text('utf8')
        assert 'video_smooth = "true"' in (session/'mouse.cfg').read_text('utf8')
        assert not cached_source.exists() and not list(cache.glob('*.tmp'))
        source.write_text('// installed shader')
        assert b'Downloading' not in launch(shader=preset)
        assert f'shader1 = "{source.as_posix()}"' in preset.read_text('utf8')
        assert 'shaders = "2"' in preset.read_text('utf8')
        assert 'video_shader_enable = "true"' in (session/'mouse.cfg').read_text('utf8')
        if download_shader:
            source.unlink()
            cached_source.write_text('interrupted download')
            assert b'Downloading xBRZ' in launch(shader=preset)
            assert f'shader1 = "{cached_source.as_posix()}"' in preset.read_text('utf8')
            assert b'Downloading' not in launch(shader=preset,offline=True)
        if driver == 'd3d11':
            ra_cfg.write_text(base_cfg,encoding='ascii')
            assert b'Downloading' not in launch(shader=preset,offline=True)
            assert 'video_driver = "d3d11"' in (session/'mouse.cfg').read_text('utf8')
    print('PASS: standalone CMD, CUE and BIOS lookup, flat disc, mouse bindings, pattern blending and xBRZ presets'
          + (', shader downloads and cache reuse' if download_shader else '')
          + (', official core download and offline reuse' if download else ''))


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gh2-mouse-') as temp:
        check(Path(temp),'--download' in sys.argv[1:],'--download-shader' in sys.argv[1:])
