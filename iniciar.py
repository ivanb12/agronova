# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Arranca Agronova entera con un solo comando.

    python iniciar.py                  # base de datos (si falta) + web + simulador + navegador
    python iniciar.py --reset          # además regenera la base de datos de ejemplo
    python iniciar.py --sin-simulador  # sin enviar datos simulados de sensores

En Windows basta con hacer doble clic en iniciar.bat (también crea el entorno la primera vez).
Para parar todo: Ctrl+C en esta ventana.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
WEB = "http://localhost:3000"
API = "http://localhost:8000/ping"
LOGS = RAIZ / "logs"


def responde(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def esperar(url: str, segundos: int, proceso: subprocess.Popen) -> bool:
    """Espera a que la URL responda (o a que el proceso se caiga)."""
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if responde(url):
            return True
        if proceso.poll() is not None:
            return False
        time.sleep(1)
    return False


def parar(proceso: subprocess.Popen | None) -> None:
    """Para un proceso y todos los que haya lanzado (Reflex arranca varios)."""
    if proceso is None or proceso.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        proceso.terminate()
        try:
            proceso.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proceso.kill()


def comprobar_entorno() -> str:
    """Comprueba Python y Reflex; devuelve la ruta del ejecutable de Reflex."""
    if sys.version_info < (3, 11):
        sys.exit("Agronova necesita Python 3.11 o superior.")
    reflex = shutil.which("reflex", path=str(Path(sys.executable).parent)) or shutil.which("reflex")
    if reflex is None:
        sys.exit("No encuentro Reflex. Instala las dependencias con:\n"
                 "    pip install -r requirements.txt")
    return reflex


def main() -> None:
    os.chdir(RAIZ)
    reflex = comprobar_entorno()

    if responde(API) and responde(WEB):
        print(f"Agronova ya está en marcha: abro {WEB}")
        webbrowser.open(WEB)
        return

    # 1) Base de datos
    # Si no existe, la crea; si existe, solo añade lo nuevo (usuarios o sensores de ejemplo)
    if "--reset" in sys.argv or not (RAIZ / "agronova.db").exists():
        print("Creando la base de datos con datos de ejemplo...")
    argumentos = [sys.executable, "scripts/init_db.py"]
    if "--reset" in sys.argv:
        argumentos.append("--reset")
    subprocess.run(argumentos, check=True)

    # 2) Web (frontend + backend + API)
    print("Arrancando la web (la primera vez tarda unos minutos)...")
    web = subprocess.Popen([reflex, "run"], cwd=RAIZ)
    simulador = None
    try:
        if not esperar(API, 600, web) or not esperar(WEB, 600, web):
            parar(web)
            sys.exit("La web no ha arrancado. Revisa los mensajes de arriba.")

        # 3) Simulador de sensores (sus mensajes van a logs/simulador.log)
        if "--sin-simulador" not in sys.argv:
            LOGS.mkdir(exist_ok=True)
            registro = open(LOGS / "simulador.log", "w", encoding="utf-8")  # noqa: SIM115
            simulador = subprocess.Popen([sys.executable, "-u", "scripts/simulador.py"], cwd=RAIZ,
                                         stdout=registro, stderr=subprocess.STDOUT)

        # 4) Navegador
        webbrowser.open(WEB)
        print()
        print("=" * 60)
        print(f"  Agronova en marcha: {WEB}")
        print("  Usuario de prueba: admin / admin")
        if simulador:
            print("  Simulador de sensores activo (logs/simulador.log)")
        print("  Para parar todo pulsa Ctrl+C")
        print("=" * 60)
        web.wait()
    except KeyboardInterrupt:
        print("\nParando Agronova...")
    finally:
        parar(simulador)
        parar(web)
        print("Agronova parada.")


if __name__ == "__main__":
    main()
