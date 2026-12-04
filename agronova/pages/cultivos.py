# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Catálogo de cultivos (/cultivos) y los diálogos para elegir o crear un cultivo."""

import reflex as rx

from ..state import CropsState


def crop_image(image, emoji, height: str = "120px", radius: str = "12px") -> rx.Component:
    """Foto del cultivo o, si no tiene, su emoji grande sobre un fondo suave."""
    return rx.cond(
        image != "",
        rx.image(src=image, alt="", width="100%", height=height, object_fit="cover",
                 border_radius=radius, loading="lazy", flex_shrink="0"),
        rx.center(rx.text(emoji, font_size=f"calc({height} * 0.45)"), width="100%", height=height,
                  border_radius=radius, background="var(--nv-marca-suave)", flex_shrink="0"),
    )


def crop_card(crop: dict, on_click=None) -> rx.Component:
    return rx.box(
        crop_image(crop["image"], crop["emoji"], height="118px", radius="10px"),
        rx.box(
            rx.text(crop["name"], size="2", weight="bold", line_height="1.3"),
            rx.text(crop["scientific_name"], size="1", line_height="1.3",
                    style={"color": "var(--nv-gris)", "font-style": "italic"},
                    white_space="nowrap", overflow="hidden", text_overflow="ellipsis"),
            rx.cond(crop["custom"], rx.badge("Añadido por el equipo", size="1", variant="soft",
                                              color_scheme="orange", margin_top="4px")),
            padding="8px 4px 2px",
        ),
        on_click=on_click,
        padding="6px",
        class_name="nv-tarjeta nv-pulsable" if on_click is not None else "nv-tarjeta",
        role="button" if on_click is not None else None,
        tab_index=0 if on_click is not None else None,
        min_width="0",
    )


def search_bar() -> rx.Component:
    return rx.vstack(
        rx.input(
            rx.input.slot(rx.icon("search", size=16)),
            placeholder="Busca un cultivo: tomate, chirimoya, olivo...",
            value=CropsState.search,
            on_change=CropsState.set_search.debounce(250),
            size="3",
            width="100%",
            radius="full",
        ),
        # Categorías en varias líneas (sin barra de desplazamiento)
        rx.flex(
            rx.button(
                "Todas", size=rx.breakpoints(initial="1", sm="2"), radius="full",
                variant=rx.cond(CropsState.category == "", "solid", "soft"),
                color_scheme=rx.cond(CropsState.category == "", "green", "gray"),
                on_click=CropsState.set_category(""),
                padding_x=["10px", "10px", "14px"],
            ),
            rx.foreach(
                CropsState.categories,
                lambda c: rx.button(
                    c, size=rx.breakpoints(initial="1", sm="2"), radius="full",
                    variant=rx.cond(CropsState.category == c, "solid", "soft"),
                    color_scheme=rx.cond(CropsState.category == c, "green", "gray"),
                    on_click=CropsState.set_category(c),
                    padding_x=["10px", "10px", "14px"],
                ),
            ),
            wrap="wrap",
            style={"gap": ["8px", "8px", "10px"]},
            width="100%",
        ),
        spacing="3",
        width="100%",
    )


def not_found_hint() -> rx.Component:
    return rx.hstack(
        rx.icon("circle-help", size=18, color="var(--nv-gris)"),
        rx.text("¿No encuentras tu cultivo?", size="2"),
        rx.button(rx.icon("plus", size=15), "Crear cultivo", size="2", variant="soft",
                  on_click=CropsState.open_create),
        spacing="3",
        align="center",
        wrap="wrap",
    )


