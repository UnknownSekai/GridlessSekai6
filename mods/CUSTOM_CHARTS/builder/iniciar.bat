@echo off
cd /d "%~dp0"
set "CHECK=import sys, tkinter; sys.exit(not (3,11) <= sys.version_info[:2] <= (3,13))"

for %%V in (3.13 3.12 3.11) do (
    py -%%V -c "%CHECK%" >nul 2>&1 && set "PY=py -%%V" && goto run
)
python -c "%CHECK%" >nul 2>&1 && set "PY=python" && goto run

set "LOCALPY=%LocalAppData%\Programs\Python\Python312\python.exe"
if exist "%LOCALPY%" goto local
echo Instalando o Python 3.12...
winget install -e --id Python.Python.3.12 --scope user
if exist "%LOCALPY%" goto local
echo Nao consegui instalar o Python. Instale o 3.12 em python.org e abra de novo.
pause
exit /b 1

:local
set PY="%LOCALPY%"

:run
%PY% main.py
if errorlevel 1 pause
