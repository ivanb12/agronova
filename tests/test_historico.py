# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas del histórico entre dos fechas y de la descarga en CSV."""

import asyncio
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import init_db
from agronova import services
from agronova.api import api
from agronova.db import Session
from agronova.state import custom_period


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        yield c


# ---------------------------------------------------------------- periodo a medida


def test_periodo_de_dias_completos_en_hora_peninsular():
    ahora = datetime(2026, 12, 10, 12, 0)
    inicio, fin = custom_period("2026-12-01", "2026-12-03", ahora)
    # 01/12 00:00 en España son las 23:00 UTC del día anterior
    assert inicio == datetime(2026, 11, 30, 23, 0)
    assert fin == datetime(2026, 12, 3, 22, 59, 59)


def test_periodo_que_acaba_hoy_no_pasa_de_ahora():
    ahora = datetime(2026, 12, 4, 9, 30)
    _, fin = custom_period("2026-12-01", "2026-12-04", ahora)
    assert fin == ahora


def test_periodo_con_fechas_mal():
    ahora = datetime(2026, 12, 4, 9, 30)
    assert custom_period("2026-12-05", "2026-12-01", ahora) == "La fecha «desde» es posterior a «hasta»."
    assert custom_period("", "2026-12-01", ahora) == "Elige las dos fechas."
    assert custom_period("2026-12-20", "2026-12-21", ahora) == "Ese periodo todavía no ha empezado."


# ---------------------------------------------------------------- series con fin


def test_series_respeta_la_fecha_de_fin(client):
    async def leer():
        async with Session() as session:
            ahora = services.utcnow()
            todo = await services.series(session, "t001", ahora - timedelta(days=3))
            recorte = await services.series(session, "t001", ahora - timedelta(days=3),
                                            date_to=ahora - timedelta(days=2))
            return ahora, todo, recorte

    ahora, todo, recorte = asyncio.run(leer())
    assert recorte and len(recorte) < len(todo)
    assert max(p.timestamp for p in recorte) <= ahora - timedelta(days=2)


# ---------------------------------------------------------------- CSV


def test_csv_del_campo(client):
    r = client.get("/api/parcels/1/data.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    texto = r.content.decode("utf-8")
    assert texto.startswith("﻿")  # BOM para el Excel
    lineas = texto.lstrip("﻿").splitlines()
    assert lineas[0] == "fecha_hora_utc;fecha_hora_local;sensor;tipo;descripcion;valor;unidad"
    assert len(lineas) > 100  # 7 días de histórico de ejemplo
    columnas = lineas[1].split(";")
    assert len(columnas) == 7
    assert columnas[0].endswith("Z")
    assert "," in columnas[5] and "." not in columnas[5]  # coma decimal
    # Solo sensores del campo 1
    sensores_campo1 = {s["id"] for s in client.get("/api/parcels/1/sensors").json()}
    assert {l.split(";")[2] for l in lineas[1:]} <= sensores_campo1


def test_csv_entre_fechas(client):
    ahora = services.utcnow()
    desde = (ahora - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hasta = (ahora - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = client.get(f"/api/parcels/1/data.csv?from={desde}&to={hasta}")
    filas = r.content.decode("utf-8").lstrip("﻿").splitlines()[1:]
    assert filas
    assert all(desde <= f.split(";")[0] <= hasta for f in filas)


def test_csv_errores(client):
    assert client.get("/api/parcels/999/data.csv").status_code == 404
    r = client.get("/api/parcels/1/data.csv?from=2026-12-05T00:00:00Z&to=2026-12-01T00:00:00Z")
    assert r.status_code == 422
