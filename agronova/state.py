# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Estado de la interfaz: lo que ve el usuario y cómo se actualiza."""

from __future__ import annotations

import dataclasses
import math
import re
import time
from uuid import uuid4
from typing import Any
from datetime import datetime, timedelta, timezone

import reflex as rx

from . import auth, catalogo, geo, services
from .db import Session

# Nombres legibles de cada tipo de sensor
TYPE_LABELS = {
    "temperatura": "Temperatura",
    "humedad_suelo": "Humedad del suelo",
    "humedad_ambiental": "Humedad ambiente",
    "luminosidad": "Luminosidad",
    "co2": "CO₂",
    "temperatura_suelo": "Temp. del suelo",  # corto para que quepa en la tarjeta del móvil
    "conductividad": "Conductividad (CE)",
    "mojado_hoja": "Mojado de hoja",
    "viento": "Viento",
}

# Orden de las tarjetas: primero lo básico (aire, suelo, luz) y luego lo demás
TYPE_ORDER = ["temperatura", "humedad_ambiental", "humedad_suelo", "luminosidad",
              "temperatura_suelo", "co2", "conductividad", "mojado_hoja", "viento"]

# Tipos con nombre masculino («CO₂ alto», «viento alto»); el resto, femenino
MASCULINE = {"co2", "mojado_hoja", "viento"}

RANGES = {"6 h": 6, "24 h": 24, "48 h": 48, "7 d": 168}
# Opción del selector para elegir el periodo con dos fechas
CUSTOM_RANGE = "Fechas"


# Escala de la barra de cada tipo de sensor (mínimo, máximo que se dibuja)
SCALES = {
    "temperatura": (-5.0, 45.0),
    "humedad_ambiental": (0.0, 100.0),
    "humedad_suelo": (0.0, 60.0),
    "luminosidad": (0.0, 70000.0),
    "co2": (200.0, 1600.0),
    "temperatura_suelo": (0.0, 40.0),
    "conductividad": (0.0, 5.0),
    "mojado_hoja": (0.0, 100.0),
    "viento": (0.0, 80.0),
}

# Color de cada tipo de sensor en las gráficas (variables CSS de assets/agronova.css)
TYPE_COLORS = {
    "temperatura": "var(--nv-temp)",
    "humedad_ambiental": "var(--nv-aire)",
    "humedad_suelo": "var(--nv-suelo)",
    "luminosidad": "var(--nv-luz)",
    "co2": "var(--nv-co2)",
    "temperatura_suelo": "var(--nv-tierra)",
    "conductividad": "var(--nv-sales)",
    "mojado_hoja": "var(--nv-hoja)",
    "viento": "var(--nv-viento)",
}


@dataclasses.dataclass
class SensorCard:
    """Tarjeta con el último valor de un sensor."""

    sensor_id: str
    type: str
    label: str
    unit: str
    value: str
    updated: str
    range_text: str
    status: str  # ok | alerta | sin_datos
    threshold_low: str = ""  # texto para el formulario de umbrales ("" = sin umbral)
    threshold_high: str = ""
    direction: str = "ok"  # ok | alto | bajo | sin_datos (para colorear)
    trend: str = "flat"  # up | down | flat (comparado con hace 1 hora)
    delta: str = ""  # "+0,4 ºC en 1 h"
    spark: list[dict[str, float]] = dataclasses.field(default_factory=list)  # últimas 24 h
    pos: float = 0.0  # posición del valor en la barra (0-100 %)
    band_lo: float = 0.0  # zona correcta en la barra (0-100 %)
    band_hi: float = 100.0
    color: str = "var(--nv-marca)"
    color_soft: str = "var(--nv-marca-suave)"
    min24: str = "—"  # resumen de las últimas 24 h
    avg24: str = "—"
    max24: str = "—"


@dataclasses.dataclass
class AlertItem:
    """Alerta mostrada en el panel."""

    id: int
    sensor_id: str
    type: str
    message: str
    when: str
    advice: str = ""
    sensor_label: str = ""
    sensor_type: str = ""
    direction: str = "alto"  # alto | bajo
    acknowledged: bool = False
    adjective: str = "alta"  # alta | baja | alto | bajo, según el nombre del sensor
    # Sacado del mensaje para mostrarlo grande: "49,2 %", "Mínimo 50 %", "0,8 % por debajo"
    place: str = ""
    value_text: str = ""
    limit_text: str = ""
    gap_text: str = ""
    ago: str = ""


def _pct(value: float, scale: tuple[float, float]) -> float:
    lo, hi = scale
    return round(max(0.0, min(100.0, (value - lo) / (hi - lo) * 100)), 1)


def _num(value: float, decimals: int = 1) -> str:
    """Número con coma decimal, como se escribe en España."""
    return f"{value:.{decimals}f}".replace(".", ",")


def _local_time(iso_text: str | None) -> str:
    """'2026-12-01T10:00:00Z' -> '01/12 11:00' (hora peninsular aprox.)."""
    if not iso_text:
        return "—"
    dt = datetime.fromisoformat(iso_text.replace("Z", "")) + timedelta(hours=1)
    return dt.strftime("%d/%m %H:%M")


# "Humedad interior: 49.2 % por debajo del mínimo (50.0 %)"
_ALERT_RE = re.compile(
    r"^(?P<place>.*): (?P<value>-?\d+(?:\.\d+)?) (?P<unit>\S+) por (?P<dir>debajo|encima) "
    r"del (?P<limit_name>mínimo|máximo) \((?P<limit>-?\d+(?:\.\d+)?) \S+\)$"
)


def _short(value: float) -> str:
    """50.0 -> '50', 49.25 -> '49,3', 1200 -> '1.200'."""
    if abs(value) >= 1000:
        return f"{value:,.0f}".replace(",", ".")
    if abs(value) >= 100:
        return f"{value:.0f}"
    texto = _num(value)
    return texto[:-2] if texto.endswith(",0") else texto


def _alert_parts(message: str) -> dict[str, str]:
    """Separa el mensaje de una alerta en sitio, valor, límite y cuánto se pasa.

    Si el mensaje no tiene la forma de siempre se devuelve vacío y el panel muestra el texto tal cual.
    """
    m = _ALERT_RE.match(message or "")
    if not m:
        return {}
    value, limit, unit = float(m["value"]), float(m["limit"]), m["unit"]
    gap = abs(value - limit)
    return {
        "place": m["place"],
        "value_text": f"{_short(value)} {unit}",
        "limit_text": f"{m['limit_name'].capitalize()} {_short(limit)} {unit}",
        "gap_text": f"{_short(gap)} {unit} por {m['dir']}",
    }


