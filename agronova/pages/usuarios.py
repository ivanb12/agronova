# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /usuarios: el administrador crea, edita y borra usuarios."""

import reflex as rx

from ..components.avatar import avatar as user_avatar
from ..state import UsersState

def role_badge(role, label) -> rx.Component:
    return rx.badge(
        rx.match(role, ("admin", rx.icon("shield", size=12)), ("tecnico", rx.icon("wrench", size=12)),
                 rx.icon("sprout", size=12)),
        label,
        variant="soft",
        radius="full",
        size="2",
        color_scheme=rx.match(role, ("admin", "violet"), ("tecnico", "blue"), "green"),
    )


def action(icon: str, text: str, on_click, color: str = "gray", disabled=False) -> rx.Component:
    return rx.tooltip(
        rx.icon_button(rx.icon(icon, size=15), size="2", variant="soft", color_scheme=color,
                       aria_label=text, on_click=on_click, disabled=disabled),
        content=text,
    )


def user_row(u: dict) -> rx.Component:
    """Fila de la tabla: persona, rol y acciones."""
    return rx.table.row(
        rx.table.cell(
            rx.hstack(
                user_avatar(
                    u["avatar"], u["initials"], size="38px", font_size="13px",
                    background=rx.match(u["role"], ("admin", "#ede9fe"), ("tecnico", "#dbeafe"), "#dcfce7"),
                    color=rx.match(u["role"], ("admin", "#6d28d9"), ("tecnico", "#1d4ed8"), "#15803d"),
                ),
                rx.box(
                    rx.hstack(
                        rx.text(rx.cond(u["full_name"] != "", u["full_name"], u["username"]),
                                weight="bold", size="2"),
                        rx.cond(u["is_me"] != "", rx.badge("Tú", variant="outline", size="1",
                                                           radius="full")),
                        spacing="2",
                        align="center",
                    ),
                    rx.text("@", u["username"], size="1", style={"color": "var(--nv-gris)"}),
                ),
                spacing="3",
                align="center",
            ),
            vertical_align="middle",
        ),
        rx.table.cell(role_badge(u["role"], u["role_label"]), vertical_align="middle"),
        rx.table.cell(
            rx.hstack(
                action("pencil", "Editar nombre y rol", UsersState.open_edit(u["id"])),
                action("key-round", "Cambiar contraseña", UsersState.open_password(u["id"])),
                action("trash-2", "Borrar usuario", UsersState.ask_delete(u["id"]), color="red",
                       disabled=u["is_me"] != ""),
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


def user_item(u: dict) -> rx.Component:
    """Versión para el móvil: una tarjeta compacta por persona con sus botones visibles."""
    return rx.hstack(
        user_avatar(
            u["avatar"], u["initials"], size="42px", font_size="14px",
            background=rx.match(u["role"], ("admin", "#ede9fe"), ("tecnico", "#dbeafe"), "#dcfce7"),
            color=rx.match(u["role"], ("admin", "#6d28d9"), ("tecnico", "#1d4ed8"), "#15803d"),
        ),
        rx.box(
            rx.hstack(
                rx.text(rx.cond(u["full_name"] != "", u["full_name"], u["username"]), weight="bold",
                        size="2", white_space="nowrap", overflow="hidden", text_overflow="ellipsis"),
                rx.cond(u["is_me"] != "", rx.badge("Tú", variant="outline", size="1", radius="full")),
                spacing="2",
                align="center",
            ),
            rx.box(role_badge(u["role"], u["role_label"]), margin_top="4px"),
            flex="1",
            min_width="0",
        ),
        rx.menu.root(
            rx.menu.trigger(rx.icon_button(rx.icon("ellipsis-vertical", size=18), variant="ghost",
                                           color_scheme="gray", aria_label="Acciones")),
            rx.menu.content(
                rx.menu.item(rx.icon("pencil", size=14), "Editar nombre y rol",
                             on_click=UsersState.open_edit(u["id"])),
                rx.menu.item(rx.icon("key-round", size=14), "Cambiar contraseña",
                             on_click=UsersState.open_password(u["id"])),
                rx.menu.separator(),
                rx.menu.item(rx.icon("trash-2", size=14), "Borrar usuario", color="red",
                             disabled=u["is_me"] != "", on_click=UsersState.ask_delete(u["id"])),
                align="end",
            ),
        ),
        spacing="3",
        align="center",
        padding="12px 14px",
        class_name="nv-tarjeta",
        width="100%",
    )


def usuarios_content() -> rx.Component:
    return rx.vstack(
        user_form_dialog(),
        password_dialog(),
        delete_dialog(),
        rx.flex(
            rx.box(
                rx.heading("Usuarios", size="7", weight="bold", style={"letter-spacing": "-0.03em"}),
                rx.text(UsersState.users_count, " personas pueden entrar en Agronova.", size="2",
                        style={"color": "var(--nv-gris)"}),
            ),
            rx.spacer(),
            rx.button(rx.icon("user-plus", size=16), "Nuevo usuario", on_click=UsersState.open_create),
            direction=rx.breakpoints(initial="column", xs="row"),
            gap="3",
            align=rx.breakpoints(initial="start", xs="center"),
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
            padding="6px 18px",
            class_name="nv-tarjeta",
            width="100%",
            overflow_x="auto",
            display=["none", "none", "block"],
        ),
        rx.vstack(rx.foreach(UsersState.users, user_item), spacing="2", width="100%",
                  display=["flex", "flex", "none"]),
        rx.hstack(
            rx.icon("info", size=15, color="var(--nv-gris)", flex_shrink="0"),
            rx.text("El agricultor ve sus invernaderos; el técnico además cambia los límites de alerta; "
                    "el administrador además gestiona los usuarios.", size="1",
                    style={"color": "var(--nv-gris)"}),
            spacing="2",
            align="start",
        ),
        spacing="4",
        padding=["16px", "20px", "28px", "32px"],
        max_width="960px",
        margin_x="auto",
        width="100%",
    )
