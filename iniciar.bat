@echo off
rem Agronova: doble clic para arrancar la web entera.
rem La primera vez crea el entorno de Python e instala las dependencias.
title Agronova
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Primera vez: creando el entorno de Python...
    py -3.12 -m venv .venv 2>nul || python -m venv .venv
    if not exist ".venv\Scripts\python.exe" (
        echo No se ha podido crear el entorno. Instala Python 3.11 o superior.
        pause
        exit /b 1
    )
    echo Instalando dependencias, puede tardar unos minutos...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

".venv\Scripts\python.exe" iniciar.py %*
pause
