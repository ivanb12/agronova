# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /usuarios: el administrador crea, edita y borra usuarios."""

import reflex as rx

from ..state import UsersState

ROLE_COLORS = {"admin": "violet", "tecnico": "blue", "agricultor": "green"}


def role_badge(role, label) -> rx.Component:
    return rx.badge(
        label,
        color_scheme=rx.match(role, ("admin", "violet"), ("tecnico", "blue"), "green"),
        variant="soft",
        radius="full",
        size="2",
    )


def avatar(initials, role) -> rx.Component:
    return rx.center(
        rx.text(initials, size="2", weight="bold"),
        width="38px",
        height="38px",
        border_radius="50%",
        flex_shrink="0",
        background=rx.match(role, ("admin", "#ede9fe"), ("tecnico", "#dbeafe"), "#dcfce7"),
        color=rx.match(role, ("admin", "#6d28d9"), ("tecnico", "#1d4ed8"), "#15803d"),
    )


def user_row(u: dict) -> rx.Component:
    return rx.table.row(
        rx.table.row_header_cell(
            rx.hstack(
                avatar(u["initials"], u["role"]),
                rx.box(
                    rx.hstack(
                        rx.text(rx.cond(u["full_name"] != "", u["full_name"], u["username"]),
                                weight="bold", size="2"),
                        rx.cond(u["is_me"] != "", rx.badge("Tú", variant="outline", size="1")),
                        spacing="2",
                        align="center",
                    ),
                    rx.text("@", u["username"], size="1", style={"color": "var(--nv-gris)"}),
                ),
                spacing="3",
                align="center",
            ),
        ),
        rx.table.cell(role_badge(u["role"], u["role_label"]), vertical_align="middle"),
        rx.table.cell(
            rx.hstack(
                rx.button(rx.icon("pencil", size=14), "Editar", size="1", variant="soft",
                          color_scheme="gray", on_click=UsersState.open_edit(u["id"])),
                rx.button(rx.icon("key-round", size=14), "Contraseña", size="1", variant="soft",
                          color_scheme="gray", on_click=UsersState.open_password(u["id"])),
                rx.icon_button(rx.icon("trash-2", size=14), size="1", variant="soft",
                               color_scheme="red", aria_label="Borrar usuario",
                               title="Borrar usuario", disabled=u["is_me"] != "",
                               on_click=UsersState.ask_delete(u["id"])),
                spacing="2",
                justify="end",
            ),
            vertical_align="middle",
        ),
    )


def role_picker() -> rx.Component:
    """Selector de rol con una explicación de qué puede hacer cada uno."""
    return rx.radio_group.root(
        rx.vstack(
            rx.foreach(
                UsersState.role_options,
                lambda o: rx.el.label(
                    rx.hstack(
                        rx.radio_group.item(value=o["value"]),
                        rx.box(
                            rx.text(o["label"], size="2", weight="bold"),
                            rx.text(o["description"], size="1", style={"color": "var(--nv-gris)"}),
                        ),
                        spacing="3",
                        align="start",
                        padding="10px 12px",
                        border_radius="10px",
                        border="1px solid var(--nv-borde)",
                        width="100%",
                        style={"cursor": "pointer"},
                    ),
                    width="100%",
                ),
            ),
            spacing="2",
            width="100%",
        ),
        value=UsersState.form_role,
        on_change=UsersState.set_form_role,
        width="100%",
    )


def user_form_dialog() -> rx.Component:
    nuevo = UsersState.form_id == 0
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(rx.cond(nuevo, "Nuevo usuario", "Editar usuario")),
            rx.form(
                rx.vstack(
                    rx.text("Usuario", size="2", weight="bold"),
                    rx.cond(
                        nuevo,
                        rx.input(name="username", placeholder="p. ej. maria.lopez", required=True,
                                 width="100%", auto_complete="off"),
                        rx.input(value=UsersState.form_username, disabled=True, width="100%"),
                    ),
                    rx.text("Nombre visible", size="2", weight="bold", margin_top="6px"),
                    rx.input(name="full_name", default_value=UsersState.form_full_name,
                             placeholder="p. ej. María López", width="100%"),
                    rx.cond(
                        nuevo,
                        rx.box(
                            rx.text("Contraseña inicial", size="2", weight="bold", margin_top="6px"),
                            rx.input(name="password", type="password", required=True,
                                     placeholder="Al menos 6 caracteres", width="100%",
                                     auto_complete="new-password"),
                            width="100%",
                        ),
                    ),
                    rx.text("Rol", size="2", weight="bold", margin_top="6px"),
                    role_picker(),
                    rx.cond(UsersState.form_error != "",
                            rx.callout(UsersState.form_error, icon="circle-alert", color_scheme="red",
                                       size="1", width="100%")),
                    rx.hstack(
                        rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray",
                                                  type="button")),
                        rx.button(rx.cond(nuevo, "Crear usuario", "Guardar cambios"), type="submit"),
                        justify="end",
                        width="100%",
                        margin_top="8px",
                    ),
                    spacing="2",
                    width="100%",
                ),
                on_submit=UsersState.save_form,
            ),
            max_width="460px",
        ),
        open=UsersState.form_open,
        on_open_change=UsersState.set_form_open,
    )


