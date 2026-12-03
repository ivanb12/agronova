# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas del catálogo de cultivos, lo plantado en cada campo y el tipo de campo."""

import pytest
from fastapi.testclient import TestClient

import init_db
from agronova.api import api
from agronova.catalogo import CATEGORIAS, CULTIVOS, TIPOS_CAMPO, slug


@pytest.fixture(scope="module")
def client():
    init_db.main(reset=True)
    with TestClient(api) as c:
        r = c.post("/api/auth/login", json={"username": "agricultor", "password": "agricultor123"})
        c.headers["Authorization"] = f"Bearer {r.json()['token']}"
        yield c


def test_catalogo_grande_y_bien_formado():
    assert len(CULTIVOS) >= 150
    assert all(cat in CATEGORIAS for _, cat, _, _ in CULTIVOS)
    nombres = [n for n, *_ in CULTIVOS]
    assert len(nombres) == len(set(nombres))                 # sin repetidos
    assert len({slug(n) for n in nombres}) == len(nombres)   # cada foto con su archivo
    assert slug("Caña de azúcar") == "cana-de-azucar"


def test_buscar_sin_tildes_y_por_categoria(client):
    nombres = [c["name"] for c in client.get("/api/crops?search=platano").json()]
    assert "Plátano" in nombres
    subtropicales = client.get("/api/crops", params={"category": "Subtropicales"}).json()
    assert {"Aguacate", "Chirimoya", "Mango"} <= {c["name"] for c in subtropicales}


def test_crear_cultivo_que_no_esta(client):
    r = client.post("/api/crops", json={"name": "pitahaya amarilla", "category": "Subtropicales"})
    assert r.status_code == 201 and r.json()["name"] == "Pitahaya amarilla" and r.json()["custom"]
    assert client.post("/api/crops", json={"name": "Tomate", "category": "Hortalizas de fruto"}).status_code == 400
    assert client.post("/api/crops", json={"name": "X", "category": "Inventada"}).status_code == 400


def test_plantar_y_quitar_en_un_campo(client):
    mango = next(c for c in client.get("/api/crops?search=mango").json() if c["name"] == "Mango")
    antes = client.get("/api/parcels/1/plantings").json()
    r = client.post("/api/parcels/1/plantings",
                    json={"crop_id": mango["id"], "planted_on": "2026-03-01", "variety": "Osteen"})
    assert r.status_code == 201
    ahora = client.get("/api/parcels/1/plantings").json()
    assert len(ahora) == len(antes) + 1
    assert ahora[0]["variety"] == "Osteen"  # ordenado por fecha de siembra: el mango es el más antiguo
    assert "Mango" in client.get("/api/parcels").json()[0]["crop"]   # el texto del campo se actualiza
    assert client.delete(f"/api/plantings/{r.json()['id']}").status_code == 200
    assert len(client.get("/api/parcels/1/plantings").json()) == len(antes)


def test_fecha_de_siembra_futura_no_vale(client):
    tomate = client.get("/api/crops?search=tomate").json()[0]
    r = client.post("/api/parcels/1/plantings", json={"crop_id": tomate["id"], "planted_on": "2999-01-01"})
    assert r.status_code == 400


def test_tipo_de_campo(client):
    claves = [k for k, *_ in TIPOS_CAMPO]
    assert {"invernadero", "aire_libre_regadio", "aire_libre_secano", "malla"} <= set(claves)
    cuadrado = {"type": "Polygon", "coordinates": [[[-3.5, 36.73], [-3.499, 36.73], [-3.499, 36.731], [-3.5, 36.731]]]}
    r = client.post("/api/parcels", json={"name": "Olivar", "geometry": cuadrado,
                                          "field_type": "aire_libre_secano"})
    assert r.status_code == 201 and r.json()["field_type_name"] == "Aire libre de secano"
    assert client.post("/api/parcels", json={"name": "X", "geometry": cuadrado,
                                             "field_type": "piscina"}).status_code == 400
