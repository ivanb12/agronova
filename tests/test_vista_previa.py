# SPDX-License-Identifier: GPL-3.0-or-later
"""La edición del mapa solo persiste al confirmar el contorno revisado."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import init_db
from agronova import geo, services
from agronova.db import Session
from agronova.state import MapState


@pytest.mark.parametrize("decision", ["guardar", "cancelar", "cambio_externo"])
def test_confirmar_contorno(decision):
    init_db.main(reset=True)

    async def probar():
        async with Session() as session:
            antes = (await services.parcels_overview(session))[0]
        ring = [[-3.5, 37], [-3.499, 37], [-3.499, 37.001], [-3.5, 37]]
        propuesta = {"type": "Polygon", "coordinates": [ring]}
        state = SimpleNamespace(fields=[antes], shape_previews=[], _session_ok=lambda: True,
                                _reload=AsyncMock())
        MapState.on_shape_edit.fn(state, {"id": antes["id"], "geometry": propuesta})
        preview, = state.shape_previews
        assert preview["oldArea"] == antes["area_ha"]
        assert preview["newArea"] == geo.area_ha(propuesta)
        async with Session() as session:
            assert (await services.parcels_overview(session))[0] == antes

        esperado = propuesta if decision == "guardar" else antes["geometry"]
        if decision == "cambio_externo":
            esperado = {"type": "Polygon", "coordinates": [
                [[-3.6, 37], [-3.599, 37], [-3.599, 37.001], [-3.6, 37]]
            ]}
            async with Session() as session:
                await services.update_parcel(session, antes["id"], geometry=esperado)
        await MapState.resolve_shape_edit.fn(state, preview["token"], decision != "cancelar")
        assert not state.shape_previews
        async with Session() as session:
            despues = (await services.parcels_overview(session))[0]
        assert despues["geometry"] == esperado
        assert despues["area_ha"] == geo.area_ha(esperado)

    asyncio.run(probar())
