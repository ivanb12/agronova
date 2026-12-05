# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /mapa: mapa interactivo para ver, dibujar, editar y borrar campos."""

import reflex as rx

from ..components.mapa import mapa_parcelas
from ..state import MapState

VERDE = "grass"
MAP_HEIGHT = "min(62vh, 640px)"


def status_color(status) -> rx.Var:
    """Color según el estado del campo."""
    return rx.match(status, ("alerta", "red"), ("sin_sensores", "gray"), VERDE)


def field_item(field: dict) -> rx.Component:
    """Un campo en la lista lateral."""
    selected = MapState.selected_id == field["id"]
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.box(
                    width="10px",
                    height="10px",
                    border_radius="50%",
                    background=rx.color(status_color(field["status"]), 9),
                    flex_shrink="0",
                ),
                rx.text(field["name"], weight="bold"),
                rx.spacer(),
                rx.badge(
                    rx.match(
                        field["status"],
                        ("alerta", "Alerta"),
                        ("sin_sensores", "Sin sensores"),
                        "OK",
                    ),
                    color_scheme=status_color(field["status"]),
                ),
                width="100%",
                align="center",
            ),
            rx.text(
                field["field_type_name"],
                " · ",
                rx.cond(field["crop"] != "", field["crop"], "sin cultivos"),
                " · ",
                field["area_ha"].to_string(),
                " ha · ",
                field["n_sensors"].to_string(),
                " sensores",
                size="1",
                color_scheme="gray",
            ),
            rx.hstack(
                rx.button(
                    rx.icon("layout-dashboard", size=14),
                    "Ver panel",
                    size="1",
                    variant="soft",
                    disabled=field["n_sensors"].to(int) == 0,
                    on_click=MapState.open_dashboard(field["id"]).stop_propagation,
                ),
                rx.spacer(),
                rx.icon_button(
                    rx.icon("pencil", size=14),
                    size="1",
                    variant="ghost",
                    title="Editar datos",
                    on_click=MapState.open_edit(field["id"]).stop_propagation,
                ),
                rx.icon_button(
                    rx.icon("trash-2", size=14),
                    size="1",
                    variant="ghost",
                    color_scheme="red",
                    title="Borrar campo",
                    on_click=MapState.ask_delete(field["id"]).stop_propagation,
                ),
                width="100%",
                align="center",
            ),
            spacing="2",
            width="100%",
        ),
        on_click=MapState.select(field["id"]),
        cursor="pointer",
        border=rx.cond(selected, f"2px solid {rx.color(VERDE, 9)}", "2px solid transparent"),
        width="100%",
        flex_shrink="0",
    )


def field_type_icon(value, size: int = 16) -> rx.Component:
    """Icono de cada tipo de campo (los nombres de icono tienen que ser fijos)."""
    return rx.match(
        value,
        ("invernadero", rx.icon("warehouse", size=size)),
        ("tunel", rx.icon("tent", size=size)),
        ("malla", rx.icon("grid-3x3", size=size)),
        ("aire_libre_regadio", rx.icon("sun", size=size)),
        ("aire_libre_secano", rx.icon("cloud-sun", size=size)),
        rx.icon("sprout", size=size),
    )


def field_type_picker() -> rx.Component:
    """Tarjetas para elegir el tipo de campo (invernadero, aire libre...)."""
    return rx.grid(
        rx.foreach(
            MapState.field_types,
            lambda t: rx.box(
                rx.hstack(
                    field_type_icon(t["value"]),
                    rx.text(t["label"], size="2", weight="bold"),
                    spacing="2",
                    align="center",
                ),
                rx.text(t["description"], size="1", style={"color": "var(--nv-gris)"}),
                on_click=MapState.set_form_field_type(t["value"]),
                role="radio",
                aria_checked=MapState.form_field_type == t["value"],
                tab_index=0,
                padding="10px",
                border_radius="10px",
                cursor="pointer",
                border=rx.cond(MapState.form_field_type == t["value"],
                               "2px solid var(--nv-marca)", "1px solid var(--nv-borde)"),
                background=rx.cond(MapState.form_field_type == t["value"],
                                   "var(--nv-marca-suave)", "transparent"),
            ),
        ),
        columns="2",
        spacing="2",
        width="100%",
    )


