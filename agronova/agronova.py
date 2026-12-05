# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Aplicación Reflex de Agronova: páginas e interfaz.

Diseño: dashboard profesional claro. Colores y tipografía en assets/agronova.css
(variables --nv-*). Cada tipo de sensor tiene su color.

Ojo con los puntos de corte: las props de Radix (columns, direction...) usan
xs = 520 px, sm = 768 px, md = 1024 px, lg = 1280 px; las listas de estilo
(display=[...]) usan los de Reflex: 30em, 48em, 62em...
"""

import reflex as rx

from .api import api
from .components.avatar import avatar
from .db import upgrade_schema
from .pages.cuaderno import FieldNotebookState, notebook_content
from .pages.ajustes import ajustes_content
from .pages.cultivos import crop_create_dialog, crop_image, crop_picker_dialog, cultivos_content
from .pages.mapa import field_type_icon, mapa_content
from .pages.usuarios import usuarios_content
from .state import (CUSTOM_RANGE, RANGES, AlertItem, AuthState, CropsState, DashboardState, MapState,
                    SensorCard, SettingsState, UsersState)

SOLO_ESCRITORIO = ["none", "none", "none", "flex"]  # se ve a partir de 62em (~990 px)
SOLO_MOVIL = ["flex", "flex", "flex", "none"]


def direction_color(direction) -> rx.Var:
    """Color según el valor esté bien, demasiado alto o demasiado bajo."""
    return rx.match(
        direction,
        ("alto", "var(--nv-peligro)"),
        ("bajo", "var(--nv-frio)"),
        ("sin_datos", "var(--nv-gris)"),
        "var(--nv-ok)",
    )


def direction_soft(direction) -> rx.Var:
    return rx.match(
        direction,
        ("alto", "var(--nv-peligro-suave)"),
        ("bajo", "var(--nv-frio-suave)"),
        ("sin_datos", "var(--nv-neutro)"),
        "var(--nv-ok-suave)",
    )


def direction_text(direction) -> rx.Var:
    return rx.match(direction, ("alto", "Alto"), ("bajo", "Bajo"), ("sin_datos", "Sin datos"), "Normal")


def sensor_icon(sensor_type, size: int = 18) -> rx.Component:
    return rx.match(
        sensor_type,
        ("temperatura", rx.icon("thermometer", size=size)),
        ("humedad_suelo", rx.icon("sprout", size=size)),
        ("humedad_ambiental", rx.icon("droplets", size=size)),
        ("luminosidad", rx.icon("sun", size=size)),
        ("co2", rx.icon("cloud", size=size)),
        ("temperatura_suelo", rx.icon("thermometer-sun", size=size)),
        ("conductividad", rx.icon("zap", size=size)),
        ("mojado_hoja", rx.icon("leaf", size=size)),
        ("viento", rx.icon("wind", size=size)),
        rx.icon("activity", size=size),
    )


def pill(*children, color: rx.Var | str, background: rx.Var | str, **props) -> rx.Component:
    """Etiqueta redondeada pequeña (estado, tendencia...)."""
    return rx.hstack(
        *children,
        spacing="1",
        align="center",
        border_radius="999px",
        font_weight="700",
        style={"color": color, "background": background, "white-space": "nowrap"},
        **{"padding": "3px 10px", "font_size": "12px", **props},
    )


# ---------------------------------------------------------------- marca y navegación


def logo(claro: bool = False, completo: bool = False, ancho: str = "200px") -> rx.Component:
    """Logo de Agronova (assets/logo*.png, sacados de docs/img/logo-original.png)."""
    if completo:
        if claro:
            return rx.image(src="/logo-claro.png", alt="Agronova, soluciones agrícolas",
                            width=ancho, height="auto")
        return rx.color_mode_cond(
            light=rx.image(src="/logo.png", alt="Agronova, soluciones agrícolas", width=ancho, height="auto"),
            dark=rx.image(src="/logo-claro.png", alt="Agronova, soluciones agrícolas", width=ancho,
                          height="auto"),
        )
    return rx.hstack(
        rx.image(src="/logo-icono.png", alt="", width="36px", height="36px"),
        rx.text("AGRONOVA", font_size="19px", font_weight="800",
                style={"letter-spacing": "0.01em",
                       "color": "#ffffff" if claro else "var(--nv-marca-oscura)"}),
        align="center",
        spacing="2",
    )


def is_active(href: str) -> rx.Var:
    """True si estamos en esa página (la de inicio de Reflex se llama "/index")."""
    path = rx.State.router.page.path
    if href == "/":
        return (path == "/") | (path == "/index")
    return path == href


def side_link(text: str, icon: str, href: str) -> rx.Component:
    active = is_active(href)
    return rx.link(
        rx.icon(icon, size=18),
        text,
        href=href,
        class_name="nv-lateral-item",
        custom_attrs={"data-activo": active},
        underline="none",
    )


def parcel_link(p: dict) -> rx.Component:
    """Invernadero en la barra lateral, con un punto de color según su estado."""
    active = DashboardState.parcel_id == p["id"]
    dot = rx.match(p["status"], ("alerta", "var(--nv-peligro)"), ("ok", "var(--nv-ok)"),
                   "var(--nv-gris-claro)")
    return rx.box(
        rx.box(width="8px", height="8px", border_radius="50%", background=dot, flex_shrink="0"),
        rx.box(
            rx.text(p["name"], size="2", weight="bold"),
            rx.text(p["zone"], size="1", style={"color": "var(--nv-gris-claro)", "font-weight": "500"}),
        ),
        class_name="nv-lateral-item",
        custom_attrs={"data-activo": active},
        on_click=DashboardState.set_parcel(p["id"]),
    )


def theme_toggle() -> rx.Component:
    """Cambia entre modo claro y modo oscuro (se recuerda en el navegador)."""
    return rx.box(
        rx.color_mode_cond(light=rx.icon("moon", size=18), dark=rx.icon("sun", size=18)),
        rx.color_mode_cond(light="Modo oscuro", dark="Modo claro"),
        class_name="nv-lateral-item",
        on_click=rx.toggle_color_mode,
        role="button",
        tab_index=0,
        margin_bottom="8px",
    )


def user_card() -> rx.Component:
    return rx.hstack(
        rx.link(avatar(AuthState.avatar, AuthState.initials, size="38px"), href="/ajustes"),
        rx.link(
            rx.text(AuthState.display_name, size="2", weight="bold", style={"color": "var(--nv-texto)"}),
            rx.text(AuthState.role_label, size="1", style={"color": "var(--nv-gris)"}),
            href="/ajustes",
            underline="none",
            min_width="0",
            title="Ajustes de tu cuenta",
        ),
        rx.spacer(),
        rx.icon_button(
            rx.icon("log-out", size=16),
            variant="ghost",
            color_scheme="gray",
            title="Cerrar sesión",
            aria_label="Cerrar sesión",
            on_click=AuthState.logout,
        ),
        align="center",
        width="100%",
        padding="12px",
        border_radius="12px",
        background="var(--nv-fondo)",
    )


def sidebar(with_parcels: bool) -> rx.Component:
    return rx.vstack(
        rx.box(logo(completo=True, ancho="136px"), padding="2px 8px 18px"),
        rx.text("Menú", size="1", weight="bold", style={"color": "var(--nv-gris-claro)"},
                padding_left="12px"),
        side_link("Panel", "layout-dashboard", "/"),
        side_link("Mapa de campos", "map", "/mapa"),
        side_link("Cultivos", "sprout", "/cultivos"),
        side_link("Cuaderno", "notebook-pen", "/cuaderno"),
        rx.cond(AuthState.is_admin, side_link("Usuarios", "users", "/usuarios")),
        side_link("Ajustes", "settings", "/ajustes"),
        rx.vstack(
            rx.text("Invernaderos", size="1", weight="bold",
                    style={"color": "var(--nv-gris-claro)"}, padding_left="12px", margin_top="20px"),
            rx.foreach(DashboardState.parcels, parcel_link),
            spacing="1",
            width="100%",
        ) if with_parcels else rx.fragment(),
        rx.spacer(),
        theme_toggle(),
        user_card(),
        spacing="1",
        width="260px",
        min_width="260px",
        height="100vh",
        position="sticky",
        top="0",
        padding="20px 14px",
        background="var(--nv-tarjeta)",
        border_right="1px solid var(--nv-borde)",
        display=SOLO_ESCRITORIO,
    )


def mobile_bar() -> rx.Component:
    """Barra superior en el móvil: logo, modo claro/oscuro y tu foto (lleva a Ajustes)."""
    return rx.hstack(
        rx.link(
            rx.hstack(
                rx.image(src="/logo-icono.png", alt="", width="32px", height="32px"),
                rx.text("AGRONOVA", font_size="17px", font_weight="800",
                        style={"color": "var(--nv-marca-oscura)", "letter-spacing": "0.01em"}),
                spacing="2",
                align="center",
            ),
            href="/",
            underline="none",
        ),
        rx.spacer(),
        rx.color_mode.button(variant="ghost", color_scheme="gray", size="2"),
        rx.link(avatar(AuthState.avatar, AuthState.initials, size="34px"), href="/ajustes",
                aria_label="Ajustes de tu cuenta"),
        align="center",
        spacing="3",
        width="100%",
        padding="10px 16px",
        background="color-mix(in srgb, var(--nv-tarjeta) 92%, transparent)",
        style={"backdrop_filter": "blur(10px)"},
        border_bottom="1px solid var(--nv-borde)",
        position="sticky",
        top="0",
        z_index="10",
        display=SOLO_MOVIL,
    )


def tab(text: str, icon: str, href: str) -> rx.Component:
    active = is_active(href)
    return rx.link(
        rx.box(rx.icon(icon, size=20), class_name="nv-pestana-icono"),
        text,
        href=href,
        class_name="nv-pestana",
        custom_attrs={"data-activo": active},
        underline="none",
    )


def bottom_tabs() -> rx.Component:
    """Barra de pestañas abajo, como en las apps del móvil (en escritorio se oculta por CSS)."""
    return rx.el.nav(
        tab("Panel", "layout-dashboard", "/"),
        tab("Mapa", "map", "/mapa"),
        tab("Cultivos", "sprout", "/cultivos"),
        tab("Cuaderno", "notebook-pen", "/cuaderno"),
        rx.cond(AuthState.is_admin, tab("Usuarios", "users", "/usuarios")),
        tab("Ajustes", "settings", "/ajustes"),
        class_name="nv-pestanas",
        aria_label="Navegación",
    )


def shell(content: rx.Component, with_parcels: bool = False) -> rx.Component:
    """Estructura común: barra lateral (escritorio) o barra superior (móvil) + contenido."""
    return rx.flex(
        sidebar(with_parcels),
        rx.box(
            mobile_bar(),
            content,
            flex="1",
            min_width="0",
            padding_bottom=["84px", "84px", "84px", "0"],  # hueco para las pestañas del móvil
        ),
        bottom_tabs(),
        min_height="100vh",
        background="var(--nv-fondo)",
    )


# ---------------------------------------------------------------- cabecera del panel


def status_chip(icon, text, active) -> rx.Component:
    return rx.hstack(
        icon,
        rx.text(text, size="2", weight="medium", white_space="nowrap"),
        spacing="2",
        align="center",
        flex_shrink="0",
        padding="6px 12px",
        border_radius="999px",
        background="var(--nv-tarjeta)",
        border="1px solid var(--nv-borde)",
        style={"color": rx.cond(active, "var(--nv-texto)", "var(--nv-gris)")},
    )


def page_header() -> rx.Component:
    return rx.vstack(
        rx.flex(
            rx.box(
                rx.text("Invernaderos", size="2", weight="medium", style={"color": "var(--nv-gris)"},
                        display=SOLO_ESCRITORIO),
                rx.heading(DashboardState.parcel_name, size="8", weight="bold",
                           style={"letter-spacing": "-0.035em"}, display=["none", "none", "none", "block"]),
                # En el móvil el nombre es un desplegable para cambiar de invernadero
                rx.box(
                    rx.select.root(
                        rx.select.trigger(variant="ghost", style={"font_size": "22px", "font_weight": "800",
                                                                  "letter-spacing": "-0.03em",
                                                                  "padding_left": "0"}),
                        rx.select.content(
                            rx.foreach(DashboardState.parcels,
                                       lambda p: rx.select.item(p["name"], value=p["id"]))
                        ),
                        value=DashboardState.parcel_id,
                        on_change=DashboardState.set_parcel,
                    ),
                    display=["block", "block", "block", "none"],
                    margin_left="0",
                ),
                rx.hstack(
                    rx.hstack(field_type_icon(DashboardState.parcel_field_type_key, size=15),
                              rx.text(DashboardState.parcel_field_type),
                              spacing="1", align="center"),
                    rx.hstack(rx.icon("map-pin", size=15), rx.text(DashboardState.parcel_location),
                              spacing="1", align="center"),
                    rx.cond(DashboardState.parcel_zone != "",
                            pill(DashboardState.parcel_zone, color="var(--nv-marca-oscura)",
                                 background="var(--nv-marca-suave)")),
                    spacing=rx.breakpoints(initial="2", sm="4"),
                    align="center",
                    wrap="wrap",
                    margin_top=["2px", "6px"],
                    font_size=["12.5px", "14px"],
                    style={"color": "var(--nv-gris)", "row-gap": "4px"},
                ),
                flex="1",
                min_width="0",
            ),
            rx.spacer(),
            rx.hstack(
                rx.box(class_name="nv-latido"),
                rx.text("Última actualización", size="2", weight="bold", display=["none", "block"]),
                rx.text(DashboardState.last_update, size="2",
                        style={"color": "var(--nv-gris)", "font-variant-numeric": "tabular-nums"}),
                spacing="2",
                align="center",
                padding="8px 14px",
                class_name="nv-tarjeta",
                border_radius="999px",
                flex_shrink="0",
                display=["none", "flex"],
            ),
            direction="row",
            gap="3",
            width="100%",
            align=rx.breakpoints(initial="start", sm="end"),
        ),
        rx.hstack(
            # En el móvil la hora de actualización va aquí, con los demás chips
            rx.hstack(
                rx.box(class_name="nv-latido"),
                rx.text(DashboardState.last_update, size="2", weight="medium",
                        style={"font-variant-numeric": "tabular-nums"}),
                spacing="2",
                align="center",
                flex_shrink="0",
                padding="6px 12px",
                border_radius="999px",
                background="var(--nv-tarjeta)",
                border="1px solid var(--nv-borde)",
                display=["flex", "none"],
            ),
            status_chip(rx.cond(DashboardState.is_day, rx.icon("sun", size=15), rx.icon("moon", size=15)),
                        rx.cond(DashboardState.is_day, "De día", "De noche"), True),
            status_chip(rx.icon("wind", size=15),
                        rx.cond(DashboardState.vents_open, "Ventanas abiertas", "Ventanas cerradas"),
                        DashboardState.vents_open),
            status_chip(rx.icon("droplets", size=15),
                        rx.cond(DashboardState.irrigating, "Regando ahora", "Sin riego ahora"),
                        DashboardState.irrigating),
            rx.spacer(),
            rx.cond(
                DashboardState.is_tecnico,
                rx.button(rx.icon("radio", size=15), "Sensores", variant="soft", radius="full",
                          size="2", flex_shrink="0", on_click=DashboardState.open_sensors),
            ),
            spacing="2",
            width="100%",
            overflow_x="auto",
            class_name="nv-sin-barra",
        ),
        spacing=rx.breakpoints(initial="3", sm="4"),
        width="100%",
    )


# ---------------------------------------------------------------- cultivos plantados


def planting_chip(p: dict) -> rx.Component:
    return rx.hstack(
        rx.box(crop_image(p["image"], p["emoji"], height="52px", radius="10px"),
               width="64px", flex_shrink="0"),
        rx.box(
            rx.text(p["name"], size="2", weight="bold"),
            rx.cond(p["variety"] != "",
                    rx.text(p["variety"], size="1", style={"color": "var(--nv-gris)"},
                            white_space="nowrap", overflow="hidden", text_overflow="ellipsis",
                            max_width="180px")),
            rx.text(p["since"], size="1", style={"color": "var(--nv-gris)"}, title=p["date"]),
            min_width="0",
        ),
        rx.icon_button(rx.icon("x", size=14), size="1", variant="ghost", color_scheme="gray",
                       aria_label="Quitar este cultivo del campo", title="Quitar del campo",
                       on_click=DashboardState.remove_planting(p["id"])),
        spacing="3",
        align="center",
        padding="6px 8px 6px 6px",
        class_name="nv-tarjeta",
        flex_shrink="0",
    )


def crop_limit_item(item: dict) -> rx.Component:
    """Un tipo de sensor con el límite recomendado y, si cambia, el que tiene ahora."""
    return rx.box(
        rx.hstack(rx.box(sensor_icon(item["type"], 15), color="var(--nv-marca)"),
                  rx.text(item["label"], size="1", weight="bold"), spacing="1", align="center"),
        rx.text(item["recommended"], size="3", weight="bold", margin_top="2px"),
        rx.cond(item["changes"] != "",
                rx.text("Ahora: ", item["current"], size="1", style={"color": "var(--nv-gris)"}),
                rx.text("Ya está así", size="1", style={"color": "var(--nv-ok)"})),
        padding="8px 12px",
        border_radius="10px",
        background="var(--nv-tarjeta)",
        border="1px solid var(--nv-borde)",
        min_width="150px",
    )


def crop_limits_box() -> rx.Component:
    """Aviso con los límites que conviene poner a los sensores según lo plantado."""
    return rx.cond(
        DashboardState.crop_limits_pending,
        rx.vstack(
            rx.flex(
                rx.hstack(
                    rx.center(rx.icon("sprout", size=18), width="36px", height="36px",
                              border_radius="10px", background="var(--nv-marca)", color="white",
                              flex_shrink="0"),
                    rx.box(
                        rx.text("Límites recomendados para ", DashboardState.crop_limits_crops,
                                size="2", weight="bold"),
                        rx.text("Los sensores de este campo tienen otros límites. Con estos, las "
                                "alertas avisan según lo que necesita lo plantado.",
                                size="1", style={"color": "var(--nv-gris)"}),
                        min_width="0",
                    ),
                    spacing="3",
                    align="center",
                    flex="1",
                ),
                rx.cond(
                    DashboardState.is_tecnico,
                    rx.button(rx.icon("check", size=16), "Aplicar a los sensores",
                              on_click=DashboardState.apply_crop_limits, flex_shrink="0"),
                    rx.text("Tu técnico puede aplicarlos.", size="1",
                            style={"color": "var(--nv-gris)"}, flex_shrink="0"),
                ),
                direction=rx.breakpoints(initial="column", sm="row"),
                gap="3",
                align=rx.breakpoints(initial="start", sm="center"),
                width="100%",
            ),
            rx.flex(rx.foreach(DashboardState.crop_limits, crop_limit_item), wrap="wrap", gap="2",
                    width="100%"),
            rx.cond(DashboardState.crop_limits_conflict != "",
                    rx.text("Para la ", DashboardState.crop_limits_conflict, " no hay un rango que "
                            "sirva a todos los cultivos: decide el técnico.", size="1",
                            style={"color": "var(--nv-gris)"})),
            spacing="3",
            padding="14px",
            border_radius="14px",
            background="var(--nv-marca-suave)",
            border="1px solid var(--nv-marca)",
            width="100%",
        ),
    )


def plantings_row() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.text("Cultivos plantados", size="3", weight="bold"),
            rx.text(DashboardState.plantings.length(), size="2", style={"color": "var(--nv-gris)"}),
            rx.cond(
                (DashboardState.crop_limits.length() > 0) & ~DashboardState.crop_limits_pending,
                pill(rx.icon("check", size=12), "Límites ajustados a estos cultivos",
                     color="var(--nv-ok)", background="var(--nv-ok-suave)"),
            ),
            align="center",
            spacing="2",
            wrap="wrap",
        ),
        rx.box(
            rx.hstack(
                rx.foreach(DashboardState.plantings, planting_chip),
                rx.button(rx.icon("plus", size=16), "Añadir cultivo", variant="soft", size="3",
                          on_click=DashboardState.open_picker, height="66px", flex_shrink="0",
                          border="1px dashed var(--nv-marca)"),
                spacing="3",
                align="center",
                padding_bottom="4px",
            ),
            width="100%",
            overflow_x="auto",
            class_name="nv-sin-barra",
        ),
        crop_limits_box(),
        spacing="2",
        width="100%",
    )


# ---------------------------------------------------------------- tarjetas KPI


def range_bar(card: SensorCard) -> rx.Component:
    """Barra con la zona correcta y una marca en el valor actual."""
    return rx.box(
        rx.box(position="absolute", top="0", bottom="0",
               left=f"{card.band_lo}%", width=f"{card.band_hi - card.band_lo}%",
               background=card.color_soft, border_radius="999px",
               border=f"1px solid {card.color}"),
        rx.box(position="absolute", top="-4px", width="12px", height="14px",
               left=f"calc({card.pos}% - 6px)", border_radius="4px",
               background=direction_color(card.direction), border="2px solid white",
               box_shadow="0 1px 4px rgba(15,23,42,.3)", style={"transition": "left .6s ease"}),
        position="relative",
        height="6px",
        border_radius="999px",
        background="var(--nv-pista)",
        width="100%",
        title=card.range_text,
    )


def kpi_card(card: SensorCard) -> rx.Component:
    selected = DashboardState.selected_sensor == card.sensor_id
    return rx.box(
        rx.hstack(
            rx.center(sensor_icon(card.type, 18), width=["32px", "38px"], height=["32px", "38px"],
                      border_radius="10px", background=card.color_soft, color=card.color, flex_shrink="0"),
            rx.spacer(),
            pill(direction_text(card.direction), color=direction_color(card.direction),
                 background=direction_soft(card.direction)),
            align="center",
            width="100%",
        ),
        rx.text(card.label, size="2", weight="bold", margin_top="10px",
                style={"color": "var(--nv-gris)"}, white_space="nowrap", overflow="hidden",
                text_overflow="ellipsis"),
        rx.hstack(
            rx.text(card.value, class_name="nv-cifra", font_size=["1.75rem", "2.2rem", "2.4rem", "2.6rem"]),
            rx.text(card.unit, size=rx.breakpoints(initial="2", sm="4"), weight="bold",
                    style={"color": "var(--nv-gris-claro)"}),
            align="baseline",
            spacing="1",
            margin_top="4px",
        ),
        rx.hstack(
            pill(
                rx.match(card.trend, ("up", rx.icon("arrow-up-right", size=13)),
                         ("down", rx.icon("arrow-down-right", size=13)), rx.icon("arrow-right", size=13)),
                rx.cond(card.delta != "", card.delta, "Estable"),
                color="var(--nv-gris)", background="var(--nv-neutro)",
                font_size=["10.5px", "12px"], padding=["2px 7px", "3px 10px"],
            ),
            rx.spacer(),
            rx.cond(
                DashboardState.is_tecnico,
                rx.icon_button(rx.icon("sliders-horizontal", size=14), size="1", variant="ghost",
                               color_scheme="gray", title="Cambiar límites de alerta",
                               aria_label="Cambiar límites de alerta",
                               on_click=DashboardState.open_thresholds(card.sensor_id).stop_propagation),
            ),
            margin_top="8px",
            align="center",
            width="100%",
        ),
        rx.box(
            rx.recharts.area_chart(
                rx.recharts.area(data_key="v", stroke=card.color, stroke_width=2.5,
                                 fill=f"color-mix(in srgb, {card.color} 16%, transparent)",
                                 dot=False, type_="monotone",
                                 is_animation_active=False),
                rx.recharts.y_axis(hide=True, domain=["dataMin", "dataMax"]),
                data=card.spark,
                width="100%",
                height="100%",
                margin={"top": 8, "bottom": 0, "left": 0, "right": 0},
            ),
            margin_x="-4px",
            margin_top="6px",
            height=["44px", "56px", "64px"],
        ),
        range_bar(card),
        rx.text(card.range_text, size="1", margin_top="8px", style={"color": "var(--nv-gris)"},
                display=["none", "block"]),
        on_click=DashboardState.select_sensor(card.sensor_id),
        role="button",
        tab_index=0,
        aria_pressed=selected,
        padding=["12px 12px 12px", "18px 18px 16px"],
        class_name="nv-tarjeta nv-pulsable",
        border=rx.cond(selected, f"2px solid {card.color}", "1px solid var(--nv-borde)"),
        box_shadow=rx.cond(selected, "var(--nv-sombra-fuerte)", "var(--nv-sombra)"),
        width="100%",
    )


# ---------------------------------------------------------------- gráfica principal


def chart_card() -> rx.Component:
    return rx.vstack(
        rx.flex(
            rx.box(
                rx.text(DashboardState.selected_label, size="4", weight="bold"),
                rx.text("Evolución ", DashboardState.range_title,
                        rx.cond(DashboardState.has_thresholds,
                                ". La franja verde marca los valores correctos.", "."),
                        size="2", style={"color": "var(--nv-gris)"}),
            ),
            rx.spacer(),
            rx.hstack(
                rx.segmented_control.root(
                    *[rx.segmented_control.item(r, value=r) for r in [*RANGES, CUSTOM_RANGE]],
                    value=DashboardState.range_label,
                    on_change=DashboardState.set_range,
                    radius="full",
                    size=rx.breakpoints(initial="1", sm="2"),
                    flex=rx.breakpoints(initial="1 1 100%", md="0 0 auto"),
                    min_width="0",
                ),
                rx.tooltip(
                    rx.button(rx.icon("download", size=15), "CSV", size="2", variant="soft",
                              color_scheme="green", radius="full",
                              on_click=DashboardState.download_csv,
                              aria_label="Descargar las lecturas del periodo en CSV"),
                    content="Descarga las lecturas de todos los sensores del campo en este periodo",
                ),
                spacing="2",
                align="center",
                wrap="wrap",
                width=rx.breakpoints(initial="100%", md="auto"),
            ),
            direction=rx.breakpoints(initial="column", md="row"),
            gap="3",
            width="100%",
            align=rx.breakpoints(initial="start", md="center"),
        ),
        rx.cond(DashboardState.custom_range, date_range_picker()),
        rx.box(
            rx.recharts.area_chart(
                rx.recharts.cartesian_grid(stroke_dasharray="4 4", vertical=False, stroke="var(--nv-rejilla)"),
                rx.recharts.reference_area(y1=DashboardState.chart_low, y2=DashboardState.chart_high,
                                           fill="var(--nv-franja)", fill_opacity=1, if_overflow="hidden"),
                # Bordes de la franja: el mínimo y el máximo del sensor
                rx.recharts.reference_line(y=DashboardState.chart_low, stroke="var(--nv-ok)",
                                           stroke_dasharray="6 4", stroke_opacity=0.7, if_overflow="hidden"),
                rx.recharts.reference_line(y=DashboardState.chart_high, stroke="var(--nv-ok)",
                                           stroke_dasharray="6 4", stroke_opacity=0.7, if_overflow="hidden"),
                rx.recharts.area(data_key="valor", name="Valor", type_="monotone",
                                 stroke=DashboardState.chart_color, stroke_width=2.5,
                                 fill=f"color-mix(in srgb, {DashboardState.chart_color} 14%, transparent)",
                                 dot=False, is_animation_active=False),
                rx.recharts.x_axis(data_key="hora", min_tick_gap=56, font_size=12, tick_line=False,
                                   axis_line=False, stroke="var(--nv-eje)"),
                rx.recharts.y_axis(width=48, font_size=12, tick_line=False, axis_line=False,
                                   stroke="var(--nv-eje)", domain=DashboardState.chart_domain,
                                   ticks=DashboardState.chart_ticks, allow_data_overflow=True),
                rx.recharts.graphing_tooltip(),
                data=DashboardState.chart_data,
                width="100%",
                height="100%",
            ),
            height=["230px", "260px", "300px", "330px"],
            width="100%",
            margin_left=["-8px", "0"],
        ),
        spacing="4",
        padding=["16px", "22px"],
        class_name="nv-tarjeta",
        width="100%",
    )


def date_field(label: str, value, on_change, min_value=None, max_value=None) -> rx.Component:
    return rx.vstack(
        rx.text(label, size="1", weight="bold", style={"color": "var(--nv-gris)"}),
        rx.input(type="date", value=value, on_change=on_change, min=min_value, max=max_value,
                 size="2", radius="large", width="100%"),
        spacing="1",
        flex="1 1 130px",
        max_width="190px",
    )


def date_range_picker() -> rx.Component:
    """Las dos fechas del periodo a medida («Fechas»)."""
    return rx.flex(
        date_field("Desde", DashboardState.date_from, DashboardState.set_date_from,
                   max_value=DashboardState.date_to),
        date_field("Hasta", DashboardState.date_to, DashboardState.set_date_to,
                   min_value=DashboardState.date_from, max_value=DashboardState.today),
        rx.cond(
            DashboardState.date_error != "",
            rx.hstack(rx.icon("circle-alert", size=15), rx.text(DashboardState.date_error, size="2"),
                      align="center", spacing="1", style={"color": "var(--nv-peligro)"}),
        ),
        align="end",
        wrap="wrap",
        gap="3",
        padding="12px 14px",
        border_radius="12px",
        background="var(--nv-fondo)",
        width="100%",
    )


# ---------------------------------------------------------------- alertas


def alert_value(alert: AlertItem, color) -> rx.Component:
    """El valor grande, con el límite y cuánto se pasa al lado."""
    flecha = rx.cond(alert.direction == "alto", rx.icon("trending-up", size=20),
                     rx.icon("trending-down", size=20))
    return rx.cond(
        alert.value_text != "",
        rx.flex(
            rx.hstack(
                flecha,
                rx.text(alert.value_text, size="7", weight="bold",
                        style={"letter_spacing": "-0.02em", "line_height": "1"}),
                align="center",
                spacing="2",
                color=color,
            ),
            rx.vstack(
                rx.text(alert.limit_text, size="2", weight="bold"),
                rx.text(alert.gap_text, size="1", style={"color": "var(--nv-gris)"}),
                spacing="0",
                align="end",
            ),
            justify="between",
            align="center",
            gap="3",
            padding="12px 14px",
            border_radius="12px",
            background=direction_soft(alert.direction),
            width="100%",
        ),
        rx.text(alert.message, size="2", style={"color": "var(--nv-gris)"}),
    )


def alert_item(alert: AlertItem) -> rx.Component:
    color = direction_color(alert.direction)
    return rx.flex(
        rx.hstack(
            rx.center(sensor_icon(alert.sensor_type, 18), width="38px", height="38px",
                      border_radius="11px", background=direction_soft(alert.direction),
                      color=color, flex_shrink="0"),
            rx.box(
                rx.text(alert.sensor_label, " demasiado ", alert.adjective, size="3", weight="bold",
                        style={"line_height": "1.25"}),
                rx.cond(alert.place != "",
                        rx.text(alert.place, size="1", style={"color": "var(--nv-gris)"})),
                flex="1",
                min_width="0",
            ),
            pill(rx.icon("clock", size=12), alert.ago, color="var(--nv-gris)",
                 background="var(--nv-fondo)", font_size="12px", padding="3px 9px",
                 title=alert.when, flex_shrink="0"),
            align="start",
            spacing="3",
            width="100%",
        ),
        alert_value(alert, color),
        rx.hstack(
            rx.center(rx.icon("lightbulb", size=15), width="28px", height="28px", border_radius="8px",
                      background="var(--nv-luz-suave)", color="var(--nv-luz)", flex_shrink="0"),
            rx.box(
                rx.text("Qué hacer", size="1", weight="bold",
                        style={"color": "var(--nv-gris-claro)", "text_transform": "uppercase",
                               "letter_spacing": "0.06em"}),
                rx.text(alert.advice, size="2", weight="medium"),
            ),
            spacing="3",
            align="start",
            width="100%",
        ),
        rx.flex(
            rx.text(alert.when, size="1", style={"color": "var(--nv-gris-claro)"}),
            rx.button(rx.icon("check", size=15), "Marcar como revisada", size="2", variant="soft",
                      color_scheme="green", radius="full", on_click=DashboardState.ack(alert.id)),
            justify="between",
            align="center",
            wrap="wrap",
            gap="2",
            padding_top="12px",
            margin_top="auto",
            border_top="1px dashed var(--nv-borde)",
            width="100%",
        ),
        direction="column",
        gap="14px",
        padding="16px",
        border_radius="14px",
        border=f"1px solid color-mix(in srgb, {color} 30%, var(--nv-borde))",
        background=f"linear-gradient(180deg, color-mix(in srgb, {color} 7%, var(--nv-tarjeta)) 0, "
                   "var(--nv-tarjeta) 96px)",
        box_shadow="0 1px 2px rgba(16, 24, 40, 0.05)",
        height="100%",
        width="100%",
    )


def history_item(alert: AlertItem) -> rx.Component:
    return rx.hstack(
        rx.center(rx.icon("check", size=13), width="22px", height="22px", border_radius="999px",
                  background="var(--nv-ok-suave)", color="var(--nv-ok)", flex_shrink="0"),
        rx.box(
            rx.text(alert.sensor_label, " ", alert.adjective, size="2", weight="medium"),
            rx.text(alert.when, size="1", style={"color": "var(--nv-gris)"}),
        ),
        align="center",
        spacing="2",
    )


def alert_history_row() -> rx.Component:
    """Las alertas ya revisadas, recogidas en un botón para que no ocupen sitio."""
    return rx.cond(
        DashboardState.alert_history.length() > 0,
        rx.popover.root(
            rx.popover.trigger(
                rx.button(rx.icon("history", size=14), DashboardState.alert_history.length(),
                          " revisadas", rx.icon("chevron-down", size=14), size="1", variant="soft",
                          color_scheme="gray", radius="full"),
            ),
            rx.popover.content(
                rx.vstack(
                    rx.text("Revisadas hace poco", size="1", weight="bold",
                            style={"color": "var(--nv-gris-claro)", "text_transform": "uppercase",
                                   "letter_spacing": "0.06em"}),
                    rx.foreach(DashboardState.alert_history, history_item),
                    spacing="3",
                ),
                size="1",
                side="bottom",
                align="end",
            ),
        ),
    )


def alerts_section() -> rx.Component:
    """Alertas arriba del panel: lo primero que hay que mirar. Sin alertas, una franja fina."""
    return rx.cond(
        DashboardState.alerts.length() > 0,
        rx.vstack(
            rx.flex(
                rx.hstack(
                    rx.icon("triangle-alert", size=18, color="var(--nv-peligro)"),
                    rx.text("Alertas", size="4", weight="bold"),
                    pill(DashboardState.alerts.length(), " sin revisar", color="var(--nv-peligro)",
                         background="var(--nv-peligro-suave)"),
                    align="center",
                    spacing="2",
                ),
                rx.spacer(),
                alert_history_row(),
                align="center",
                wrap="wrap",
                gap="2",
                width="100%",
            ),
            rx.grid(
                rx.foreach(DashboardState.alerts, alert_item),
                # Reparte el ancho según cuántas alertas haya (1, 2 o 3 por fila)
                grid_template_columns="repeat(auto-fit, minmax(min(100%, 300px), 1fr))",
                spacing="3",
                width="100%",
            ),
            spacing="3",
            padding=["14px", "18px"],
            class_name="nv-tarjeta",
            border="1px solid color-mix(in srgb, var(--nv-peligro) 35%, var(--nv-borde))",
            width="100%",
        ),
        rx.flex(
            rx.hstack(
                rx.center(rx.icon("shield-check", size=18, color="var(--nv-ok)"),
                          width="34px", height="34px", border_radius="10px",
                          background="var(--nv-ok-suave)", flex_shrink="0"),
                rx.box(
                    rx.text("Todo en orden", size="2", weight="bold"),
                    rx.text("Los sensores están dentro de sus límites.", size="1",
                            style={"color": "var(--nv-gris)"}),
                ),
                align="center",
                spacing="3",
            ),
            rx.spacer(),
            alert_history_row(),
            align="center",
            wrap="wrap",
            gap="3",
            padding="12px 16px",
            class_name="nv-tarjeta",
            width="100%",
        ),
    )


# ---------------------------------------------------------------- riesgo de enfermedades


def risk_color(nivel) -> rx.Var:
    return rx.match(nivel, ("alto", "var(--nv-peligro)"), ("medio", "var(--nv-medio)"), "var(--nv-ok)")


def risk_soft(nivel) -> rx.Var:
    return rx.match(nivel, ("alto", "var(--nv-peligro-suave)"), ("medio", "var(--nv-luz-suave)"),
                    "var(--nv-ok-suave)")


def risk_item(r: dict) -> rx.Component:
    color = risk_color(r["nivel"])
    return rx.vstack(
        rx.hstack(
            rx.center(rx.icon("leaf", size=16), width="34px", height="34px", border_radius="10px",
                      background=risk_soft(r["nivel"]), color=color, flex_shrink="0"),
            rx.text(r["nombre"], size="2", weight="bold", flex="1", min_width="0"),
            pill(r["nivel_texto"], color=color, background=risk_soft(r["nivel"]), flex_shrink="0"),
            spacing="3",
            align="center",
            width="100%",
        ),
        rx.text(rx.text.strong(r["horas"], " h"), " favorables en las últimas 24 h (",
                r["condiciones"], ").", size="1", style={"color": "var(--nv-gris)"}),
        rx.hstack(
            rx.cond(r["nivel"] == "bajo",
                    rx.icon("circle-check", size=15, flex_shrink="0", color="var(--nv-ok)"),
                    rx.icon("lightbulb", size=15, flex_shrink="0", color="var(--nv-luz)")),
            rx.text(r["consejo"], size="2", weight="medium"),
            spacing="2",
            align="start",
            padding="8px 10px",
            border_radius="10px",
            background="var(--nv-fondo)",
            width="100%",
        ),
        rx.cond(r["afecta"] != "",
                rx.text("Afecta a lo plantado: ", rx.text.strong(r["afecta"]), size="1",
                        style={"color": "var(--nv-gris)"})),
        spacing="2",
        padding="14px",
        border_radius="12px",
        border="1px solid var(--nv-borde)",
        border_top=f"3px solid {color}",
        width="100%",
    )


def risk_card() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.text("Riesgo de enfermedades", size="4", weight="bold"),
            rx.text("Calculado con la temperatura y la humedad",
                    rx.cond(DashboardState.risk_leaf, " (y el mojado de hoja)", ""),
                    " de las últimas 24 horas. Es orientativo: confírmalo mirando las plantas.",
                    size="2", style={"color": "var(--nv-gris)"}),
        ),
        rx.cond(
            DashboardState.risk_available,
            rx.grid(rx.foreach(DashboardState.risks, risk_item),
                    columns=rx.breakpoints(initial="1", md="3"), spacing="3", width="100%"),
            rx.hstack(
                rx.icon("info", size=16, color="var(--nv-gris)", flex_shrink="0"),
                rx.text("Hace falta un sensor de temperatura y otro de humedad ambiente con datos "
                        "en este campo para calcular el riesgo.", size="2",
                        style={"color": "var(--nv-gris)"}),
                spacing="2",
                align="start",
            ),
        ),
        spacing="3",
        padding=["16px", "22px"],
        class_name="nv-tarjeta",
        width="100%",
    )


# ---------------------------------------------------------------- resumen 24 h


def summary_row(card: SensorCard) -> rx.Component:
    return rx.table.row(
        rx.table.row_header_cell(
            rx.hstack(rx.box(sensor_icon(card.type, 16), color=card.color), rx.text(card.label),
                      spacing="2", align="center"),
        ),
        rx.table.cell(rx.text(card.value, " ", card.unit, weight="bold")),
        rx.table.cell(card.min24),
        rx.table.cell(card.avg24),
        rx.table.cell(card.max24),
        rx.table.cell(pill(direction_text(card.direction), color=direction_color(card.direction),
                           background=direction_soft(card.direction), width="fit-content")),
        on_click=DashboardState.select_sensor(card.sensor_id),
        style={"cursor": "pointer"},
    )


def summary_item(card: SensorCard) -> rx.Component:
    """Versión del resumen para el móvil: una línea por sensor."""
    return rx.hstack(
        rx.center(sensor_icon(card.type, 16), width="32px", height="32px", border_radius="9px",
                  background=card.color_soft, color=card.color, flex_shrink="0"),
        rx.box(
            rx.text(card.label, size="2", weight="bold"),
            rx.text("Mín ", card.min24, " · Media ", card.avg24, " · Máx ", card.max24, size="1",
                    style={"color": "var(--nv-gris)"}),
            min_width="0",
            flex="1",
        ),
        rx.text(card.value, " ", card.unit, size="2", weight="bold", white_space="nowrap"),
        spacing="3",
        align="center",
        width="100%",
        padding_y="10px",
        border_bottom="1px solid var(--nv-borde)",
        on_click=DashboardState.select_sensor(card.sensor_id),
    )


def summary_card() -> rx.Component:
    return rx.vstack(
        rx.text("Resumen de las últimas 24 horas", size="4", weight="bold"),
        rx.vstack(rx.foreach(DashboardState.cards, summary_item), spacing="0", width="100%",
                  display=["flex", "flex", "none"]),
        rx.box(
            rx.table.root(
                rx.table.header(
                    rx.table.row(
                        rx.table.column_header_cell("Sensor"),
                        rx.table.column_header_cell("Ahora"),
                        rx.table.column_header_cell("Mínimo"),
                        rx.table.column_header_cell("Media"),
                        rx.table.column_header_cell("Máximo"),
                        rx.table.column_header_cell("Estado"),
                    )
                ),
                rx.table.body(rx.foreach(DashboardState.cards, summary_row)),
                variant="ghost",
                size="2",
                width="100%",
            ),
            width="100%",
            overflow_x="auto",
            display=["none", "none", "block"],
        ),
        spacing="3",
        padding=["16px", "22px"],
        class_name="nv-tarjeta",
        width="100%",
    )


# ---------------------------------------------------------------- límites (técnico)


def sensor_row(s: dict) -> rx.Component:
    deleting = DashboardState.sensor_delete_id == s["id"]
    return rx.hstack(
        rx.center(sensor_icon(s["type"], 16), width="34px", height="34px", border_radius="10px",
                  background="var(--nv-marca-suave)", color="var(--nv-marca)", flex_shrink="0"),
        rx.box(
            rx.text(s["description"], size="2", weight="bold"),
            rx.text(s["id"], " · ", s["type_label"], " · ", s["limits"], size="1",
                    style={"color": "var(--nv-gris)"}),
            flex="1",
            min_width="0",
        ),
        rx.cond(
            deleting,
            rx.hstack(
                rx.button("Borrar", size="1", color_scheme="red", on_click=DashboardState.confirm_delete_sensor),
                rx.button("No", size="1", variant="soft", color_scheme="gray",
                          on_click=DashboardState.cancel_delete_sensor),
                spacing="1",
            ),
            rx.icon_button(rx.icon("trash-2", size=15), size="2", variant="ghost", color_scheme="red",
                           aria_label="Borrar sensor", title="Borrar sensor",
                           on_click=DashboardState.ask_delete_sensor(s["id"])),
        ),
        spacing="3",
        align="center",
        width="100%",
        padding_y="10px",
        border_bottom="1px solid var(--nv-borde)",
    )


def sensors_dialog() -> rx.Component:
    """Ver, añadir y borrar los sensores del invernadero (técnico o administrador)."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Sensores de ", DashboardState.parcel_name),
            rx.dialog.description(
                "Cada sensor envía sus lecturas a la API con su identificador "
                "(POST /api/sensors/{id}/data).", size="2", margin_bottom="0.5em",
            ),
            rx.cond(
                DashboardState.sensors_list.length() > 0,
                rx.vstack(rx.foreach(DashboardState.sensors_list, sensor_row), spacing="0", width="100%"),
                rx.text("Aún no hay sensores.", size="2", style={"color": "var(--nv-gris)"}),
            ),
            rx.cond(DashboardState.sensor_delete_id != "",
                    rx.text("Al borrar un sensor se borran también sus lecturas y alertas.",
                            size="1", color_scheme="red", margin_top="6px")),
            rx.form(
                rx.vstack(
                    rx.text("Añadir sensor", size="3", weight="bold", margin_top="14px"),
                    rx.flex(
                        rx.box(
                            rx.select.root(
                                rx.select.trigger(width="100%"),
                                rx.select.content(rx.foreach(
                                    DashboardState.sensor_types,
                                    lambda t: rx.select.item(t["label"], value=t["value"]))),
                                value=DashboardState.new_sensor_type,
                                on_change=DashboardState.set_new_sensor_type,
                            ),
                            flex="1",
                            min_width="0",
                        ),
                        rx.box(
                            rx.input(id="new_sensor_description", name="description",
                                     placeholder="Nombre (opcional), p. ej. Suelo sector 2", width="100%"),
                            flex="1.4",
                            min_width="0",
                        ),
                        direction=rx.breakpoints(initial="column", xs="row"),
                        gap="2",
                        width="100%",
                    ),
                    rx.text("Se crea con los límites de alerta típicos de ese tipo; luego puedes "
                            "cambiarlos desde su tarjeta.", size="1", style={"color": "var(--nv-gris)"}),
                    rx.cond(DashboardState.sensor_error != "",
                            rx.text(DashboardState.sensor_error, color_scheme="red", size="2")),
                    rx.hstack(
                        rx.dialog.close(rx.button("Cerrar", variant="soft", color_scheme="gray", type="button")),
                        rx.button(rx.icon("plus", size=15), "Añadir sensor", type="submit"),
                        justify="end",
                        width="100%",
                    ),
                    spacing="2",
                    width="100%",
                ),
                on_submit=DashboardState.add_sensor,
                reset_on_submit=False,
            ),
            max_width="560px",
        ),
        open=DashboardState.sensors_open,
        on_open_change=DashboardState.set_sensors_open,
    )


