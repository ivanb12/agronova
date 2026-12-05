# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""API REST de Agronova.

Se monta dentro de la app de Reflex (ver `api_transformer` en agronova.py),
así que funciona en el mismo puerto que el backend de Reflex (8000).
Documentación interactiva: http://localhost:8000/docs

Seguridad:
- Enviar y leer datos de sensores es abierto (los sensores no inician sesión).
- Marcar alertas y cambiar umbrales necesita un token: se obtiene con
  POST /api/auth/login y se envía en la cabecera ``Authorization: Bearer <token>``.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field

from . import auth, services
from .db import Session
from .models import Parcel, Sensor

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


class LoginIn(BaseModel):
    username: str
    password: str


class SessionIn(BaseModel):
    """Cuántas horas dura la sesión del usuario (1, 4, 8, 12, 24, 168 o 720)."""

    hours: int = Field(examples=[12])


class ThresholdsIn(BaseModel):
    """Umbrales de un sensor. null = sin ese límite."""

    threshold_low: float | None = None
    threshold_high: float | None = None


class ParcelIn(BaseModel):
    """Datos de un campo. En PUT solo se cambian los campos que se envían."""

    name: str | None = Field(default=None, examples=["Bancal del río"])
    crop: str | None = Field(default=None, examples=["Aguacate"])
    location: str | None = Field(default=None, examples=["Motril (Granada)"])
    field_type: str | None = Field(
        default=None, examples=["invernadero"],
        description="invernadero, tunel, malla, aire_libre_regadio, aire_libre_secano o vivero",
    )
    geometry: dict | None = Field(
        default=None,
        description="Polígono GeoJSON con coordenadas [longitud, latitud]",
        examples=[{"type": "Polygon", "coordinates": [[[-3.50, 36.73], [-3.49, 36.73],
                                                       [-3.49, 36.74], [-3.50, 36.73]]]}],
    )


# ---------- Autenticación ----------


