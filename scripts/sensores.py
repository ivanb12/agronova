# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Datos de ejemplo y fórmulas de valores realistas (los usan init_db.py y simulador.py)."""

from __future__ import annotations

import math
import random
from datetime import datetime

# Contornos aproximados de ejemplo (GeoJSON: [longitud, latitud])
PARCELAS = [
    {
        "id": 1, "name": "Finca Los Aguacates", "location": "Motril (Granada)", "crop": "Aguacate",
        "geometry": {"type": "Polygon", "coordinates": [[
            [-3.5062, 36.7358], [-3.5041, 36.7362], [-3.5036, 36.7349],
            [-3.5049, 36.7341], [-3.5065, 36.7346], [-3.5062, 36.7358],
        ]]},
    },
    {
        "id": 2, "name": "Invernadero El Soto", "location": "Chauchina (Granada)", "crop": "Tomate",
        "geometry": {"type": "Polygon", "coordinates": [[
            [-3.7712, 37.1986], [-3.7698, 37.1986], [-3.7698, 37.1979],
            [-3.7712, 37.1979], [-3.7712, 37.1986],
        ]]},
    },
]

# Usuarios de ejemplo para la demo: (usuario, contraseña, rol).
# Son credenciales de prueba; en una instalación real hay que cambiarlas.
USUARIOS = [
    ("admin", "admin", "tecnico"),  # cuenta principal para la demo: todos los permisos
    ("agricultor", "agricultor123", "agricultor"),
    ("tecnico", "tecnico123", "tecnico"),
]

# id, parcela, tipo, unidad, descripción, umbral bajo, umbral alto
SENSORES = [
    ("t001", 1, "temperatura", "ºC", "Temperatura aire", 5.0, 35.0),
    ("hs001", 1, "humedad_suelo", "%", "Humedad suelo", 25.0, 80.0),
    ("l001", 1, "luminosidad", "lx", "Luminosidad", None, None),
    ("ha001", 1, "humedad_ambiental", "%", "Humedad ambiente", 30.0, 90.0),
    ("t002", 2, "temperatura", "ºC", "Temperatura invernadero", 10.0, 32.0),
    ("hs002", 2, "humedad_suelo", "%", "Humedad sustrato", 35.0, 85.0),
    ("l002", 2, "luminosidad", "lx", "Luminosidad", None, None),
    ("ha002", 2, "humedad_ambiental", "%", "Humedad ambiente", 40.0, 90.0),
]


def valor_realista(tipo: str, momento: datetime, parcela: int = 1) -> float:
    """Genera un valor creíble según el tipo de sensor y la hora del día (UTC)."""
    hora = momento.hour + momento.minute / 60
    # Curva diaria: mínimo ~6h, máximo ~15h (valor entre -1 y 1)
    ciclo = math.sin((hora - 9) / 24 * 2 * math.pi)
    invernadero = parcela == 2

    if tipo == "temperatura":
        base = 22 if invernadero else 18
        return round(base + 8 * ciclo + random.uniform(-1, 1), 1)
    if tipo == "humedad_suelo":
        # Baja poco a poco durante el día (evaporación)
        base = 55 if invernadero else 45
        return round(base - 10 * ciclo + random.uniform(-2, 2), 1)
    if tipo == "humedad_ambiental":
        base = 70 if invernadero else 60
        return round(base - 20 * ciclo + random.uniform(-3, 3), 1)
    if tipo == "luminosidad":
        if hora < 7 or hora > 19:
            return round(random.uniform(0, 20), 0)
        sol = math.sin((hora - 7) / 12 * math.pi)
        maximo = 40000 if invernadero else 80000
        return round(max(0.0, maximo * sol + random.uniform(-2000, 2000)), 0)
    return round(random.uniform(0, 100), 1)
