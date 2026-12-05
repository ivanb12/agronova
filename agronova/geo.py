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
from decimal import Decimal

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
    if len(ring) < 3:
        raise ValueError("Un campo necesita al menos 3 puntos")
    for point in ring:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            raise ValueError("Coordenada mal formada")
        lon, lat = float(point[0]), float(point[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Coordenadas fuera de rango")
    points = [[float(p[0]), float(p[1])] for p in ring]
    if points[0] != points[-1]:
        points.append(points[0].copy())

    # La fórmula del cordón detecta también rectas diagonales. Usamos las
    # coordenadas decimales para evitar residuos al restar productos de floats.
    vertices = [(Decimal(str(x)), Decimal(str(y))) for x, y in points]
    x0, y0 = vertices[0]
    twice_area = sum(
        (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        for (x1, y1), (x2, y2) in zip(vertices, vertices[1:])
    )
    if not twice_area:
        raise ValueError("El contorno debe encerrar una superficie")

    # En un triángulo dibujado a mano, tres clics casi alineados pueden
    # producir un área distinta de cero. Medimos la altura respecto al lado mayor.
    corners = list(dict.fromkeys(tuple(point) for point in points))
    if len(corners) == 3:
        (lon0, lat0), (lon1, lat1), (lon2, lat2) = corners
        lon_scale = math.cos(math.radians(lat0))
        bx, by = (lon1 - lon0) * lon_scale, lat1 - lat0
        cx, cy = (lon2 - lon0) * lon_scale, lat2 - lat0
        longest_squared = max(bx*bx + by*by, cx*cx + cy*cy, (cx-bx)**2 + (cy-by)**2)
        if abs(bx * cy - by * cx) <= 0.04 * longest_squared:
            raise ValueError("Los tres puntos están casi en línea. Separa el vértice central para dibujar el campo.")
    return {"type": "Polygon", "coordinates": [points]}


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
