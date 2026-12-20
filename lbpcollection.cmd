@echo off
rem Abre a central do LittleBigPlanet Collection no navegador.
setlocal
where py >nul 2>nul
if not errorlevel 1 goto withpy
python "%~dp0hub\collection.py" %*
exit /b
:withpy
py -3 "%~dp0hub\collection.py" %*
exit /b
