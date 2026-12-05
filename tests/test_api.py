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


# ---------- Autenticación ----------


def _token(client, user, password):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_login_correcto_e_incorrecto(client):
    r = client.post("/api/auth/login", json={"username": "tecnico", "password": "tecnico123"})
    assert r.status_code == 200
    assert r.json()["role"] == "tecnico"
    r = client.post("/api/auth/login", json={"username": "tecnico", "password": "mala"})
    assert r.status_code == 401


def test_contrasena_no_se_guarda_en_claro():
    from agronova.auth import hash_password, verify_password
    h = hash_password("secreto")
    assert "secreto" not in h
    assert verify_password("secreto", h)
    assert not verify_password("otra", h)


def test_token_manipulado_no_vale(client):
    headers = _token(client, "agricultor", "agricultor123")
    headers["Authorization"] += "x"
    assert client.post("/api/alerts/1/ack", headers=headers).status_code == 401


def test_marcar_alerta_requiere_sesion(client):
    alerta = client.get("/api/dashboard?parcel_id=1").json()["alerts"][0]
    assert client.post(f"/api/alerts/{alerta['id']}/ack").status_code == 401
    headers = _token(client, "agricultor", "agricultor123")
    assert client.post(f"/api/alerts/{alerta['id']}/ack", headers=headers).status_code == 200


def test_umbrales_solo_tecnico(client):
    body = {"threshold_low": 0, "threshold_high": 40}
    agricultor = _token(client, "agricultor", "agricultor123")
    tecnico = _token(client, "tecnico", "tecnico123")
    assert client.put("/api/sensors/t001/thresholds", json=body, headers=agricultor).status_code == 403
    r = client.put("/api/sensors/t001/thresholds", json=body, headers=tecnico)
    assert r.status_code == 200 and r.json()["threshold_high"] == 40
    malo = {"threshold_low": 50, "threshold_high": 10}
    assert client.put("/api/sensors/t001/thresholds", json=malo, headers=tecnico).status_code == 400


# ---------- Campos dibujados en el mapa ----------

CUADRADO = {"type": "Polygon", "coordinates": [[
    [-3.500, 36.730], [-3.499, 36.730], [-3.499, 36.731], [-3.500, 36.731],
]]}


def test_area_de_un_poligono():
    from agronova.geo import area_ha, validate_polygon
    poligono = validate_polygon(CUADRADO)  # lo cierra automáticamente
    assert poligono["coordinates"][0][0] == poligono["coordinates"][0][-1]
    # 0.001º x 0.001º a 36.7º de latitud son unos 89 m x 111 m, casi 1 ha
    assert 0.9 < area_ha(poligono) < 1.1


def test_poligono_invalido():
    from agronova.geo import validate_polygon
    with pytest.raises(ValueError):
        validate_polygon({"type": "Point", "coordinates": [1, 2]})
    with pytest.raises(ValueError):
        validate_polygon({"type": "Polygon", "coordinates": [[[0, 0], [1, 1]]]})


def test_parcelas_incluyen_geometria_y_estado(client):
    p = client.get("/api/parcels").json()[0]
    assert p["geometry"]["type"] == "Polygon"
    assert p["area_ha"] > 0
    assert p["n_sensors"] == 9  # 4 básicos + CO₂, suelo, CE, mojado de hoja y viento
    assert p["status"] in ("ok", "alerta")


def test_crear_editar_y_borrar_campo(client):
    headers = _token(client, "agricultor", "agricultor123")
    nuevo = {"name": "Bancal del río", "crop": "Olivar", "geometry": CUADRADO}
    assert client.post("/api/parcels", json=nuevo).status_code == 401

    r = client.post("/api/parcels", json=nuevo, headers=headers)
    assert r.status_code == 201
    campo = r.json()
    assert campo["name"] == "Bancal del río" and 0.9 < campo["area_ha"] < 1.1

    r = client.put(f"/api/parcels/{campo['id']}", json={"crop": "Almendro"}, headers=headers)
    assert r.json()["crop"] == "Almendro" and r.json()["name"] == "Bancal del río"

    assert client.delete(f"/api/parcels/{campo['id']}", headers=headers).status_code == 200
    assert all(p["id"] != campo["id"] for p in client.get("/api/parcels").json())


