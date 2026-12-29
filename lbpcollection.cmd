@echo off
rem Abre o app do LittleBigPlanet Collection (uma janela propria, sem navegador).
rem Opens the LittleBigPlanet Collection app (its own window, no browser).
setlocal
if exist "%~dp0LittleBigPlanetCollection.exe" (
    start "" "%~dp0LittleBigPlanetCollection.exe" %*
    exit /b
)
rem From the source code: needs Python 3 and pywebview (py -3 -m pip install pywebview).
where py >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0hub\app.py" %*
    exit /b
)
python "%~dp0hub\app.py" %*
exit /b