def password_dialog() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Cambiar contraseña"),
            rx.dialog.description("Nueva contraseña para @", UsersState.pass_username, margin_bottom="1em"),
            rx.form(
                rx.vstack(
                    rx.input(name="password", type="password", placeholder="Nueva contraseña",
                             required=True, width="100%", auto_complete="new-password"),
                    rx.input(name="repeat", type="password", placeholder="Repite la contraseña",
                             required=True, width="100%", auto_complete="new-password"),
                    rx.cond(UsersState.pass_error != "",
                            rx.callout(UsersState.pass_error, icon="circle-alert", color_scheme="red",
                                       size="1", width="100%")),
                    rx.hstack(
                        rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray",
                                                  type="button")),
                        rx.button("Cambiar contraseña", type="submit"),
                        justify="end",
                        width="100%",
                    ),
                    spacing="3",
                    width="100%",
                ),
                on_submit=UsersState.save_password,
                reset_on_submit=True,
            ),
            max_width="420px",
        ),
        open=UsersState.pass_open,
        on_open_change=UsersState.set_pass_open,
    )


def delete_dialog() -> rx.Component:
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title("Borrar usuario"),
            rx.alert_dialog.description(
                "¿Seguro que quieres borrar a @", UsersState.delete_username,
                "? Ya no podrá entrar en Agronova. No se puede deshacer.",
            ),
            rx.hstack(
                rx.alert_dialog.cancel(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                rx.alert_dialog.action(rx.button("Borrar usuario", color_scheme="red",
                                                 on_click=UsersState.confirm_delete)),
                justify="end",
                margin_top="1em",
            ),
        ),
        open=UsersState.delete_open,
        on_open_change=UsersState.set_delete_open,
    )


def usuarios_content() -> rx.Component:
    return rx.vstack(
        user_form_dialog(),
        password_dialog(),
        delete_dialog(),
        rx.flex(
            rx.box(
                rx.text("Administración", size="2", weight="medium", style={"color": "var(--nv-gris)"}),
                rx.heading("Usuarios", size="8", weight="bold", style={"letter-spacing": "-0.035em"}),
                rx.text(UsersState.users_count, " personas pueden entrar en Agronova.",
                        size="2", style={"color": "var(--nv-gris)"}),
            ),
            rx.spacer(),
            rx.button(rx.icon("user-plus", size=16), "Nuevo usuario", size="3",
                      on_click=UsersState.open_create),
            direction=rx.breakpoints(initial="column", xs="row"),
            gap="3",
            align=rx.breakpoints(initial="start", xs="end"),
            width="100%",
        ),
        rx.box(
            rx.table.root(
                rx.table.header(
                    rx.table.row(
                        rx.table.column_header_cell("Persona"),
                        rx.table.column_header_cell("Rol"),
                        rx.table.column_header_cell(""),
                    )
                ),
                rx.table.body(rx.foreach(UsersState.users, user_row)),
                variant="ghost",
                size="3",
                width="100%",
            ),
            padding="8px 18px",
            class_name="nv-tarjeta",
            width="100%",
            overflow_x="auto",
        ),
        rx.grid(
            rx.foreach(
                UsersState.role_options,
                lambda o: rx.box(
                    role_badge(o["value"], o["label"]),
                    rx.text(o["description"], size="2", margin_top="8px",
                            style={"color": "var(--nv-gris)"}),
                    padding="16px",
                    class_name="nv-tarjeta",
                ),
            ),
            columns=rx.breakpoints(initial="1", sm="3"),
            spacing="3",
            width="100%",
        ),
        spacing="5",
        padding=["16px", "20px", "28px", "32px"],
        max_width="1100px",
        margin_x="auto",
        width="100%",
    )