def field_form_dialog() -> rx.Component:
    """Dar nombre y cultivo a un campo recién dibujado, o editar uno existente."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(rx.cond(MapState.form_id == 0, "Nuevo campo", "Editar campo")),
            rx.dialog.description("Superficie: ", MapState.form_area, " ha", margin_bottom="1em"),
            rx.form(
                rx.vstack(
                    rx.text("Nombre *", size="2", weight="medium"),
                    rx.input(
                        name="name",
                        default_value=MapState.form_name,
                        placeholder="Ej.: Bancal del río",
                        required=True,
                        width="100%",
                    ),
                    rx.text("Tipo de campo", size="2", weight="medium"),
                    field_type_picker(),
                    rx.text("Lo que hay plantado se añade desde el panel del campo, "
                            "eligiéndolo del catálogo de cultivos.", size="1",
                            style={"color": "var(--nv-gris)"}),
                    rx.text("Ubicación", size="2", weight="medium"),
                    rx.input(
                        name="location",
                        default_value=MapState.form_location,
                        placeholder="Ej.: Motril (Granada)",
                        width="100%",
                    ),
                    rx.cond(
                        MapState.form_error != "",
                        rx.text(MapState.form_error, color_scheme="red", size="2"),
                    ),
                    rx.hstack(
                        rx.dialog.close(
                            rx.button("Cancelar", variant="soft", color_scheme="gray", type="button")
                        ),
                        rx.button("Guardar", type="submit"),
                        justify="end",
                        width="100%",
                    ),
                    spacing="2",
                    width="100%",
                ),
                on_submit=MapState.save_form,
            ),
            max_width="440px",
        ),
        open=MapState.form_open,
        on_open_change=MapState.set_form_open,
    )


def delete_dialog() -> rx.Component:
    """Confirmación antes de borrar un campo."""
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title("Borrar campo"),
            rx.alert_dialog.description(
                "¿Seguro que quieres borrar «", MapState.delete_name, "»? No se puede deshacer."
            ),
            rx.hstack(
                rx.alert_dialog.cancel(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                rx.alert_dialog.action(
                    rx.button("Borrar", color_scheme="red", on_click=MapState.confirm_delete)
                ),
                justify="end",
                margin_top="1em",
            ),
        ),
        open=MapState.delete_open,
        on_open_change=MapState.set_delete_open,
    )


def mapa_content() -> rx.Component:
    """Contenido de la página (la barra superior la pone agronova.py)."""
    return rx.vstack(
        field_form_dialog(),
        delete_dialog(),
        rx.flex(
            rx.box(
                rx.heading("Mis campos", size="7"),
                rx.text(
                    MapState.fields.length(),
                    " campos · ",
                    MapState.total_area,
                    " ha en total",
                    color_scheme="gray",
                ),
            ),
            rx.spacer(),
            rx.callout(
                "Para crear un campo usa el botón de polígono o de rectángulo del mapa: "
                "haz clic en cada esquina y vuelve a pulsar el primer punto para cerrarlo.",
                icon="pencil-ruler",
                size="1",
                max_width="520px",
                display=["none", "none", "flex"],
            ),
            direction=rx.breakpoints(initial="column", md="row"),
            gap="3",
            width="100%",
        ),
        rx.grid(
            rx.box(
                mapa_parcelas(
                    parcels=MapState.fields,
                    selected_id=MapState.selected_id,
                    can_edit=MapState.logged_in,
                    height=MAP_HEIGHT,
                    on_create=MapState.on_draw,
                    on_select=MapState.select,
                    on_edit=MapState.on_shape_edit,
                    preview=MapState.shape_preview,
                    on_resolve=MapState.resolve_shape_edit,
                ),
                grid_column=rx.breakpoints(initial="auto", lg="span 2"),
                min_width="0",
            ),
            rx.vstack(
                rx.cond(
                    MapState.fields.length() == 0,
                    rx.text("Aún no hay campos. ¡Dibuja el primero en el mapa!", color_scheme="gray"),
                ),
                rx.foreach(MapState.fields, field_item),
                spacing="2",
                max_height=rx.breakpoints(initial="none", lg=MAP_HEIGHT),
                overflow_y="auto",
                padding="2px",
            ),
            columns=rx.breakpoints(initial="1", lg="3"),
            spacing="4",
            width="100%",
        ),
        spacing="4",
        padding=["1em", "1em", "2em"],
        max_width="1400px",
        margin_x="auto",
        width="100%",
    )
