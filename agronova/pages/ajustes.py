# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /ajustes: perfil, seguridad y apariencia del propio usuario."""

import reflex as rx
from reflex_base.style import color_mode, set_color_mode

from ..components.avatar import avatar
from ..state import SettingsState

def role_badge() -> rx.Component:
    return rx.badge(
        rx.match(SettingsState.role, ("admin", rx.icon("shield", size=13)),
                 ("tecnico", rx.icon("wrench", size=13)), rx.icon("sprout", size=13)),
        SettingsState.role_label,
        color_scheme=rx.match(SettingsState.role, ("admin", "violet"), ("tecnico", "blue"), "green"),
        variant="soft",
        radius="full",
        size="2",
    )


def field(label: str, *children, hint: str = "") -> rx.Component:
    return rx.vstack(
        rx.text(label, size="2", weight="bold"),
        *children,
        rx.cond(hint != "", rx.text(hint, size="1", style={"color": "var(--nv-gris)"})) if hint else rx.fragment(),
        spacing="1",
        width="100%",
    )


# ---------------------------------------------------------------- cabecera


def avatar_editor() -> rx.Component:
    """Foto grande con un botón de cámara encima para cambiarla."""
    return rx.box(
        rx.box(
            avatar(SettingsState.avatar, SettingsState.initials, size="112px", font_size="36px"),
            border_radius="50%",
            padding="4px",
            background="var(--nv-tarjeta)",
            box_shadow="var(--nv-sombra-fuerte)",
        ),
        rx.upload.root(
            rx.center(
                rx.cond(SettingsState.uploading, rx.spinner(size="2"), rx.icon("camera", size=17)),
                width="36px",
                height="36px",
                border_radius="50%",
                background="var(--nv-marca)",
                color="white",
                border="3px solid var(--nv-tarjeta)",
                cursor="pointer",
                title="Cambiar foto",
            ),
            id="avatar",
            accept={"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"], "image/webp": [".webp"]},
            max_files=1,
            multiple=False,
            on_drop=SettingsState.upload_avatar(rx.upload_files(upload_id="avatar")),
            border="none",
            padding="0",
            position="absolute",
            right="2px",
            bottom="6px",
        ),
        position="relative",
        width="fit-content",
    )


def profile_header() -> rx.Component:
    return rx.box(
        # Franja de color con los tonos del logo
        rx.box(
            height="120px",
            border_radius="16px 16px 0 0",
            background=(
                "radial-gradient(600px 180px at 85% 0%, rgba(245,158,11,.55), transparent 60%),"
                "linear-gradient(120deg, #0d4a2b 0%, #1f8a3c 55%, #7cc242 100%)"
            ),
        ),
        rx.flex(
            rx.box(avatar_editor(), margin_top="-62px", flex_shrink="0"),
            rx.box(
                rx.heading(SettingsState.display_name, size="7", weight="bold",
                           style={"letter-spacing": "-0.03em"}),
                rx.hstack(
                    rx.text("@", SettingsState.username, size="2", style={"color": "var(--nv-gris)"}),
                    role_badge(),
                    spacing="3",
                    align="center",
                    wrap="wrap",
                ),
                min_width="0",
            ),
            rx.spacer(),
            rx.cond(
                SettingsState.avatar != "",
                rx.button(rx.icon("trash-2", size=15), "Quitar foto", variant="soft",
                          color_scheme="gray", size="2", on_click=SettingsState.remove_avatar),
            ),
            direction=rx.breakpoints(initial="column", sm="row"),
            style={"gap": "20px"},
            align=rx.breakpoints(initial="start", sm="end"),
            padding="0 28px 22px",
        ),
        rx.cond(
            SettingsState.avatar_error != "",
            rx.box(rx.callout(SettingsState.avatar_error, icon="circle-alert", color_scheme="red",
                              size="1"), padding="0 24px 18px"),
        ),
        class_name="nv-tarjeta",
        width="100%",
    )


# ---------------------------------------------------------------- pestañas


