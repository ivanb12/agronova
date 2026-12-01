# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de la conversión de datos de Open-Meteo (no necesitan internet)."""

from datetime import datetime

import meteo


def test_convertir_unidades():
    assert meteo.convertir("humedad_suelo", 0.183) == 18.3          # m³/m³ -> %
    assert meteo.convertir("luminosidad", 500) == 60000             # W/m² -> lux
    assert meteo.convertir("temperatura", 15.04) == 15.0


def test_ajustes_invernadero():
    assert meteo.convertir("temperatura", 15, invernadero=True) == 21     # +6 ºC de día
    assert meteo.convertir("temperatura", 2, invernadero=True) == 5      # +3 ºC de noche
    assert meteo.convertir("luminosidad", 500, invernadero=True) == 39000  # el plástico filtra
    assert meteo.convertir("humedad_ambiental", 95, invernadero=True) == 100  # nunca > 100 %
    assert meteo.es_invernadero("Invernadero El Soto")
    assert not meteo.es_invernadero("Finca Los Aguacates")


def test_interpolar_entre_horas():
    serie = [
        (datetime(2026, 12, 1, 10), {"temperatura": 10.0}),
        (datetime(2026, 12, 1, 11), {"temperatura": 14.0}),
    ]
    assert meteo.interpolar(serie, datetime(2026, 12, 1, 10, 15))["temperatura"] == 11.0
    assert meteo.interpolar(serie, datetime(2026, 12, 1, 9))["temperatura"] == 10.0   # antes del inicio
    assert meteo.interpolar(serie, datetime(2026, 12, 1, 12))["temperatura"] == 14.0  # después del final