def _ago(moment: datetime, now: datetime) -> str:
    """Hace cuánto: 'hace 5 min', 'hace 3 h', 'ayer', 'hace 4 días'."""
    minutos = max(0, int((now - moment).total_seconds() // 60))
    if minutos < 1:
        return "ahora mismo"
    if minutos < 60:
        return f"hace {minutos} min"
    if minutos < 24 * 60:
        return f"hace {minutos // 60} h"
    dias = minutos // (24 * 60)
    return "ayer" if dias == 1 else f"hace {dias} días"


def custom_period(date_from: str, date_to: str, now: datetime) -> tuple[datetime, datetime] | str:
    """Fechas 'AAAA-MM-DD' (hora peninsular) -> (inicio, fin) en UTC, o el error a mostrar.

    Va del principio del primer día (00:00) al final del último (23:59:59), sin pasar de ahora.
    """
    try:
        desde = datetime.strptime(date_from, "%Y-%m-%d")
        hasta = datetime.strptime(date_to, "%Y-%m-%d")
    except ValueError:
        return "Elige las dos fechas."
    if desde > hasta:
        return "La fecha «desde» es posterior a «hasta»."
    inicio = desde - services.HORA_LOCAL
    fin = min(hasta + timedelta(days=1, seconds=-1) - services.HORA_LOCAL, now)
    if fin <= inicio:
        return "Ese periodo todavía no ha empezado."
    return inicio, fin


def _fmt(value: float | None) -> str:
    if value is None:
        return "—"
    if abs(value) >= 1000:
        return f"{value:,.0f}".replace(",", ".")
    return f"{value:.0f}" if abs(value) >= 100 else _num(value)


class AuthState(rx.State):
    """Sesión del usuario. Los estados de páginas privadas heredan de este."""

    username: str = ""
    role: str = ""
    full_name: str = ""
    avatar: str = ""  # archivo de la foto de perfil ("" = sin foto)
    login_error: str = ""
    # Duración de la sesión que eligió el usuario y momento en que caduca (segundos Unix)
    session_hours: int = auth.DEFAULT_SESSION_HOURS
    session_expires: float = 0.0
    expired_notice: str = ""  # aviso en la página de entrar cuando la sesión ha caducado

    def _clear_session(self):
        self.username = ""
        self.role = ""
        self.full_name = ""
        self.avatar = ""
        self.session_expires = 0.0

    def _session_ok(self) -> bool:
        """¿Hay sesión y no ha caducado? Si ha caducado, la cierra y deja un aviso."""
        if not self.username:
            return False
        if self.session_expires and time.time() > self.session_expires:
            self._clear_session()
            self.expired_notice = "Tu sesión ha caducado. Vuelve a entrar."
            return False
        return True

    @rx.var
    def logged_in(self) -> bool:
        return self.username != ""

    @rx.var
    def is_tecnico(self) -> bool:
        """Puede configurar sensores (técnico o administrador)."""
        return self.role in auth.TECH_ROLES

    @rx.var
    def is_admin(self) -> bool:
        return self.role == "admin"

    @rx.var
    def display_name(self) -> str:
        return self.full_name or self.username

    @rx.var
    def initials(self) -> str:
        parts = (self.full_name or self.username).split()
        return "".join(p[0] for p in parts[:2]).upper() if len(parts) > 1 else (self.username[:2].upper())

    @rx.var
    def role_label(self) -> str:
        return auth.ROLE_LABELS.get(self.role, self.role)

    @rx.event
    async def login(self, form_data: dict):
        """Comprueba usuario y contraseña del formulario de login."""
        async with Session() as session:
            user = await auth.authenticate(
                session, form_data.get("username", ""), form_data.get("password", "")
            )
        if user is None:
            self.login_error = "Usuario o contraseña incorrectos"
            return
        self.username = user.username
        self.role = user.role
        self.full_name = user.full_name or ""
        self.avatar = user.avatar or ""
        self.session_hours = auth.session_hours(user)
        self.session_expires = time.time() + self.session_hours * 3600
        self.login_error = ""
        self.expired_notice = ""
        return rx.redirect("/")

    @rx.event
    def logout(self):
        self._clear_session()
        self.expired_notice = ""
        return rx.redirect("/login")

    @rx.event
    def redirect_if_logged_in(self):
        """En la página de login: si ya hay sesión (y no ha caducado), ir al panel."""
        self.login_error = ""
        if self._session_ok():
            return rx.redirect("/")


class DashboardState(AuthState):
    """Datos del panel principal (solo con sesión iniciada)."""

    parcels: list[dict[str, str]] = []
    parcel_id: str = "1"
    cards: list[SensorCard] = []
    alerts: list[AlertItem] = []  # pendientes
    alert_history: list[AlertItem] = []  # ya revisadas (las últimas)
    selected_sensor: str = ""
    range_label: str = "24 h"
    # Periodo a medida (opción «Fechas»), como 'AAAA-MM-DD' (lo que da un <input type="date">)
    date_from: str = ""
    date_to: str = ""
    date_error: str = ""
    chart_data: list[dict[str, float | str]] = []
    last_update: str = ""
    # Lo plantado en el campo seleccionado
    plantings: list[dict[str, str]] = []

    async def _load_plantings(self):
        async with Session() as session:
            rows = await services.list_plantings(session, int(self.parcel_id))
        today = services.utcnow().date()
        self.plantings = [
            {
                "id": str(p.id), "name": c.name, "emoji": c.emoji,
                "image": services.crop_image_url(c), "variety": p.variety,
                "since": (f"Hace {(today - p.planted_on).days} días" if p.planted_on else "Sin fecha"),
                "date": p.planted_on.strftime("%d/%m/%Y") if p.planted_on else "",
            }
            for p, c in rows
        ]
        await self._load_crop_limits()

    @rx.event
    async def remove_planting(self, planting_id: str):
        if not self._session_ok():
            return
        async with Session() as session:
            await services.remove_planting(session, int(planting_id))
        await self._load_plantings()
        return rx.toast.success("Cultivo quitado del campo")

    @rx.event
    async def open_picker(self):
        """Abre el buscador de cultivos para añadir uno a este campo."""
        picker = await self.get_state(CropsState)
        picker.target_parcel = int(self.parcel_id)
        picker.target_name = self.parcel_name
        picker.picked = {}
        picker.picker_open = True
        await picker.load_crops()

    # Estado del invernadero (se deduce de los sensores)
    local_hour: float = 12.0
    irrigating: bool = False
    vents_open: bool = False
    is_day: bool = True

    @rx.var
    def parcel_location(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["location"]
        return ""

    @rx.var
    def parcel_field_type_key(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["field_type"]
        return "invernadero"

    @rx.var
    def parcel_field_type(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["field_type_name"]
        return ""

    @rx.var
    def parcel_crop(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["crop"]
        return ""

    @rx.var
    def parcel_zone(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["zone"]
        return ""

    @rx.var
    def summary(self) -> str:
        """Frase de estado general del invernadero."""
        n = len(self.alerts)
        if n == 0:
            return "Todo en orden"
        return "1 aviso sin revisar" if n == 1 else f"{n} avisos sin revisar"

    @rx.var
    def chart_color(self) -> str:
        c = self.selected_card
        return c.color if c else "var(--nv-marca)"

    # Zona correcta de la gráfica (recharts admite el número como texto)
    @rx.var
    def chart_low(self) -> str:
        c = self.selected_card
        return c.threshold_low if c and c.threshold_low else "-1000000"

    @rx.var
    def chart_high(self) -> str:
        c = self.selected_card
        return c.threshold_high if c and c.threshold_high else "1000000"

    @rx.var
    def chart_ticks(self) -> list[int]:
        """Marcas del eje vertical: abarcan los datos y los límites, para que se vea la franja."""
        valores = [float(p["valor"]) for p in self.chart_data]
        c = self.selected_card
        for limite in (c.threshold_low, c.threshold_high) if c else ():
            if limite:
                valores.append(float(limite))
        if not valores:
            return []
        bajo, alto = min(valores), max(valores)
        paso = next((p for p in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000,
                                 10000, 20000) if (alto - bajo) / p <= 6), 50000)
        inicio = int(math.floor(bajo / paso) * paso)
        fin = max(int(math.ceil(alto / paso) * paso), inicio + paso)
        return list(range(inicio, fin + 1, paso))

    @rx.var
    def chart_domain(self) -> list[int]:
        t = self.chart_ticks
        return [t[0], t[-1]] if t else [0, 1]

    @rx.var
    def has_thresholds(self) -> bool:
        c = self.selected_card
        return bool(c and (c.threshold_low or c.threshold_high))

    @rx.var
    def parcel_name(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return p["name"]
        return ""

    @rx.var
    def parcel_info(self) -> str:
        for p in self.parcels:
            if p["id"] == self.parcel_id:
                return f"{p['crop']} · {p['location']}"
        return ""

    @rx.var
    def selected_card(self) -> SensorCard | None:
        for c in self.cards:
            if c.sensor_id == self.selected_sensor:
                return c
        return None

    @rx.var
    def selected_label(self) -> str:
        c = self.selected_card
        return f"{c.label} ({c.unit})" if c else ""

    @rx.var
    def range_title(self) -> str:
        if self.range_label == CUSTOM_RANGE:
            if not (self.date_from and self.date_to):
                return "entre dos fechas"
            desde, hasta = (datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m/%Y")
                            for d in (self.date_from, self.date_to))
            return f"del {desde} al {hasta}" if desde != hasta else f"del {desde}"
        return {"6 h": "en las últimas 6 horas", "24 h": "en las últimas 24 horas",
                "48 h": "en las últimas 48 horas", "7 d": "en los últimos 7 días"}.get(self.range_label, "")

    @rx.var
    def custom_range(self) -> bool:
        return self.range_label == CUSTOM_RANGE

    @rx.var
    def today(self) -> str:
        """Hoy (hora peninsular), para no dejar elegir fechas futuras."""
        return (services.utcnow() + services.HORA_LOCAL).strftime("%Y-%m-%d")

    def _period(self) -> tuple[datetime, datetime] | None:
        """Inicio y fin (UTC) del periodo elegido. None si las fechas no valen."""
        now = services.utcnow()
        if self.range_label != CUSTOM_RANGE:
            return now - timedelta(hours=RANGES.get(self.range_label, 24)), now
        periodo = custom_period(self.date_from, self.date_to, now)
        if isinstance(periodo, str):
            self.date_error = periodo
            return None
        self.date_error = ""
        return periodo

    @rx.event
    async def load(self):
        """Carga inicial de la página. Sin sesión, manda al login."""
        if not self._session_ok():
            return rx.redirect("/login")
        async with Session() as session:
            parcels = await services.list_parcels(session)
        self.parcels = [
            {"id": str(p.id), "name": p.name, "crop": p.crop, "location": p.location,
             "zone": geo.zone_name(p.geometry), "status": "ok",
             "field_type": p.field_type or "invernadero",
             "field_type_name": catalogo.TIPOS_CAMPO_NOMBRE.get(p.field_type or "invernadero", "")}
            for p in parcels
        ]
        await self.refresh()

    @rx.event
    async def refresh(self):
        """Vuelve a leer últimos valores, alertas y gráfica (se llama cada pocos segundos)."""
        if not self._session_ok():
            return
        pid = int(self.parcel_id)
        now = services.utcnow()
        async with Session() as session:
            readings = await services.last_readings(session, pid)
            alerts = await services.recent_alerts(session, pid, limit=12)
            # Medias de cada cuarto de hora de las últimas 24 h (da igual cada cuánto lleguen datos)
            histories = {
                r["sensor_id"]: await services.series(session, r["sensor_id"], now - timedelta(hours=24))
                for r in readings
            }
            risk = await services.disease_risk(session, pid)
        self._set_risk(risk)

        orden = {t: i for i, t in enumerate(TYPE_ORDER)}
        readings = sorted(readings, key=lambda r: (orden.get(r["type"], len(orden)), r["sensor_id"]))
        self.cards = [self._card(r, histories.get(r["sensor_id"], [])) for r in readings]
        labels = {c.sensor_id: c.label for c in self.cards}
        items = [
            AlertItem(
                id=a.id,
                sensor_id=a.sensor_id,
                type=a.type,
                message=a.message,
                when=_local_time(services.iso(a.timestamp)),
                advice=services.advice_for(sensor.type, a.type),
                sensor_label=labels.get(a.sensor_id, sensor.description),
                sensor_type=sensor.type,
                direction="alto" if a.type == "HIGH" else "bajo",
                acknowledged=a.acknowledged,
                adjective=("alt" if a.type == "HIGH" else "baj")
                + ("o" if sensor.type in MASCULINE else "a"),
                ago=_ago(a.timestamp, now),
                **_alert_parts(a.message),
            )
            for a, sensor in alerts
        ]
        self.alerts = [a for a in items if not a.acknowledged]
        self.alert_history = [a for a in items if a.acknowledged][:4]

        # Estado de cada invernadero para la barra lateral
        async with Session() as session:
            overview = {str(o["id"]): o["status"] for o in await services.parcels_overview(session)}
        self.parcels = [{**p, "status": overview.get(p["id"], "sin_sensores")} for p in self.parcels]

        local = now + timedelta(hours=1)
        self.local_hour = local.hour + local.minute / 60
        by_type = {c.type: c for c in self.cards}
        temp = by_type.get("temperatura")
        soil = by_type.get("humedad_suelo")
        self.vents_open = bool(temp and temp.spark and temp.spark[-1]["v"] > 24)
        self.is_day = 8 <= self.local_hour < 18.5
        self.irrigating = bool(soil and soil.trend == "up")

        if self.cards and self.selected_sensor not in [c.sensor_id for c in self.cards]:
            self.selected_sensor = self.cards[0].sensor_id
        await self._load_plantings()
        await self._load_chart()
        self.last_update = local.strftime("%H:%M:%S")

    def _card(self, r: dict, rows: list) -> SensorCard:
        """Prepara la tarjeta de un sensor: valor, tendencia, minigráfica y barra de rango."""
        value, low, high = r["value"], r["threshold_low"], r["threshold_high"]
        scale = SCALES.get(r["type"], (0.0, 100.0))
        direction = "sin_datos"
        if value is not None:
            direction = "ok"
            if low is not None and value < low:
                direction = "bajo"
            elif high is not None and value > high:
                direction = "alto"

        # Tendencia: último valor frente al de hace ~1 hora
        trend, delta = "flat", ""
        if len(rows) >= 5 and value is not None:
            change = value - rows[-5].value
            small = 0.02 * (scale[1] - scale[0])
            trend = "up" if change > small else "down" if change < -small else "flat"
            sign = "+" if change >= 0 else "−"
            amount = f"{abs(change):,.0f}".replace(",", ".") if abs(change) >= 100 else _num(abs(change))
            delta = f"{sign}{amount} {r['unit']} en 1 h"

        # Minigráfica: una muestra por hora aprox.
        step = max(1, len(rows) // 24)
        spark = [{"v": round(x.value, 2)} for x in rows[::step]]

        unit = r["unit"]
        if low is not None and high is not None:
            range_text = f"Bien entre {_fmt(low)} y {_fmt(high)} {unit}"
        elif low is not None:
            range_text = f"Bien por encima de {_fmt(low)} {unit}"
        elif high is not None:
            range_text = f"Bien por debajo de {_fmt(high)} {unit}"
        else:
            range_text = "Sin límites de alerta"

        return SensorCard(
            sensor_id=r["sensor_id"],
            type=r["type"],
            label=TYPE_LABELS.get(r["type"], r["type"]),
            unit=unit,
            value=_fmt(value),
            updated=_local_time(r["timestamp"]),
            range_text=range_text,
            status=r["status"],
            threshold_low="" if low is None else f"{low:g}",
            threshold_high="" if high is None else f"{high:g}",
            direction=direction,
            trend=trend,
            delta=delta,
            spark=spark,
            pos=_pct(value, scale) if value is not None else 0.0,
            band_lo=_pct(low, scale) if low is not None else 0.0,
            band_hi=_pct(high, scale) if high is not None else 100.0,
            color=TYPE_COLORS.get(r["type"], "var(--nv-marca)"),
            color_soft=TYPE_COLORS.get(r["type"], "var(--nv-marca)").replace(")", "-suave)"),
            min24=_fmt(min(x.value for x in rows)) if rows else "—",
            avg24=_fmt(sum(x.value for x in rows) / len(rows)) if rows else "—",
            max24=_fmt(max(x.value for x in rows)) if rows else "—",
        )

    async def _load_chart(self):
        if not self.selected_sensor:
            self.chart_data = []
            return
        periodo = self._period()
        if periodo is None:
            self.chart_data = []
            return
        inicio, fin = periodo
        segundos = max(1, int((fin - inicio).total_seconds()))
        async with Session() as session:
            # Unos 300 puntos sea cual sea el periodo (6 h: cada 72 s; 7 días: cada 35 min)
            rows = await services.series(
                session,
                self.selected_sensor,
                inicio,
                bucket_seconds=max(60, segundos // 300),
                date_to=fin,
            )
        fmt = "%d/%m %H:%M" if segundos > 24 * 3600 else "%H:%M"
        self.chart_data = [
            {"hora": (r.timestamp + timedelta(hours=1)).strftime(fmt), "valor": round(r.value, 2)}
            for r in rows
        ]

    # ---------- Riesgo de enfermedades (últimas 24 h) ----------

    risks: list[dict[str, str]] = []
    risk_available: bool = False
    risk_hours: str = ""
    risk_leaf: bool = False  # el campo tiene sensor de mojado de hoja

    def _set_risk(self, risk: dict):
        textos = {"alto": "Riesgo alto", "medio": "Riesgo medio", "bajo": "Riesgo bajo"}
        self.risk_available = risk["available"]
        self.risk_leaf = risk.get("leaf_wetness", False)
        self.risk_hours = _num(risk["hours"], 0) if risk["hours"] >= 10 else _num(risk["hours"])
        self.risks = [
            {
                "clave": r["clave"], "nombre": r["nombre"], "nivel": r["nivel"],
                "nivel_texto": textos[r["nivel"]],
                "horas": (_num(r["horas"]) if r["horas"] % 1 else f"{r['horas']:.0f}"),
                "condiciones": r["condiciones"], "consejo": r["consejo"],
                "afecta": ", ".join(r["afecta"]),
            }
            for r in risk["risks"]
        ]

    # ---------- Límites recomendados según lo plantado ----------

    crop_limits: list[dict[str, str]] = []
    crop_limits_crops: str = ""
    crop_limits_pending: bool = False  # algún sensor tiene límites distintos a los recomendados
    crop_limits_conflict: str = ""

    async def _load_crop_limits(self):
        pid = int(self.parcel_id)
        async with Session() as session:
            rec = await services.crop_limits(session, pid)
            sensors = await services.list_sensors(session, pid)
        nombres = rec["crops"]
        self.crop_limits_crops = (" y ".join([", ".join(nombres[:-1]), nombres[-1]])
                                  if len(nombres) > 1 else "".join(nombres))
        items, pending = [], False
        for tipo, (bajo, alto) in rec["limits"].items():
            del_tipo = [s for s in sensors if s.type == tipo]
            if not del_tipo:
                continue
            unidad = del_tipo[0].unit
            distinto = any((s.threshold_low, s.threshold_high) != (bajo, alto) for s in del_tipo)
            pending = pending or distinto
            ahora = del_tipo[0]
            items.append({
                "type": tipo, "label": TYPE_LABELS.get(tipo, tipo),
                "recommended": f"{_fmt(bajo)} – {_fmt(alto)} {unidad}",
                "current": (f"{_fmt(ahora.threshold_low)} – {_fmt(ahora.threshold_high)} {unidad}"
                            if ahora.threshold_low is not None or ahora.threshold_high is not None
                            else "sin límites"),
                "changes": "1" if distinto else "",
            })
        self.crop_limits = items
        self.crop_limits_pending = pending
        self.crop_limits_conflict = ", ".join(
            TYPE_LABELS.get(t, t).lower() for t in rec["conflicts"])

    @rx.event
    async def apply_crop_limits(self):
        """Pone a los sensores del campo los límites recomendados para lo plantado (técnico)."""
        if not self.is_tecnico:  # también se comprueba aquí, no solo ocultando el botón
            return
        async with Session() as session:
            cambiados = await services.apply_crop_limits(session, int(self.parcel_id))
        await self.refresh()
        n = len(cambiados)
        return rx.toast.success(
            f"Límites ajustados a {self.crop_limits_crops}: {n} sensor{'es' if n != 1 else ''} "
            "actualizado" + ("s" if n != 1 else "")
        )

    @rx.event
    async def set_parcel(self, value: str):
        self.parcel_id = value
        self.selected_sensor = ""
        await self.refresh()

    @rx.event
    async def set_parcel_tab(self, value: str | list[str]):
        await self.set_parcel(value if isinstance(value, str) else value[0])

    @rx.event
    async def select_sensor(self, sensor_id: str):
        self.selected_sensor = sensor_id
        await self._load_chart()

    @rx.event
    async def set_range(self, value: str | list[str]):
        self.range_label = value if isinstance(value, str) else value[0]
        if self.range_label == CUSTOM_RANGE and not (self.date_from and self.date_to):
            # Para empezar, la última semana
            hoy = (services.utcnow() + services.HORA_LOCAL).date()
            self.date_from = (hoy - timedelta(days=7)).isoformat()
            self.date_to = hoy.isoformat()
        await self._load_chart()

    @rx.event
    async def set_date_from(self, value: str):
        self.date_from = value
        await self._load_chart()

    @rx.event
    async def set_date_to(self, value: str):
        self.date_to = value
        await self._load_chart()

    @rx.event
    async def download_csv(self):
        """Descarga las lecturas de todos los sensores del campo en el periodo que se ve."""
        if not self._session_ok():
            return
        periodo = self._period()
        if periodo is None:
            return rx.toast.error(self.date_error)
        inicio, fin = periodo
        async with Session() as session:
            texto, filas = await services.readings_csv(session, int(self.parcel_id), inicio, fin)
        if not filas:
            return rx.toast.info("No hay lecturas en ese periodo.")
        nombre = re.sub(r"[^a-z0-9]+", "-", self.parcel_name.lower()).strip("-") or "campo"
        desde = (inicio + services.HORA_LOCAL).strftime("%Y%m%d")
        hasta = (fin + services.HORA_LOCAL).strftime("%Y%m%d")
        return rx.download(data=texto, filename=f"agronova-{nombre}-{desde}-{hasta}.csv",
                           mime_type="text/csv;charset=utf-8")

    @rx.event
    async def ack(self, alert_id: int):
        """Marca una alerta como revisada."""
        if not self._session_ok():
            return
        async with Session() as session:
            await services.acknowledge_alert(session, alert_id)
        await self.refresh()

    # ---------- Alta y baja de sensores (técnico o administrador) ----------

    sensors_open: bool = False
    sensors_list: list[dict[str, str]] = []
    sensor_types: list[dict[str, str]] = [
        {"value": k, "label": v[0]} for k, v in services.SENSOR_TYPES.items()
    ]
    new_sensor_type: str = "temperatura"
    sensor_error: str = ""
    sensor_delete_id: str = ""
    sensor_delete_name: str = ""

    async def _load_sensors_list(self):
        async with Session() as session:
            sensors = await services.list_sensors(session, int(self.parcel_id))
        self.sensors_list = [
            {
                "id": s.id, "type": s.type, "description": s.description or s.id,
                "type_label": services.SENSOR_TYPES.get(s.type, (s.type,))[0],
                "limits": (
                    f"Límites {_fmt(s.threshold_low)} – {_fmt(s.threshold_high)} {s.unit}"
                    if s.threshold_low is not None or s.threshold_high is not None
                    else "Sin límites de alerta"
                ),
            }
            for s in sensors
        ]

    @rx.event
    async def open_sensors(self):
        if not self.is_tecnico:
            return
        self.sensor_error, self.sensor_delete_id = "", ""
        await self._load_sensors_list()
        self.sensors_open = True

    @rx.event
    def set_sensors_open(self, value: bool):
        self.sensors_open = value

    @rx.event
    def set_new_sensor_type(self, value: str):
        self.new_sensor_type = value

    @rx.event
    async def add_sensor(self, form_data: dict):
        """Añade un sensor al invernadero que se está viendo."""
        if not self.is_tecnico:  # también se comprueba aquí, no solo ocultando el botón
            return
        try:
            async with Session() as session:
                sensor = await services.create_sensor(
                    session, int(self.parcel_id), self.new_sensor_type, form_data.get("description", "")
                )
        except ValueError as e:
            self.sensor_error = str(e)
            return
        self.sensor_error = ""
        await self._load_sensors_list()
        await self.refresh()
        return [rx.set_value("new_sensor_description", ""),
                rx.toast.success(f"Sensor {sensor.id} añadido. Recibirá datos en cuanto envíe lecturas.")]

    @rx.event
    def ask_delete_sensor(self, sensor_id: str):
        for s in self.sensors_list:
            if s["id"] == sensor_id:
                self.sensor_delete_id, self.sensor_delete_name = sensor_id, s["description"]

    @rx.event
    def cancel_delete_sensor(self):
        self.sensor_delete_id = ""

    @rx.event
    async def confirm_delete_sensor(self):
        if not self.is_tecnico or not self.sensor_delete_id:
            return
        async with Session() as session:
            await services.delete_sensor(session, self.sensor_delete_id)
        name = self.sensor_delete_name
        self.sensor_delete_id = ""
        await self._load_sensors_list()
        await self.refresh()
        return rx.toast.success(f"Sensor «{name}» borrado")

    # ---------- Umbrales (solo técnico) ----------

    edit_open: bool = False
    edit_sensor: str = ""
    edit_label: str = ""
    edit_low: str = ""
    edit_high: str = ""
    edit_error: str = ""

    @rx.event
    def open_thresholds(self, sensor_id: str):
        """Abre el diálogo para cambiar los umbrales de un sensor."""
        if not self.is_tecnico:
            return
        for c in self.cards:
            if c.sensor_id == sensor_id:
                self.edit_sensor = sensor_id
                self.edit_label = f"{c.label} ({c.sensor_id})"
                self.edit_low = c.threshold_low
                self.edit_high = c.threshold_high
                self.edit_error = ""
                self.edit_open = True

    @rx.event
    def set_edit_open(self, value: bool):
        self.edit_open = value

    @rx.event
    async def save_thresholds(self, form_data: dict):
        """Guarda los umbrales. Un campo vacío significa 'sin umbral'."""
        if not self.is_tecnico:  # se comprueba también en el servidor, no solo en la vista
            return

        def parse(text: str) -> float | None:
            text = (text or "").strip().replace(",", ".")
            return float(text) if text else None

        try:
            low, high = parse(form_data.get("low")), parse(form_data.get("high"))
            async with Session() as session:
                await services.update_thresholds(session, self.edit_sensor, low, high)
        except ValueError as e:
            msg = str(e)
            self.edit_error = msg if "mínimo" in msg else "Introduce números válidos"
            return
        self.edit_open = False
        await self.refresh()
        return rx.toast.success("Umbrales actualizados")


class MapState(AuthState):
    """Página del mapa: ver, dibujar, editar y borrar campos."""

    fields: list[dict[str, Any]] = []
    selected_id: int = 0

    # Diálogo de crear / editar campo
    form_open: bool = False
    form_id: int = 0  # 0 = campo nuevo
    form_name: str = ""
    form_crop: str = ""
    form_location: str = ""
    form_field_type: str = "invernadero"
    field_types: list[dict[str, str]] = [
        {"value": k, "label": n, "icon": i, "description": d} for k, n, i, d in catalogo.TIPOS_CAMPO
    ]
    form_area: str = ""
    form_error: str = ""
    _pending_geometry: dict = {}  # polígono recién dibujado (solo en el servidor)

    # Geoman puede terminar la edición de varios campos al desactivar la herramienta.
    shape_previews: list[dict[str, Any]] = []

    @rx.var
    def shape_preview(self) -> dict[str, Any]:
        return self.shape_previews[0] if self.shape_previews else {}

    # Diálogo de borrar
    delete_open: bool = False
    delete_id: int = 0
    delete_name: str = ""

    @rx.var
    def selected_field(self) -> dict[str, Any]:
        for f in self.fields:
            if f["id"] == self.selected_id:
                return f
        return {}

    @rx.var
    def total_area(self) -> str:
        total = sum(f["area_ha"] or 0 for f in self.fields)
        return f"{total:.2f}"

    @rx.event
    async def load(self):
        if not self._session_ok():
            return rx.redirect("/login")
        self.shape_previews = []
        await self._reload()

    async def _reload(self):
        async with Session() as session:
            self.fields = await services.parcels_overview(session)

    @rx.event
    def select(self, field_id: int):
        self.selected_id = field_id

    # ----- Crear -----

    @rx.event
    def on_draw(self, geometry: dict):
        """El usuario ha terminado de dibujar un polígono: pedimos nombre y cultivo."""
        try:
            polygon = geo.validate_polygon(geometry)
        except ValueError as e:
            return rx.toast.error(str(e))
        self._pending_geometry = polygon
        self.form_id = 0
        self.form_name = ""
        self.form_crop = ""
        self.form_location = ""
        self.form_field_type = "invernadero"
        self.form_area = f"{geo.area_ha(polygon):.2f}"
        self.form_error = ""
        self.form_open = True

    # ----- Editar datos -----

    @rx.event
    def open_edit(self, field_id: int):
        for f in self.fields:
            if f["id"] == field_id:
                self.form_id = field_id
                self.form_name = f["name"]
                self.form_crop = f["crop"]
                self.form_location = f["location"]
                self.form_field_type = f["field_type"]
                self.form_area = f"{f['area_ha'] or 0:.2f}"
                self.form_error = ""
                self.form_open = True

    @rx.event
    def set_form_open(self, value: bool):
        self.form_open = value

    @rx.event
    def set_form_field_type(self, value: str):
        self.form_field_type = value

    @rx.event
    async def save_form(self, form_data: dict):
        """Guarda el campo nuevo o los cambios de uno existente."""
        if not self._session_ok():
            return
        name = form_data.get("name", "")
        crop = form_data.get("crop", "")
        location = form_data.get("location", "")
        try:
            async with Session() as session:
                if self.form_id == 0:
                    parcel = await services.create_parcel(
                        session, name, self._pending_geometry, crop, location,
                        self.form_field_type,
                    )
                    self.selected_id = parcel.id
                    message = f"Campo «{parcel.name}» creado"
                else:
                    await services.update_parcel(
                        session, self.form_id, name=name, crop=None, location=location,
                        field_type=self.form_field_type,
                    )
                    message = "Campo actualizado"
        except ValueError as e:
            self.form_error = str(e)
            return
        self.form_open = False
        self._pending_geometry = {}
        await self._reload()
        return rx.toast.success(message)

    # ----- Editar contorno -----

    @rx.event
    def on_shape_edit(self, data: dict):
        """Prepara la comparación sin escribir en la parcela."""
        if not self._session_ok():
            return
        try:
            polygon = geo.validate_polygon(data["geometry"])
            field_id = int(data["id"])
        except (ValueError, KeyError, TypeError) as e:
            return rx.toast.error(f"No se pudo preparar el contorno: {e}")
        field = next((f for f in self.fields if f["id"] == field_id), None)
        if not field or field["geometry"] == polygon:
            return
        self.shape_previews = [p for p in self.shape_previews if p["id"] != field_id] + [{
            "token": uuid4().hex, "id": field_id, "name": field["name"],
            "before": field["geometry"], "after": polygon,
            "oldArea": field["area_ha"], "newArea": geo.area_ha(polygon),
        }]

    @rx.event
    async def resolve_shape_edit(self, token: str, save: bool):
        if not self._session_ok() or not self.shape_previews:
            return
        preview = self.shape_previews[0]
        if token != preview["token"]:
            return
        if not save:
            self.shape_previews = self.shape_previews[1:]
            return
        async with Session() as session:
            saved = await services.confirm_parcel_shape(
                session, preview["id"], preview["before"], preview["after"]
            )
        self.shape_previews = self.shape_previews[1:]
        await self._reload()
        if not saved:
            return rx.toast.error("La parcela ha cambiado. Revisa el contorno actual.")
        return rx.toast.success("Contorno actualizado")

    # ----- Borrar -----

    @rx.event
    def ask_delete(self, field_id: int):
        for f in self.fields:
            if f["id"] == field_id:
                self.delete_id = field_id
                self.delete_name = f["name"]
                self.delete_open = True

    @rx.event
    def set_delete_open(self, value: bool):
        self.delete_open = value

    @rx.event
    async def confirm_delete(self):
        if not self._session_ok():
            return
        self.delete_open = False
        try:
            async with Session() as session:
                await services.delete_parcel(session, self.delete_id)
        except ValueError as e:
            return rx.toast.error(str(e))
        if self.selected_id == self.delete_id:
            self.selected_id = 0
        await self._reload()
        return rx.toast.success(f"Campo «{self.delete_name}» borrado")

    # ----- Ir al panel de un campo -----

    @rx.event
    async def open_dashboard(self, field_id: int):
        dashboard = await self.get_state(DashboardState)
        dashboard.parcel_id = str(field_id)
        dashboard.selected_sensor = ""
        return rx.redirect("/")


class UsersState(AuthState):
    """Gestor de usuarios (solo administrador)."""

    users: list[dict[str, str]] = []
    role_options: list[dict[str, str]] = [
        {"value": r, "label": auth.ROLE_LABELS[r], "description": auth.ROLE_DESCRIPTIONS[r]}
        for r in auth.ROLES
    ]

    # Diálogo de crear / editar
    form_open: bool = False
    form_id: int = 0  # 0 = usuario nuevo
    form_username: str = ""
    form_full_name: str = ""
    form_role: str = "agricultor"
    form_error: str = ""

    # Diálogo de cambiar contraseña
    pass_open: bool = False
    pass_id: int = 0
    pass_username: str = ""
    pass_error: str = ""

    # Diálogo de borrar
    delete_open: bool = False
    delete_id: int = 0
    delete_username: str = ""

    @rx.var
    def users_count(self) -> int:
        return len(self.users)

    @rx.event
    async def load(self):
        if not self._session_ok():
            return rx.redirect("/login")
        if not self.is_admin:
            return [rx.redirect("/"), rx.toast.error("Solo el administrador puede gestionar usuarios")]
        await self._reload()

    async def _reload(self):
        async with Session() as session:
            users = await services.list_users(session)
        self.users = [
            {
                "id": str(u.id),
                "username": u.username,
                "full_name": u.full_name or "",
                "initials": (u.full_name or u.username)[:2].upper(),
                "avatar": u.avatar or "",
                "role": u.role,
                "role_label": auth.ROLE_LABELS.get(u.role, u.role),
                "role_description": auth.ROLE_DESCRIPTIONS.get(u.role, ""),
                "is_me": "1" if u.username == self.username else "",
            }
            for u in users
        ]

    # ----- Crear y editar -----

    @rx.event
    def open_create(self):
        self.form_id, self.form_username, self.form_full_name = 0, "", ""
        self.form_role, self.form_error, self.form_open = "agricultor", "", True

    @rx.event
    def open_edit(self, user_id: str):
        for u in self.users:
            if u["id"] == user_id:
                self.form_id = int(user_id)
                self.form_username = u["username"]
                self.form_full_name = u["full_name"]
                self.form_role = u["role"]
                self.form_error = ""
                self.form_open = True

    @rx.event
    def set_form_open(self, value: bool):
        self.form_open = value

    @rx.event
    def set_form_role(self, value: str):
        self.form_role = value

    @rx.event
    async def save_form(self, form_data: dict):
        if not self.is_admin:  # se comprueba también en el servidor
            return
        try:
            async with Session() as session:
                if self.form_id == 0:
                    user = await services.create_user(
                        session, form_data.get("username", ""), form_data.get("password", ""),
                        self.form_role, form_data.get("full_name", ""),
                    )
                    message = f"Usuario «{user.username}» creado"
                else:
                    user = await services.update_user(
                        session, self.form_id, role=self.form_role,
                        full_name=form_data.get("full_name", ""),
                    )
                    message = f"Cambios de «{user.username}» guardados"
                    if user.username == self.username:  # el admin se edita a sí mismo
                        self.role, self.full_name = user.role, user.full_name or ""
        except ValueError as e:
            self.form_error = str(e)
            return
        self.form_open = False
        await self._reload()
        return rx.toast.success(message)

    # ----- Contraseña -----

    @rx.event
    def open_password(self, user_id: str):
        for u in self.users:
            if u["id"] == user_id:
                self.pass_id, self.pass_username = int(user_id), u["username"]
                self.pass_error, self.pass_open = "", True

    @rx.event
    def set_pass_open(self, value: bool):
        self.pass_open = value

    @rx.event
    async def save_password(self, form_data: dict):
        if not self.is_admin:
            return
        new, repeat = form_data.get("password", ""), form_data.get("repeat", "")
        if new != repeat:
            self.pass_error = "Las dos contraseñas no coinciden"
            return
        try:
            async with Session() as session:
                await services.set_password(session, self.pass_id, new)
        except ValueError as e:
            self.pass_error = str(e)
            return
        self.pass_open = False
        return rx.toast.success(f"Contraseña de «{self.pass_username}» cambiada")

    # ----- Borrar -----

    @rx.event
    def ask_delete(self, user_id: str):
        for u in self.users:
            if u["id"] == user_id:
                self.delete_id, self.delete_username = int(user_id), u["username"]
                self.delete_open = True

    @rx.event
    def set_delete_open(self, value: bool):
        self.delete_open = value

    @rx.event
    async def confirm_delete(self):
        if not self.is_admin:
            return
        self.delete_open = False
        if self.delete_username == self.username:
            return rx.toast.error("No puedes borrar tu propio usuario")
        try:
            async with Session() as session:
                await services.delete_user(session, self.delete_id)
        except ValueError as e:
            return rx.toast.error(str(e))
        await self._reload()
        return rx.toast.success(f"Usuario «{self.delete_username}» borrado")


class SettingsState(AuthState):
    """Ajustes del propio usuario: nombre visible y contraseña."""

    profile_message: str = ""
    password_error: str = ""
    avatar_error: str = ""
    uploading: bool = False

    @rx.event
    async def upload_avatar(self, files: list[rx.UploadFile]):
        """Recibe la foto elegida, la valida, la recorta y la guarda."""
        if not self._session_ok() or not files:
            return
        self.uploading, self.avatar_error = True, ""
        yield
        try:
            data = await files[0].read()
            async with Session() as session:
                self.avatar = await services.set_avatar(session, self.username, data)
        except ValueError as e:
            self.avatar_error = str(e)
            self.uploading = False
            return
        self.uploading = False
        yield rx.toast.success("Foto de perfil actualizada")

    @rx.event
    async def remove_avatar(self):
        if not self._session_ok():
            return
        async with Session() as session:
            await services.remove_avatar(session, self.username)
        self.avatar = ""
        return rx.toast.success("Foto de perfil quitada")

    @rx.var
    def role_description(self) -> str:
        return auth.ROLE_DESCRIPTIONS.get(self.role, "")

    session_choices: list[dict[str, str]] = [
        {"value": str(h), "label": texto} for h, texto in auth.SESSION_OPTIONS.items()
    ]

    @rx.var
    def session_value(self) -> str:
        return str(self.session_hours)

    @rx.var
    def session_until(self) -> str:
        """Cuándo caduca la sesión abierta ahora, en hora peninsular."""
        if not self.session_expires:
            return ""
        fin = datetime.fromtimestamp(self.session_expires, timezone.utc).replace(tzinfo=None) + services.HORA_LOCAL
        return fin.strftime("el %d/%m/%Y a las %H:%M")

    @rx.event
    async def set_session_hours(self, value: str):
        """Guarda la duración elegida y la aplica ya a la sesión abierta (contando desde ahora)."""
        if not self._session_ok():
            return rx.redirect("/login")
        try:
            async with Session() as session:
                hours = await services.set_session_hours(session, self.username, int(value))
        except ValueError as e:
            return rx.toast.error(str(e))
        self.session_hours = hours
        self.session_expires = time.time() + hours * 3600
        return rx.toast.success(f"Tu sesión durará {auth.SESSION_OPTIONS[hours]}")

    @rx.event
    def load(self):
        if not self._session_ok():
            return rx.redirect("/login")
        self.password_error = ""

    @rx.event
    async def save_profile(self, form_data: dict):
        if not self._session_ok():
            return
        async with Session() as session:
            users = await services.list_users(session)
            me = next((u for u in users if u.username == self.username), None)
            if me is None:
                return rx.toast.error("Tu usuario ya no existe")
            await services.update_user(session, me.id, full_name=form_data.get("full_name", ""))
        self.full_name = form_data.get("full_name", "").strip()
        return rx.toast.success("Perfil guardado")

    @rx.event
    async def change_password(self, form_data: dict):
        if not self._session_ok():
            return
        new, repeat = form_data.get("new", ""), form_data.get("repeat", "")
        if new != repeat:
            self.password_error = "Las dos contraseñas nuevas no coinciden"
            return
        try:
            async with Session() as session:
                await services.change_own_password(
                    session, self.username, form_data.get("current", ""), new
                )
        except ValueError as e:
            self.password_error = str(e)
            return
        self.password_error = ""
        return [rx.toast.success("Contraseña cambiada"), rx.set_value("current", ""),
                rx.set_value("new", ""), rx.set_value("repeat", "")]


class CropsState(AuthState):
    """Catálogo de cultivos: buscar, filtrar, crear y elegir uno para un campo."""

    search: str = ""
    category: str = ""  # "" = todas
    crops: list[dict[str, Any]] = []
    categories: list[str] = catalogo.CATEGORIAS

    # Buscador para añadir a un campo
    picker_open: bool = False
    target_parcel: int = 0
    target_name: str = ""
    picked: dict[str, Any] = {}  # cultivo elegido (paso 2: fecha y variedad)
    planting_error: str = ""

    # Crear un cultivo nuevo
    create_open: bool = False
    new_name: str = ""
    new_category: str = "Hortalizas de fruto"
    new_emoji: str = "🌱"
    new_scientific: str = ""
    create_error: str = ""
    creating: bool = False

    @rx.var
    def crops_count(self) -> int:
        return len(self.crops)

    @rx.var
    def today(self) -> str:
        return services.utcnow().date().isoformat()

    @rx.event
    async def load(self):
        if not self._session_ok():
            return rx.redirect("/login")
        await self.load_crops()

    async def load_crops(self):
        async with Session() as session:
            crops = await services.list_crops(session, self.search, self.category)
        self.crops = [services.crop_to_dict(c) for c in crops]

    @rx.event
    async def set_search(self, value: str):
        self.search = value
        await self.load_crops()

    @rx.event
    async def set_category(self, value: str):
        self.category = "" if value == self.category else value
        await self.load_crops()

    # ----- Elegir para un campo -----

    @rx.event
    def set_picker_open(self, value: bool):
        self.picker_open = value

    @rx.event
    def pick(self, crop: dict):
        self.picked = crop
        self.planting_error = ""

    @rx.event
    def unpick(self):
        self.picked = {}

    @rx.event
    async def add_to_parcel(self, form_data: dict):
        """Guarda el cultivo elegido en el campo, con su fecha y variedad."""
        if not self._session_ok() or not self.picked:
            return
        from datetime import date

        try:
            texto = form_data.get("planted_on", "")
            fecha = date.fromisoformat(texto) if texto else None
            async with Session() as session:
                await services.add_planting(session, self.target_parcel, int(self.picked["id"]),
                                            fecha, form_data.get("variety", ""),
                                            form_data.get("notes", ""))
        except ValueError as e:
            self.planting_error = str(e) if "fecha" in str(e) or "encontrad" in str(e) else "Fecha no válida"
            return
        name = self.picked["name"]
        self.picker_open, self.picked = False, {}
        dashboard = await self.get_state(DashboardState)
        await dashboard._load_plantings()
        return rx.toast.success(f"{name} añadido a {self.target_name}")

    # ----- Crear -----

    @rx.event
    def open_create(self):
        self.new_name = self.search.strip().capitalize()
        self.new_category = self.category or "Hortalizas de fruto"
        self.new_emoji, self.new_scientific, self.create_error = "🌱", "", ""
        self.create_open = True

    @rx.event
    def set_create_open(self, value: bool):
        self.create_open = value

    @rx.event
    def set_new_name(self, value: str):
        self.new_name = value

    @rx.event
    def set_new_category(self, value: str):
        self.new_category = value

    @rx.event
    def set_new_emoji(self, value: str):
        self.new_emoji = value

    @rx.event
    def set_new_scientific(self, value: str):
        self.new_scientific = value

    @rx.event
    async def create_crop(self, files: list[rx.UploadFile]):
        """Crea el cultivo (con la foto si se ha elegido una)."""
        if not self._session_ok():
            return
        self.creating, self.create_error = True, ""
        yield
        try:
            photo = await files[0].read() if files else None
            async with Session() as session:
                crop = await services.create_crop(session, self.new_name, self.new_category,
                                                  self.username, self.new_emoji,
                                                  self.new_scientific, photo)
                created = services.crop_to_dict(crop)
        except ValueError as e:
            self.create_error, self.creating = str(e), False
            return
        self.creating, self.create_open = False, False
        self.search, self.category = "", ""
        await self.load_crops()
        if self.picker_open:  # si veníamos de añadir a un campo, queda elegido
            self.picked = created
        yield rx.clear_selected_files("crop_photo")
        yield rx.toast.success(f"Cultivo «{created['name']}» creado")