def tab_perfil() -> rx.Component:
    return rx.form(
        rx.vstack(
            rx.grid(
                field("Usuario", rx.input(rx.input.slot(rx.icon("at-sign", size=15)),
                                          value=SettingsState.username, disabled=True, size="3",
                                          width="100%"),
                      hint="Solo el administrador puede cambiarlo."),
                field("Nombre visible", rx.input(rx.input.slot(rx.icon("user", size=15)),
                                                 name="full_name", default_value=SettingsState.full_name,
                                                 placeholder="p. ej. Iván Banderas", size="3",
                                                 width="100%", key=SettingsState.full_name),
                      hint="Así te verán los demás en Agronova."),
                columns=rx.breakpoints(initial="1", sm="2"),
                spacing="4",
                width="100%",
            ),
            rx.box(
                rx.hstack(
                    rx.icon("info", size=16, color="var(--nv-marca)", flex_shrink="0"),
                    rx.text(rx.text.strong("Tu rol: ", SettingsState.role_label, ". "),
                            SettingsState.role_description, size="2"),
                    spacing="2",
                    align="start",
                ),
                padding="12px 14px",
                border_radius="12px",
                background="var(--nv-marca-suave)",
                width="100%",
            ),
            rx.hstack(
                rx.button(rx.icon("check", size=16), "Guardar perfil", type="submit", size="3"),
                justify="end",
                width="100%",
            ),
            spacing="5",
            width="100%",
        ),
        on_submit=SettingsState.save_profile,
        reset_on_submit=False,
        width="100%",
    )


def password_input(id_: str, placeholder: str, **props) -> rx.Component:
    return rx.input(
        rx.input.slot(rx.icon("lock", size=15)),
        rx.input.slot(
            rx.icon_button(
                rx.cond(SettingsState.show_password, rx.icon("eye-off", size=15), rx.icon("eye", size=15)),
                variant="ghost", color_scheme="gray", size="1", type="button",
                aria_label="Mostrar u ocultar la contraseña",
                on_click=SettingsState.toggle_show_password,
            ),
            side="right",
        ),
        id=id_,
        name=id_,
        type=rx.cond(SettingsState.show_password, "text", "password"),
        placeholder=placeholder,
        required=True,
        size="3",
        width="100%",
        **props,
    )


def strength_meter() -> rx.Component:
    color = rx.match(SettingsState.password_strength, (1, "var(--nv-peligro)"), (2, "var(--nv-luz)"),
                     (3, "var(--nv-suelo)"), (4, "var(--nv-marca)"), "var(--nv-pista)")
    return rx.vstack(
        rx.hstack(
            *[rx.box(height="6px", flex="1", border_radius="999px",
                     background=rx.cond(SettingsState.password_strength >= i, color, "var(--nv-pista)"),
                     style={"transition": "background .25s ease"}) for i in range(1, 5)],
            spacing="1",
            width="100%",
        ),
        rx.text(rx.cond(SettingsState.password_strength > 0, SettingsState.strength_label,
                        "Usa al menos 6 caracteres; mejor 12 mezclando letras, números y símbolos."),
                size="1", style={"color": rx.cond(SettingsState.password_strength > 0, color,
                                                  "var(--nv-gris)")}),
        spacing="1",
        width="100%",
    )


def tab_seguridad() -> rx.Component:
    return rx.form(
        rx.vstack(
            field("Contraseña actual", password_input("current", "Tu contraseña de ahora",
                                                      auto_complete="current-password")),
            rx.grid(
                field("Nueva contraseña",
                      password_input("new", "Nueva contraseña", auto_complete="new-password",
                                     on_change=SettingsState.check_strength.debounce(150)),
                      strength_meter()),
                field("Repite la nueva contraseña",
                      password_input("repeat", "Repite la nueva contraseña",
                                     auto_complete="new-password")),
                columns=rx.breakpoints(initial="1", sm="2"),
                spacing="4",
                width="100%",
            ),
            rx.cond(SettingsState.password_error != "",
                    rx.callout(SettingsState.password_error, icon="circle-alert", color_scheme="red",
                               size="1", width="100%")),
            rx.hstack(
                rx.button(rx.icon("key-round", size=16), "Cambiar contraseña", type="submit", size="3"),
                justify="end",
                width="100%",
            ),
            rx.divider(),
            rx.flex(
                rx.box(
                    rx.text("Cerrar sesión", size="3", weight="bold"),
                    rx.text("Hazlo si usas un ordenador compartido.", size="2",
                            style={"color": "var(--nv-gris)"}),
                ),
                rx.spacer(),
                rx.button(rx.icon("log-out", size=16), "Cerrar sesión", variant="soft",
                          color_scheme="red", size="3", type="button", on_click=SettingsState.logout),
                direction=rx.breakpoints(initial="column", xs="row"),
                gap="3",
                align=rx.breakpoints(initial="start", xs="center"),
                width="100%",
            ),
            spacing="5",
            width="100%",
        ),
        on_submit=SettingsState.change_password,
        reset_on_submit=False,
        width="100%",
    )


