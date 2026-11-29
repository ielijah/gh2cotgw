@echo off
setlocal
set "ra=%RETROARCH_DIR%"
if not defined ra if exist "C:\RetroArch-Win64\retroarch.exe" set "ra=C:\RetroArch-Win64"
if not defined ra for %%I in (retroarch.exe) do if not "%%~$PATH:I"=="" set "ra=%%~dp$PATH:I"
if not exist "%ra%\retroarch.exe" goto :missing_emulator
if not exist "%ra%\cores\genesis_plus_gx_libretro.dll" goto :missing_emulator
set "disc=%~dp0build\playable-dub"
if not exist "%disc%\track01.iso" set "disc=%~dp0dub"
if not exist "%disc%\track01.iso" goto :missing_disc
if not exist "%disc%\game.cue" goto :missing_disc
set "session=%LOCALAPPDATA%\GenghisKhanII-CD\mouse"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\mouse-system.ps1" -RetroArchDir "%ra%" -SessionDir "%session%"
if errorlevel 1 exit /b 1
start "" /d "%ra%" "%ra%\retroarch.exe" --appendconfig "%session%\mouse.cfg" --device 1:513 --device 2:262 -L "%ra%\cores\genesis_plus_gx_libretro.dll" "%disc%\game.cue"
exit /b 0

:missing_emulator
echo Set RETROARCH_DIR to the RetroArch folder containing the Genesis Plus GX core.
pause
exit /b 1

:missing_disc
echo The Russian mouse-enabled track01.iso and game.cue are required in the dub folder.
pause
exit /b 1