@pytest.mark.parametrize("puntos", [
    [[-3.77, 37.19], [-3.769, 37.19], [-3.768, 37.19]],
    [[-3.77, 37.19], [-3.769, 37.191], [-3.768, 37.192]],
    [[-3.77, 37.19]] * 3,
])
def test_crear_campo_sin_superficie(client, puntos):
    headers = _token(client, "agricultor", "agricultor123")
    antes = client.get("/api/parcels").json()
    geometry = {"type": "Polygon", "coordinates": [puntos + [puntos[0]]]}
    r = client.post("/api/parcels", json={"name": "Bancal", "geometry": geometry}, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"] == "El contorno debe encerrar una superficie"
    assert client.get("/api/parcels").json() == antes


@pytest.mark.parametrize("ring", [
    [[-3.6773893368397563, 37.09316905876395], [-3.677308900392134, 37.09372515721444],
     [-3.677255276093732, 37.09394545662586]],
    [[-3.9770507812500004, 36.91235022869374], [-3.7628173828125004, 37.02210990123814],
     [-3.5183715820312504, 37.114185665812904]],
])
def test_trazos_del_mapa_no_abren_el_formulario(ring):
    from types import SimpleNamespace
    from agronova.state import MapState

    form = SimpleNamespace(form_open=False)
    aviso = MapState.on_draw.fn(form, {"type": "Polygon", "coordinates": [ring + [ring[0]]]})
    assert aviso is not None
    assert not form.form_open


def test_edicion_sin_superficie_conserva_el_contorno(client):
    headers = _token(client, "agricultor", "agricultor123")
    antes = client.get("/api/parcels").json()
    geometry = {"type": "Polygon", "coordinates": [[[1, 0], [1, 1], [1, 2], [1, 0]]]}
    r = client.put(f"/api/parcels/{antes[0]['id']}", json={"geometry": geometry}, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"] == "El contorno debe encerrar una superficie"
    assert client.get("/api/parcels").json() == antes


def test_campo_pequeno_con_superficie_inferior_al_redondeo(client):
    headers = _token(client, "agricultor", "agricultor123")
    ring = [[-3.77, 37.19], [-3.76999, 37.19], [-3.77, 37.19001]]
    geometry = {"type": "Polygon", "coordinates": [ring]}
    r = client.post("/api/parcels", json={"name": "Semillero", "geometry": geometry}, headers=headers)
    assert r.status_code == 201
    campo = r.json()
    assert campo["area_ha"] == 0.0
    assert campo["geometry"]["coordinates"] == [ring + [ring[0]]]
    assert client.delete(f"/api/parcels/{campo['id']}", headers=headers).status_code == 200


def test_no_se_borra_campo_con_sensores(client):
    headers = _token(client, "agricultor", "agricultor123")
    assert client.delete("/api/parcels/1", headers=headers).status_code == 409


def test_campo_sin_nombre_o_geometria_mala(client):
    headers = _token(client, "agricultor", "agricultor123")
    assert client.post("/api/parcels", json={"name": "", "geometry": CUADRADO},
                       headers=headers).status_code == 400
    assert client.post("/api/parcels", json={"name": "X", "geometry": {"type": "Point"}},
                       headers=headers).status_code == 400


def test_usuario_admin(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin"
    headers = {"Authorization": f"Bearer {r.json()['token']}"}
    body = {"threshold_low": 5, "threshold_high": 35}
    assert client.put("/api/sensors/t001/thresholds", json=body, headers=headers).status_code == 200


def test_no_repite_alertas_pendientes(client):
    """Varias lecturas fuera de rango seguidas = una sola alerta pendiente."""
    for minuto in range(3):
        client.post("/api/sensors/hs002/data",
                    json={"value": 99, "timestamp": f"2030-02-01T10:0{minuto}:00Z"})
    alertas = client.get("/api/dashboard?parcel_id=2").json()["alerts"]
    assert len([a for a in alertas if a["sensor_id"] == "hs002" and a["type"] == "HIGH"]) == 1


# ---------- Alta y baja de sensores ----------


def test_alta_cambio_y_baja_de_sensor(client):
    tecnico = _token(client, "tecnico", "tecnico123")
    agricultor = _token(client, "agricultor", "agricultor123")
    nuevo = {"type": "humedad_suelo", "description": "Suelo sector norte"}
    assert client.post("/api/parcels/1/sensors", json=nuevo, headers=agricultor).status_code == 403
    r = client.post("/api/parcels/1/sensors", json=nuevo, headers=tecnico)
    assert r.status_code == 201
    sensor = r.json()
    assert sensor["id"].startswith("hs") and sensor["unit"] == "%"
    assert sensor["threshold_low"] == 18.0  # límites típicos del tipo
    # Recibe datos como cualquier otro
    assert client.post(f"/api/sensors/{sensor['id']}/data", json={"value": 25}).status_code == 201
    r = client.put(f"/api/sensors/{sensor['id']}", json={"description": "Suelo norte"}, headers=tecnico)
    assert r.json()["description"] == "Suelo norte"
    assert client.delete(f"/api/sensors/{sensor['id']}", headers=tecnico).status_code == 200
    ids = [s["id"] for s in client.get("/api/parcels/1/sensors").json()]
    assert sensor["id"] not in ids


def test_sensor_tipo_no_valido(client):
    tecnico = _token(client, "tecnico", "tecnico123")
    r = client.post("/api/parcels/1/sensors", json={"type": "ph"}, headers=tecnico)
    assert r.status_code == 400