def thresholds_dialog() -> rx.Component:
    """Diálogo para que el técnico cambie los límites de alerta de un sensor."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Límites de alerta"),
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
                    rx.text("Deja un campo vacío para no tener ese límite.", size="1", color_scheme="gray"),
                    rx.cond(DashboardState.edit_error != "",
                            rx.text(DashboardState.edit_error, color_scheme="red", size="2")),
                    rx.hstack(
                        rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray",
                                                  type="button")),
                        rx.button("Guardar límites", type="submit"),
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


# ---------------------------------------------------------------- páginas


def index() -> rx.Component:
    content = rx.vstack(
        page_header(),
        plantings_row(),
        rx.cond(
            DashboardState.cards.length() == 0,
            rx.vstack(
                rx.center(rx.icon("radio", size=26, color="var(--nv-marca)"), width="56px", height="56px",
                          border_radius="16px", background="var(--nv-marca-suave)"),
                rx.text("Este campo todavía no tiene sensores", size="4", weight="bold"),
                rx.text(
                    rx.cond(DashboardState.is_tecnico,
                            "Añade los sensores que tienes instalados y aquí verás sus datos.",
                            "Cuando un técnico añada los sensores, aquí verás sus datos."),
                    size="2", align="center", style={"color": "var(--nv-gris)"},
                ),
                rx.cond(DashboardState.is_tecnico,
                        rx.button(rx.icon("plus", size=16), "Añadir sensor", size="3",
                                  on_click=DashboardState.open_sensors)),
                align="center",
                spacing="3",
                padding="36px 20px",
                class_name="nv-tarjeta",
                width="100%",
            ),
            rx.vstack(
                alerts_section(),
                rx.grid(
                    rx.foreach(DashboardState.cards, kpi_card),
                    # 2 por fila en el móvil; en pantallas grandes, tantas como quepan
                    # (con 9 sensores salen 5 + 4)
                    style={"grid_template_columns": [
                        "repeat(2, minmax(0, 1fr))", "repeat(2, minmax(0, 1fr))",
                        "repeat(auto-fit, minmax(200px, 1fr))"]},
                    spacing=rx.breakpoints(initial="3", sm="4"),
                    width="100%",
                ),
                chart_card(),
                risk_card(),
                summary_card(),
                spacing="4",
                width="100%",
            ),
        ),
        rx.text("Datos de demostración generados por el simulador de Agronova "
                "(clima de la Costa Tropical y de la Vega de Granada).",
                size="1", style={"color": "var(--nv-gris-claro)"}),
        spacing=rx.breakpoints(initial="4", sm="5"),
        padding=["14px", "20px", "28px", "32px"],
        max_width="1400px",
        margin_x="auto",
        width="100%",
    )
    return rx.fragment(
        thresholds_dialog(),
        sensors_dialog(),
        crop_picker_dialog(),
        crop_create_dialog(),
        # Refresca los datos cada 5 segundos (tiempo casi real)
        rx.moment(interval=5000, on_change=DashboardState.refresh, display="none"),
        shell(content, with_parcels=True),
    )


def feature(icon: str, text: str) -> rx.Component:
    return rx.hstack(
        rx.center(rx.icon(icon, size=16), width="32px", height="32px", border_radius="9px",
                  background="rgba(255,255,255,0.12)", flex_shrink="0"),
        rx.text(text, size="3", style={"color": "#d1fae5"}),
        spacing="3",
        align="center",
    )


def login() -> rx.Component:
    """Inicio de sesión: portada de color a la izquierda, formulario a la derecha."""
    return rx.grid(
        rx.vstack(
            logo(claro=True, completo=True, ancho="180px"),
            rx.spacer(),
            rx.heading("Tus invernaderos, controlados desde cualquier sitio.",
                       size="8", weight="bold",
                       style={"letter-spacing": "-0.035em", "line-height": "1.08", "max-width": "16ch",
                              "color": "#f8fafc"}),
            rx.vstack(
                feature("thermometer", "Temperatura, humedad, riego y luz en tiempo real"),
                feature("bell-ring", "Alertas con consejos cuando algo se sale de lo normal"),
                feature("map", "Tus campos dibujados en el mapa, con su superficie"),
                spacing="3",
                margin_top="12px",
            ),
            rx.spacer(),
            rx.text("II Reto Agrotech 2026. Equipo Agronova, EFA El Soto.",
                    size="1", style={"color": "#a7f3d0"}),
            class_name="nv-portada",
            padding="48px",
            min_height="100vh",
            spacing="4",
            display=["none", "none", "flex"],
        ),
        rx.center(
            # Cabecera de color solo en el móvil
            rx.vstack(
                logo(claro=True, completo=True, ancho="170px"),
                rx.text("Tus invernaderos, controlados desde cualquier sitio.", size="3",
                        weight="medium", style={"color": "#d1fae5"}),
                class_name="nv-portada",
                padding="36px 24px 30px",
                width="100%",
                border_radius="0 0 24px 24px",
                spacing="3",
                display=["flex", "none"],
                position="absolute",
                top="0",
                left="0",
            ),
            rx.vstack(
                rx.box(logo(), display=["none", "block", "none"]),
                rx.heading("Te damos la bienvenida", size="7", weight="bold",
                           style={"letter-spacing": "-0.03em"}),
                rx.text("Entra con tu usuario para ver tus invernaderos.",
                        size="2", style={"color": "var(--nv-gris)"}),
                rx.cond(AuthState.expired_notice != "",
                        rx.callout(AuthState.expired_notice, icon="clock", color_scheme="amber",
                                   size="1", width="100%")),
                rx.form(
                    rx.vstack(
                        rx.text("Usuario", size="2", weight="bold"),
                        rx.input(name="username", placeholder="Tu usuario", auto_focus=True,
                                 auto_complete="username", size="3", width="100%"),
                        rx.text("Contraseña", size="2", weight="bold", margin_top="8px"),
                        rx.input(name="password", type="password", placeholder="Tu contraseña",
                                 auto_complete="current-password", size="3", width="100%"),
                        rx.cond(AuthState.login_error != "",
                                rx.callout(AuthState.login_error, icon="circle-alert",
                                           color_scheme="red", size="1", width="100%")),
                        rx.button("Entrar", type="submit", size="3", width="100%", margin_top="12px"),
                        spacing="2",
                        width="100%",
                    ),
                    on_submit=AuthState.login,
                    reset_on_submit=False,
                    width="100%",
                ),
                rx.hstack(
                    rx.icon("info", size=14),
                    rx.text("Para la demo: usuario admin y contraseña admin.", size="1"),
                    spacing="2",
                    align="center",
                    padding="10px 12px",
                    border_radius="10px",
                    background="var(--nv-marca-suave)",
                    style={"color": "var(--nv-marca-oscura)"},
                    width="100%",
                ),
                spacing="4",
                width="100%",
                max_width="380px",
            ),
            padding="24px",
            padding_top=["210px", "24px"],  # en el móvil, debajo de la cabecera de color
            position="relative",
            align_items=["start", "center"],
            background="var(--nv-tarjeta)",
            min_height="100vh",
        ),
        columns=rx.breakpoints(initial="1", sm="2"),
        min_height="100vh",
    )


def mapa() -> rx.Component:
    """Página del mapa de campos (contenido en pages/mapa.py)."""
    return shell(mapa_content())


def cultivos() -> rx.Component:
    return shell(cultivos_content())


def usuarios() -> rx.Component:
    return shell(usuarios_content())


def ajustes() -> rx.Component:
    return shell(ajustes_content())


# Si la base de datos es de una versión anterior, añade las tablas/columnas nuevas.
upgrade_schema()

# La API REST se monta dentro del backend de Reflex (puerto 8000).
app = rx.App(api_transformer=api, stylesheets=["/agronova.css"])
app.add_page(index, title="Agronova · Panel", on_load=DashboardState.load)
app.add_page(mapa, route="/mapa", title="Agronova · Mapa de campos", on_load=MapState.load)
app.add_page(cultivos, route="/cultivos", title="Agronova · Cultivos", on_load=CropsState.load)
def cuaderno() -> rx.Component:
    return shell(notebook_content())


app.add_page(cuaderno, route="/cuaderno", title="Agronova · Cuaderno de campo",
             on_load=FieldNotebookState.load)
app.add_page(usuarios, route="/usuarios", title="Agronova · Usuarios", on_load=UsersState.load)
app.add_page(ajustes, route="/ajustes", title="Agronova · Ajustes", on_load=SettingsState.load)
app.add_page(login, route="/login", title="Agronova · Entrar",
             on_load=AuthState.redirect_if_logged_in)
