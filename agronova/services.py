# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Lógica de negocio compartida por la API y por la interfaz.

Aquí está todo lo que lee o escribe en la base de datos, para que
la API (api.py) y las páginas (state.py) no repitan código.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

from sqlalchemy import Integer, cast, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import agronomia, auth, geo
from .models import Alert, Crop, FieldTask, Parcel, Planting, Sensor, SensorData, User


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


class Punto(NamedTuple):
    """Media de las lecturas de un sensor en un tramo de tiempo."""

    timestamp: datetime
    value: float


async def series(
    session: AsyncSession,
    sensor_id: str,
    date_from: datetime,
    bucket_seconds: int = 900,
    date_to: datetime | None = None,
) -> list[Punto]:
    """Lecturas desde `date_from` agrupadas en tramos (por defecto de 15 min), con su media.

    Así da igual que el simulador envíe una lectura cada 5 segundos o cada 15 minutos: 24 horas
    son siempre ~96 puntos, y las gráficas y los cálculos cubren de verdad todo el periodo.
    """
    segundos = cast(func.strftime("%s", SensorData.timestamp), Integer)
    tramo = segundos // bucket_seconds
    query = (
        select(func.min(SensorData.timestamp), func.avg(SensorData.value))
        .where(SensorData.sensor_id == sensor_id, SensorData.timestamp >= to_utc_naive(date_from))
        .group_by(tramo)
        .order_by(tramo)
    )
    if date_to:
        query = query.where(SensorData.timestamp <= to_utc_naive(date_to))
    return [Punto(ts, float(v)) for ts, v in (await session.execute(query)).all()]


# Hora peninsular aproximada (la misma que usa el panel)
HORA_LOCAL = timedelta(hours=1)
CSV_MAX_FILAS = 100_000


async def readings_csv(
    session: AsyncSession, parcel_id: int, date_from: datetime, date_to: datetime
) -> tuple[str, int]:
    """Lecturas de todos los sensores de un campo entre dos fechas, en CSV.

    Va separado por punto y coma, con coma decimal y con BOM, que es como lo abre bien el Excel
    en español. Devuelve el texto y cuántas lecturas lleva.
    """
    query = (
        select(SensorData, Sensor)
        .join(Sensor, Sensor.id == SensorData.sensor_id)
        .where(
            Sensor.parcel_id == parcel_id,
            SensorData.timestamp >= to_utc_naive(date_from),
            SensorData.timestamp <= to_utc_naive(date_to),
        )
        .order_by(SensorData.timestamp, Sensor.id)
        .limit(CSV_MAX_FILAS)
    )
    salida = io.StringIO()
    salida.write("\ufeff")  # BOM: así el Excel reconoce las tildes
    w = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    w.writerow(["fecha_hora_utc", "fecha_hora_local", "sensor", "tipo", "descripcion", "valor", "unidad"])
    filas = 0
    for dato, sensor in (await session.execute(query)).all():
        w.writerow([
            iso(dato.timestamp),
            (dato.timestamp + HORA_LOCAL).strftime("%d/%m/%Y %H:%M:%S"),
            sensor.id,
            sensor.type,
            sensor.description or "",
            f"{dato.value:.2f}".replace(".", ","),
            sensor.unit,
        ])
        filas += 1
    return salida.getvalue(), filas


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


def _field_type_name(field_type: str | None) -> str:
    from .catalogo import TIPOS_CAMPO_NOMBRE

    return TIPOS_CAMPO_NOMBRE.get(field_type or "invernadero", "")


def parcel_to_dict(parcel: Parcel) -> dict:
    """Parcela en formato JSON (la geometría como objeto GeoJSON)."""
    return {
        "id": parcel.id,
        "name": parcel.name,
        "location": parcel.location,
        "crop": parcel.crop,
        "area_ha": parcel.area_ha,
        "field_type": parcel.field_type or "invernadero",
        "field_type_name": _field_type_name(parcel.field_type),
        "geometry": json.loads(parcel.geometry) if parcel.geometry else None,
    }


def _check_field_type(field_type: str) -> str:
    from .catalogo import TIPOS_CAMPO_NOMBRE

    if field_type not in TIPOS_CAMPO_NOMBRE:
        raise ValueError("Tipo de campo no válido")
    return field_type


