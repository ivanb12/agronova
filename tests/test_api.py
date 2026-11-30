# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas básicas de la API y de la lógica de alertas."""

import pytest
from fastapi.testclient import TestClient

import init_db
from agronova.api import api
from agronova.models import Sensor
from agronova.services import check_thresholds


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        yield c


def test_umbrales():
    s = Sensor(id="x", parcel_id=1, type="temperatura", unit="ºC",
               threshold_low=5.0, threshold_high=35.0)
    assert check_thresholds(s, 20) is None
    assert check_thresholds(s, 2)[0] == "LOW"
    assert check_thresholds(s, 40)[0] == "HIGH"


def test_listar_parcelas(client):
    r = client.get("/api/parcels")
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_sensores_de_parcela(client):
    r = client.get("/api/parcels/1/sensors")
    assert {s["id"] for s in r.json()} >= {"t001", "hs001"}


def test_enviar_dato_formato_reto(client):
    payload = {"sensor_id": "t001", "timestamp": "2030-01-01T12:00:00Z",
               "type": "temperatura", "value": 23.7, "unit": "ºC"}
    r = client.post("/api/sensors/t001/data", json=payload)
    assert r.status_code == 201
    assert r.json()["reading"] == payload
    assert r.json()["alert"] is None


def test_enviar_dato_genera_alerta(client):
    r = client.post("/api/sensors/t001/data",
                    json={"value": 50, "timestamp": "2030-01-01T12:05:00Z"})
    assert r.json()["alert"]["type"] == "HIGH"
    alertas = client.get("/api/dashboard?parcel_id=1").json()["alerts"]
    assert any(a["sensor_id"] == "t001" for a in alertas)


def test_sensor_inexistente(client):
    assert client.post("/api/sensors/nope/data", json={"value": 1}).status_code == 404


def test_sensor_id_no_coincide(client):
    r = client.post("/api/sensors/t001/data", json={"sensor_id": "hs001", "value": 1})
    assert r.status_code == 400


def test_historico_con_limite(client):
    r = client.get("/api/sensors/t001/data?limit=5")
    assert r.status_code == 200
    datos = r.json()
    assert len(datos) == 5
    assert datos[-1]["value"] == 50  # el último enviado
