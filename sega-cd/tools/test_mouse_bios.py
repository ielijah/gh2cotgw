"""Cold-boot the same private Wondermega BIOS and controller setup as the launcher."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mouse_movement import ROOT, run


def check(work):
    firmware = ROOT.parent/'.runtime'/'bios_CD_J.bin'
    original = hashlib.sha256(firmware.read_bytes()).digest()
    (work/'retroarch.cfg').write_text(f'system_directory = "{firmware.parent.as_posix()}"\n','utf8')
    session = work/'mouse'
    subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                    str(ROOT/'tools/mouse-system.ps1'),'-RetroArchDir',str(work),
                    '-SessionDir',str(session)],check=True)
    system = session/'system'
    assert f'system_directory = "{system.as_posix()}"' in (session/'mouse.cfg').read_text('utf8')
    assert original == hashlib.sha256(firmware.read_bytes()).digest()

    def boot(name, mouse=(), keys=(), frames=900):
        ram = run(work,name,None,mouse,keys,frames)
        return (work/name/'screen-latest.png').read_bytes(), ram

    with patch.dict(os.environ, EMULATOR_SYSTEM_DIR=str(system)):
        # The test pointer is normalized to 256 columns. GAME is displayed
        # in the BIOS's 320-column viewport. All later events are mouse-only.
        idle,_ = boot('idle')
        start,_ = boot('controller',keys=[(300,304,3)])
        assert idle != start
        assert boot('game',[(300,304,45,24,2)])[0] == start
        assert boot('held',[(300,850,45,24,2)])[0] == start
        misses = [(180,184,45,24,2),(290,294,45,24,3),(310,314,105,24,2),
                  (330,334,45,32,2),(350,354,15,24,2),(370,374,45,14,2)]
        assert boot('outside',misses)[0] == idle
        drag = [(290,320,12,23,2),(300,320,48,23,2)]
        assert boot('held-outside',drag)[0] == idle
        screen,prg = boot('game-loaded',[(300,304,45,24,2)],frames=3500)
        assert screen == boot('game-loaded-pad',keys=[(300,304,3)],frames=3500)[0]
        assert prg[0xc000:0xc006] == bytes.fromhex('41fa005c7000')  # SMAIN running
    print('PASS: GAME launches the disc with just a mouse, same as Start; misses and dragging stay in the player')


if __name__ == '__main__':
    with TemporaryDirectory(prefix='gh2-bios-') as tmp:
        check(Path(tmp))
