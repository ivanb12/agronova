# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Simulador de sensores: envía lecturas a la API como lo haría un sensor real.

Por defecto usa datos meteorológicos REALES de Open-Meteo para la ubicación de cada
campo (sus coordenadas del mapa), con el pequeño error de medida de un sensor.
Así en Motril y en Chauchina se ve el tiempo que hace de verdad en ese momento.

Pregunta a la API qué campos y sensores hay, así que también funciona con los
campos nuevos que se dibujen en el mapa (si se les añaden sensores).

Uso (con la app arrancada con `reflex run`):
    python scripts/simulador.py                       # datos reales, cada 5 s
    python scripts/simulador.py --intervalo 2
    python scripts/simulador.py --fuente inventada    # sin internet
    python scripts/simulador.py --anomalias 0.05      # mete valores raros para probar alertas
    python scripts/simulador.py --url http://otra-maquina:8000
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import meteo  # noqa: E402
from agronova.geo import center  # noqa: E402
from sensores import con_ruido, valor_realista  # noqa: E402


def cargar_sensores(client: httpx.Client) -> list[dict]:
    """Pide a la API los campos y sus sensores (con coordenadas e invernadero sí/no)."""
    sensores = []
    for campo in client.get("/api/parcels").json():
        coords = center(campo["geometry"]) if campo.get("geometry") else None
        for s in client.get(f"/api/parcels/{campo['id']}/sensors").json():
            sensores.append({
                **s,
                "campo_id": campo["id"],
                "campo": campo["name"],
                "coords": coords,
                "invernadero": meteo.es_invernadero(campo["name"]),
            })
    return sensores


def valor_anomalo(sensor: dict) -> float | None:
    """Un valor fuera de rango para comprobar que saltan las alertas."""
    if sensor["threshold_high"] is not None:
        return sensor["threshold_high"] + 3
    if sensor["threshold_low"] is not None:
        return sensor["threshold_low"] - 3
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulador de sensores Agronova")
    parser.add_argument("--url", default="http://localhost:8000", help="URL del backend")
    parser.add_argument("--intervalo", type=float, default=5, help="Segundos entre envíos")
    parser.add_argument("--fuente", choices=["open-meteo", "inventada"], default="open-meteo",
                        help="De dónde salen los valores (por defecto, datos reales)")
    parser.add_argument("--anomalias", type=float, default=0.0,
                        help="Probabilidad (0-1) de enviar un valor fuera de rango")
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, timeout=10) as client:
        try:
            sensores = cargar_sensores(client)
        except httpx.HTTPError as e:
            sys.exit(f"No se puede conectar con {args.url}: {e}\n¿Está arrancada la app (reflex run)?")
        if not sensores:
            sys.exit("No hay sensores dados de alta. Ejecuta: python scripts/init_db.py")

        # Una fuente de Open-Meteo por campo (pide datos nuevos cada 10 minutos)
        fuentes: dict[int, meteo.FuenteOpenMeteo] = {}
        if args.fuente == "open-meteo":
            for s in sensores:
                if s["coords"] and s["campo_id"] not in fuentes:
                    fuentes[s["campo_id"]] = meteo.FuenteOpenMeteo(*s["coords"])

        campos = sorted({s["campo"] for s in sensores})
        print(f"{len(sensores)} sensores en {len(campos)} campos: {', '.join(campos)}")
        print(f"Fuente: {'Open-Meteo (datos reales)' if fuentes else 'valores inventados'}")
        print(f"Enviando a {args.url} cada {args.intervalo} s (Ctrl+C para parar)\n")

        while True:
            ahora = datetime.now(timezone.utc)
            reales: dict[int, dict] = {}
            for campo_id, fuente in fuentes.items():
                try:
                    reales[campo_id] = fuente.valores()
                except meteo.MeteoError as e:
                    print(f"  ({e}; se usan valores inventados para este envío)")

            for s in sensores:
                if s["campo_id"] in reales and s["type"] in reales[s["campo_id"]]:
                    valor = meteo.convertir(s["type"], reales[s["campo_id"]][s["type"]],
                                            s["invernadero"])
                    valor = con_ruido(s["type"], valor)
                else:
                    valor = valor_realista(s["type"], ahora, 2 if s["invernadero"] else 1)
                if random.random() < args.anomalias:
                    valor = valor_anomalo(s) or valor

                payload = {
                    "sensor_id": s["id"],
                    "timestamp": ahora.isoformat(timespec="seconds").replace("+00:00", "Z"),
                    "type": s["type"],
                    "value": valor,
                    "unit": s["unit"],
                }
                try:
                    r = client.post(f"/api/sensors/{s['id']}/data", json=payload)
                    alerta = r.json().get("alert") if r.is_success else None
                    marca = f"  ⚠ {alerta['type']}" if alerta else ""
                    print(f"{ahora:%H:%M:%S} {s['campo'][:20]:20} {s['id']:6} "
                          f"{valor:>9} {s['unit']:3} -> {r.status_code}{marca}")
                except httpx.HTTPError as e:
                    print(f"Error enviando {s['id']}: {e}")
            print()
            time.sleep(args.intervalo)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulador detenido.")
