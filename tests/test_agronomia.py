# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de los límites según el cultivo, el riesgo de enfermedades y las series de datos."""

import asyncio
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

import init_db
from agronova import agronomia, services
from agronova.api import api
from agronova.catalogo import CATEGORIAS, CULTIVOS
from agronova.db import Session


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        yield c


def _cabecera(client, user, password):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    return {"Authorization": f"Bearer {r.json()['token']}"}


# ---------- Límites según el cultivo ----------


def test_todas_las_categorias_tienen_limites():
    assert set(CATEGORIAS) <= set(agronomia.POR_CATEGORIA)
    for nombre, categoria, *_ in CULTIVOS:
        limites = agronomia.limites_cultivo(nombre, categoria)
        for bajo, alto in limites.values():
            assert bajo < alto, nombre


def test_el_cultivo_manda_sobre_su_categoria():
    tomate = agronomia.limites_cultivo("Tomate", "Hortalizas de fruto")
    assert tomate["temperatura"] == (10, 30)
    assert tomate["humedad_suelo"] == agronomia.POR_CATEGORIA["Hortalizas de fruto"]["humedad_suelo"]


def test_varios_cultivos_usan_la_parte_comun():
    limites, conflictos = agronomia.combinar([("Tomate", "Hortalizas de fruto"),
                                              ("Albahaca", "Aromáticas y medicinales")])
    assert limites["temperatura"] == (12.0, 30.0)  # mínimo más alto, máximo más bajo
    assert conflictos == []


def test_cultivos_incompatibles_se_marcan_como_conflicto():
    _, conflictos = agronomia.combinar([("Champiñón", "Setas"), ("Melón", "Hortalizas de fruto")])
    assert "humedad_ambiental" in conflictos


def test_aplicar_limites_del_cultivo(client):
    rec = client.get("/api/parcels/1/crop-limits").json()
    assert rec["crops"] == ["Tomate cherry", "Albahaca"]
    assert rec["limits"]["temperatura"] == {"low": 12.0, "high": 30.0}

    url = "/api/parcels/1/crop-limits/apply"
    assert client.post(url).status_code == 401  # sin sesión
    agricultor = _cabecera(client, "agricultor", "agricultor123")
    assert client.post(url, headers=agricultor).status_code == 403
    tecnico = _cabecera(client, "tecnico", "tecnico123")
    r = client.post(url, headers=tecnico)
    assert r.status_code == 200 and "t001" in r.json()["updated"]
    t001 = next(s for s in client.get("/api/parcels/1/sensors").json() if s["id"] == "t001")
    assert (t001["threshold_low"], t001["threshold_high"]) == (12.0, 30.0)
    # La segunda vez ya no cambia nada
    assert client.post(url, headers=tecnico).json()["updated"] == []


# ---------- Riesgo de enfermedades ----------


def test_noche_humeda_da_riesgo_alto_de_botritis():
    noche = [(18.0, 95.0)] * 32  # 8 h (tramos de 15 min) muy húmedas y templadas
    riesgos = {r["clave"]: r for r in agronomia.riesgo_enfermedades(noche, 0.25, ["Tomate cherry"])}
    assert riesgos["botritis"]["nivel"] == "alto"
    assert riesgos["botritis"]["horas"] == 8
    assert riesgos["botritis"]["afecta"] == ["Tomate cherry"]
    assert riesgos["oidio"]["nivel"] == "bajo"


def test_tiempo_seco_no_da_riesgo():
    seco = [(24.0, 40.0)] * 96
    assert all(r["nivel"] == "bajo" for r in agronomia.riesgo_enfermedades(seco, 0.25, []))


def test_el_riesgo_mas_alto_va_primero():
    datos = [(25.0, 65.0)] * 64  # 16 h templadas y secas: oídio
    assert agronomia.riesgo_enfermedades(datos, 0.25, [])[0]["clave"] == "oidio"


def test_riesgo_de_un_campo(client):
    r = client.get("/api/parcels/1/disease-risk").json()
    assert r["available"] and r["hours"] > 20  # init_db deja 7 días de datos cada 15 min
    assert {x["clave"] for x in r["risks"]} == {"botritis", "mildiu", "oidio"}


def test_sin_sensores_no_hay_riesgo(client):
    tecnico = _cabecera(client, "tecnico", "tecnico123")
    geometria = {"type": "Polygon", "coordinates": [[[-3.7, 37.2], [-3.69, 37.2], [-3.69, 37.21],
                                                     [-3.7, 37.2]]]}
    campo = client.post("/api/parcels", headers=tecnico,
                        json={"name": "Vacío", "geometry": geometria}).json()
    r = client.get(f"/api/parcels/{campo['id']}/disease-risk").json()
    assert r == {"available": False, "hours": 0.0, "risks": [], "leaf_wetness": False}


# ---------- Series agrupadas por tramos ----------


def test_series_agrupa_lecturas_rapidas(client):
    """Muchas lecturas seguidas (como el simulador, cada 5 s) dan un solo punto por tramo."""
    for i in range(12):
        client.post("/api/sensors/l001/data",
                    json={"value": 1000 + i, "timestamp": f"2030-01-01T12:00:{i * 5:02d}Z"})

    async def leer():
        async with Session() as session:
            return await services.series(session, "l001", datetime(2030, 1, 1, 11, 0))

    puntos = asyncio.run(leer())
    assert len(puntos) == 1
    assert puntos[0].value == pytest.approx(1005.5)
    assert puntos[0].timestamp == datetime(2030, 1, 1, 12, 0, 0)


# ---------- El simulador rellena el tiempo que ha estado parado ----------


def test_simulador_rellena_huecos(client):
    import simulador

    tecnico = _cabecera(client, "tecnico", "tecnico123")
    nuevo = client.post("/api/parcels/2/sensors", headers=tecnico, json={"type": "temperatura"}).json()
    sensor = {**nuevo, "zona": "vega", "tipo_campo": "invernadero"}
    assert simulador.rellenar_huecos(client, [sensor]) == 7 * 24 * 4  # 7 días, cada 15 min
    assert simulador.rellenar_huecos(client, [sensor]) == 0  # ya no hay hueco
