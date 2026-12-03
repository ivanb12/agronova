# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Crea la base de datos agronova.db con campos, sensores, usuarios y 7 días de histórico.

Los datos son ficticios pero creíbles: salen del modelo de clima de clima.py, que tiene
en cuenta la zona (Costa Tropical o Vega de Granada), que los sensores están dentro de
un invernadero y el riego por goteo. No necesita internet.

Uso (desde la carpeta del proyecto):
    python scripts/init_db.py          # crea las tablas y datos si no existen
    python scripts/init_db.py --reset  # borra todo y empieza de cero
"""

from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path

# Permite importar el paquete agronova al ejecutar el script directamente.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy.orm import Session  # noqa: E402

import clima  # noqa: E402
from agronova.auth import hash_password  # noqa: E402
from agronova.db import sync_engine, upgrade_schema  # noqa: E402
from agronova.geo import area_ha  # noqa: E402
from agronova.models import Alert, Base, Parcel, Sensor, SensorData, User  # noqa: E402
from agronova.services import check_thresholds, utcnow  # noqa: E402
from sensores import PARCELAS, SENSORES, USUARIOS, con_ruido  # noqa: E402

DIAS_HISTORICO = 7
INTERVALO_MIN = 15


def crear_usuarios(session: Session) -> None:
    """Crea los usuarios de ejemplo que falten (aunque la BD ya tuviera datos)."""
    existentes = {u for (u,) in session.query(User.username)}
    nuevos = [u for u in USUARIOS if u[0] not in existentes]
    for username, password, role in nuevos:
        session.add(User(username=username, password_hash=hash_password(password), role=role))
    session.commit()
    if nuevos:
        print(f"Usuarios de ejemplo creados: {', '.join(u[0] for u in nuevos)}")


def generar_historico(session: Session, sensores: list[Sensor]) -> int:
    """Una lectura cada 15 min de cada sensor durante los últimos días."""
    zona = {p["id"]: p["zona"] for p in PARCELAS}
    ahora = utcnow().replace(second=0, microsecond=0)
    ahora -= timedelta(minutes=ahora.minute % INTERVALO_MIN)
    momento = ahora - timedelta(days=DIAS_HISTORICO)
    alertas_abiertas: set[tuple[str, str]] = set()
    lecturas_normales: dict[str, int] = {}  # lecturas seguidas dentro de rango por sensor
    total = 0

    while momento <= ahora:
        valores = {z: clima.lecturas(z, momento) for z in set(zona.values())}
        for s in sensores:
            valor = con_ruido(s.type, valores[zona[s.parcel_id]][s.type])
            session.add(SensorData(sensor_id=s.id, timestamp=momento, value=valor))
            total += 1

            # Igual que la API: una alerta por episodio, no una por lectura.
            # Las de hace más de 6 h se dan por revisadas.
            alerta = check_thresholds(s, valor)
            lecturas_normales[s.id] = 0 if alerta else lecturas_normales.get(s.id, 0) + 1
            if alerta and (s.id, alerta[0]) not in alertas_abiertas:
                alertas_abiertas.add((s.id, alerta[0]))
                session.add(Alert(
                    sensor_id=s.id, timestamp=momento, type=alerta[0], message=alerta[1],
                    acknowledged=momento < ahora - timedelta(hours=6),
                ))
            elif lecturas_normales[s.id] >= 4:  # 1 h seguida bien: termina el episodio
                alertas_abiertas -= {(s.id, "LOW"), (s.id, "HIGH")}
        momento += timedelta(minutes=INTERVALO_MIN)
    return total


def main(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(sync_engine)
    upgrade_schema()  # crea tablas y añade columnas nuevas si la BD es antigua

    with Session(sync_engine) as session:
        crear_usuarios(session)

        if session.get(Parcel, 1):
            print("La base de datos ya tiene datos. Usa --reset para regenerarla.")
            return

        for p in PARCELAS:
            datos = {k: v for k, v in p.items() if k != "zona"}
            datos["geometry"] = json.dumps(p["geometry"])
            datos["area_ha"] = area_ha(p["geometry"])
            session.add(Parcel(**datos))

        sensores = []
        for sid, parcela, tipo, unidad, desc, low, high in SENSORES:
            s = Sensor(id=sid, parcel_id=parcela, type=tipo, unit=unidad,
                       description=desc, threshold_low=low, threshold_high=high)
            session.add(s)
            sensores.append(s)
        session.flush()

        total = generar_historico(session, sensores)
        session.commit()
        print(f"Base de datos creada: {len(PARCELAS)} invernaderos, {len(sensores)} sensores, "
              f"{total} lecturas de los últimos {DIAS_HISTORICO} días.")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
