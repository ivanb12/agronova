# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Simulador de sensores: envía lecturas a la API como lo haría un sensor real.

Los valores salen del modelo de clima de clima.py (sin internet): tienen en cuenta si
el invernadero está en la Costa Tropical o en la Vega, la hora, el mes, el efecto del
plástico y el riego por goteo, más el pequeño error de medida de un sensor.

Pregunta a la API qué campos y sensores hay, así que también funciona con los campos
nuevos que se dibujen en el mapa (si se les añaden sensores). La zona se deduce de las
coordenadas del campo.

Uso (con la app arrancada con `reflex run`):
    python scripts/simulador.py                     # una lectura por sensor cada 5 s
    python scripts/simulador.py --intervalo 2
    python scripts/simulador.py --anomalias 0.05    # mete valores raros para probar alertas
    python scripts/simulador.py --url http://otra-maquina:8000
    python scripts/simulador.py --sin-rellenar      # no rellena el hueco si estuvo parado

Al arrancar rellena el tiempo que ha estado parado (una lectura cada 15 min, máximo 7 días).
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import clima  # noqa: E402
from agronova.geo import center  # noqa: E402
from sensores import con_ruido  # noqa: E402


def cargar_sensores(client: httpx.Client) -> list[dict]:
    """Pide a la API los campos y sus sensores, y calcula la zona de cada campo."""
    sensores = []
    for campo in client.get("/api/parcels").json():
        zona = clima.zona_por_coordenadas(*center(campo["geometry"])) if campo.get("geometry") else "vega"
        for s in client.get(f"/api/parcels/{campo['id']}/sensors").json():
            sensores.append({**s, "campo": campo["name"], "zona": zona,
                             "tipo_campo": campo.get("field_type", "invernadero")})
    return sensores


HUECO_MAX = timedelta(days=7)
PASO_HUECO = timedelta(minutes=15)


def rellenar_huecos(client: httpx.Client, sensores: list[dict]) -> int:
    """Si el simulador ha estado parado, rellena el hueco hasta ahora (máximo 7 días).

    Envía una lectura cada 15 minutos con el mismo modelo de clima, así la gráfica de 24 h,
    los mínimos y el riesgo de enfermedades tienen datos aunque el portátil haya estado apagado.
    """
    ahora = datetime.now(timezone.utc).replace(tzinfo=None, second=0, microsecond=0)
    enviadas = 0
    for s in sensores:
        ultimas = client.get(f"/api/sensors/{s['id']}/data", params={"limit": 1}).json()
        desde = ahora - HUECO_MAX
        if ultimas:
            ultima = datetime.fromisoformat(ultimas[-1]["timestamp"].replace("Z", ""))
            desde = max(desde, ultima + PASO_HUECO)
        momento = desde
        while momento < ahora - PASO_HUECO / 2:
            valor = con_ruido(s["type"], clima.lecturas(s["zona"], momento, s["tipo_campo"])[s["type"]])
            client.post(f"/api/sensors/{s['id']}/data", json={
                "sensor_id": s["id"], "timestamp": momento.isoformat(timespec="seconds") + "Z",
                "type": s["type"], "value": valor, "unit": s["unit"],
            })
            enviadas += 1
            momento += PASO_HUECO
    return enviadas


def valor_anomalo(sensor: dict) -> float | None:
    """Un valor fuera de rango para comprobar que saltan las alertas."""
    if sensor["threshold_high"] is not None:
        return sensor["threshold_high"] + 3
    if sensor["threshold_low"] is not None:
        return sensor["threshold_low"] - 3
    return None


def main() -> None:
    # En Windows, si la salida va a un archivo (logs/simulador.log con iniciar.py), Python usa
    # cp1252 y se caía al escribir «⚠» o «º». Con UTF-8 se puede escribir cualquier carácter.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Simulador de sensores Agronova")
    parser.add_argument("--url", default="http://localhost:8000", help="URL del backend")
    parser.add_argument("--intervalo", type=float, default=5, help="Segundos entre envíos")
    parser.add_argument("--anomalias", type=float, default=0.0,
                        help="Probabilidad (0-1) de enviar un valor fuera de rango")
    parser.add_argument("--sin-rellenar", action="store_true",
                        help="No rellenar el tiempo que el simulador ha estado parado")
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, timeout=10) as client:
        try:
            sensores = cargar_sensores(client)
        except httpx.HTTPError as e:
            sys.exit(f"No se puede conectar con {args.url}: {e}\n¿Está arrancada la app (reflex run)?")
        if not sensores:
            sys.exit("No hay sensores dados de alta. Ejecuta: python scripts/init_db.py")

        campos = sorted({f"{s['campo']} ({clima.ZONAS[s['zona']]['nombre']})" for s in sensores})
        print(f"{len(sensores)} sensores en {len(campos)} invernaderos:")
        for c in campos:
            print(f"  - {c}")
        if not args.sin_rellenar:
            print("Rellenando el tiempo que el simulador ha estado parado...", flush=True)
            rellenas = rellenar_huecos(client, sensores)
            print(f"  {rellenas} lecturas añadidas" if rellenas else "  No había huecos")
        print(f"Enviando a {args.url} cada {args.intervalo} s (Ctrl+C para parar)\n")

        ultima_carga = time.monotonic()
        while True:
            # Cada minuto vuelve a preguntar qué sensores hay: así los que se den de
            # alta desde la web empiezan a recibir datos sin reiniciar el simulador.
            if time.monotonic() - ultima_carga > 60:
                try:
                    nuevos = cargar_sensores(client)
                    añadidos = {s["id"] for s in nuevos} - {s["id"] for s in sensores}
                    if añadidos:
                        print(f"Sensores nuevos: {', '.join(sorted(añadidos))}")
                    sensores = nuevos or sensores
                except httpx.HTTPError:
                    pass
                ultima_carga = time.monotonic()
            ahora = datetime.now(timezone.utc)
            momento = ahora.replace(tzinfo=None)
            claves = {(s["zona"], s["tipo_campo"]) for s in sensores}
            modelo = {k: clima.lecturas(k[0], momento, k[1]) for k in claves}

            for s in sensores:
                valor = con_ruido(s["type"], modelo[(s["zona"], s["tipo_campo"])][s["type"]])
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
                    print(f"{ahora:%H:%M:%S} {s['campo'][:22]:22} {s['id']:6} "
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
