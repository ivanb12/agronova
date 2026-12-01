# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Aplicación Reflex de Agronova: páginas e interfaz."""

import reflex as rx

from .api import api
from .db import upgrade_schema
from .pages.mapa import mapa_content
from .state import RANGES, AlertItem, AuthState, DashboardState, MapState, SensorCard

VERDE = "grass"  # color principal (el tema se define en rxconfig.py)


# Icono (lucide) para cada tipo de sensor
def sensor_icon(sensor_type) -> rx.Component:
    return rx.match(
        sensor_type,
        ("temperatura", rx.icon("thermometer", size=22)),
        ("humedad_suelo", rx.icon("sprout", size=22)),
        ("humedad_ambiental", rx.icon("droplets", size=22)),
        ("luminosidad", rx.icon("sun", size=22)),
        rx.icon("activity", size=22),
    )


def nav_link(text: str, icon: str, href: str) -> rx.Component:
    """Enlace del menú superior; se resalta si es la página actual."""
    active = rx.State.router.page.path == href
    return rx.link(
        rx.button(
            rx.icon(icon, size=16),
            rx.text(text, display=["none", "block"]),
            variant=rx.cond(active, "soft", "ghost"),
            color_scheme=rx.cond(active, VERDE, "gray"),
            size="2",
        ),
        href=href,
    )


def navbar(updated: rx.Var | str = "") -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.icon("leaf", size=28, color=rx.color(VERDE, 9)),
            rx.heading("Agronova", size="6", display=["none", "none", "block"]),
            align="center",
            spacing="2",
        ),
        rx.hstack(
            nav_link("Panel", "layout-dashboard", "/"),
            nav_link("Mapa", "map", "/mapa"),
            spacing="1",
            margin_left="1em",
        ),
        rx.spacer(),
        rx.hstack(
            rx.cond(
                updated != "",
                rx.text(
                    "Actualizado ", updated,
                    size="1", color_scheme="gray", display=["none", "none", "block"],
                ),
            ),
            rx.color_mode.button(),
            user_menu(),
            align="center",
        ),
        width="100%",
        padding_y="0.75em",
        padding_x=["1em", "1em", "2em"],
        border_bottom=f"1px solid {rx.color('gray', 5)}",
        position="sticky",
        top="0",
        z_index="10",
        background=rx.color("gray", 1),
        align="center",
    )


def user_menu() -> rx.Component:
    """Usuario conectado, su rol y botón de salir."""
    return rx.menu.root(
        rx.menu.trigger(
            rx.button(
                rx.icon("circle-user", size=18),
                rx.text(AuthState.username, display=["none", "none", "block"]),
                variant="soft",
                size="2",
            )
        ),
        rx.menu.content(
            rx.menu.item(
                rx.hstack(rx.text(AuthState.username), rx.badge(AuthState.role_label)),
                disabled=True,
            ),
            rx.menu.separator(),
            rx.menu.item("Cerrar sesión", color="red", on_click=AuthState.logout),
        ),
    )


def parcel_selector() -> rx.Component:
    return rx.flex(
        rx.box(
            rx.heading(DashboardState.parcel_name, size="7"),
            rx.text(DashboardState.parcel_info, color_scheme="gray"),
        ),
        rx.spacer(),
        rx.select.root(
            rx.select.trigger(placeholder="Parcela"),
            rx.select.content(
                rx.foreach(
                    DashboardState.parcels,
                    lambda p: rx.select.item(p["name"], value=p["id"]),
                )
            ),
            value=DashboardState.parcel_id,
            on_change=DashboardState.set_parcel,
        ),
        direction=rx.breakpoints(initial="column", sm="row"),
        gap="3",
        width="100%",
        align=rx.breakpoints(initial="start", sm="center"),
    )


