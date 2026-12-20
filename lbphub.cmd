@echo off
rem Abre a central do LBP Hub no navegador.
setlocal
where py >nul 2>nul
if not errorlevel 1 goto withpy
python "%~dp0hub\lbphub.py" %*
exit /b
:withpy
py -3 "%~dp0hub\lbphub.py" %*
exit /b
