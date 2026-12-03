# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Avatar de usuario: su foto de perfil o, si no tiene, sus iniciales."""

import reflex as rx


def avatar(file, initials, size: str = "36px", font_size: str = "13px",
           background: str | rx.Var = "var(--nv-marca-suave)",
           color: str | rx.Var = "var(--nv-marca-oscura)") -> rx.Component:
    """`file` es la ruta guardada en users.avatar ("" = sin foto)."""
    return rx.cond(
        file != "",
        rx.image(
            src=rx.get_upload_url(file),
            alt="Foto de perfil",
            width=size,
            height=size,
            border_radius="50%",
            object_fit="cover",
            flex_shrink="0",
            border="2px solid white",
            box_shadow="0 1px 3px rgba(15,23,42,.2)",
        ),
        rx.center(
            rx.text(initials, font_size=font_size, font_weight="700"),
            width=size,
            height=size,
            border_radius="50%",
            flex_shrink="0",
            background=background,
            color=color,
        ),
    )
