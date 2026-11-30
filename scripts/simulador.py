# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Simulador de sensores: envía lecturas a la API como lo haría un sensor real.

Hace un POST a /api/sensors/{sensor_id}/data por cada sensor cada N segundos.

Uso (con la app arrancada con `reflex run`):
    python scripts/simulador.py                  # cada 5 s, a http://localhost:8000
    python scripts/simulador.py --intervalo 2
    python scripts/simulador.py --url http://otra-maquina:8000
"""

from __future__ import annotations

import argparse
import random
import time
from datetime import datetime, timezone

import httpx

from sensores import SENSORES, valor_realista


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulador de sensores Agronova")
    parser.add_argument("--url", default="http://localhost:8000", help="URL del backend")
    parser.add_argument("--intervalo", type=float, default=5, help="Segundos entre envíos")
    parser.add_argument(
        "--anomalias", type=float, default=0.03,
        help="Probabilidad (0-1) de enviar un valor fuera de rango para probar alertas",
    )
    args = parser.parse_args()

    print(f"Enviando datos a {args.url} cada {args.intervalo} s (Ctrl+C para parar)")
    with httpx.Client(base_url=args.url, timeout=5) as client:
        while True:
            ahora = datetime.now(timezone.utc)
            for sid, parcela, tipo, unidad, _desc, low, high in SENSORES:
                valor = valor_realista(tipo, ahora, parcela)
                if random.random() < args.anomalias and (low is not None or high is not None):
                    valor = (high + 5) if high is not None else (low - 5)
                payload = {
                    "sensor_id": sid,
                    "timestamp": ahora.isoformat().replace("+00:00", "Z"),
                    "type": tipo,
                    "value": valor,
                    "unit": unidad,
                }
                try:
                    r = client.post(f"/api/sensors/{sid}/data", json=payload)
                    alerta = r.json().get("alert") if r.is_success else None
                    marca = f"  ⚠ {alerta['type']}" if alerta else ""
                    print(f"{ahora:%H:%M:%S} {sid:6} {valor:>9} {unidad:3} -> {r.status_code}{marca}")
                except httpx.HTTPError as e:
                    print(f"Error enviando {sid}: {e}")
            time.sleep(args.intervalo)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulador detenido.")
