# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuaderno de labores por parcela."""

import reflex as rx

from .. import services
from ..db import Session
from ..state import AuthState, DashboardState


class FieldNotebookState(AuthState):
    parcels: list[dict[str, str]] = []
    parcel_id: str = ""
    entries: list[dict[str, str]] = []
    today: str = ""
    error: str = ""

    @rx.event
    async def load(self):
        if not self._session_ok():
            return rx.redirect("/login")
        async with Session() as session:
            parcels = await services.list_parcels(session)
        self.parcels = [{"id": str(p.id), "name": p.name} for p in parcels]
        dashboard = await self.get_state(DashboardState)
        ids = [p["id"] for p in self.parcels]
        self.parcel_id = dashboard.parcel_id if dashboard.parcel_id in ids else next(iter(ids), "")
        self.today = (services.utcnow() + services.HORA_LOCAL).date().isoformat()
        self.error = ""
        await self._load_entries()

    async def _load_entries(self):
        self.entries = []
        if not self.parcel_id:
            return
        async with Session() as session:
            entries = await services.list_field_tasks(session, int(self.parcel_id))
        self.entries = [
            {
                "id": str(e.id), "kind": e.kind,
                "date": e.performed_on.strftime("%d/%m/%Y"), "notes": e.notes,
            }
            for e in entries
        ]

    @rx.event
    async def select_parcel(self, parcel_id: str):
        if not self._session_ok() or not any(p["id"] == parcel_id for p in self.parcels):
            return
        self.parcel_id = parcel_id
        self.error = ""
        await self._load_entries()

    @rx.event
    async def save(self, data: dict):
        if not self._session_ok() or not self.parcel_id:
            return
        self.error = ""
        try:
            async with Session() as session:
                await services.add_field_task(
                    session, int(self.parcel_id), data.get("kind", ""),
                    data.get("date", ""), data.get("notes", ""),
                )
        except ValueError as exc:
            self.error = str(exc)
            return
        await self._load_entries()
        return [rx.set_value("field-notebook-notes", ""), rx.toast.success("Labor registrada")]


    @rx.event
    async def delete_entry(self, task_id: str):
        if not self._session_ok() or not self.parcel_id or not task_id.isdecimal():
            return
        async with Session() as session:
            deleted = await services.delete_field_task(session, int(self.parcel_id), int(task_id))
        await self._load_entries()
        if deleted:
            return rx.toast.success("Labor borrada")
        return rx.toast.error("La labor ya no está en esta parcela.")


def entry_row(entry: dict) -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.text(entry["kind"], weight="bold"),
            rx.spacer(),
            rx.text(entry["date"], size="2", color_scheme="gray"),
            rx.alert_dialog.root(
                rx.alert_dialog.trigger(
                    rx.button(
                        rx.icon("trash-2", size=16), size="2", variant="ghost",
                        color_scheme="red", aria_label="Borrar labor", title="Borrar labor",
                    ),
                ),
                rx.alert_dialog.content(
                    rx.alert_dialog.title("¿Borrar esta labor?"),
                    rx.alert_dialog.description(
                        entry["kind"], " · ", entry["date"], " · Este cambio es permanente."
                    ),
                    rx.hstack(
                        rx.alert_dialog.cancel(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                        rx.alert_dialog.action(
                            rx.button("Borrar", color_scheme="red",
                                      on_click=FieldNotebookState.delete_entry(entry["id"])),
                        ),
                        justify="end", spacing="3", margin_top="4",
                    ),
                    max_width="420px",
                ),
            ),
            width="100%",
        ),
        rx.cond(entry["notes"] != "", rx.text(entry["notes"], size="2", white_space="pre-wrap",
                                              overflow_wrap="anywhere")),
        key=entry["id"], spacing="1", width="100%", padding_y="12px",
        border_bottom="1px solid var(--nv-borde)",
    )


def notebook_content() -> rx.Component:
    state = FieldNotebookState
    return rx.vstack(
        rx.heading("Cuaderno de campo", size="7"),
        rx.cond(
            state.parcel_id == "",
            rx.text("Crea una parcela en el mapa para registrar sus labores.", color_scheme="gray"),
            rx.vstack(
                rx.text("Parcela", size="2", weight="bold", id="notebook-parcel-label"),
                rx.select.root(
                    rx.select.trigger(width="100%", aria_labelledby="notebook-parcel-label"),
                    rx.select.content(rx.foreach(
                        state.parcels, lambda p: rx.select.item(p["name"], value=p["id"])
                    )),
                    value=state.parcel_id, on_change=state.select_parcel,
                ),
                rx.grid(
                    rx.vstack(
                        rx.heading("Registrar labor", size="4"),
                        rx.form(
                            rx.vstack(
                                rx.el.label("Tipo de labor", html_for="field-notebook-kind"),
                                rx.el.select(
                                    *(rx.el.option(k, value=k) for k in services.FIELD_TASK_KINDS),
                                    name="kind", id="field-notebook-kind", required=True,
                                    style={"width": "100%", "padding": "8px",
                                           "background": "var(--nv-tarjeta)", "color": "inherit",
                                           "border": "1px solid var(--nv-borde)", "borderRadius": "6px"},
                                ),
                                rx.el.label("Fecha", html_for="field-notebook-date"),
                                rx.input(id="field-notebook-date", name="date", type="date",
                                         key=state.today, default_value=state.today, max=state.today,
                                         required=True, width="100%"),
                                rx.el.label("Observación (opcional)", html_for="field-notebook-notes"),
                                rx.text_area(id="field-notebook-notes", name="notes", max_length=500,
                                             placeholder="Ej. Riego por goteo durante 20 minutos",
                                             width="100%"),
                                rx.cond(state.error != "", rx.text(state.error, color_scheme="red",
                                                                  role="alert")),
                                rx.button("Guardar labor", type="submit"),
                                spacing="2", width="100%",
                            ),
                            on_submit=state.save, width="100%",
                        ),
                        class_name="nv-tarjeta", padding="20px", width="100%",
                    ),
                    rx.vstack(
                        rx.heading("Historial de labores", size="4"),
                        rx.cond(
                            state.entries.length() == 0,
                            rx.text("Todavía no hay labores registradas en esta parcela.",
                                    size="2", color_scheme="gray"),
                            rx.foreach(state.entries, entry_row),
                        ),
                        class_name="nv-tarjeta", padding="20px", width="100%",
                    ),
                    columns=rx.breakpoints(initial="1", md="2"), spacing="4", width="100%",
                ),
                width="100%", spacing="3",
            ),
        ),
        padding=["14px", "20px", "28px", "32px"], max_width="1100px",
        width="100%", margin_x="auto", spacing="4",
    )