def theme_option(mode: str, label: str, icon: str, fondo: str, tarjeta: str, linea: str) -> rx.Component:
    """Tarjeta con una miniatura del panel en ese modo."""
    active = color_mode == mode
    # Miniatura del panel: barra lateral + título + 3 tarjetas + gráfica (CSS grid simple)
    bloque = {"background": tarjeta, "border_radius": "5px"}
    preview = rx.el.div(
        rx.el.div(style={**bloque, "grid_row": "1 / 4"}),
        rx.el.div(style={"background": linea, "border_radius": "4px", "height": "9px", "width": "55%"}),
        rx.el.div(
            *[rx.el.div(style={**bloque, "height": "26px"}) for _ in range(3)],
            style={"display": "grid", "grid_template_columns": "repeat(3, 1fr)", "gap": "5px"},
        ),
        rx.el.div(style={**bloque}),
        style={"display": "grid", "grid_template_columns": "1fr 3fr", "grid_template_rows": "9px 26px 1fr",
               "gap": "6px", "height": "110px", "width": "100%", "box_sizing": "border-box",
               "padding": "8px", "border_radius": "10px",
               "background": fondo, "border": "1px solid var(--nv-borde)"},
    )
    return rx.vstack(
        preview,
        rx.hstack(rx.icon(icon, size=16), rx.text(label, size="2", weight="bold"),
                  rx.spacer(), rx.cond(active, rx.icon("circle-check", size=18, color="var(--nv-marca)")),
                  align="center", width="100%"),
        on_click=set_color_mode(mode),
        role="radio",
        aria_checked=active,
        tab_index=0,
        padding="10px",
        border_radius="14px",
        cursor="pointer",
        border=rx.cond(active, "2px solid var(--nv-marca)", "1px solid var(--nv-borde)"),
        class_name="nv-pulsable",
        spacing="2",
        align="stretch",
        width="100%",
    )


def tab_apariencia() -> rx.Component:
    return rx.vstack(
        rx.text("Elige cómo quieres ver Agronova en este dispositivo.", size="2",
                style={"color": "var(--nv-gris)"}),
        rx.grid(
            theme_option("light", "Claro", "sun", "#f5f7fa", "#ffffff", "#d9e0e8"),
            theme_option("dark", "Oscuro", "moon", "#0b1220", "#111a2b", "#2a3a55"),
            theme_option("system", "Como el sistema", "monitor",
                         "linear-gradient(115deg, #f5f7fa 50%, #0b1220 50%)",
                         "rgba(148,163,184,.35)", "#8a96a8"),
            columns=rx.breakpoints(initial="1", xs="3"),
            spacing="3",
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def ajustes_content() -> rx.Component:
    return rx.vstack(
        profile_header(),
        rx.tabs.root(
            rx.tabs.list(
                rx.tabs.trigger(rx.hstack(rx.icon("user", size=15), "Perfil", spacing="2", align="center"),
                                value="perfil"),
                rx.tabs.trigger(rx.hstack(rx.icon("shield-check", size=15), "Seguridad", spacing="2",
                                          align="center"), value="seguridad"),
                rx.tabs.trigger(rx.hstack(rx.icon("palette", size=15), "Apariencia", spacing="2",
                                          align="center"), value="apariencia"),
                size="2",
            ),
            rx.box(
                rx.tabs.content(tab_perfil(), value="perfil"),
                rx.tabs.content(tab_seguridad(), value="seguridad"),
                rx.tabs.content(tab_apariencia(), value="apariencia"),
                padding="24px",
            ),
            value=SettingsState.tab,
            on_change=SettingsState.set_tab,
            class_name="nv-tarjeta",
            width="100%",
        ),
        spacing="5",
        padding=["16px", "20px", "28px", "32px"],
        max_width="960px",
        margin_x="auto",
        width="100%",
    )
