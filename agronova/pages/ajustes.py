# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /ajustes: foto, nombre visible, contraseña y duración de la sesión del propio usuario."""

import reflex as rx

from ..components.avatar import avatar
from ..state import SettingsState


def card(icon: str, title: str, description: str, *children) -> rx.Component:
    """Tarjeta con cabecera (icono, título y explicación corta) y su contenido."""
    return rx.vstack(
        rx.hstack(
            rx.center(rx.icon(icon, size=18), width="36px", height="36px", border_radius="10px",
                      background="var(--nv-marca-suave)", color="var(--nv-marca)", flex_shrink="0"),
            rx.box(
                rx.text(title, size="3", weight="bold"),
                rx.text(description, size="2", style={"color": "var(--nv-gris)"}),
            ),
            spacing="3",
            align="center",
        ),
        rx.box(*children, width="100%", padding_top="4px"),
        spacing="4",
        padding="22px",
        class_name="nv-tarjeta",
        width="100%",
    )


def label(text: str) -> rx.Component:
    return rx.text(text, size="2", weight="medium", margin_bottom="4px")


def profile_summary() -> rx.Component:
    """Foto, nombre y rol, con los botones de la foto a la derecha."""
    return rx.flex(
        rx.hstack(
            avatar(SettingsState.avatar, SettingsState.initials, size="72px", font_size="24px"),
            rx.box(
                rx.text(SettingsState.display_name, size="5", weight="bold"),
                rx.hstack(
                    rx.text("@", SettingsState.username, size="2", style={"color": "var(--nv-gris)"}),
                    rx.badge(SettingsState.role_label, variant="soft", radius="full",
                             color_scheme=rx.match(SettingsState.role, ("admin", "violet"),
                                                   ("tecnico", "blue"), "green")),
                    spacing="2",
                    align="center",
                ),
            ),
            spacing="4",
            align="center",
        ),
        rx.spacer(),
        rx.hstack(
            rx.upload.root(
                rx.button(rx.cond(SettingsState.uploading, rx.spinner(size="2"), rx.icon("camera", size=15)),
                          rx.cond(SettingsState.avatar != "", "Cambiar foto", "Subir foto"),
                          variant="soft", type="button"),
                id="avatar",
                accept={"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"], "image/webp": [".webp"]},
                max_files=1,
                multiple=False,
                on_drop=SettingsState.upload_avatar(rx.upload_files(upload_id="avatar")),
                border="none",
                padding="0",
            ),
            rx.cond(SettingsState.avatar != "",
                    rx.icon_button(rx.icon("trash-2", size=15), variant="soft", color_scheme="gray",
                                   title="Quitar foto", aria_label="Quitar foto",
                                   on_click=SettingsState.remove_avatar)),
            spacing="2",
        ),
        direction=rx.breakpoints(initial="column", xs="row"),
        gap="4",
        align=rx.breakpoints(initial="start", xs="center"),
        padding="22px",
        class_name="nv-tarjeta",
        width="100%",
    )


def ajustes_content() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.heading("Ajustes", size="7", weight="bold", style={"letter-spacing": "-0.03em"}),
            rx.text("Tu foto, tu nombre, tu contraseña y tu sesión.", size="2", style={"color": "var(--nv-gris)"}),
        ),
        profile_summary(),
        rx.cond(SettingsState.avatar_error != "",
                rx.callout(SettingsState.avatar_error, icon="circle-alert", color_scheme="red",
                           size="1", width="100%")),
        card(
            "user", "Datos personales", "Así te verán los demás en Agronova.",
            rx.form(
                rx.vstack(
                    rx.grid(
                        rx.box(label("Usuario"),
                               rx.input(value=SettingsState.username, disabled=True, width="100%")),
                        rx.box(label("Nombre visible"),
                               rx.input(name="full_name", default_value=SettingsState.full_name,
                                        placeholder="p. ej. Iván Banderas", width="100%",
                                        key=SettingsState.full_name)),
                        columns=rx.breakpoints(initial="1", xs="2"),
                        spacing="3",
                        width="100%",
                    ),
                    rx.hstack(rx.button("Guardar cambios", type="submit"), justify="end", width="100%"),
                    spacing="4",
                    width="100%",
                ),
                on_submit=SettingsState.save_profile,
                reset_on_submit=False,
            ),
        ),
        card(
            "lock", "Contraseña", "Necesitas la actual para cambiarla. Mínimo 6 caracteres.",
            rx.form(
                rx.vstack(
                    rx.box(label("Contraseña actual"),
                           rx.input(id="current", name="current", type="password", required=True,
                                    width="100%", auto_complete="current-password"),
                           width="100%"),
                    rx.grid(
                        rx.box(label("Nueva contraseña"),
                               rx.input(id="new", name="new", type="password", required=True,
                                        width="100%", auto_complete="new-password")),
                        rx.box(label("Repite la nueva"),
                               rx.input(id="repeat", name="repeat", type="password", required=True,
                                        width="100%", auto_complete="new-password")),
                        columns=rx.breakpoints(initial="1", xs="2"),
                        spacing="3",
                        width="100%",
                    ),
                    rx.cond(SettingsState.password_error != "",
                            rx.callout(SettingsState.password_error, icon="circle-alert",
                                       color_scheme="red", size="1", width="100%")),
                    rx.hstack(rx.button("Cambiar contraseña", type="submit"), justify="end", width="100%"),
                    spacing="4",
                    width="100%",
                ),
                on_submit=SettingsState.change_password,
                reset_on_submit=False,
            ),
        ),
        card(
            "clock", "Sesión", "Cuánto tiempo sigues dentro antes de que Agronova te pida entrar otra vez.",
            rx.vstack(
                rx.box(
                    label("Duración de la sesión"),
                    rx.select.root(
                        rx.select.trigger(width=rx.breakpoints(initial="100%", xs="240px")),
                        rx.select.content(
                            rx.foreach(SettingsState.session_choices,
                                       lambda o: rx.select.item(o["label"], value=o["value"])),
                        ),
                        value=SettingsState.session_value,
                        on_change=SettingsState.set_session_hours,
                    ),
                    rx.text(
                        rx.cond(SettingsState.session_until != "",
                                rx.fragment("La sesión abierta ahora caduca ", rx.text.strong(SettingsState.session_until),
                                            ". Vale para la web y para la API."),
                                "Vale para la web y para la API."),
                        size="2", style={"color": "var(--nv-gris)"}, margin_top="8px",
                    ),
                    width="100%",
                ),
                rx.flex(
                    rx.text("Cierra la sesión si usas un ordenador compartido.", size="2",
                            style={"color": "var(--nv-gris)"}),
                    rx.spacer(),
                    rx.button(rx.icon("log-out", size=15), "Cerrar sesión", variant="soft", color_scheme="red",
                              on_click=SettingsState.logout),
                    direction=rx.breakpoints(initial="column", xs="row"),
                    gap="3",
                    align=rx.breakpoints(initial="start", xs="center"),
                    width="100%",
                    padding_top="14px",
                    border_top="1px dashed var(--nv-borde)",
                ),
                spacing="4",
                width="100%",
            ),
        ),
        spacing="4",
        padding=["16px", "20px", "28px", "32px"],
        max_width="760px",
        margin_x="auto",
        width="100%",
    )
