# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Aplicación Reflex de Agronova: páginas e interfaz."""

import reflex as rx

from .api import api
from .state import RANGES, AlertItem, DashboardState, SensorCard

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


def navbar() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.icon("leaf", size=28, color=rx.color(VERDE, 9)),
            rx.heading("Agronova", size="6"),
            align="center",
            spacing="2",
        ),
        rx.spacer(),
        rx.hstack(
            rx.text("Actualizado ", DashboardState.last_update, size="1", color_scheme="gray"),
            rx.color_mode.button(),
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


def index() -> rx.Component:
    return rx.box(
        navbar(),
        # Refresca los datos cada 5 segundos (tiempo casi real)
        rx.moment(interval=5000, on_change=DashboardState.refresh, display="none"),
        rx.vstack(
            parcel_selector(),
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
            spacing="5",
            padding=["1em", "1em", "2em"],
            max_width="1280px",
            margin_x="auto",
        ),
    )


# La API REST se monta dentro del backend de Reflex (puerto 8000).
app = rx.App(api_transformer=api)
app.add_page(index, title="Agronova · Panel", on_load=DashboardState.load)
