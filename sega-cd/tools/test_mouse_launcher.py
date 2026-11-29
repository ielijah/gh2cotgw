"""Run the distributed CMD in a flat Windows disc folder, without repository tools."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from package_disc import ROOT, write_mouse_launcher


def check(work, download=False):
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
    (ra/'retroarch.cfg').write_text('libretro_directory = ":/custom cores"\n',encoding='ascii')
    env = dict(os.environ, RETROARCH_DIR=str(ra), LOCALAPPDATA=str(work/'Local AppData'))
    session = Path(env['LOCALAPPDATA'])/'GenghisKhanII-CD/mouse'
    launcher = disc/'play-with-mouse.cmd'
    shutil.copyfile(ROOT/'dub'/launcher.name,launcher)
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

    def launch(success=True):
        argv.unlink(missing_ok=True)
        result = subprocess.run(['cmd.exe','/d','/c',launcher.name],cwd=disc,env=env,
                                input=b'\n',capture_output=True,timeout=180)
        output = result.stdout + result.stderr
        if not success:
            assert result.returncode and not argv.exists(),output
            return output
        assert result.returncode == 0,output
        for _ in range(100):
            if argv.exists() and argv.stat().st_size: break
            time.sleep(.05)
        assert argv.read_text('utf-8-sig').splitlines() == [
            '--appendconfig',str(session/'mouse.cfg'),'--device','1:513','--device','2:262',
            '-L',str(dll),str(cue)]
        return output

    assert b'Missing disc file: track02.wav' in launch(False)
    (disc/'track02.wav').touch()
    if download:
        assert b'Downloading Genesis Plus GX' in launch()
        assert dll.read_bytes()[:2] == b'MZ'
    else:
        dll.write_bytes(b'existing core')
    before = dll.stat().st_mtime_ns
    assert b'Downloading' not in launch()
    assert dll.stat().st_mtime_ns == before
    assert (disc/'bios_CD_J.bin').read_bytes() == bios.read_bytes()
    cfg = (session/'mouse.cfg').read_text('utf8')
    assert 'input_player1_l_mbtn = "wu"' in cfg and 'input_player1_r_mbtn = "wd"' in cfg
    assert (session/'system/bios_CD_J.bin').is_file()
    # The normal RetroArch BIOS location also works without a game-local copy.
    (ra/'system').mkdir()
    (disc/'bios_CD_J.bin').rename(ra/'system/bios_CD_J.bin')
    launch()
    print('PASS: standalone CMD, CUE and BIOS lookup, flat disc, existing core and mouse bindings'
          + (', official core download and offline reuse' if download else ''))


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='gh2-mouse-') as temp:
        check(Path(temp),'--download' in sys.argv[1:])
