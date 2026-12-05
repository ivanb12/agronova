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

# Columnas añadidas después de la primera versión: (tabla, columna, tipo SQL).
# Así quien ya tenía agronova.db no tiene que borrarla al actualizar el código.
_NEW_COLUMNS = [
    ("parcels", "geometry", "TEXT"),
    ("parcels", "area_ha", "FLOAT"),
    ("users", "full_name", "VARCHAR(100)"),
    ("users", "avatar", "VARCHAR(100)"),
    ("parcels", "field_type", "VARCHAR(30) DEFAULT 'invernadero'"),
    ("users", "session_hours", "INTEGER DEFAULT 12"),
]


def upgrade_schema() -> None:
    """Crea las tablas que falten y añade las columnas nuevas a una BD antigua."""
    from sqlalchemy import inspect, text

    from .models import Base

    Base.metadata.create_all(sync_engine)
    inspector = inspect(sync_engine)
    with sync_engine.begin() as conn:
        for table, column, sql_type in _NEW_COLUMNS:
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
    sync_catalog()


def sync_catalog() -> None:
    """Mete en la tabla de cultivos los del catálogo que falten (y su foto si ya existe)."""
    from pathlib import Path

    from sqlalchemy import select
    from sqlalchemy.orm import Session as SyncSession

    from .catalogo import CULTIVOS, slug
    from .models import Crop

    fotos = Path(__file__).resolve().parent.parent / "assets" / "cultivos"
    with SyncSession(sync_engine) as session:
        existentes = {c.name: c for c in session.scalars(select(Crop))}
        for nombre, categoria, emoji, cientifico in CULTIVOS:
            imagen = f"/cultivos/{slug(nombre)}.jpg" if (fotos / f"{slug(nombre)}.jpg").exists() else ""
            crop = existentes.get(nombre)
            if crop is None:
                session.add(Crop(name=nombre, category=categoria, emoji=emoji,
                                 scientific_name=cientifico, image=imagen))
            elif not crop.custom and crop.image != imagen:
                crop.image = imagen  # foto descargada después, o quitada por no ser buena
        session.commit()
