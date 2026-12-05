# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Usuarios, contraseñas y tokens de acceso.

Solo usa la librería estándar de Python (hashlib, hmac), sin dependencias extra.

Roles:
- ``agricultor``: ve sus parcelas y marca alertas como revisadas.
- ``tecnico``: lo mismo y además configura los umbrales de los sensores.
- ``admin``: todo lo anterior y además gestiona los usuarios.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import User

ROLES = ("agricultor", "tecnico", "admin")
ROLE_LABELS = {"agricultor": "Agricultor", "tecnico": "Técnico", "admin": "Administrador"}
ROLE_DESCRIPTIONS = {
    "agricultor": "Ve sus invernaderos y marca las alertas como revisadas.",
    "tecnico": "Además cambia los límites de alerta de los sensores.",
    "admin": "Además crea, edita y borra usuarios.",
}
# Roles que pueden configurar sensores
TECH_ROLES = ("tecnico", "admin")

# Clave para firmar los tokens de la API. En producción hay que definir
# la variable de entorno AGRONOVA_SECRET con un valor largo y secreto.
SECRET = os.environ.get("AGRONOVA_SECRET", "agronova-clave-de-desarrollo")
# Duración de la sesión: cada usuario elige una de estas en Ajustes (12 h si no cambia nada).
# Vale para la web y para los tokens de la API.
SESSION_OPTIONS = {
    1: "1 hora",
    4: "4 horas",
    8: "8 horas",
    12: "12 horas",
    24: "1 día",
    168: "7 días",
    720: "30 días",
}
DEFAULT_SESSION_HOURS = 12
TOKEN_HOURS = DEFAULT_SESSION_HOURS  # se mantiene por compatibilidad
_ITERATIONS = 200_000


# ---------- Contraseñas ----------


def hash_password(password: str) -> str:
    """Devuelve 'pbkdf2_sha256$iteraciones$sal$hash'. Nunca guardamos la contraseña en claro."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Comprueba una contraseña contra el hash guardado."""
    try:
        algorithm, iterations, salt, expected = stored.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    # compare_digest evita ataques por tiempo de respuesta
    return hmac.compare_digest(digest.hex(), expected)


async def authenticate(session: AsyncSession, username: str, password: str) -> User | None:
    """Devuelve el usuario si el nombre y la contraseña son correctos."""
    user = await session.scalar(select(User).where(User.username == username.strip().lower()))
    if user and verify_password(password, user.password_hash):
        return user
    return None


# ---------- Tokens para la API ----------


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest())


def session_hours(user: User) -> int:
    """Horas que dura la sesión de este usuario (la que eligió o la de por defecto)."""
    hours = user.session_hours or DEFAULT_SESSION_HOURS
    return hours if hours in SESSION_OPTIONS else DEFAULT_SESSION_HOURS


def create_token(user: User) -> str:
    """Token firmado con el usuario, su rol y la caducidad (formato 'datos.firma')."""
    data = {"sub": user.username, "role": user.role, "exp": int(time.time()) + session_hours(user) * 3600}
    payload = _b64(json.dumps(data).encode())
    return f"{payload}.{_sign(payload)}"


def read_token(token: str) -> dict | None:
    """Devuelve los datos del token si la firma es válida y no ha caducado."""
    try:
        payload, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(payload)):
            return None
        data = json.loads(_unb64(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    if data.get("exp", 0) < time.time():
        return None
    return data
