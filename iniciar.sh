#!/usr/bin/env sh
# Agronova: arranca la web entera en Linux o macOS (./iniciar.sh).
# La primera vez crea el entorno de Python e instala las dependencias.
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/python" ]; then
    echo "Primera vez: creando el entorno de Python..."
    python3 -m venv .venv || exit 1
    echo "Instalando dependencias, puede tardar unos minutos..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || exit 1
fi

exec .venv/bin/python iniciar.py "$@"
