# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de los sensores nuevos: CO₂, suelo, conductividad, mojado de hoja y viento."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import clima
import init_db
from agronova import agronomia, services
from agronova.api import api
from sensores import SENSORES, con_ruido

NUEVOS = ("co2", "temperatura_suelo", "conductividad", "mojado_hoja", "viento")
TIPOS_CAMPO = ("invernadero", "vivero", "tunel", "malla", "aire_libre_regadio", "aire_libre_secano")


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        yield c


def _semana(zona, tipo_campo):
    fin = datetime(2026, 12, 4)
    return [clima.lecturas(zona, fin - timedelta(hours=h), tipo_campo) for h in range(0, 168, 2)]


def test_el_modelo_da_todos_los_tipos_de_sensor():
    for zona in clima.ZONAS:
        for tipo_campo in TIPOS_CAMPO:
            assert set(services.SENSOR_TYPES) <= set(clima.lecturas(zona, datetime(2026, 12, 4, 12), tipo_campo))


def test_valores_creibles():
    for zona in clima.ZONAS:
        semana = _semana(zona, "invernadero")
        co2 = [v["co2"] for v in semana]
        assert 280 <= min(co2) < 420 < max(co2) <= 700  # baja de día, sube de noche
        suelo = [v["temperatura_suelo"] for v in semana]
        aire = [v["temperatura"] for v in semana]
        assert max(suelo) - min(suelo) < max(aire) - min(aire)  # el suelo oscila menos
        assert all(0.5 < v["conductividad"] < 5 for v in semana)
        assert all(0 <= v["mojado_hoja"] <= 100 and v["viento"] >= 0 for v in semana)


def test_la_conductividad_sube_cuando_se_seca_el_suelo():
    seco = clima.conductividad("costa", datetime(2026, 12, 4), 22.0, "invernadero")
    regado = clima.conductividad("costa", datetime(2026, 12, 4), 34.0, "invernadero")
    assert seco > regado


def test_cada_tipo_tiene_consejo_y_ruido_valido():
    for tipo in NUEVOS:
        _, _, _, (bajo, alto) = services.SENSOR_TYPES[tipo]
        for limite, alerta in ((bajo, "LOW"), (alto, "HIGH")):
            if limite is not None:
                assert services.advice_for(tipo, alerta) != "Revisa el invernadero.", (tipo, alerta)
    assert con_ruido("mojado_hoja", 100) <= 100
    assert con_ruido("viento", 0) >= 0
    co2 = con_ruido("co2", 420)
    assert co2 == int(co2)  # el CO₂ va sin decimales


def test_ids_de_sensor_sin_repetir_y_prefijos_distintos():
    ids = [s[0] for s in SENSORES]
    assert len(ids) == len(set(ids))
    prefijos = [v[2] for v in services.SENSOR_TYPES.values()]
    assert len(prefijos) == len(set(prefijos))


def test_alta_de_sensor_nuevo_desde_la_api(client):
    r = client.post("/api/auth/login", json={"username": "tecnico", "password": "tecnico123"})
    cabecera = {"Authorization": f"Bearer {r.json()['token']}"}
    nuevo = client.post("/api/parcels/2/sensors", headers=cabecera, json={"type": "mojado_hoja"}).json()
    assert nuevo["id"] == "mh002" and nuevo["unit"] == "%"
    assert nuevo["threshold_low"] is None and nuevo["threshold_high"] is None


def test_la_base_de_ejemplo_trae_los_sensores_nuevos(client):
    tipos = {s["type"] for s in client.get("/api/parcels/1/sensors").json()}
    assert set(NUEVOS) <= tipos


def test_una_base_antigua_recibe_los_sensores_nuevos(client):
    """Una base de datos de antes (sin los sensores nuevos) los recibe sin perder nada."""
    from sqlalchemy.orm import Session

    from agronova.db import sync_engine
    from agronova.models import Sensor, SensorData

    with Session(sync_engine) as s:
        s.query(SensorData).filter(SensorData.sensor_id == "co001").delete()
        s.query(Sensor).filter(Sensor.id == "co001").delete()
        s.commit()
        assert [x.id for x in init_db.anadir_sensores_que_faltan(s)] == ["co001"]
        assert s.query(SensorData).filter(SensorData.sensor_id == "co001").count() > 600
        assert init_db.anadir_sensores_que_faltan(s) == []


def test_hoja_mojada_cuenta_como_humedad_alta():
    assert agronomia.humedad_efectiva(80.0, 70.0) == 90.0
    assert agronomia.humedad_efectiva(80.0, 10.0) == 80.0
    assert agronomia.humedad_efectiva(80.0, None) == 80.0
    # 8 h a 18 ºC con 85 % de humedad: sin mojado no hay botritis; con la hoja mojada, sí
    seco = [(18.0, 85.0)] * 32
    mojado = [(18.0, agronomia.humedad_efectiva(85.0, 100.0))] * 32
    botritis = lambda pts: next(r for r in agronomia.riesgo_enfermedades(pts, 0.25, []) if r["clave"] == "botritis")
    assert botritis(seco)["nivel"] == "bajo"
    assert botritis(mojado)["nivel"] == "alto"


def test_el_riesgo_dice_si_usa_el_mojado_de_hoja(client):
    assert client.get("/api/parcels/1/disease-risk").json()["leaf_wetness"] is True
