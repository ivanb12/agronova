# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Página /usuarios: el administrador crea, edita y borra usuarios."""

import reflex as rx

from ..components.avatar import avatar as user_avatar
from ..state import UsersState

def role_icon(role, size: int = 14) -> rx.Component:
    return rx.match(role, ("admin", rx.icon("shield", size=size)),
                    ("tecnico", rx.icon("wrench", size=size)), rx.icon("sprout", size=size))


def role_color(role) -> rx.Var:
    return rx.match(role, ("admin", "#7c3aed"), ("tecnico", "#2563eb"), "#16a34a")


def actions_menu(u: dict) -> rx.Component:
    """Menú «⋯» con las acciones sobre un usuario."""
    return rx.menu.root(
        rx.menu.trigger(
            rx.icon_button(rx.icon("ellipsis", size=18), variant="ghost", color_scheme="gray",
                           aria_label="Acciones sobre el usuario")
        ),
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
    )


def user_card(u: dict) -> rx.Component:
    """Tarjeta de una persona: foto, nombre, usuario, rol y acciones."""
    color = role_color(u["role"])
    return rx.box(
        rx.box(height="6px", background=color, border_radius="16px 16px 0 0", opacity="0.85"),
        rx.vstack(
            rx.hstack(
                user_avatar(
                    u["avatar"], u["initials"], size="56px", font_size="18px",
                    background=rx.match(u["role"], ("admin", "#ede9fe"), ("tecnico", "#dbeafe"), "#dcfce7"),
                    color=color,
                ),
                rx.spacer(),
                rx.cond(u["is_me"] != "", rx.badge("Tú", variant="surface", radius="full")),
                actions_menu(u),
                align="start",
                width="100%",
            ),
            rx.box(
                rx.text(rx.cond(u["full_name"] != "", u["full_name"], u["username"]),
                        size="4", weight="bold", style={"letter-spacing": "-0.01em"}),
                rx.text("@", u["username"], size="2", style={"color": "var(--nv-gris)"}),
            ),
            rx.hstack(
                role_icon(u["role"]),
                rx.text(u["role_label"], size="2", weight="bold"),
                spacing="2",
                align="center",
                padding="4px 10px",
                border_radius="999px",
                style={"color": color, "background": f"color-mix(in srgb, {color} 12%, transparent)"},
            ),
            rx.text(u["role_description"], size="1", style={"color": "var(--nv-gris)"}),
            spacing="3",
            padding="16px 18px 18px",
            width="100%",
        ),
        class_name="nv-tarjeta",
        width="100%",
    )


def stat(label: str, value, icon: str, color: str) -> rx.Component:
    return rx.hstack(
        rx.center(rx.icon(icon, size=18), width="40px", height="40px", border_radius="12px",
                  style={"color": color, "background": f"color-mix(in srgb, {color} 14%, transparent)"},
                  flex_shrink="0"),
        rx.box(
            rx.text(value, class_name="nv-cifra", font_size="1.7rem"),
            rx.text(label, size="2", style={"color": "var(--nv-gris)"}),
        ),
        spacing="3",
        align="center",
        padding="16px",
        class_name="nv-tarjeta",
        width="100%",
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
                rx.text("Quién puede entrar en Agronova y qué puede hacer.", size="2",
                        style={"color": "var(--nv-gris)"}),
            ),
            rx.spacer(),
            rx.button(rx.icon("user-plus", size=16), "Nuevo usuario", size="3",
                      on_click=UsersState.open_create),
            direction=rx.breakpoints(initial="column", xs="row"),
            gap="3",
            align=rx.breakpoints(initial="start", xs="end"),
            width="100%",
        ),
        rx.grid(
            stat("Personas", UsersState.users_count, "users", "var(--nv-marca)"),
            stat("Administradores", UsersState.count_admin, "shield", "#7c3aed"),
            stat("Técnicos", UsersState.count_tecnico, "wrench", "#2563eb"),
            stat("Agricultores", UsersState.count_agricultor, "sprout", "#16a34a"),
            columns=rx.breakpoints(initial="2", md="4"),
            spacing="3",
            width="100%",
        ),
        rx.flex(
            rx.input(
                rx.input.slot(rx.icon("search", size=16)),
                placeholder="Buscar por nombre o usuario",
                value=UsersState.search,
                on_change=UsersState.set_search,
                size="3",
                radius="full",
                width="100%",
                max_width=rx.breakpoints(initial="100%", sm="360px"),
            ),
            rx.spacer(),
            rx.box(rx.segmented_control.root(
                rx.segmented_control.item("Todos", value="todos"),
                rx.segmented_control.item("Administradores", value="admin"),
                rx.segmented_control.item("Técnicos", value="tecnico"),
                rx.segmented_control.item("Agricultores", value="agricultor"),
                value=UsersState.role_filter,
                on_change=UsersState.set_role_filter,
                radius="full",
            ), overflow_x="auto", max_width="100%", flex_shrink="0"),
            direction=rx.breakpoints(initial="column", sm="row"),
            gap="3",
            width="100%",
            align=rx.breakpoints(initial="stretch", sm="center"),
        ),
        rx.cond(
            UsersState.filtered_users.length() > 0,
            rx.grid(
                rx.foreach(UsersState.filtered_users, user_card),
                columns=rx.breakpoints(initial="1", xs="2", md="3"),
                spacing="4",
                width="100%",
            ),
            rx.center(
                rx.vstack(
                    rx.icon("user-search", size=32, color="var(--nv-gris-claro)"),
                    rx.text("Nadie coincide con esa búsqueda.", size="3", weight="bold"),
                    rx.text("Prueba con otro nombre o quita el filtro de rol.", size="2",
                            style={"color": "var(--nv-gris)"}),
                    align="center",
                    spacing="2",
                ),
                padding="48px",
                class_name="nv-tarjeta",
                width="100%",
            ),
        ),
        spacing="5",
        padding=["16px", "20px", "28px", "32px"],
        max_width="1200px",
        margin_x="auto",
        width="100%",
    )
