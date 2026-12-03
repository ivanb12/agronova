# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /ajustes: cada usuario cambia su nombre visible y su contraseña."""

import reflex as rx

from ..state import SettingsState


def section(title: str, description: str, *children) -> rx.Component:
    """Bloque de ajustes: título y explicación a la izquierda, controles a la derecha."""
    return rx.flex(
        rx.box(
            rx.text(title, size="3", weight="bold"),
            rx.text(description, size="2", style={"color": "var(--nv-gris)"}),
            flex="1 1 0",
            min_width="0",
        ),
        rx.box(*children, flex="1.4 1 0", min_width="0", width="100%"),
        direction=rx.breakpoints(initial="column", sm="row"),
        gap="5",
        padding="24px",
        width="100%",
        class_name="nv-tarjeta",
    )


def ajustes_content() -> rx.Component:
    return rx.vstack(
        rx.box(
            rx.text("Tu cuenta", size="2", weight="medium", style={"color": "var(--nv-gris)"}),
            rx.heading("Ajustes", size="8", weight="bold", style={"letter-spacing": "-0.035em"}),
        ),
        section(
            "Perfil",
            "Así te verán los demás en Agronova.",
            rx.form(
                rx.vstack(
                    rx.text("Usuario", size="2", weight="bold"),
                    rx.input(value=SettingsState.username, disabled=True, width="100%"),
                    rx.text("Nombre visible", size="2", weight="bold", margin_top="6px"),
                    rx.input(name="full_name", default_value=SettingsState.full_name,
                             placeholder="p. ej. Iván Banderas", width="100%",
                             key=SettingsState.full_name),
                    rx.text("Rol", size="2", weight="bold", margin_top="6px"),
                    rx.hstack(
                        rx.badge(SettingsState.role_label, radius="full", size="2"),
                        rx.text(SettingsState.role_description, size="2",
                                style={"color": "var(--nv-gris)"}),
                        spacing="2",
                        align="center",
                        wrap="wrap",
                    ),
                    rx.button("Guardar perfil", type="submit", margin_top="10px"),
                    spacing="2",
                    width="100%",
                ),
                on_submit=SettingsState.save_profile,
                reset_on_submit=False,
            ),
        ),
        section(
            "Contraseña",
            "Usa al menos 6 caracteres. Necesitas tu contraseña actual para cambiarla.",
            rx.form(
                rx.vstack(
                    rx.text("Contraseña actual", size="2", weight="bold"),
                    rx.input(id="current", name="current", type="password", required=True,
                             width="100%", auto_complete="current-password"),
                    rx.text("Nueva contraseña", size="2", weight="bold", margin_top="6px"),
                    rx.input(id="new", name="new", type="password", required=True, width="100%",
                             auto_complete="new-password"),
                    rx.text("Repite la nueva contraseña", size="2", weight="bold", margin_top="6px"),
                    rx.input(id="repeat", name="repeat", type="password", required=True,
                             width="100%", auto_complete="new-password"),
                    rx.cond(SettingsState.password_error != "",
                            rx.callout(SettingsState.password_error, icon="circle-alert",
                                       color_scheme="red", size="1", width="100%")),
                    rx.button("Cambiar contraseña", type="submit", margin_top="10px"),
                    spacing="2",
                    width="100%",
                ),
                on_submit=SettingsState.change_password,
                reset_on_submit=False,
            ),
        ),
        section(
            "Sesión",
            "Cierra la sesión si usas un ordenador compartido.",
            rx.button(rx.icon("log-out", size=16), "Cerrar sesión", variant="soft",
                      color_scheme="red", on_click=SettingsState.logout),
        ),
        spacing="5",
        padding=["16px", "20px", "28px", "32px"],
        max_width="1000px",
        margin_x="auto",
        width="100%",
    )