async def create_parcel(
    session: AsyncSession, name: str, geometry: dict, crop: str = "", location: str = "",
    field_type: str = "invernadero",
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
        field_type=_check_field_type(field_type),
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
    field_type: str | None = None,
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
    if field_type is not None:
        parcel.field_type = _check_field_type(field_type)
    if geometry is not None:
        polygon = geo.validate_polygon(geometry)
        parcel.geometry = json.dumps(polygon)
        parcel.area_ha = geo.area_ha(polygon)
    await session.commit()
    return parcel


FIELD_TASK_KINDS = ("Riego", "Abonado", "Cosecha", "Otra labor")


async def list_field_tasks(session: AsyncSession, parcel_id: int) -> list[FieldTask]:
    query = select(FieldTask).where(FieldTask.parcel_id == parcel_id).order_by(
        FieldTask.performed_on.desc(), FieldTask.id.desc()
    )
    return list(await session.scalars(query))


async def add_field_task(
    session: AsyncSession, parcel_id: int, kind: str, performed_on: str, notes: str
) -> None:
    if kind not in FIELD_TASK_KINDS:
        raise ValueError("Elige un tipo de labor.")
    try:
        day = date.fromisoformat(performed_on)
    except ValueError as exc:
        raise ValueError("Introduce una fecha válida.") from exc
    if day > (utcnow() + HORA_LOCAL).date():
        raise ValueError("La fecha no puede ser futura.")
    notes = notes.strip()
    if len(notes) > 500:
        raise ValueError("La observación admite hasta 500 caracteres.")
    if await session.get(Parcel, parcel_id) is None:
        raise ValueError("La parcela ya no está disponible.")
    session.add(FieldTask(parcel_id=parcel_id, kind=kind, performed_on=day, notes=notes))
    await session.commit()


async def delete_field_task(session: AsyncSession, parcel_id: int, task_id: int) -> bool:
    result = await session.execute(
        delete(FieldTask).where(FieldTask.id == task_id, FieldTask.parcel_id == parcel_id)
    )
    await session.commit()
    return result.rowcount == 1


async def confirm_parcel_shape(session: AsyncSession, parcel_id: int, before: dict, after: dict) -> bool:
    """Confirma solo si el contorno guardado sigue siendo el de la vista previa."""
    stored = await session.scalar(select(Parcel.geometry).where(Parcel.id == parcel_id))
    if not stored or json.loads(stored) != before:
        return False
    polygon = geo.validate_polygon(after)
    result = await session.execute(
        update(Parcel).where(Parcel.id == parcel_id, Parcel.geometry == stored)
        .values(geometry=json.dumps(polygon), area_ha=geo.area_ha(polygon))
    )
    await session.commit()
    return result.rowcount == 1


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
    for planting in (await session.scalars(select(Planting).where(Planting.parcel_id == parcel_id))).all():
        await session.delete(planting)  # lo plantado en ese campo se borra con él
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


# ---------- Consejos para cada tipo de alerta ----------

ADVICE = {
    ("temperatura", "LOW"): "Cierra ventanas y comprueba la calefacción antiheladas.",
    ("temperatura", "HIGH"): "Abre las ventanas cenitales o despliega la malla de sombreo.",
    ("humedad_suelo", "LOW"): "Revisa goteros y filtros, y adelanta el próximo riego.",
    ("humedad_suelo", "HIGH"): "Suelo encharcado: retrasa el riego y revisa el drenaje.",
    ("humedad_ambiental", "HIGH"): "Riesgo de botritis: ventila a primera hora y evita mojar las hojas.",
    ("humedad_ambiental", "LOW"): "Ambiente muy seco: valora la nebulización a mediodía.",
    ("luminosidad", "LOW"): "Poca luz: limpia el plástico o retira el blanqueo.",
    ("luminosidad", "HIGH"): "Exceso de luz: blanquea el plástico o usa malla de sombreo.",
    ("co2", "LOW"): "Falta CO₂ y la planta crece menos: ventila un rato a mediodía para renovar el aire.",
    ("co2", "HIGH"): "Aire cargado: ventila antes de entrar a trabajar y revisa la calefacción de gas.",
    ("temperatura_suelo", "LOW"): "Suelo frío: las raíces absorben mal. Riega en las horas de calor y valora el acolchado.",
    ("temperatura_suelo", "HIGH"): "Suelo muy caliente: riega más a menudo y blanquea o sombrea.",
    ("conductividad", "HIGH"): "Demasiadas sales: riega con más agua para lavarlas y revisa el abonado.",
    ("conductividad", "LOW"): "Faltan nutrientes: revisa el equipo de fertirrigación.",
    ("mojado_hoja", "HIGH"): "Hojas mojadas mucho rato: ventila y no riegues por encima. Riesgo de hongos.",
    ("viento", "HIGH"): "Viento fuerte: cierra las ventanas del lado del viento y revisa que el plástico esté bien sujeto.",
}


def advice_for(sensor_type: str, alert_type: str) -> str:
    """Qué hacer ante una alerta, en lenguaje de agricultor."""
    return ADVICE.get((sensor_type, alert_type), "Revisa el invernadero.")


async def recent_alerts(
    session: AsyncSession, parcel_id: int | None = None, limit: int = 30
) -> list[tuple[Alert, Sensor]]:
    """Alertas (pendientes y revisadas) con su sensor, las más recientes primero."""
    query = select(Alert, Sensor).join(Sensor, Sensor.id == Alert.sensor_id)
    if parcel_id is not None:
        query = query.where(Sensor.parcel_id == parcel_id)
    query = query.order_by(Alert.acknowledged, Alert.timestamp.desc()).limit(limit)
    return list((await session.execute(query)).all())


# ---------- Usuarios (gestión por el administrador) ----------

USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,30}$")
MIN_PASSWORD = 6


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"La contraseña necesita al menos {MIN_PASSWORD} caracteres")


