# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Componente Reflex que envuelve el mapa de React (mapa_parcelas.jsx).

Así se usa un componente de React propio desde Python: Reflex copia el .jsx
al frontend e instala las librerías de npm indicadas en `lib_dependencies`.
"""

from typing import Any

import reflex as rx
from reflex.event import passthrough_event_spec


class MapaParcelas(rx.NoSSRComponent):
    """Mapa con los campos dibujados. NoSSR porque Leaflet necesita el navegador."""

    library = rx.asset("mapa_parcelas.jsx", shared=True).importable_path
    tag = "MapaParcelas"
    is_default = False
    lib_dependencies: list[str] = [
        "leaflet@1.9.4",
        "@geoman-io/leaflet-geoman-free@2.17.0",
    ]

    # Datos que se pasan al mapa
    parcels: rx.Var[list[dict[str, Any]]]
    selected_id: rx.Var[int]
    can_edit: rx.Var[bool]
    height: rx.Var[str]
    preview: rx.Var[dict[str, Any]]
    on_resolve: rx.EventHandler[passthrough_event_spec(str, bool)]

    # Eventos que el mapa envía a Python
    on_create: rx.EventHandler[passthrough_event_spec(dict)]
    on_select: rx.EventHandler[passthrough_event_spec(int)]
    on_edit: rx.EventHandler[passthrough_event_spec(dict)]


mapa_parcelas = MapaParcelas.create