def sensor_card(card: SensorCard) -> rx.Component:
    color = rx.match(card.status, ("alerta", "red"), ("sin_datos", "gray"), VERDE)
    selected = DashboardState.selected_sensor == card.sensor_id
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.box(sensor_icon(card.type), color=rx.color(color, 11)),
                rx.text(card.label, weight="medium"),
                rx.spacer(),
                # Solo el técnico puede cambiar los umbrales
                rx.cond(
                    DashboardState.is_tecnico,
                    rx.icon_button(
                        rx.icon("sliders-horizontal", size=14),
                        size="1",
                        variant="ghost",
                        title="Configurar umbrales",
                        on_click=DashboardState.open_thresholds(card.sensor_id).stop_propagation,
                    ),
                ),
                rx.badge(
                    rx.match(card.status, ("alerta", "Alerta"), ("sin_datos", "Sin datos"), "OK"),
                    color_scheme=color,
                ),
                width="100%",
                align="center",
            ),
            rx.hstack(
                rx.heading(card.value, size="8"),
                rx.text(card.unit, size="4", color_scheme="gray"),
                align="baseline",
                spacing="1",
            ),
            rx.text(card.range_text, size="1", color_scheme="gray"),
            rx.text("Última lectura: ", card.updated, size="1", color_scheme="gray"),
            spacing="2",
            width="100%",
        ),
        on_click=DashboardState.select_sensor(card.sensor_id),
        cursor="pointer",
        border=rx.cond(selected, f"2px solid {rx.color(VERDE, 9)}", "2px solid transparent"),
        width="100%",
    )


def chart_panel() -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.flex(
                rx.heading("Histórico: ", DashboardState.selected_label, size="4"),
                rx.spacer(),
                rx.segmented_control.root(
                    *[rx.segmented_control.item(r, value=r) for r in RANGES],
                    value=DashboardState.range_label,
                    on_change=DashboardState.set_range,
                ),
                direction=rx.breakpoints(initial="column", sm="row"),
                gap="2",
                width="100%",
            ),
            rx.recharts.area_chart(
                rx.recharts.cartesian_grid(stroke_dasharray="3 3", opacity=0.4),
                rx.recharts.area(
                    data_key="valor",
                    type_="monotone",
                    stroke=rx.color(VERDE, 9),
                    fill=rx.color(VERDE, 4),
                    dot=False,
                    is_animation_active=False,
                ),
                rx.recharts.x_axis(data_key="hora", min_tick_gap=40, font_size=12),
                rx.recharts.y_axis(width=50, font_size=12),
                rx.recharts.graphing_tooltip(),
                data=DashboardState.chart_data,
                width="100%",
                height=300,
            ),
            width="100%",
        ),
        width="100%",
    )


def alert_row(alert: AlertItem) -> rx.Component:
    return rx.callout.root(
        rx.callout.icon(rx.icon("triangle-alert")),
        rx.flex(
            rx.box(
                rx.text(alert.message, weight="medium", size="2"),
                rx.text(alert.when, size="1", color_scheme="gray"),
            ),
            rx.spacer(),
            rx.button(
                "Revisada",
                size="1",
                variant="soft",
                on_click=DashboardState.ack(alert.id),
            ),
            gap="2",
            width="100%",
            align="center",
        ),
        color_scheme=rx.cond(alert.type == "HIGH", "red", "orange"),
        width="100%",
    )


def alerts_panel() -> rx.Component:
    return rx.card(
        rx.vstack(
            rx.hstack(
                rx.heading("Alertas", size="4"),
                rx.badge(DashboardState.alerts.length(), color_scheme="red"),
                align="center",
            ),
            rx.cond(
                DashboardState.alerts.length() > 0,
                rx.vstack(rx.foreach(DashboardState.alerts, alert_row), width="100%"),
                rx.text("Todo en orden, no hay alertas pendientes.", color_scheme="gray"),
            ),
            width="100%",
        ),
        width="100%",
    )