async def list_users(session: AsyncSession) -> list[User]:
    return list((await session.scalars(select(User).order_by(User.username))).all())


async def create_user(
    session: AsyncSession, username: str, password: str, role: str, full_name: str = ""
) -> User:
    """Crea un usuario. Lanza ValueError si algún dato no vale."""
    username = username.strip().lower()
    if not USERNAME_RE.match(username):
        raise ValueError("El usuario debe tener de 3 a 30 letras minúsculas, números, '.', '_' o '-'")
    if role not in auth.ROLES:
        raise ValueError("Rol no válido")
    _check_password(password)
    if await session.scalar(select(User).where(User.username == username)):
        raise ValueError(f"Ya existe un usuario llamado «{username}»")
    user = User(username=username, password_hash=auth.hash_password(password), role=role,
                full_name=full_name.strip() or None)
    session.add(user)
    await session.commit()
    return user


async def _admins(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(User).where(User.role == "admin"))


async def update_user(
    session: AsyncSession, user_id: int, role: str | None = None, full_name: str | None = None
) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise ValueError("Usuario no encontrado")
    if role is not None:
        if role not in auth.ROLES:
            raise ValueError("Rol no válido")
        if user.role == "admin" and role != "admin" and await _admins(session) <= 1:
            raise ValueError("Tiene que quedar al menos un administrador")
        user.role = role
    if full_name is not None:
        user.full_name = full_name.strip() or None
    await session.commit()
    return user


async def set_password(session: AsyncSession, user_id: int, new_password: str) -> None:
    _check_password(new_password)
    user = await session.get(User, user_id)
    if user is None:
        raise ValueError("Usuario no encontrado")
    user.password_hash = auth.hash_password(new_password)
    await session.commit()


async def change_own_password(
    session: AsyncSession, username: str, current: str, new_password: str
) -> None:
    """El propio usuario cambia su contraseña: tiene que saber la actual."""
    user = await auth.authenticate(session, username, current)
    if user is None:
        raise ValueError("La contraseña actual no es correcta")
    await set_password(session, user.id, new_password)


async def set_session_hours(session: AsyncSession, username: str, hours: int) -> int:
    """El propio usuario elige cuántas horas dura su sesión (una de auth.SESSION_OPTIONS)."""
    if hours not in auth.SESSION_OPTIONS:
        opciones = ", ".join(auth.SESSION_OPTIONS.values())
        raise ValueError(f"Duración no válida. Elige una de estas: {opciones}")
    user = await session.scalar(select(User).where(User.username == username))
    if user is None:
        raise ValueError("Usuario no encontrado")
    user.session_hours = hours
    await session.commit()
    return hours


async def delete_user(session: AsyncSession, user_id: int) -> None:
    user = await session.get(User, user_id)
    if user is None:
        raise ValueError("Usuario no encontrado")
    if user.role == "admin" and await _admins(session) <= 1:
        raise ValueError("No se puede borrar el último administrador")
    await _remove_avatar_file(user.avatar)
    await session.delete(user)
    await session.commit()


# ---------- Foto de perfil ----------

AVATAR_MAX_BYTES = 5 * 1024 * 1024
AVATAR_SIZE = 256


