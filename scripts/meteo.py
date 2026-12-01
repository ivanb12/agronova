# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Datos meteorológicos reales de Open-Meteo para que los sensores simulados sean realistas.

Open-Meteo (https://open-meteo.com) es gratuito para uso no comercial y no necesita clave.
Licencia de los datos: CC BY 4.0 (hay que citar "Weather data by Open-Meteo.com").

Da datos de un modelo meteorológico para unas coordenadas, actualizados cada 15 min.
Los convertimos a lo que mediría cada uno de nuestros sensores:

| Sensor            | Variable Open-Meteo        | Conversión                      |
|-------------------|----------------------------|---------------------------------|
| temperatura       | temperature_2m (°C)        | -                               |
| humedad_ambiental | relative_humidity_2m (%)   | -                               |
| humedad_suelo     | soil_moisture_9_to_27cm    | m³/m³ x 100 -> % volumétrico    |
| luminosidad       | shortwave_radiation (W/m²) | x 120 -> lux (luz solar aprox.) |

Invernaderos: el modelo da el tiempo al aire libre. Dentro de un invernadero
aproximamos: +6 ºC de día y +3 ºC de noche, +10 % de humedad, 65 % de la luz
(el plástico filtra) y +10 puntos de humedad de suelo (riego por goteo).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import httpx

URL = "https://api.open-meteo.com/v1/forecast"

VARIABLES = {
    "temperatura": "temperature_2m",
    "humedad_ambiental": "relative_humidity_2m",
    "humedad_suelo": "soil_moisture_9_to_27cm",
    "luminosidad": "shortwave_radiation",
}
LUX_POR_WM2 = 120  # equivalencia aproximada para luz solar


class MeteoError(Exception):
    """No se han podido obtener datos (sin internet, API caída...)."""


def es_invernadero(nombre: str) -> bool:
    """Consideramos invernadero un campo cuyo nombre lo diga."""
    return "invernadero" in nombre.lower()


def convertir(tipo: str, valor: float, invernadero: bool = False) -> float:
    """Valor de Open-Meteo -> valor que daría nuestro sensor (con sus unidades)."""
    if tipo == "temperatura":
        if invernadero:
            valor += 6 if valor > 12 else 3
        return round(valor, 1)
    if tipo == "humedad_ambiental":
        if invernadero:
            valor += 10
        return round(min(valor, 100), 1)
    if tipo == "humedad_suelo":
        valor *= 100  # m³/m³ -> %
        if invernadero:
            valor += 10
        return round(valor, 1)
    if tipo == "luminosidad":
        valor *= LUX_POR_WM2 * (0.65 if invernadero else 1)
        return round(valor, 0)
    return round(valor, 2)


def _parse_utc(texto: str) -> datetime:
    return datetime.fromisoformat(texto)  # pedimos timezone=UTC, así que ya viene en UTC


def serie_horaria(lat: float, lon: float, dias_pasados: int = 2) -> list[tuple[datetime, dict]]:
    """Datos horarios (UTC sin zona) desde hace `dias_pasados` días hasta mañana."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(VARIABLES.values()),
        "past_days": dias_pasados,
        "forecast_days": 2,
        "timezone": "UTC",
    }
    try:
        r = httpx.get(URL, params=params, timeout=15)
        r.raise_for_status()
        datos = r.json()["hourly"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        raise MeteoError(f"Open-Meteo no responde: {e}") from e

    serie = []
    for i, texto in enumerate(datos["time"]):
        valores = {tipo: datos[var][i] for tipo, var in VARIABLES.items()}
        if all(v is not None for v in valores.values()):
            serie.append((_parse_utc(texto), valores))
    if not serie:
        raise MeteoError("Open-Meteo no ha devuelto datos")
    return serie


def interpolar(serie: list[tuple[datetime, dict]], momento: datetime) -> dict:
    """Valores en un momento cualquiera, interpolando entre las dos horas más cercanas."""
    if momento <= serie[0][0]:
        return dict(serie[0][1])
    for (t1, v1), (t2, v2) in zip(serie, serie[1:]):
        if t1 <= momento <= t2:
            f = (momento - t1) / (t2 - t1)
            return {k: v1[k] + (v2[k] - v1[k]) * f for k in v1}
    return dict(serie[-1][1])


class FuenteOpenMeteo:
    """Da valores realistas para unas coordenadas, pidiendo a la API como mucho cada 10 min."""

    def __init__(self, lat: float, lon: float, cache_segundos: int = 600):
        self.lat, self.lon = lat, lon
        self.cache_segundos = cache_segundos
        self._serie: list | None = None
        self._pedido = 0.0

    def valores(self, momento: datetime | None = None) -> dict:
        """Valores (sin convertir) para `momento` (UTC). Por defecto, ahora."""
        if self._serie is None or time.monotonic() - self._pedido > self.cache_segundos:
            self._serie = serie_horaria(self.lat, self.lon, dias_pasados=1)
            self._pedido = time.monotonic()
        momento = momento or datetime.now(timezone.utc).replace(tzinfo=None)
        return interpolar(self._serie, momento)


def horas_atras(horas: int) -> datetime:
    """Momento (UTC sin zona) de hace `horas` horas, redondeado a 15 min."""
    ahora = datetime.now(timezone.utc).replace(tzinfo=None, second=0, microsecond=0)
    ahora -= timedelta(minutes=ahora.minute % 15)
    return ahora - timedelta(hours=horas)
