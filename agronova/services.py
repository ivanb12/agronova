# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Lógica de negocio compartida por la API y por la interfaz.

Aquí está todo lo que lee o escribe en la base de datos, para que
la API (api.py) y las páginas (state.py) no repitan código.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import geo
from .models import Alert, Parcel, Sensor, SensorData


def utcnow() -> datetime:
    """Hora actual en UTC sin zona horaria."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_utc_naive(dt: datetime) -> datetime:
    """Normaliza una fecha a UTC sin zona horaria (así se guarda en SQLite)."""
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def iso(dt: datetime) -> str:
    """Fecha guardada (UTC) -> texto ISO 8601 con 'Z'."""
    return dt.replace(microsecond=0).isoformat() + "Z"


def check_thresholds(sensor: Sensor, value: float) -> tuple[str, str] | None:
    """Devuelve (tipo, mensaje) si el valor se sale de los umbrales del sensor."""
    if sensor.threshold_low is not None and value < sensor.threshold_low:
        return "LOW", (
            f"{sensor.description or sensor.id}: {value} {sensor.unit} "
            f"por debajo del mínimo ({sensor.threshold_low} {sensor.unit})"
        )
    if sensor.threshold_high is not None and value > sensor.threshold_high:
        return "HIGH", (
            f"{sensor.description or sensor.id}: {value} {sensor.unit} "
            f"por encima del máximo ({sensor.threshold_high} {sensor.unit})"
        )
    return None


async def save_reading(
    session: AsyncSession,
    sensor: Sensor,
    value: float,
    timestamp: datetime | None = None,
    raw: dict | None = None,
) -> tuple[SensorData, Alert | None]:
    """Guarda una lectura y, si se sale de los umbrales, devuelve su alerta.

    Si el sensor ya tiene una alerta pendiente (sin revisar) del mismo tipo, no se
    crea otra: así una helada de toda la noche es UNA alerta, no una cada 15 minutos.
    """
    ts = to_utc_naive(timestamp) if timestamp else utcnow()
    reading = SensorData(
        sensor_id=sensor.id,
        timestamp=ts,
        value=value,
        raw=json.dumps(raw, ensure_ascii=False) if raw else None,
    )
    session.add(reading)

    alert = None
    result = check_thresholds(sensor, value)
    if result:
        alert_type, message = result
        alert = await session.scalar(
            select(Alert).where(
                Alert.sensor_id == sensor.id,
                Alert.type == alert_type,
                Alert.acknowledged.is_(False),
            )
        )
        if alert is None:
            alert = Alert(sensor_id=sensor.id, timestamp=ts, type=alert_type, message=message)
            session.add(alert)

    await session.commit()
    return reading, alert


async def list_parcels(session: AsyncSession) -> list[Parcel]:
    """Todas las parcelas ordenadas por id."""
    return list((await session.scalars(select(Parcel).order_by(Parcel.id))).all())


async def list_sensors(session: AsyncSession, parcel_id: int) -> list[Sensor]:
    """Sensores de una parcela."""
    query = select(Sensor).where(Sensor.parcel_id == parcel_id).order_by(Sensor.id)
    return list((await session.scalars(query)).all())


async def history(
    session: AsyncSession,
    sensor_id: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 100,
) -> list[SensorData]:
    """Últimas `limit` lecturas de un sensor (ordenadas de antigua a reciente)."""
    query = select(SensorData).where(SensorData.sensor_id == sensor_id)
    if date_from:
        query = query.where(SensorData.timestamp >= to_utc_naive(date_from))
    if date_to:
        query = query.where(SensorData.timestamp <= to_utc_naive(date_to))
    query = query.order_by(SensorData.timestamp.desc()).limit(limit)
    rows = list((await session.scalars(query)).all())
    rows.reverse()
    return rows


async def last_readings(session: AsyncSession, parcel_id: int | None = None) -> list[dict]:
    """Último valor de cada sensor (de una parcela o de todas)."""
    latest = (
        select(SensorData.sensor_id, func.max(SensorData.timestamp).label("ts"))
        .group_by(SensorData.sensor_id)
        .subquery()
    )
    query = (
        select(Sensor, SensorData)
        .join(latest, latest.c.sensor_id == Sensor.id, isouter=True)
        .join(
            SensorData,
            (SensorData.sensor_id == latest.c.sensor_id) & (SensorData.timestamp == latest.c.ts),
            isouter=True,
        )
        .order_by(Sensor.id)
    )
    if parcel_id is not None:
        query = query.where(Sensor.parcel_id == parcel_id)

    result = []
    seen = set()
    for sensor, data in (await session.execute(query)).all():
        if sensor.id in seen:  # por si hay dos lecturas con el mismo timestamp
            continue
        seen.add(sensor.id)
        status = "sin_datos"
        if data is not None:
            status = "alerta" if check_thresholds(sensor, data.value) else "ok"
        result.append(
            {
                "sensor_id": sensor.id,
                "parcel_id": sensor.parcel_id,
                "type": sensor.type,
                "unit": sensor.unit,
                "description": sensor.description,
                "value": data.value if data else None,
                "timestamp": iso(data.timestamp) if data else None,
                "threshold_low": sensor.threshold_low,
                "threshold_high": sensor.threshold_high,
                "status": status,
            }
        )
    return result


async def pending_alerts(
    session: AsyncSession, parcel_id: int | None = None, limit: int = 20
) -> list[Alert]:
    """Alertas sin revisar, las más recientes primero."""
    query = select(Alert).where(Alert.acknowledged.is_(False))
    if parcel_id is not None:
        query = query.join(Sensor, Sensor.id == Alert.sensor_id).where(
            Sensor.parcel_id == parcel_id
        )
    query = query.order_by(Alert.timestamp.desc()).limit(limit)
    return list((await session.scalars(query)).all())


async def acknowledge_alert(session: AsyncSession, alert_id: int) -> bool:
    """Marca una alerta como revisada. Devuelve False si no existe."""
    alert = await session.get(Alert, alert_id)
    if alert is None:
        return False
    alert.acknowledged = True
    await session.commit()
    return True


async def update_thresholds(
    session: AsyncSession, sensor_id: str, low: float | None, high: float | None
) -> Sensor | None:
    """Cambia los umbrales de alerta de un sensor. Devuelve None si no existe."""
    if low is not None and high is not None and low >= high:
        raise ValueError("El mínimo tiene que ser menor que el máximo")
    sensor = await session.get(Sensor, sensor_id)
    if sensor is None:
        return None
    sensor.threshold_low = low
    sensor.threshold_high = high
    await session.commit()
    return sensor


# ---------- Campos (parcelas) dibujados en el mapa ----------


def parcel_to_dict(parcel: Parcel) -> dict:
    """Parcela en formato JSON (la geometría como objeto GeoJSON)."""
    return {
        "id": parcel.id,
        "name": parcel.name,
        "location": parcel.location,
        "crop": parcel.crop,
        "area_ha": parcel.area_ha,
        "geometry": json.loads(parcel.geometry) if parcel.geometry else None,
    }


async def create_parcel(
    session: AsyncSession, name: str, geometry: dict, crop: str = "", location: str = ""
) -> Parcel:
    """Crea un campo a partir del polígono dibujado. Lanza ValueError si los datos no valen."""
    name = name.strip()
    if not name:
        raise ValueError("El campo necesita un nombre")
    polygon = geo.validate_polygon(geometry)
    parcel = Parcel(
        name=name,
        crop=crop.strip(),
        location=location.strip(),
        geometry=json.dumps(polygon),
        area_ha=geo.area_ha(polygon),
    )
    session.add(parcel)
    await session.commit()
    return parcel


async def update_parcel(
    session: AsyncSession,
    parcel_id: int,
    name: str | None = None,
    crop: str | None = None,
    location: str | None = None,
    geometry: dict | None = None,
) -> Parcel | None:
    """Cambia los datos o el contorno de un campo. None si no existe."""
    parcel = await session.get(Parcel, parcel_id)
    if parcel is None:
        return None
    if name is not None:
        if not name.strip():
            raise ValueError("El campo necesita un nombre")
        parcel.name = name.strip()
    if crop is not None:
        parcel.crop = crop.strip()
    if location is not None:
        parcel.location = location.strip()
    if geometry is not None:
        polygon = geo.validate_polygon(geometry)
        parcel.geometry = json.dumps(polygon)
        parcel.area_ha = geo.area_ha(polygon)
    await session.commit()
    return parcel


async def delete_parcel(session: AsyncSession, parcel_id: int) -> bool:
    """Borra un campo. Por seguridad no deja borrar campos que tienen sensores."""
    parcel = await session.get(Parcel, parcel_id)
    if parcel is None:
        return False
    n_sensors = await session.scalar(
        select(func.count()).select_from(Sensor).where(Sensor.parcel_id == parcel_id)
    )
    if n_sensors:
        raise ValueError(
            f"«{parcel.name}» tiene {n_sensors} sensores. Quita los sensores antes de borrarlo."
        )
    await session.delete(parcel)
    await session.commit()
    return True


async def parcels_overview(session: AsyncSession) -> list[dict]:
    """Todas las parcelas con su nº de sensores y su estado (ok / alerta / sin_sensores)."""
    readings = await last_readings(session)
    result = []
    for parcel in await list_parcels(session):
        mine = [r for r in readings if r["parcel_id"] == parcel.id]
        if not mine:
            status = "sin_sensores"
        elif any(r["status"] == "alerta" for r in mine):
            status = "alerta"
        else:
            status = "ok"
        result.append({**parcel_to_dict(parcel), "n_sensors": len(mine), "status": status})
    return result
