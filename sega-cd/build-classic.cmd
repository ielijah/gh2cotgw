@echo off
setlocal
set "gh2python=%~dp0..\.runtime\python\python.exe"
if not exist "%gh2python%" set "gh2python=python"
"%gh2python%" -X utf8 "%~dp0tools\release_disc.py" --edition classic
exit /b %errorlevel%
