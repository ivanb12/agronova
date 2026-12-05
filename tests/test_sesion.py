# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de la duración de la sesión que elige cada usuario."""

import asyncio
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import init_db
from agronova import auth, services
from agronova.api import api
from agronova.db import Session
from agronova.state import AuthState


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        yield c


def _entrar(client, usuario="agricultor", clave="agricultor123"):
    r = client.post("/api/auth/login", json={"username": usuario, "password": clave})
    assert r.status_code == 200
    return r.json()


def _caduca_en_horas(token):
    return (auth.read_token(token)["exp"] - time.time()) / 3600


def test_por_defecto_dura_12_horas(client):
    datos = _entrar(client)
    assert datos["expires_in"] == 12 * 3600
    assert 11.9 < _caduca_en_horas(datos["token"]) <= 12


def test_cambiar_la_duracion_por_la_api(client):
    token = _entrar(client)["token"]
    cabecera = {"Authorization": f"Bearer {token}"}
    r = client.put("/api/auth/session", json={"hours": 168}, headers=cabecera)
    assert r.status_code == 200
    assert r.json() == {"username": "agricultor", "session_hours": 168, "label": "7 días"}
    # El siguiente token ya dura 7 días
    datos = _entrar(client)
    assert datos["expires_in"] == 168 * 3600
    assert 167.9 < _caduca_en_horas(datos["token"]) <= 168
    # Solo cambia la de ese usuario
    assert _entrar(client, "tecnico", "tecnico123")["expires_in"] == 12 * 3600


def test_errores_al_cambiar_la_duracion(client):
    assert client.put("/api/auth/session", json={"hours": 8}).status_code == 401
    cabecera = {"Authorization": f"Bearer {_entrar(client)['token']}"}
    r = client.put("/api/auth/session", json={"hours": 5}, headers=cabecera)
    assert r.status_code == 422
    assert "Duración no válida" in r.json()["detail"]


def test_servicio_valida_las_opciones(client):
    async def poner(horas):
        async with Session() as s:
            return await services.set_session_hours(s, "admin", horas)
    assert run(poner(1)) == 1
    with pytest.raises(ValueError):
        run(poner(0))
    with pytest.raises(ValueError):
        run(poner(10_000))


def _estado(username="admin", expira=0.0):
    est = SimpleNamespace(username=username, role="admin", full_name="", avatar="",
                          session_expires=expira, expired_notice="")
    est._clear_session = lambda: AuthState._clear_session(est)
    return est


def test_la_web_cierra_la_sesion_caducada():
    viva = _estado(expira=time.time() + 60)
    assert AuthState._session_ok(viva) is True
    assert viva.username == "admin"

    caducada = _estado(expira=time.time() - 1)
    assert AuthState._session_ok(caducada) is False
    assert caducada.username == "" and caducada.session_expires == 0.0
    assert "caducado" in caducada.expired_notice

    assert AuthState._session_ok(_estado(username="")) is False
