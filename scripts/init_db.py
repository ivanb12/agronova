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
from agronova.models import Alert, Base, Crop, Parcel, Planting, Sensor, SensorData, User  # noqa: E402
from agronova.services import check_thresholds, utcnow  # noqa: E402
from sensores import INCIDENCIAS, PARCELAS, PLANTACIONES, SENSORES, USUARIOS, con_ruido  # noqa: E402

DIAS_HISTORICO = 7
INTERVALO_MIN = 15


def crear_usuarios(session: Session) -> None:
    """Crea los usuarios de ejemplo que falten (aunque la BD ya tuviera datos)."""
    existentes = {u for (u,) in session.query(User.username)}
    nuevos = [u for u in USUARIOS if u[0] not in existentes]
    for username, password, role in nuevos:
        session.add(User(username=username, password_hash=hash_password(password), role=role))
    # La cuenta "admin" de versiones anteriores era técnico: ahora es administrador
    antiguo = session.query(User).filter_by(username="admin", role="tecnico").first()
    if antiguo:
        antiguo.role = "admin"
    session.commit()
    if nuevos:
        print(f"Usuarios de ejemplo creados: {', '.join(u[0] for u in nuevos)}")


def _ventanas_incidencias(ahora) -> list[dict]:
    """Convierte INCIDENCIAS en ventanas de tiempo concretas (UTC)."""
    ventanas = []
    for campo, tipo, inicio, horas, valor, revisada, causa in INCIDENCIAS:
        if isinstance(inicio, tuple):  # (días atrás, hora local) -> UTC (invierno: UTC+1)
            dias, hora = inicio
            dia = ahora - timedelta(days=dias)
            empieza = dia.replace(hour=hora, minute=0) - timedelta(hours=1)
        else:  # "hace N h"
            empieza = ahora - timedelta(hours=float(inicio.split()[1]))
        ventanas.append({"campo": campo, "tipo": tipo, "inicio": empieza,
                         "fin": empieza + timedelta(hours=horas), "valor": valor,
                         "revisada": revisada, "causa": causa})
    return ventanas


def _aplicar_incidencia(valor: float, momento, inc: dict) -> float:
    """Lleva el valor hacia el de la incidencia, con 1 h de entrada y 1 h de salida."""
    entrada = (momento - inc["inicio"]).total_seconds() / 3600
    salida = (inc["fin"] - momento).total_seconds() / 3600
    peso = max(0.0, min(1.0, entrada, salida))
    return valor + (inc["valor"] - valor) * peso


def generar_historico(session: Session, sensores: list[Sensor]) -> int:
    """Una lectura cada 15 min de cada sensor durante los últimos días."""
    zona = {p["id"]: p["zona"] for p in PARCELAS}
    ahora = utcnow().replace(second=0, microsecond=0)
    ahora -= timedelta(minutes=ahora.minute % INTERVALO_MIN)
    momento = ahora - timedelta(days=DIAS_HISTORICO)
    incidencias = _ventanas_incidencias(ahora)
    alertas_abiertas: set[tuple[str, str]] = set()
    lecturas_normales: dict[str, int] = {}  # lecturas seguidas dentro de rango por sensor
    total = 0

    while momento <= ahora:
        valores = {z: clima.lecturas(z, momento) for z in set(zona.values())}
        for s in sensores:
            valor = valores[zona[s.parcel_id]][s.type]
            activa = next((i for i in incidencias if i["campo"] == s.parcel_id
                           and i["tipo"] == s.type and i["inicio"] <= momento <= i["fin"]), None)
            if activa:
                valor = _aplicar_incidencia(valor, momento, activa)
            valor = con_ruido(s.type, valor)
            session.add(SensorData(sensor_id=s.id, timestamp=momento, value=valor))
            total += 1

            # Igual que la API: una alerta por episodio, no una por lectura.
            # Las de hace más de 6 h se dan por revisadas.
            alerta = check_thresholds(s, valor)
            lecturas_normales[s.id] = 0 if alerta else lecturas_normales.get(s.id, 0) + 1
            if alerta and (s.id, alerta[0]) not in alertas_abiertas:
                alertas_abiertas.add((s.id, alerta[0]))
                mensaje = alerta[1] + (f". Causa: {activa['causa']}" if activa else "")
                revisada = activa["revisada"] if activa else momento < ahora - timedelta(hours=6)
                session.add(Alert(
                    sensor_id=s.id, timestamp=momento, type=alerta[0], message=mensaje,
                    acknowledged=revisada,
                ))
            elif lecturas_normales[s.id] >= 4:  # 1 h seguida bien: termina el episodio
                alertas_abiertas -= {(s.id, "LOW"), (s.id, "HIGH")}
        momento += timedelta(minutes=INTERVALO_MIN)
    return total


def anadir_sensores_que_faltan(session: Session) -> list[Sensor]:
    """Da de alta en una base de datos antigua los sensores de ejemplo nuevos, con su histórico.

    Así, al actualizar Agronova, los campos de ejemplo reciben los sensores nuevos (CO₂,
    suelo, conductividad...) sin perder lo que ya había. Solo en los campos de ejemplo
    que siguen existiendo.
    """
    existentes = {sid for (sid,) in session.query(Sensor.id)}
    campos = {pid for (pid,) in session.query(Parcel.id)}
    nuevos = []
    for sid, parcela, tipo, unidad, desc, low, high in SENSORES:
        if sid in existentes or parcela not in campos:
            continue
        s = Sensor(id=sid, parcel_id=parcela, type=tipo, unit=unidad,
                   description=desc, threshold_low=low, threshold_high=high)
        session.add(s)
        nuevos.append(s)
    if nuevos:
        session.flush()
        total = generar_historico(session, nuevos)
        session.commit()
        print(f"Sensores nuevos en los campos de ejemplo: {', '.join(s.id for s in nuevos)} "
              f"({total} lecturas de los últimos {DIAS_HISTORICO} días).")
    return nuevos


def main(reset: bool = False) -> None:
    if reset:
        Base.metadata.drop_all(sync_engine)
    upgrade_schema()  # crea tablas y añade columnas nuevas si la BD es antigua

    with Session(sync_engine) as session:
        crear_usuarios(session)

        if session.get(Parcel, 1):
            nuevos = anadir_sensores_que_faltan(session)
            if not nuevos:
                print("La base de datos ya tiene datos. Usa --reset para regenerarla.")
            return

        for p in PARCELAS:
            datos = {k: v for k, v in p.items() if k != "zona"}
            datos["geometry"] = json.dumps(p["geometry"])
            datos["area_ha"] = area_ha(p["geometry"])
            session.add(Parcel(**datos))

        # Lo plantado en cada campo (los cultivos vienen del catálogo)
        hoy = utcnow().date()
        for campo, cultivo, dias, variedad in PLANTACIONES:
            crop = session.query(Crop).filter_by(name=cultivo).one()
            session.add(Planting(parcel_id=campo, crop_id=crop.id, variety=variedad,
                                 planted_on=hoy - timedelta(days=dias)))
        session.flush()
        for parcela in session.query(Parcel):  # texto "cultivo" = lo que hay plantado
            nombres = [c.name for c in session.query(Crop).join(Planting, Planting.crop_id == Crop.id)
                       .filter(Planting.parcel_id == parcela.id).order_by(Planting.planted_on)]
            parcela.crop = ", ".join(nombres) or parcela.crop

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