def current_user(authorization: str | None = Header(default=None)) -> dict:
    """Lee el token de la cabecera Authorization. Responde 401 si falta o no es válido."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Falta el token (cabecera Authorization: Bearer ...)")
    data = auth.read_token(authorization[7:].strip())
    if data is None:
        raise HTTPException(401, "Token no válido o caducado")
    return data


def require_tecnico(user: dict = Depends(current_user)) -> dict:
    """Solo deja pasar a técnicos y administradores."""
    if user.get("role") not in auth.TECH_ROLES:
        raise HTTPException(403, "Solo un técnico puede hacer esto")
    return user


@api.post("/api/auth/login")
async def login(data: LoginIn):
    """Devuelve un token para usar en los endpoints protegidos."""
    async with Session() as session:
        user = await auth.authenticate(session, data.username, data.password)
    if user is None:
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    return {
        "token": auth.create_token(user),
        "token_type": "bearer",
        "username": user.username,
        "role": user.role,
        "expires_in": auth.session_hours(user) * 3600,
    }


@api.put("/api/auth/session")
async def set_session(data: SessionIn, user: dict = Depends(current_user)):
    """Cambia cuánto dura tu sesión. Se aplica a los próximos tokens y a la web."""
    async with Session() as session:
        try:
            hours = await services.set_session_hours(session, user["sub"], data.hours)
        except ValueError as e:
            raise HTTPException(422, str(e))
    return {"username": user["sub"], "session_hours": hours, "label": auth.SESSION_OPTIONS[hours]}


# ---------- Endpoints ----------


@api.get("/api/parcels")
async def get_parcels():
    """Lista de parcelas con su contorno (GeoJSON), superficie, nº de sensores y estado."""
    async with Session() as session:
        return await services.parcels_overview(session)


@api.post("/api/parcels", status_code=201)
async def post_parcel(data: ParcelIn, user: dict = Depends(current_user)):
    """Crea un campo nuevo a partir de su contorno (requiere sesión)."""
    if data.geometry is None:
        raise HTTPException(400, "Falta la geometría del campo")
    async with Session() as session:
        try:
            parcel = await services.create_parcel(
                session, data.name or "", data.geometry, data.crop or "", data.location or "",
                data.field_type or "invernadero",
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return services.parcel_to_dict(parcel)


@api.put("/api/parcels/{parcel_id}")
async def put_parcel(parcel_id: int, data: ParcelIn, user: dict = Depends(current_user)):
    """Cambia nombre, cultivo, ubicación o contorno de un campo (requiere sesión)."""
    async with Session() as session:
        try:
            parcel = await services.update_parcel(
                session, parcel_id, data.name, data.crop, data.location, data.geometry,
                data.field_type,
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        if parcel is None:
            raise HTTPException(404, "Campo no encontrado")
        return services.parcel_to_dict(parcel)


@api.delete("/api/parcels/{parcel_id}")
async def delete_parcel(parcel_id: int, user: dict = Depends(current_user)):
    """Borra un campo sin sensores (requiere sesión)."""
    async with Session() as session:
        try:
            if not await services.delete_parcel(session, parcel_id):
                raise HTTPException(404, "Campo no encontrado")
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return {"ok": True}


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


@api.get("/api/parcels/{parcel_id}/data.csv")
async def get_parcel_csv(
    parcel_id: int,
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
):
    """Lecturas de todos los sensores de un campo en CSV (por defecto, los últimos 7 días).

    Separado por punto y coma y con coma decimal, para abrirlo directamente en Excel o LibreOffice.
    """
    fin = services.to_utc_naive(date_to) if date_to else services.utcnow()
    inicio = services.to_utc_naive(date_from) if date_from else fin - timedelta(days=7)
    if inicio > fin:
        raise HTTPException(422, "'from' es posterior a 'to'")
    async with Session() as session:
        if await session.get(Parcel, parcel_id) is None:
            raise HTTPException(404, f"Campo {parcel_id} no existe")
        texto, _ = await services.readings_csv(session, parcel_id, inicio, fin)
    nombre = f"agronova-campo{parcel_id}-{inicio:%Y%m%d}-{fin:%Y%m%d}.csv"
    return Response(texto.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@api.get("/api/dashboard")
async def get_dashboard(parcel_id: int | None = None):
    """Resumen: último valor de cada sensor y alertas pendientes (con consejo)."""
    async with Session() as session:
        alerts = await services.recent_alerts(session, parcel_id)
        return {
            "sensors": await services.last_readings(session, parcel_id),
            "alerts": [
                {
                    "id": a.id,
                    "sensor_id": a.sensor_id,
                    "timestamp": services.iso(a.timestamp),
                    "type": a.type,
                    "message": a.message,
                    "advice": services.advice_for(s.type, a.type),
                }
                for a, s in alerts
                if not a.acknowledged
            ],
        }


@api.put("/api/sensors/{sensor_id}/thresholds")
async def put_thresholds(sensor_id: str, data: ThresholdsIn, user: dict = Depends(require_tecnico)):
    """Cambia los umbrales de alerta de un sensor (solo técnico)."""
    async with Session() as session:
        try:
            sensor = await services.update_thresholds(
                session, sensor_id, data.threshold_low, data.threshold_high
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        if sensor is None:
            raise HTTPException(404, f"Sensor '{sensor_id}' no existe")
        return {"id": sensor.id, "threshold_low": sensor.threshold_low,
                "threshold_high": sensor.threshold_high}


@api.post("/api/alerts/{alert_id}/ack")
async def ack_alert(alert_id: int, user: dict = Depends(current_user)):
    """Marca una alerta como revisada (requiere sesión)."""
    async with Session() as session:
        if not await services.acknowledge_alert(session, alert_id):
            raise HTTPException(404, "Alerta no encontrada")
        return {"ok": True}


# ---------- Cultivos y plantaciones ----------


class CropIn(BaseModel):
    name: str = Field(examples=["Pitahaya amarilla"])
    category: str = Field(examples=["Subtropicales"])
    emoji: str = "🌱"
    scientific_name: str = ""


class PlantingIn(BaseModel):
    crop_id: int
    planted_on: date | None = Field(default=None, examples=["2026-10-15"])
    variety: str = ""
    notes: str = ""


@api.get("/api/crops")
async def get_crops(search: str = "", category: str = ""):
    """Catálogo de cultivos. Filtros opcionales: ?search=tom&category=Hortalizas de fruto"""
    async with Session() as session:
        return [services.crop_to_dict(c) for c in await services.list_crops(session, search, category)]


@api.post("/api/crops", status_code=201)
async def post_crop(data: CropIn, user: dict = Depends(current_user)):
    """Crea un cultivo que no está en el catálogo (requiere sesión)."""
    async with Session() as session:
        try:
            crop = await services.create_crop(session, data.name, data.category, user["sub"],
                                              data.emoji, data.scientific_name)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return services.crop_to_dict(crop)


@api.get("/api/parcels/{parcel_id}/plantings")
async def get_plantings(parcel_id: int):
    """Lo que está plantado en un campo."""
    async with Session() as session:
        return [
            {"id": p.id, "crop": services.crop_to_dict(c), "variety": p.variety, "notes": p.notes,
             "planted_on": p.planted_on.isoformat() if p.planted_on else None}
            for p, c in await services.list_plantings(session, parcel_id)
        ]


@api.post("/api/parcels/{parcel_id}/plantings", status_code=201)
async def post_planting(parcel_id: int, data: PlantingIn, user: dict = Depends(current_user)):
    """Añade un cultivo a un campo (requiere sesión)."""
    async with Session() as session:
        try:
            p = await services.add_planting(session, parcel_id, data.crop_id, data.planted_on,
                                            data.variety, data.notes)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"id": p.id}


@api.delete("/api/plantings/{planting_id}")
async def delete_planting(planting_id: int, user: dict = Depends(current_user)):
    """Quita un cultivo de un campo (requiere sesión)."""
    async with Session() as session:
        try:
            await services.remove_planting(session, planting_id)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}


# ---------- Alta y baja de sensores (técnico o administrador) ----------


class SensorIn(BaseModel):
    type: str = Field(examples=["humedad_suelo"],
                      description="temperatura, humedad_suelo, humedad_ambiental, luminosidad, co2, "
                                  "temperatura_suelo, conductividad, mojado_hoja o viento")
    description: str = Field(default="", examples=["Humedad suelo sector 2"])
    threshold_low: float | None = None
    threshold_high: float | None = None


class SensorNameIn(BaseModel):
    description: str


@api.post("/api/parcels/{parcel_id}/sensors", status_code=201)
async def post_sensor(parcel_id: int, data: SensorIn, user: dict = Depends(require_tecnico)):
    """Da de alta un sensor en un campo. Sin límites se usan los típicos de ese tipo."""
    async with Session() as session:
        try:
            sensor = await services.create_sensor(
                session, parcel_id, data.type, data.description, data.threshold_low, data.threshold_high
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"id": sensor.id, "type": sensor.type, "unit": sensor.unit,
                "description": sensor.description, "threshold_low": sensor.threshold_low,
                "threshold_high": sensor.threshold_high}


@api.put("/api/sensors/{sensor_id}")
async def put_sensor(sensor_id: str, data: SensorNameIn, user: dict = Depends(require_tecnico)):
    """Cambia el nombre de un sensor."""
    async with Session() as session:
        try:
            sensor = await services.rename_sensor(session, sensor_id, data.description)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"id": sensor.id, "description": sensor.description}


@api.delete("/api/sensors/{sensor_id}")
async def delete_sensor(sensor_id: str, user: dict = Depends(require_tecnico)):
    """Borra un sensor con sus lecturas y alertas."""
    async with Session() as session:
        try:
            await services.delete_sensor(session, sensor_id)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}


# ---------- Límites según el cultivo y riesgo de enfermedades ----------


async def _parcel_or_404(session, parcel_id: int) -> None:
    if await session.get(Parcel, parcel_id) is None:
        raise HTTPException(404, "Campo no encontrado")


@api.get("/api/parcels/{parcel_id}/crop-limits")
async def get_crop_limits(parcel_id: int):
    """Límites recomendados para los sensores del campo según lo que hay plantado."""
    async with Session() as session:
        await _parcel_or_404(session, parcel_id)
        rec = await services.crop_limits(session, parcel_id)
    return {
        "crops": rec["crops"],
        "limits": {t: {"low": lo, "high": hi} for t, (lo, hi) in rec["limits"].items()},
        "conflicts": rec["conflicts"],
    }


@api.post("/api/parcels/{parcel_id}/crop-limits/apply")
async def apply_crop_limits(parcel_id: int, user: dict = Depends(require_tecnico)):
    """Pone a los sensores del campo los límites recomendados para lo plantado (técnico)."""
    async with Session() as session:
        await _parcel_or_404(session, parcel_id)
        changed = await services.apply_crop_limits(session, parcel_id)
    return {"updated": [s.id for s in changed]}


@api.get("/api/parcels/{parcel_id}/disease-risk")
async def get_disease_risk(parcel_id: int, hours: int = Query(default=24, ge=1, le=168)):
    """Riesgo de botritis, mildiu y oídio según la temperatura y la humedad recientes."""
    async with Session() as session:
        await _parcel_or_404(session, parcel_id)
        return await services.disease_risk(session, parcel_id, hours)
