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
# Umbrales agronómicos aproximados (revisar con los compañeros de agraria):
# - Aguacate: sufre por debajo de ~3 ºC y por encima de ~35 ºC.
# - Tomate en invernadero: deja de crecer por debajo de ~8 ºC; por encima de 32 ºC cuaja mal.
# - Humedad del suelo en % de agua en volumen (capa de 9-27 cm, donde están las raíces):
#   por debajo de ~12-20 % la planta pasa sed; por encima de ~40-45 % hay encharcamiento.
# - Humedad ambiente > 95 % mucho rato favorece hongos (mildiu, botritis).
SENSORES = [
    ("t001", 1, "temperatura", "ºC", "Temperatura aire", 3.0, 35.0),
    ("hs001", 1, "humedad_suelo", "%", "Humedad suelo (% vol.)", 12.0, 40.0),
    ("l001", 1, "luminosidad", "lx", "Luminosidad", None, None),
    ("ha001", 1, "humedad_ambiental", "%", "Humedad ambiente", 20.0, 95.0),
    ("t002", 2, "temperatura", "ºC", "Temperatura invernadero", 8.0, 32.0),
    ("hs002", 2, "humedad_suelo", "%", "Humedad sustrato (% vol.)", 20.0, 45.0),
    ("l002", 2, "luminosidad", "lx", "Luminosidad", None, None),
    ("ha002", 2, "humedad_ambiental", "%", "Humedad ambiente", 40.0, 95.0),
]

# Pequeño error de medida de un sensor real (desviación típica) para que los datos
# no salgan "perfectos" como los del modelo meteorológico.
RUIDO = {"temperatura": 0.15, "humedad_ambiental": 0.8, "humedad_suelo": 0.2, "luminosidad": 0.02}


def con_ruido(tipo: str, valor: float) -> float:
    """Añade el error de medida típico de un sensor (relativo en la luminosidad)."""
    sigma = RUIDO.get(tipo, 0)
    if tipo == "luminosidad":
        return round(max(0.0, valor * (1 + random.gauss(0, sigma))), 0)
    valor = valor + random.gauss(0, sigma)
    if tipo.startswith("humedad"):
        valor = min(max(valor, 0.0), 100.0)  # un porcentaje no puede pasar de 0-100
    return round(valor, 1)


def valor_realista(tipo: str, momento: datetime, parcela: int = 1) -> float:
    """Valor inventado según la hora del día (UTC). Solo se usa si no hay internet
    para pedir datos reales a Open-Meteo (ver meteo.py)."""
    hora = momento.hour + momento.minute / 60
    # Curva diaria: mínimo ~6h, máximo ~15h (valor entre -1 y 1)
    ciclo = math.sin((hora - 9) / 24 * 2 * math.pi)
    invernadero = parcela == 2

    if tipo == "temperatura":
        base = 17 if invernadero else 13
        return round(base + 5 * ciclo + random.uniform(-1, 1), 1)
    if tipo == "humedad_suelo":
        # Baja poco a poco durante el día (evaporación)
        base = 28 if invernadero else 18
        return round(base - 1 * ciclo + random.uniform(-0.3, 0.3), 1)
    if tipo == "humedad_ambiental":
        base = 70 if invernadero else 60
        return round(base - 20 * ciclo + random.uniform(-3, 3), 1)
    if tipo == "luminosidad":
        if hora < 7 or hora > 19:
            return round(random.uniform(0, 20), 0)
        sol = math.sin((hora - 7) / 12 * math.pi)
        maximo = 38000 if invernadero else 60000
        return round(max(0.0, maximo * sol + random.uniform(-2000, 2000)), 0)
    return round(random.uniform(0, 100), 1)
