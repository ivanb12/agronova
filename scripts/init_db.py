# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Crea la base de datos agronova.db con parcelas, sensores y 48 h de histórico.

Uso (desde la carpeta del proyecto):
    python scripts/init_db.py          # crea las tablas y datos si no existen
    python scripts/init_db.py --reset  # borra todo y empieza de cero
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

# Permite importar el paquete agronova al ejecutar el script directamente.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy.orm import Session  # noqa: E402

import json  # noqa: E402

from agronova.db import sync_engine, upgrade_schema  # noqa: E402
from agronova.geo import area_ha  # noqa: E402
from agronova.auth import hash_password  # noqa: E402
from agronova.models import Alert, Base, Parcel, Sensor, SensorData, User  # noqa: E402
from agronova.services import check_thresholds, utcnow  # noqa: E402
from sensores import PARCELAS, SENSORES, USUARIOS, valor_realista  # noqa: E402

HORAS_HISTORICO = 48
INTERVALO_MIN = 15


def main(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(sync_engine)
    upgrade_schema()  # crea tablas y añade columnas nuevas si la BD es antigua

    with Session(sync_engine) as session:
        # Usuarios de ejemplo: se crean los que falten (aunque la BD ya tuviera datos)
        existentes = {u for (u,) in session.query(User.username)}
        nuevos = [u for u in USUARIOS if u[0] not in existentes]
        for username, password, role in nuevos:
            session.add(User(username=username, password_hash=hash_password(password), role=role))
        session.commit()
        if nuevos:
            print(f"Usuarios de ejemplo creados: {', '.join(u[0] for u in nuevos)}")

        # Contornos de las parcelas de ejemplo (por si la BD es de antes del mapa)
        for p in PARCELAS:
            parcela = session.get(Parcel, p["id"])
            if parcela is not None and not parcela.geometry:
                parcela.geometry = json.dumps(p["geometry"])
                parcela.area_ha = area_ha(p["geometry"])
        session.commit()

        if session.get(Parcel, 1):
            print("La base de datos ya tiene datos. Usa --reset para regenerarla.")
            return

        for p in PARCELAS:
            session.add(Parcel(**{**p, "geometry": json.dumps(p["geometry"]),
                                  "area_ha": area_ha(p["geometry"])}))
        sensores = []
        for sid, parcela, tipo, unidad, desc, low, high in SENSORES:
            s = Sensor(
                id=sid, parcel_id=parcela, type=tipo, unit=unidad,
                description=desc, threshold_low=low, threshold_high=high,
            )
            session.add(s)
            sensores.append(s)
        session.flush()

        # Histórico: una lectura cada 15 minutos durante las últimas 48 h.
        ahora = utcnow().replace(second=0, microsecond=0)
        inicio = ahora - timedelta(hours=HORAS_HISTORICO)
        total = 0
        momento = inicio
        while momento <= ahora:
            for s in sensores:
                valor = valor_realista(s.type, momento, s.parcel_id)
                session.add(SensorData(sensor_id=s.id, timestamp=momento, value=valor))
                alerta = check_thresholds(s, valor)
                if alerta:
                    session.add(
                        Alert(sensor_id=s.id, timestamp=momento, type=alerta[0],
                              message=alerta[1], acknowledged=momento < ahora - timedelta(hours=6))
                    )
                total += 1
            momento += timedelta(minutes=INTERVALO_MIN)

        session.commit()
        print(f"Base de datos creada: {len(PARCELAS)} parcelas, {len(sensores)} sensores, "
              f"{total} lecturas.")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