def crop_create_dialog() -> rx.Component:
    """Crear un cultivo que no está en el catálogo, con foto opcional."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Crear cultivo"),
            rx.dialog.description("Quedará en el catálogo para todo el equipo.", margin_bottom="1em"),
            rx.vstack(
                rx.text("Nombre *", size="2", weight="bold"),
                rx.input(value=CropsState.new_name, on_change=CropsState.set_new_name,
                         placeholder="p. ej. Pitahaya amarilla", width="100%"),
                rx.text("Categoría", size="2", weight="bold", margin_top="6px"),
                rx.select(CropsState.categories, value=CropsState.new_category,
                          on_change=CropsState.set_new_category, width="100%"),
                rx.hstack(
                    rx.box(
                        rx.text("Emoji", size="2", weight="bold"),
                        rx.input(value=CropsState.new_emoji, on_change=CropsState.set_new_emoji,
                                 max_length=8, width="80px"),
                    ),
                    rx.box(
                        rx.text("Nombre científico (opcional)", size="2", weight="bold"),
                        rx.input(value=CropsState.new_scientific,
                                 on_change=CropsState.set_new_scientific,
                                 placeholder="p. ej. Selenicereus megalanthus", width="100%"),
                        flex="1",
                    ),
                    width="100%",
                    margin_top="6px",
                ),
                rx.text("Foto (opcional)", size="2", weight="bold", margin_top="6px"),
                rx.upload.root(
                    rx.vstack(
                        rx.icon("image-plus", size=22, color="var(--nv-gris)"),
                        rx.cond(
                            rx.selected_files("crop_photo").length() > 0,
                            rx.text(rx.selected_files("crop_photo")[0], size="2", weight="bold"),
                            rx.text("Arrastra una foto o pulsa para elegirla", size="2",
                                    style={"color": "var(--nv-gris)"}),
                        ),
                        align="center",
                        spacing="1",
                    ),
                    id="crop_photo",
                    accept={"image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"],
                            "image/webp": [".webp"]},
                    max_files=1,
                    multiple=False,
                    border="1px dashed var(--nv-borde)",
                    border_radius="12px",
                    padding="16px",
                    width="100%",
                    cursor="pointer",
                ),
                rx.cond(CropsState.create_error != "",
                        rx.callout(CropsState.create_error, icon="circle-alert", color_scheme="red",
                                   size="1", width="100%")),
                rx.hstack(
                    rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                    rx.button(
                        rx.cond(CropsState.creating, rx.spinner(size="2"), rx.icon("plus", size=16)),
                        "Crear cultivo",
                        on_click=CropsState.create_crop(rx.upload_files(upload_id="crop_photo")),
                        disabled=CropsState.creating,
                    ),
                    justify="end",
                    width="100%",
                    margin_top="8px",
                ),
                spacing="2",
                width="100%",
            ),
            max_width="480px",
        ),
        open=CropsState.create_open,
        on_open_change=CropsState.set_create_open,
    )


def picked_form() -> rx.Component:
    """Paso 2: fecha de siembra y variedad del cultivo elegido."""
    return rx.vstack(
        rx.hstack(
            rx.box(crop_image(CropsState.picked["image"], CropsState.picked["emoji"], height="96px"),
                   width="128px", flex_shrink="0"),
            rx.box(
                rx.text(CropsState.picked["name"], size="5", weight="bold"),
                rx.text(CropsState.picked["category"], size="2", style={"color": "var(--nv-gris)"}),
                rx.button(rx.icon("arrow-left", size=14), "Elegir otro", size="1", variant="ghost",
                          margin_top="8px", on_click=CropsState.unpick),
            ),
            spacing="4",
            align="center",
        ),
        rx.form(
            rx.vstack(
                rx.text("Fecha de siembra o trasplante", size="2", weight="bold"),
                rx.input(name="planted_on", type="date", default_value=CropsState.today,
                         max=CropsState.today, width="100%"),
                rx.text("Variedad (opcional)", size="2", weight="bold", margin_top="6px"),
                rx.input(name="variety", placeholder="p. ej. Cherry pera, Hass, Romana...",
                         width="100%"),
                rx.text("Notas (opcional)", size="2", weight="bold", margin_top="6px"),
                rx.text_area(name="notes", placeholder="Marco de plantación, injerto...",
                             width="100%", rows="2"),
                rx.cond(CropsState.planting_error != "",
                        rx.callout(CropsState.planting_error, icon="circle-alert",
                                   color_scheme="red", size="1", width="100%")),
                rx.hstack(
                    rx.dialog.close(rx.button("Cancelar", variant="soft", color_scheme="gray",
                                              type="button")),
                    rx.button(rx.icon("check", size=16), "Añadir al campo", type="submit"),
                    justify="end",
                    width="100%",
                    margin_top="8px",
                ),
                spacing="2",
                width="100%",
            ),
            on_submit=CropsState.add_to_parcel,
            width="100%",
        ),
        spacing="4",
        width="100%",
    )


def crop_picker_dialog() -> rx.Component:
    """Buscador de cultivos para añadir uno a un campo."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Añadir cultivo a ", CropsState.target_name),
            rx.cond(
                CropsState.picked.length() > 0,
                picked_form(),
                rx.vstack(
                    search_bar(),
                    rx.box(
                        rx.grid(
                            rx.foreach(CropsState.crops,
                                       lambda c: crop_card(c, on_click=CropsState.pick(c))),
                            columns=rx.breakpoints(initial="2", xs="3", sm="4"),
                            spacing="3",
                            width="100%",
                        ),
                        rx.cond(CropsState.crops_count == 0,
                                rx.text("No hay ningún cultivo con ese nombre.", size="2",
                                        style={"color": "var(--nv-gris)"}, padding="12px 0")),
                        max_height="52vh",
                        overflow_y="auto",
                        width="100%",
                        padding="2px",
                    ),
                    not_found_hint(),
                    spacing="3",
                    width="100%",
                ),
            ),
            max_width="760px",
        ),
        open=CropsState.picker_open,
        on_open_change=CropsState.set_picker_open,
    )


def cultivos_content() -> rx.Component:
    return rx.vstack(
        crop_create_dialog(),
        rx.flex(
            rx.box(
                rx.text("Catálogo", size="2", weight="medium", style={"color": "var(--nv-gris)"},
                        display=["none", "block"]),
                rx.heading("Cultivos", size=rx.breakpoints(initial="7", sm="8"), weight="bold",
                           style={"letter-spacing": "-0.035em"}),
                rx.text(CropsState.crops_count, " cultivos. Fotos de Wikimedia Commons; los créditos "
                        "están en docs/CREDITOS_IMAGENES.md.", size="2", style={"color": "var(--nv-gris)"}),
            ),
            rx.spacer(),
            rx.button(rx.icon("plus", size=16), "Crear cultivo", size="3", on_click=CropsState.open_create),
            direction=rx.breakpoints(initial="column", xs="row"),
            gap="3",
            align=rx.breakpoints(initial="start", xs="end"),
            width="100%",
        ),
        search_bar(),
        rx.grid(
            rx.foreach(CropsState.crops, lambda c: crop_card(c)),
            columns=rx.breakpoints(initial="2", xs="3", sm="4", md="6"),
            spacing="3",
            width="100%",
        ),
        rx.cond(CropsState.crops_count == 0,
                rx.vstack(rx.text("No hay ningún cultivo con ese nombre.", size="3", weight="bold"),
                          not_found_hint(), align="start", spacing="2")),
        spacing="5",
        padding=["16px", "20px", "28px", "32px"],
        max_width="1400px",
        margin_x="auto",
        width="100%",
    )
