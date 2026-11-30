# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Conexión a la base de datos.

- `Session` (asíncrona) se usa dentro de la app: API y estados de Reflex.
- `sync_engine` se usa en scripts (crear tablas, cargar datos de ejemplo).
"""

import reflex as rx
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

_config = rx.config.get_config()

async_engine = create_async_engine(_config.async_db_url)
Session = async_sessionmaker(async_engine, expire_on_commit=False)

sync_engine = create_engine(_config.db_url)
