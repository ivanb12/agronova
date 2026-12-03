# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de la gestión de usuarios (crear, roles, contraseñas, borrar)."""

import asyncio

import pytest

import init_db
from agronova import auth, services
from agronova.db import Session


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(scope="module", autouse=True)
def bd():
    init_db.main(reset=True)


async def _crear(username, password="secreto1", role="agricultor", nombre=""):
    async with Session() as s:
        return await services.create_user(s, username, password, role, nombre)


def test_crear_usuario_y_entrar():
    u = run(_crear("Maria.Lopez", nombre="María López"))
    assert u.username == "maria.lopez" and u.full_name == "María López"

    async def entrar():
        async with Session() as s:
            return await auth.authenticate(s, "maria.lopez", "secreto1")
    assert run(entrar()) is not None


def test_datos_no_validos():
    with pytest.raises(ValueError):
        run(_crear("ab"))                       # usuario demasiado corto
    with pytest.raises(ValueError):
        run(_crear("pepe", password="123"))     # contraseña corta
    with pytest.raises(ValueError):
        run(_crear("juan", role="jefe"))        # rol inexistente
    with pytest.raises(ValueError):
        run(_crear("admin"))                    # ya existe


def test_cambiar_contrasena_propia_exige_la_actual():
    run(_crear("ana.ruiz", password="vieja123"))

    async def cambiar(actual):
        async with Session() as s:
            await services.change_own_password(s, "ana.ruiz", actual, "nueva123")
    with pytest.raises(ValueError):
        run(cambiar("equivocada"))
    run(cambiar("vieja123"))

    async def entrar():
        async with Session() as s:
            return await auth.authenticate(s, "ana.ruiz", "nueva123")
    assert run(entrar()) is not None


def test_siempre_queda_un_administrador():
    async def admin():
        async with Session() as s:
            return next(u for u in await services.list_users(s) if u.username == "admin")
    a = run(admin())

    async def quitar_rol():
        async with Session() as s:
            await services.update_user(s, a.id, role="agricultor")

    async def borrar():
        async with Session() as s:
            await services.delete_user(s, a.id)
    with pytest.raises(ValueError):
        run(quitar_rol())
    with pytest.raises(ValueError):
        run(borrar())


def test_admin_puede_configurar_sensores_por_api():
    from fastapi.testclient import TestClient
    from agronova.api import api
    with TestClient(api) as c:
        r = c.post("/api/auth/login", json={"username": "admin", "password": "admin"})
        assert r.json()["role"] == "admin"
        h = {"Authorization": f"Bearer {r.json()['token']}"}
        assert c.put("/api/sensors/t001/thresholds", json={"threshold_low": 10, "threshold_high": 32},
                     headers=h).status_code == 200


# ---------- Foto de perfil ----------


def _jpeg(ancho=800, alto=500) -> bytes:
    import io

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), "#2e7d32").save(buf, "JPEG")
    return buf.getvalue()


def test_foto_de_perfil_se_recorta_en_cuadrado():
    import io

    from PIL import Image

    async def subir():
        async with Session() as s:
            return await services.set_avatar(s, "admin", _jpeg())
    nombre = run(subir())
    ruta = services.avatar_dir().parent / nombre
    assert Image.open(io.BytesIO(ruta.read_bytes())).size == (256, 256)

    async def quitar():
        async with Session() as s:
            await services.remove_avatar(s, "admin")
    run(quitar())
    assert not ruta.exists()  # al quitarla se borra el archivo


def test_foto_no_valida_o_demasiado_grande():
    async def subir(datos):
        async with Session() as s:
            await services.set_avatar(s, "admin", datos)
    with pytest.raises(ValueError):
        run(subir(b"esto no es una imagen"))
    with pytest.raises(ValueError):
        run(subir(b"0" * (services.AVATAR_MAX_BYTES + 1)))
