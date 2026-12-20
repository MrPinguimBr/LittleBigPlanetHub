@echo off
rem LittleBigPlanet: RecompLauncher's setup step and Play on Windows (and the terminal's).
setlocal
set "HERE=%~dp0"
where py >nul 2>nul
if not errorlevel 1 goto withpy
where python >nul 2>nul
if not errorlevel 1 goto withpython
echo Missing: Python 3.
echo Falta o Python 3. Instale em https://www.python.org/downloads/ e tente de novo.
exit /b 1
:withpy
py -3 "%HERE%games\lbp1\lbp1.py" %*
exit /b
:withpython
python "%HERE%games\lbp1\lbp1.py" %*
exit /b
