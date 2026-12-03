# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /ajustes: foto, nombre visible y contraseña del propio usuario."""

import reflex as rx

from ..components.avatar import avatar
from ..state import SettingsState


def block(title: str, *children) -> rx.Component:
    """Bloque sencillo con título."""
    return rx.vstack(
        rx.text(title, size="4", weight="bold"),
        *children,
        spacing="3",
        padding="20px",
        class_name="nv-tarjeta",
        width="100%",
    )


def ajustes_content() -> rx.Component:
    return rx.vstack(
        rx.heading("Ajustes", size="7", weight="bold"),
        block(
            "Foto de perfil",
            rx.hstack(
                avatar(SettingsState.avatar, SettingsState.initials, size="64px", font_size="22px"),
                rx.upload.root(
                    rx.button(rx.cond(SettingsState.uploading, rx.spinner(size="2"), rx.icon("camera", size=15)),
                              "Cambiar foto", variant="soft", type="button"),
                    id="avatar",
                    accept={"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"],
                            "image/webp": [".webp"]},
                    max_files=1,
                    multiple=False,
                    on_drop=SettingsState.upload_avatar(rx.upload_files(upload_id="avatar")),
                    border="none",
                    padding="0",
                ),
                rx.cond(SettingsState.avatar != "",
                        rx.button("Quitar", variant="ghost", color_scheme="gray",
                                  on_click=SettingsState.remove_avatar)),
                spacing="3",
                align="center",
            ),
            rx.cond(SettingsState.avatar_error != "",
                    rx.text(SettingsState.avatar_error, color_scheme="red", size="2")),
        ),
        block(
            "Perfil",
            rx.form(
                rx.vstack(
                    rx.text("Usuario: ", rx.text.strong(SettingsState.username), " · Rol: ",
                            rx.text.strong(SettingsState.role_label), size="2"),
                    rx.text("Nombre visible", size="2", weight="medium"),
                    rx.input(name="full_name", default_value=SettingsState.full_name,
                             placeholder="p. ej. Iván Banderas", width="100%",
                             key=SettingsState.full_name),
                    rx.button("Guardar", type="submit"),
                    spacing="2",
                    width="100%",
                ),
                on_submit=SettingsState.save_profile,
                reset_on_submit=False,
                width="100%",
            ),
        ),
        block(
            "Contraseña",
            rx.form(
                rx.vstack(
                    rx.input(id="current", name="current", type="password", required=True,
                             placeholder="Contraseña actual", width="100%",
                             auto_complete="current-password"),
                    rx.input(id="new", name="new", type="password", required=True,
                             placeholder="Nueva contraseña (mínimo 6 caracteres)", width="100%",
                             auto_complete="new-password"),
                    rx.input(id="repeat", name="repeat", type="password", required=True,
                             placeholder="Repite la nueva contraseña", width="100%",
                             auto_complete="new-password"),
                    rx.cond(SettingsState.password_error != "",
                            rx.text(SettingsState.password_error, color_scheme="red", size="2")),
                    rx.button("Cambiar contraseña", type="submit"),
                    spacing="2",
                    width="100%",
                ),
                on_submit=SettingsState.change_password,
                reset_on_submit=False,
                width="100%",
            ),
        ),
        rx.button(rx.icon("log-out", size=15), "Cerrar sesión", variant="soft", color_scheme="red",
                  on_click=SettingsState.logout),
        spacing="4",
        padding=["16px", "20px", "28px", "32px"],
        max_width="560px",
        width="100%",
    )
