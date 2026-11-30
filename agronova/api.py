# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""API REST de Agronova.

Se monta dentro de la app de Reflex (ver `api_transformer` en agronova.py),
así que funciona en el mismo puerto que el backend de Reflex (8000).
Documentación interactiva: http://localhost:8000/docs
"""

from __future__ import annotations

from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from . import services
from .db import Session
from .models import Sensor

api = FastAPI(
    title="Agronova API",
    description="Recepción y consulta de datos de sensores agrícolas.",
    version="0.1.0",
)


# ---------- Esquemas JSON ----------


class ReadingIn(BaseModel):
    """JSON que envía un sensor (o el simulador)."""

    value: float = Field(examples=[23.7])
    timestamp: datetime | None = Field(
        default=None,
        description="ISO 8601. Si no se envía se usa la hora del servidor.",
        examples=["2026-12-01T12:34:56Z"],
    )
    # Campos opcionales que se aceptan para ser compatibles con el formato del reto.
    sensor_id: str | None = None
    type: str | None = None
    unit: str | None = None


class ReadingOut(BaseModel):
    """Formato de lectura del reto: sensor_id, timestamp, type, value, unit."""

    sensor_id: str
    timestamp: str
    type: str
    value: float
    unit: str


# ---------- Endpoints ----------


@api.get("/api/parcels")
async def get_parcels():
    """Lista de parcelas."""
    async with Session() as session:
        parcels = await services.list_parcels(session)
        return [
            {"id": p.id, "name": p.name, "location": p.location, "crop": p.crop}
            for p in parcels
        ]


@api.get("/api/parcels/{parcel_id}/sensors")
async def get_parcel_sensors(parcel_id: int):
    """Sensores de una parcela."""
    async with Session() as session:
        sensors = await services.list_sensors(session, parcel_id)
        return [
            {
                "id": s.id,
                "type": s.type,
                "unit": s.unit,
                "description": s.description,
                "threshold_low": s.threshold_low,
                "threshold_high": s.threshold_high,
            }
            for s in sensors
        ]


@api.post("/api/sensors/{sensor_id}/data", status_code=201)
async def post_sensor_data(sensor_id: str, reading: ReadingIn):
    """Recibe una lectura de un sensor y la guarda en la base de datos."""
    if reading.sensor_id and reading.sensor_id != sensor_id:
        raise HTTPException(400, "El sensor_id del JSON no coincide con el de la URL")

    async with Session() as session:
        sensor = await session.get(Sensor, sensor_id)
        if sensor is None:
            raise HTTPException(404, f"Sensor '{sensor_id}' no existe")
        data, alert = await services.save_reading(
            session,
            sensor,
            reading.value,
            reading.timestamp,
            raw=reading.model_dump(mode="json", exclude_none=True),
        )
        return {
            "ok": True,
            "reading": ReadingOut(
                sensor_id=sensor.id,
                timestamp=services.iso(data.timestamp),
                type=sensor.type,
                value=data.value,
                unit=sensor.unit,
            ),
            "alert": {"type": alert.type, "message": alert.message} if alert else None,
        }


@api.get("/api/sensors/{sensor_id}/data", response_model=list[ReadingOut])
async def get_sensor_data(
    sensor_id: str,
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=100, ge=1, le=5000),
):
    """Histórico de un sensor. Filtros opcionales: ?from=&to=&limit="""
    async with Session() as session:
        sensor = await session.get(Sensor, sensor_id)
        if sensor is None:
            raise HTTPException(404, f"Sensor '{sensor_id}' no existe")
        rows = await services.history(session, sensor_id, date_from, date_to, limit)
        return [
            ReadingOut(
                sensor_id=sensor.id,
                timestamp=services.iso(r.timestamp),
                type=sensor.type,
                value=r.value,
                unit=sensor.unit,
            )
            for r in rows
        ]


@api.get("/api/dashboard")
async def get_dashboard(parcel_id: int | None = None):
    """Resumen: último valor de cada sensor y alertas pendientes."""
    async with Session() as session:
        alerts = await services.pending_alerts(session, parcel_id)
        return {
            "sensors": await services.last_readings(session, parcel_id),
            "alerts": [
                {
                    "id": a.id,
                    "sensor_id": a.sensor_id,
                    "timestamp": services.iso(a.timestamp),
                    "type": a.type,
                    "message": a.message,
                }
                for a in alerts
            ],
        }


@api.post("/api/alerts/{alert_id}/ack")
async def ack_alert(alert_id: int):
    """Marca una alerta como revisada."""
    async with Session() as session:
        if not await services.acknowledge_alert(session, alert_id):
            raise HTTPException(404, "Alerta no encontrada")
        return {"ok": True}