def thresholds_dialog() -> rx.Component:
    """Diálogo para que el técnico cambie los umbrales de alerta de un sensor."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Umbrales de alerta"),
            rx.dialog.description(DashboardState.edit_label, margin_bottom="1em"),
            rx.form(
                rx.vstack(
                    rx.hstack(
                        rx.box(
                            rx.text("Mínimo", size="2", weight="medium"),
                            rx.input(name="low", default_value=DashboardState.edit_low,
                                     placeholder="Sin mínimo", input_mode="decimal"),
                            width="100%",
                        ),
                        rx.box(
                            rx.text("Máximo", size="2", weight="medium"),
                            rx.input(name="high", default_value=DashboardState.edit_high,
                                     placeholder="Sin máximo", input_mode="decimal"),
                            width="100%",
                        ),
                        width="100%",
                    ),
                    rx.text("Deja un campo vacío para no tener ese límite.",
                            size="1", color_scheme="gray"),
                    rx.cond(
                        DashboardState.edit_error != "",
                        rx.text(DashboardState.edit_error, color_scheme="red", size="2"),
                    ),
                    rx.hstack(
                        rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray",
                                                  type="button")),
                        rx.button("Guardar", type="submit"),
                        justify="end",
                        width="100%",
                    ),
                    spacing="3",
                ),
                on_submit=DashboardState.save_thresholds,
            ),
            max_width="420px",
        ),
        open=DashboardState.edit_open,
        on_open_change=DashboardState.set_edit_open,
    )


def index() -> rx.Component:
    return rx.box(
        navbar(DashboardState.last_update),
        thresholds_dialog(),
        # Refresca los datos cada 5 segundos (tiempo casi real)
        rx.moment(interval=5000, on_change=DashboardState.refresh, display="none"),
        rx.vstack(
            parcel_selector(),
            rx.cond(
                DashboardState.cards.length() == 0,
                rx.callout(
                    "Este campo todavía no tiene sensores. Cuando se instalen, "
                    "sus datos aparecerán aquí.",
                    icon="info",
                    width="100%",
                ),
            ),
            rx.grid(
                rx.foreach(DashboardState.cards, sensor_card),
                columns=rx.breakpoints(initial="1", sm="2", lg="4"),
                spacing="4",
                width="100%",
            ),
            rx.grid(
                chart_panel(),
                alerts_panel(),
                columns=rx.breakpoints(initial="1", lg="2"),
                spacing="4",
                width="100%",
            ),
            # Atribución obligatoria por la licencia CC BY 4.0 de Open-Meteo
            rx.text(
                "Sensores de demostración con datos meteorológicos reales de ",
                rx.link("Open-Meteo.com", href="https://open-meteo.com/", is_external=True),
                " (CC BY 4.0).",
                size="1",
                color_scheme="gray",
            ),
            spacing="5",
            padding=["1em", "1em", "2em"],
            max_width="1280px",
            margin_x="auto",
        ),
    )


def login() -> rx.Component:
    """Página de inicio de sesión."""
    return rx.center(
        rx.card(
            rx.vstack(
                rx.hstack(
                    rx.icon("leaf", size=32, color=rx.color(VERDE, 9)),
                    rx.heading("Agronova", size="7"),
                    align="center",
                ),
                rx.text("Monitoriza tus parcelas en tiempo real", color_scheme="gray"),
                rx.form(
                    rx.vstack(
                        rx.text("Usuario", size="2", weight="medium"),
                        rx.input(name="username", placeholder="usuario", auto_focus=True,
                                 auto_complete="username", size="3", width="100%"),
                        rx.text("Contraseña", size="2", weight="medium"),
                        rx.input(name="password", type="password", placeholder="••••••••",
                                 auto_complete="current-password", size="3", width="100%"),
                        rx.cond(
                            AuthState.login_error != "",
                            rx.callout(AuthState.login_error, icon="circle-alert",
                                       color_scheme="red", size="1", width="100%"),
                        ),
                        rx.button("Entrar", type="submit", size="3", width="100%"),
                        spacing="2",
                        width="100%",
                    ),
                    on_submit=AuthState.login,
                    reset_on_submit=False,
                    width="100%",
                ),
                rx.text(
                    "Demo: usuario admin · contraseña admin",
                    size="1", color_scheme="gray",
                ),
                spacing="4",
                align="center",
                width="100%",
            ),
            size="4",
            width="100%",
            max_width="400px",
        ),
        min_height="100vh",
        padding="1em",
    )


def mapa() -> rx.Component:
    """Página del mapa de campos (contenido en pages/mapa.py)."""
    return rx.box(navbar(), mapa_content())


# Si la base de datos es de una versión anterior, añade las tablas/columnas nuevas.
upgrade_schema()

# La API REST se monta dentro del backend de Reflex (puerto 8000).
app = rx.App(api_transformer=api)
app.add_page(index, title="Agronova · Panel", on_load=DashboardState.load)
app.add_page(mapa, route="/mapa", title="Agronova · Mapa de campos", on_load=MapState.load)
app.add_page(login, route="/login", title="Agronova · Entrar",
             on_load=AuthState.redirect_if_logged_in)
