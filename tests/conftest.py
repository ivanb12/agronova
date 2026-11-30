# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Configuración de pytest: usa una base de datos temporal para no tocar agronova.db."""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

_tmp = Path(tempfile.mkdtemp()) / "test.db"
# Reflex permite sobrescribir cualquier campo de rxconfig con REFLEX_<CAMPO>.
os.environ["REFLEX_DB_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["REFLEX_ASYNC_DB_URL"] = f"sqlite+aiosqlite:///{_tmp.as_posix()}"
os.chdir(ROOT)
