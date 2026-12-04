# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de cómo se muestran las alertas en el panel."""

from datetime import datetime, timedelta

from agronova import services
from agronova.models import Sensor
from agronova.state import _ago, _alert_parts


def test_separa_el_mensaje_en_valor_limite_y_diferencia():
    partes = _alert_parts("Humedad interior: 49.2 % por debajo del mínimo (50.0 %)")
    assert partes == {
        "place": "Humedad interior",
        "value_text": "49,2 %",
        "limit_text": "Mínimo 50 %",
        "gap_text": "0,8 % por debajo",
    }


def test_numeros_grandes_y_negativos():
    alto = _alert_parts("CO₂ nave: 1620.4 ppm por encima del máximo (1500.0 ppm)")
    assert alto["value_text"] == "1.620 ppm"
    assert alto["limit_text"] == "Máximo 1.500 ppm"
    assert alto["gap_text"] == "120 ppm por encima"
    helada = _alert_parts("Temperatura exterior: -1.5 °C por debajo del mínimo (2.0 °C)")
    assert helada["value_text"] == "-1,5 °C"
    assert helada["gap_text"] == "3,5 °C por debajo"


def test_vale_para_los_mensajes_que_genera_el_servicio():
    sensor = Sensor(id="t1", parcel_id=1, type="temperatura", unit="°C", description="Temperatura interior",
                    threshold_low=10.0, threshold_high=35.0)
    _, mensaje = services.check_thresholds(sensor, 37.25)
    partes = _alert_parts(mensaje)
    assert partes["place"] == "Temperatura interior"
    assert partes["limit_text"] == "Máximo 35 °C"


def test_mensaje_desconocido_no_rompe_nada():
    assert _alert_parts("Algo raro ha pasado") == {}
    assert _alert_parts("") == {}


def test_hace_cuanto():
    ahora = datetime(2026, 12, 4, 12, 0)
    assert _ago(ahora, ahora) == "ahora mismo"
    assert _ago(ahora - timedelta(minutes=7), ahora) == "hace 7 min"
    assert _ago(ahora - timedelta(hours=3, minutes=20), ahora) == "hace 3 h"
    assert _ago(ahora - timedelta(days=1, hours=2), ahora) == "ayer"
    assert _ago(ahora - timedelta(days=4), ahora) == "hace 4 días"
