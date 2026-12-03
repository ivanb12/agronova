# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Estado de la interfaz: lo que ve el usuario y cómo se actualiza."""

from __future__ import annotations

import dataclasses
from typing import Any
from datetime import datetime, timedelta

import reflex as rx

from . import auth, geo, services
from .db import Session

# Nombres legibles de cada tipo de sensor
TYPE_LABELS = {
    "temperatura": "Temperatura",
    "humedad_suelo": "Humedad del suelo",
    "humedad_ambiental": "Humedad ambiente",
    "luminosidad": "Luminosidad",
}

RANGES = {"6 h": 6, "24 h": 24, "48 h": 48, "7 d": 168}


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


@dataclasses.dataclass
class AlertItem:
    """Alerta pendiente mostrada en el panel."""

    id: int
    sensor_id: str
    type: str
    message: str
    when: str


def _local_time(iso_text: str | None) -> str:
    """'2026-12-01T10:00:00Z' -> '01/12 11:00' (hora peninsular aprox.)."""
    if not iso_text:
        return "—"
    dt = datetime.fromisoformat(iso_text.replace("Z", "")) + timedelta(hours=1)
    return dt.strftime("%d/%m %H:%M")


def _fmt(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:.0f}" if abs(value) >= 100 else f"{value:.1f}"


class AuthState(rx.State):
    """Sesión del usuario. Los estados de páginas privadas heredan de este."""

    username: str = ""
    role: str = ""
    login_error: str = ""

    @rx.var
    def logged_in(self) -> bool:
        return self.username != ""

    @rx.var
    def is_tecnico(self) -> bool:
        return self.role == "tecnico"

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
        self.login_error = ""
        return rx.redirect("/")

    @rx.event
    def logout(self):
        self.username = ""
        self.role = ""
        return rx.redirect("/login")

    @rx.event
    def redirect_if_logged_in(self):
        """En la página de login: si ya hay sesión, ir al panel."""
        self.login_error = ""
        if self.logged_in:
            return rx.redirect("/")


class DashboardState(AuthState):
    """Datos del panel principal (solo con sesión iniciada)."""

    parcels: list[dict[str, str]] = []
    parcel_id: str = "1"
    cards: list[SensorCard] = []
    alerts: list[AlertItem] = []
    selected_sensor: str = ""
    range_label: str = "24 h"
    chart_data: list[dict[str, float | str]] = []
    last_update: str = ""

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

    @rx.event
    async def load(self):
        """Carga inicial de la página. Sin sesión, manda al login."""
        if not self.logged_in:
            return rx.redirect("/login")
        async with Session() as session:
            parcels = await services.list_parcels(session)
        self.parcels = [
            {"id": str(p.id), "name": p.name, "crop": p.crop, "location": p.location}
            for p in parcels
        ]
        await self.refresh()

    @rx.event
    async def refresh(self):
        """Vuelve a leer últimos valores, alertas y gráfica (se llama cada pocos segundos)."""
        if not self.logged_in:
            return
        pid = int(self.parcel_id)
        async with Session() as session:
            readings = await services.last_readings(session, pid)
            alerts = await services.pending_alerts(session, pid)

        self.cards = [
            SensorCard(
                sensor_id=r["sensor_id"],
                type=r["type"],
                label=TYPE_LABELS.get(r["type"], r["type"]),
                unit=r["unit"],
                value=_fmt(r["value"]),
                updated=_local_time(r["timestamp"]),
                range_text=(
                    f"Rango {_fmt(r['threshold_low'])} – {_fmt(r['threshold_high'])} {r['unit']}"
                    if r["threshold_low"] is not None or r["threshold_high"] is not None
                    else "Sin umbrales"
                ),
                status=r["status"],
                threshold_low="" if r["threshold_low"] is None else f"{r['threshold_low']:g}",
                threshold_high="" if r["threshold_high"] is None else f"{r['threshold_high']:g}",
            )
            for r in readings
        ]
        self.alerts = [
            AlertItem(
                id=a.id,
                sensor_id=a.sensor_id,
                type=a.type,
                message=a.message,
                when=_local_time(services.iso(a.timestamp)),
            )
            for a in alerts
        ]
        if self.cards and self.selected_sensor not in [c.sensor_id for c in self.cards]:
            self.selected_sensor = self.cards[0].sensor_id
        await self._load_chart()
        self.last_update = (services.utcnow() + timedelta(hours=1)).strftime("%H:%M:%S")

    async def _load_chart(self):
        if not self.selected_sensor:
            self.chart_data = []
            return
        hours = RANGES.get(self.range_label, 24)
        async with Session() as session:
            rows = await services.history(
                session,
                self.selected_sensor,
                date_from=services.utcnow() - timedelta(hours=hours),
                limit=2000,
            )
        self.chart_data = [
            {"hora": (r.timestamp + timedelta(hours=1)).strftime("%d/%m %H:%M"), "valor": r.value}
            for r in rows
        ]

    @rx.event
    async def set_parcel(self, value: str):
        self.parcel_id = value
        self.selected_sensor = ""
        await self.refresh()

    @rx.event
    async def select_sensor(self, sensor_id: str):
        self.selected_sensor = sensor_id
        await self._load_chart()

    @rx.event
    async def set_range(self, value: str | list[str]):
        self.range_label = value if isinstance(value, str) else value[0]
        await self._load_chart()

    @rx.event
    async def ack(self, alert_id: int):
        """Marca una alerta como revisada."""
        if not self.logged_in:
            return
        async with Session() as session:
            await services.acknowledge_alert(session, alert_id)
        await self.refresh()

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
    form_area: str = ""
    form_error: str = ""
    _pending_geometry: dict = {}  # polígono recién dibujado (solo en el servidor)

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
        if not self.logged_in:
            return rx.redirect("/login")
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
                self.form_area = f"{f['area_ha'] or 0:.2f}"
                self.form_error = ""
                self.form_open = True

    @rx.event
    def set_form_open(self, value: bool):
        self.form_open = value

    @rx.event
    async def save_form(self, form_data: dict):
        """Guarda el campo nuevo o los cambios de uno existente."""
        if not self.logged_in:
            return
        name = form_data.get("name", "")
        crop = form_data.get("crop", "")
        location = form_data.get("location", "")
        try:
            async with Session() as session:
                if self.form_id == 0:
                    parcel = await services.create_parcel(
                        session, name, self._pending_geometry, crop, location
                    )
                    self.selected_id = parcel.id
                    message = f"Campo «{parcel.name}» creado"
                else:
                    await services.update_parcel(
                        session, self.form_id, name=name, crop=crop, location=location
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
    async def on_shape_edit(self, data: dict):
        """El usuario ha movido los vértices de un campo en el mapa."""
        if not self.logged_in:
            return
        try:
            async with Session() as session:
                await services.update_parcel(
                    session, int(data["id"]), geometry=data["geometry"]
                )
        except (ValueError, KeyError) as e:
            await self._reload()
            return rx.toast.error(f"No se pudo guardar el contorno: {e}")
        await self._reload()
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
        if not self.logged_in:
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