def avatar_dir():
    """Carpeta donde se guardan las fotos (uploaded_files/avatars, fuera de git)."""
    import reflex as rx

    folder = rx.get_upload_dir() / "avatars"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _square_jpeg(data: bytes) -> bytes:
    """Comprueba que es una imagen, la recorta en cuadrado y la reduce.

    Al volver a guardarla se pierden los metadatos (por ejemplo, la ubicación GPS
    que guardan las fotos del móvil).
    """
    import io

    from PIL import Image, ImageOps, UnidentifiedImageError

    if len(data) > AVATAR_MAX_BYTES:
        raise ValueError("La foto pesa demasiado: el máximo son 5 MB")
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)  # respeta la orientación del móvil
    except (UnidentifiedImageError, OSError) as e:
        raise ValueError("El archivo no es una imagen válida (usa JPG, PNG o WebP)") from e
    img = ImageOps.fit(img.convert("RGB"), (AVATAR_SIZE, AVATAR_SIZE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


async def set_avatar(session: AsyncSession, username: str, data: bytes) -> str:
    """Guarda la foto de perfil de un usuario. Devuelve el nombre del archivo."""
    import uuid

    user = await session.scalar(select(User).where(User.username == username))
    if user is None:
        raise ValueError("Usuario no encontrado")
    jpeg = _square_jpeg(data)
    name = f"avatars/{user.id}-{uuid.uuid4().hex[:10]}.jpg"  # nombre nuevo: evita la caché
    (avatar_dir().parent / name).write_bytes(jpeg)
    await _remove_avatar_file(user.avatar)
    user.avatar = name
    await session.commit()
    return name


async def remove_avatar(session: AsyncSession, username: str) -> None:
    user = await session.scalar(select(User).where(User.username == username))
    if user is None:
        return
    await _remove_avatar_file(user.avatar)
    user.avatar = None
    await session.commit()


async def _remove_avatar_file(name: str | None) -> None:
    if name and name.startswith("avatars/") and ".." not in name:
        path = avatar_dir().parent / name
        path.unlink(missing_ok=True)


# ---------- Cultivos y plantaciones ----------


def crop_image_url(crop: Crop) -> str:
    """URL de la foto de un cultivo ("" si no tiene: se usa el emoji)."""
    if not crop.image:
        return ""
    if crop.image.startswith("/"):
        return crop.image  # foto del catálogo, servida desde assets/
    import reflex as rx

    return f"{rx.config.get_config().api_url}/_upload/{crop.image}"  # foto subida


def crop_to_dict(crop: Crop) -> dict:
    return {
        "id": crop.id, "name": crop.name, "category": crop.category, "emoji": crop.emoji,
        "scientific_name": crop.scientific_name, "image": crop_image_url(crop),
        "custom": crop.custom,
    }


async def list_crops(session: AsyncSession, search: str = "", category: str = "") -> list[Crop]:
    """Cultivos del catálogo, con búsqueda por nombre (sin importar tildes) y categoría."""
    import unicodedata

    def plano(t: str) -> str:
        return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()

    crops = list((await session.scalars(select(Crop).order_by(Crop.name))).all())
    if category:
        crops = [c for c in crops if c.category == category]
    if search.strip():
        q = plano(search.strip())
        crops = [c for c in crops if q in plano(c.name) or q in plano(c.scientific_name)]
    return crops


async def create_crop(
    session: AsyncSession, name: str, category: str, username: str,
    emoji: str = "🌱", scientific_name: str = "", photo: bytes | None = None,
) -> Crop:
    """Crea un cultivo que no estaba en el catálogo. La foto es opcional."""
    import uuid

    from .catalogo import CATEGORIAS

    name = " ".join(name.strip().split())
    if len(name) < 2:
        raise ValueError("Escribe el nombre del cultivo")
    name = name[0].upper() + name[1:]
    if category not in CATEGORIAS:
        raise ValueError("Elige una categoría")
    existing = await session.scalar(select(Crop).where(func.lower(Crop.name) == name.lower()))
    if existing:
        raise ValueError(f"«{existing.name}» ya está en el catálogo")
    image = ""
    if photo:
        jpeg = _square_jpeg(photo)
        image = f"crops/{uuid.uuid4().hex[:12]}.jpg"
        folder = avatar_dir().parent / "crops"
        folder.mkdir(parents=True, exist_ok=True)
        (folder.parent / image).write_bytes(jpeg)
    crop = Crop(name=name, category=category, emoji=(emoji or "🌱")[:8],
                scientific_name=scientific_name.strip(), image=image, custom=True,
                created_by=username)
    session.add(crop)
    await session.commit()
    return crop


async def list_plantings(session: AsyncSession, parcel_id: int) -> list[tuple[Planting, Crop]]:
    query = (select(Planting, Crop).join(Crop, Crop.id == Planting.crop_id)
             .where(Planting.parcel_id == parcel_id).order_by(Planting.planted_on, Planting.id))
    return list((await session.execute(query)).all())


async def _sync_parcel_crop(session: AsyncSession, parcel_id: int) -> None:
    """Mantiene parcels.crop (texto) con los nombres de lo plantado, para la API y el mapa."""
    parcel = await session.get(Parcel, parcel_id)
    if parcel is not None:
        names = [c.name for _, c in await list_plantings(session, parcel_id)]
        parcel.crop = ", ".join(dict.fromkeys(names))


async def add_planting(
    session: AsyncSession, parcel_id: int, crop_id: int,
    planted_on: date | None = None, variety: str = "", notes: str = "",
) -> Planting:
    if await session.get(Parcel, parcel_id) is None:
        raise ValueError("Campo no encontrado")
    if await session.get(Crop, crop_id) is None:
        raise ValueError("Cultivo no encontrado")
    if planted_on and planted_on > date.today():
        raise ValueError("La fecha de siembra no puede ser futura")
    planting = Planting(parcel_id=parcel_id, crop_id=crop_id, planted_on=planted_on,
                        variety=variety.strip()[:80], notes=notes.strip()[:300])
    session.add(planting)
    await session.flush()
    await _sync_parcel_crop(session, parcel_id)
    await session.commit()
    return planting


async def remove_planting(session: AsyncSession, planting_id: int) -> None:
    planting = await session.get(Planting, planting_id)
    if planting is None:
        raise ValueError("Plantación no encontrada")
    parcel_id = planting.parcel_id
    await session.delete(planting)
    await session.flush()
    await _sync_parcel_crop(session, parcel_id)
    await session.commit()


# ---------- Sensores: alta, cambios y baja ----------

# Tipos de sensor: (nombre, unidad, prefijo del id, límites por defecto)
SENSOR_TYPES = {
    "temperatura": ("Temperatura", "ºC", "t", (5.0, 35.0)),
    "humedad_suelo": ("Humedad del suelo", "%", "hs", (18.0, 40.0)),
    "humedad_ambiental": ("Humedad ambiente", "%", "ha", (35.0, 95.0)),
    "luminosidad": ("Luminosidad", "lx", "l", (None, None)),
    "co2": ("CO₂", "ppm", "co", (300.0, 1500.0)),
    "temperatura_suelo": ("Temperatura del suelo", "ºC", "ts", (8.0, 30.0)),
    "conductividad": ("Conductividad (CE)", "dS/m", "ce", (1.0, 3.5)),
    "mojado_hoja": ("Mojado de hoja", "%", "mh", (None, None)),
    "viento": ("Viento", "km/h", "v", (None, 45.0)),
}


async def _next_sensor_id(session: AsyncSession, prefix: str) -> str:
    """Siguiente id libre con ese prefijo: t001, t002... (los de ejemplo ya usan 001 y 002)."""
    ids = (await session.scalars(select(Sensor.id).where(Sensor.id.like(f"{prefix}%")))).all()
    numbers = [int(i[len(prefix):]) for i in ids if i[len(prefix):].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


async def create_sensor(
    session: AsyncSession, parcel_id: int, sensor_type: str, description: str = "",
    low: float | None = None, high: float | None = None, use_defaults: bool = True,
) -> Sensor:
    """Da de alta un sensor en un campo. El id se genera solo (p. ej. «hs003»)."""
    if sensor_type not in SENSOR_TYPES:
        raise ValueError("Tipo de sensor no válido")
    if await session.get(Parcel, parcel_id) is None:
        raise ValueError("Campo no encontrado")
    name, unit, prefix, (def_low, def_high) = SENSOR_TYPES[sensor_type]
    if use_defaults and low is None and high is None:
        low, high = def_low, def_high
    if low is not None and high is not None and low >= high:
        raise ValueError("El mínimo tiene que ser menor que el máximo")
    sensor = Sensor(
        id=await _next_sensor_id(session, prefix), parcel_id=parcel_id, type=sensor_type, unit=unit,
        description=description.strip()[:200] or name, threshold_low=low, threshold_high=high,
    )
    session.add(sensor)
    await session.commit()
    return sensor


async def rename_sensor(session: AsyncSession, sensor_id: str, description: str) -> Sensor:
    sensor = await session.get(Sensor, sensor_id)
    if sensor is None:
        raise ValueError("Sensor no encontrado")
    if not description.strip():
        raise ValueError("Escribe un nombre para el sensor")
    sensor.description = description.strip()[:200]
    await session.commit()
    return sensor


async def delete_sensor(session: AsyncSession, sensor_id: str) -> None:
    """Borra un sensor con todas sus lecturas y alertas (no se puede deshacer)."""
    from sqlalchemy import delete

    sensor = await session.get(Sensor, sensor_id)
    if sensor is None:
        raise ValueError("Sensor no encontrado")
    await session.execute(delete(SensorData).where(SensorData.sensor_id == sensor_id))
    await session.execute(delete(Alert).where(Alert.sensor_id == sensor_id))
    await session.delete(sensor)
    await session.commit()


# ---------- Límites recomendados según lo plantado ----------


async def crop_limits(session: AsyncSession, parcel_id: int) -> dict:
    """Límites que conviene poner a los sensores de un campo según sus cultivos.

    Devuelve {"crops": [nombres], "limits": {tipo: (mín, máx)}, "conflicts": [tipos]}.
    """
    rows = await list_plantings(session, parcel_id)
    cultivos = list(dict.fromkeys((c.name, c.category) for _, c in rows))
    limites, conflictos = agronomia.combinar(cultivos)
    return {"crops": [n for n, _ in cultivos], "limits": limites, "conflicts": conflictos}


async def apply_crop_limits(session: AsyncSession, parcel_id: int) -> list[Sensor]:
    """Pone a los sensores del campo los límites recomendados para lo plantado.

    Devuelve los sensores que han cambiado. Si no hay cultivos, no cambia nada.
    """
    if await session.get(Parcel, parcel_id) is None:
        raise ValueError("Campo no encontrado")
    limites = (await crop_limits(session, parcel_id))["limits"]
    cambiados = []
    for sensor in await list_sensors(session, parcel_id):
        if sensor.type in limites:
            bajo, alto = limites[sensor.type]
            if (sensor.threshold_low, sensor.threshold_high) != (bajo, alto):
                sensor.threshold_low, sensor.threshold_high = bajo, alto
                cambiados.append(sensor)
    await session.commit()
    return cambiados


# ---------- Riesgo de enfermedades ----------

TRAMO_RIESGO = 900  # segundos: se mira la media de cada cuarto de hora


async def disease_risk(session: AsyncSession, parcel_id: int, hours: int = 24) -> dict:
    """Riesgo de botritis, mildiu y oídio en un campo según sus últimas `hours` horas.

    Necesita un sensor de temperatura y otro de humedad ambiente en el campo. Devuelve
    {"available": bool, "hours": horas con datos, "risks": [...]} (ver agronomia.riesgo_enfermedades).
    """
    sensores = {s.type: s for s in await list_sensors(session, parcel_id)}
    temp, hum = sensores.get("temperatura"), sensores.get("humedad_ambiental")
    if temp is None or hum is None:
        return {"available": False, "hours": 0.0, "risks": [], "leaf_wetness": False}
    desde = utcnow() - timedelta(hours=hours)

    def por_tramo(puntos: list[Punto]) -> dict[int, float]:
        return {int(p.timestamp.timestamp()) // TRAMO_RIESGO: p.value for p in puntos}

    t = por_tramo(await series(session, temp.id, desde, TRAMO_RIESGO))
    h = por_tramo(await series(session, hum.id, desde, TRAMO_RIESGO))
    # Con sensor de mojado de hoja el cálculo es más fino (ver agronomia.humedad_efectiva)
    hoja = sensores.get("mojado_hoja")
    m = por_tramo(await series(session, hoja.id, desde, TRAMO_RIESGO)) if hoja else {}
    pares = [(t[k], agronomia.humedad_efectiva(h[k], m.get(k))) for k in sorted(t.keys() & h.keys())]
    cultivos = [c.name for _, c in await list_plantings(session, parcel_id)]
    horas_tramo = TRAMO_RIESGO / 3600
    return {
        "available": bool(pares),
        "hours": len(pares) * horas_tramo,
        "leaf_wetness": hoja is not None,
        "risks": agronomia.riesgo_enfermedades(pares, horas_tramo, list(dict.fromkeys(cultivos))),
    }
