# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Cálculos geográficos sencillos sobre polígonos GeoJSON (sin librerías externas).

Un campo se guarda como un polígono GeoJSON:
    {"type": "Polygon", "coordinates": [[[lon, lat], [lon, lat], ..., [lon, lat]]]}
OJO: GeoJSON usa el orden (longitud, latitud).
"""

from __future__ import annotations

import json
import math

EARTH_RADIUS_M = 6_371_008.8


def validate_polygon(geometry: dict | str) -> dict:
    """Comprueba que es un polígono GeoJSON válido y lo devuelve como dict.

    Lanza ValueError con un mensaje claro si no lo es.
    """
    if isinstance(geometry, str):
        try:
            geometry = json.loads(geometry)
        except json.JSONDecodeError as e:
            raise ValueError("La geometría no es JSON válido") from e
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise ValueError("La geometría tiene que ser un polígono GeoJSON")
    rings = geometry.get("coordinates")
    if not rings or not isinstance(rings, list) or not isinstance(rings[0], list):
        raise ValueError("El polígono no tiene coordenadas")
    ring = rings[0]
    if len(ring) < 4:
        raise ValueError("Un campo necesita al menos 3 puntos")
    for point in ring:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            raise ValueError("Coordenada mal formada")
        lon, lat = float(point[0]), float(point[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Coordenadas fuera de rango")
    if list(ring[0][:2]) != list(ring[-1][:2]):
        ring.append(list(ring[0]))  # GeoJSON exige cerrar el polígono
    return {"type": "Polygon", "coordinates": [[[float(p[0]), float(p[1])] for p in ring]]}


def area_ha(geometry: dict) -> float:
    """Superficie aproximada del polígono en hectáreas (fórmula esférica)."""
    ring = geometry["coordinates"][0]
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(ring, ring[1:]):
        total += math.radians(lon2 - lon1) * (
            2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2))
        )
    area_m2 = abs(total) * EARTH_RADIUS_M**2 / 2
    return round(area_m2 / 10_000, 2)


def center(geometry: dict) -> tuple[float, float]:
    """Punto central aproximado (lat, lon): media de los vértices."""
    ring = geometry["coordinates"][0][:-1]
    lat = sum(p[1] for p in ring) / len(ring)
    lon = sum(p[0] for p in ring) / len(ring)
    return round(lat, 6), round(lon, 6)


def zone_name(geometry: str | dict | None) -> str:
    """Zona climática de un campo según su latitud (provincia de Granada).

    Por debajo de ~36,85º estamos en la Costa Tropical; por encima, en el interior.
    """
    if not geometry:
        return ""
    if isinstance(geometry, str):
        geometry = json.loads(geometry)
    lat, _ = center(geometry)
    return "Costa Tropical" if lat < 36.85 else "Vega de Granada"
