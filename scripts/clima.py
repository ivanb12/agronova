# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Modelo de clima para generar datos de sensores ficticios pero creíbles, SIN internet.

Agronova monitoriza invernaderos, así que los sensores están DENTRO del invernadero.
El modelo trabaja en tres pasos:

1. Clima EXTERIOR de la zona según el mes y la hora (climatología aproximada):
   - "costa": Costa Tropical (Motril, Carchuna, 10 m). Inviernos suaves (~9-18 ºC en
     diciembre), sin heladas, humedad alta por el mar.
   - "vega": Vega de Granada (Chauchina, 555 m). Inviernos fríos con heladas nocturnas
     (~2-13 ºC en diciembre), nieblas, veranos muy calurosos (~35 ºC en julio).
   Cada día tiene su propio "tiempo" (más frío, más calor, nublado...) generado con una
   semilla fija a partir de la fecha: el mismo día da siempre el mismo tiempo, y así el
   histórico y el simulador en directo encajan.

2. Efecto del INVERNADERO de plástico (tipo "parral" almeriense/granadino):
   - Deja pasar ~68 % de la luz en invierno y ~45 % en verano (se blanquea con cal).
   - De día el sol lo calienta (efecto invernadero): hasta +11 ºC sobre el exterior.
     Por encima de ~25 ºC se abren las ventanas y la subida se frena.
   - De noche guarda algo de calor: +2/+2,5 ºC sobre el exterior.
   - Vega: calefacción antiheladas que intenta no bajar de 3 ºC.
   - Más humedad que fuera, porque las plantas transpiran y está cerrado.

3. RIEGO por goteo: la humedad del suelo sube con cada riego y luego baja poco a poco.
   Algún día (3 %) falla el riego, lo que puede provocar una alerta de suelo seco.

4. Otros sensores:
   - CO₂: de noche las plantas respiran y sube; de día lo gastan en la fotosíntesis y baja,
     sobre todo con las ventanas cerradas en invierno. Fuera hay unas 420 ppm.
   - Temperatura del suelo: sigue a la del aire, pero más suave y con unas horas de retraso.
   - Conductividad eléctrica (CE): el abonado se da con el riego; al secarse el suelo las
     sales se concentran y la CE sube (si falla el riego, bastante).
   - Mojado de hoja: la hoja se moja cuando la humedad pasa de ~90 % (condensación).
   - Viento exterior: cada día tiene su viento, más fuerte por la tarde; algún día hay
     temporal (levante en la costa, poniente en la vega).

Los números son aproximados (climatología de AEMET de Motril y del aeropuerto de
Granada, y valores típicos de invernaderos del sureste). Conviene que los compañeros
de agraria los revisen.
"""

from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta

LUX_POR_WM2 = 120  # equivalencia aproximada para luz solar
LATITUD = 37.0     # latitud media de la provincia (para la altura del sol)
LONGITUD = -3.6

# Temperaturas medias mínimas/máximas de cada mes (enero ... diciembre)
ZONAS = {
    "costa": {
        "nombre": "Costa Tropical (Motril)",
        "tmin": [8.0, 8.6, 10.2, 11.8, 14.6, 18.2, 20.9, 21.4, 19.0, 15.4, 11.6, 9.2],
        "tmax": [16.9, 17.4, 19.1, 20.6, 23.2, 26.6, 29.4, 29.9, 27.6, 24.0, 20.0, 17.6],
        "rocio_bajo_tmin": 3.0,     # el mar da humedad, pero no suele haber niebla
        "calor_noche": 2.0,         # ºC que guarda el invernadero de noche
        "calefaccion": None,        # en la costa no hace falta
        # Riego: horas (locales) y rango de humedad del suelo en % de agua en volumen
        "riego_horas": [10, 14], "riego_cada_dias": 1,
        "suelo_seco": 24.0, "suelo_lleno": 34.0, "suelo_tau_h": 10.0,
    },
    "vega": {
        "nombre": "Vega de Granada (Chauchina)",
        "tmin": [0.9, 2.1, 4.3, 6.3, 9.9, 14.4, 17.3, 17.2, 13.9, 9.4, 4.6, 2.0],
        "tmax": [12.6, 14.6, 18.2, 20.1, 24.8, 30.8, 34.3, 33.9, 29.3, 23.1, 16.9, 13.3],
        "rocio_bajo_tmin": 1.0,     # noches húmedas y nieblas en la Vega
        "calor_noche": 2.5,
        "calefaccion": 3.0,         # antiheladas: intenta no bajar de 3 ºC
        "riego_horas": [11], "riego_cada_dias": 2,  # en invierno se riega menos
        "suelo_seco": 21.0, "suelo_lleno": 32.0, "suelo_tau_h": 30.0,
    },
}


def zona_por_coordenadas(lat: float, lon: float) -> str:
    """En la provincia de Granada, por debajo de ~36,85º de latitud estamos en la costa."""
    return "costa" if lat < 36.85 else "vega"


# ---------------------------------------------------------------- utilidades


def _hora_local(momento_utc: datetime) -> datetime:
    """Hora oficial de España (aprox.): UTC+2 de abril a octubre, UTC+1 el resto."""
    return momento_utc + timedelta(hours=2 if 4 <= momento_utc.month <= 10 else 1)


def _solar(momento_utc: datetime) -> datetime:
    """Fecha y hora solar (a las 12 el sol está en lo más alto)."""
    return momento_utc + timedelta(hours=LONGITUD / 15)


def _hora_solar(momento_utc: datetime) -> float:
    solar = _solar(momento_utc)
    return solar.hour + solar.minute / 60 + solar.second / 3600


def _mensual(valores: list[float], dia: date) -> float:
    """Valor del mes interpolado según el día, para que no haya saltos entre meses."""
    i = dia.month - 1
    f = (dia.day - 15) / 30
    j = (i + (1 if f >= 0 else -1)) % 12
    return valores[i] + (valores[j] - valores[i]) * abs(f)


def _presion_vapor(t: float) -> float:
    """Presión de vapor de saturación (hPa), fórmula de Magnus."""
    return 6.112 * math.exp(17.62 * t / (243.12 + t))


# ---------------------------------------------------------------- tiempo de cada día


def tiempo_del_dia(zona: str, dia: date) -> dict:
    """Tiempo de un día concreto: siempre el mismo para la misma fecha y zona."""
    cfg = ZONAS[zona]
    rnd = random.Random(f"{zona}-{dia.isoformat()}")
    invierno = dia.month in (11, 12, 1, 2, 3)
    nubes = rnd.random() < (0.30 if invierno else 0.10)
    nubosidad = rnd.uniform(0.5, 0.9) if nubes else rnd.uniform(0.0, 0.2)
    anomalia = rnd.gauss(0, 1.8)  # día más frío o más cálido de lo normal
    tmin = _mensual(cfg["tmin"], dia) + anomalia + 2.0 * nubosidad  # las nubes abrigan
    tmax = _mensual(cfg["tmax"], dia) + anomalia - 4.0 * nubosidad  # y quitan sol
    return {
        "tmin": tmin,
        "tmax": max(tmax, tmin + 2),
        "nubosidad": nubosidad,
        "rocio": tmin - cfg["rocio_bajo_tmin"] + 2.0 * nubosidad,
        "fallo_riego": rnd.random() < 0.03,
    }


# ---------------------------------------------------------------- exterior


def _rocio(zona: str, momento_utc: datetime) -> float:
    """Punto de rocío: pasa suavemente del de un día al del siguiente (a las 7 h solar)."""
    solar = _solar(momento_utc)
    h = _hora_solar(momento_utc)
    hoy = solar.date() if h >= 7 else solar.date() - timedelta(days=1)
    f = ((h - 7) % 24) / 24
    r1 = tiempo_del_dia(zona, hoy)["rocio"]
    r2 = tiempo_del_dia(zona, hoy + timedelta(days=1))["rocio"]
    return r1 + (r2 - r1) * f


def temperatura_exterior(zona: str, momento_utc: datetime) -> float:
    """Mínima al amanecer (~7 h solar), máxima a media tarde (~15 h) y bajada nocturna."""
    h = _hora_solar(momento_utc)
    hoy = _solar(momento_utc).date()
    if h < 7:  # madrugada: seguimos en la bajada que empezó ayer por la tarde
        hoy -= timedelta(days=1)
        h += 24
    dia = tiempo_del_dia(zona, hoy)
    if h < 15:
        return dia["tmin"] + (dia["tmax"] - dia["tmin"]) * math.sin(math.pi / 2 * (h - 7) / 8)
    manana = tiempo_del_dia(zona, hoy + timedelta(days=1))
    total = math.exp(-16 / 5)
    f = (math.exp(-(h - 15) / 5) - total) / (1 - total)
    return manana["tmin"] + (dia["tmax"] - manana["tmin"]) * f


def radiacion_exterior(zona: str, momento_utc: datetime) -> float:
    """Radiación solar (W/m²) según la altura del sol, menos lo que quiten las nubes."""
    dia_del_ano = momento_utc.timetuple().tm_yday
    declinacion = math.radians(23.44 * math.sin(2 * math.pi * (284 + dia_del_ano) / 365))
    angulo_horario = math.radians(15 * (_hora_solar(momento_utc) - 12))
    lat = math.radians(LATITUD)
    seno_altura = (math.sin(lat) * math.sin(declinacion)
                   + math.cos(lat) * math.cos(declinacion) * math.cos(angulo_horario))
    if seno_altura <= 0.02:
        return 0.0
    masa_aire = 1 / seno_altura
    cielo_despejado = 1.1 * 1353 * 0.7 ** (masa_aire ** 0.678) * seno_altura
    nubosidad = tiempo_del_dia(zona, _solar(momento_utc).date())["nubosidad"]
    return cielo_despejado * (1 - 0.75 * nubosidad)


def humedad_exterior(zona: str, momento_utc: datetime) -> float:
    """Humedad relativa (%) a partir del punto de rocío del día: alta de noche, baja de día."""
    t = temperatura_exterior(zona, momento_utc)
    rocio = min(_rocio(zona, momento_utc), t)
    return min(100.0, 100 * _presion_vapor(rocio) / _presion_vapor(t))


# ---------------------------------------------------------------- interior del invernadero


def transmision_luz(mes: int) -> float:
    """Fracción de luz que deja pasar el plástico (en verano se blanquea con cal)."""
    return 0.45 if 5 <= mes <= 9 else 0.68


def _interior_sin_ventilar(zona: str, momento_utc: datetime) -> float:
    """Temperatura que habría dentro con todo cerrado."""
    fuera = temperatura_exterior(zona, momento_utc)
    sol = radiacion_exterior(zona, momento_utc)
    # De noche guarda algo de calor; de día el sol lo calienta (efecto invernadero)
    return fuera + max(ZONAS[zona]["calor_noche"], 2.2 * sol / 100)


def ventanas_abiertas(zona: str, momento_utc: datetime) -> float:
    """Cuánto se ventila (0 = cerrado, 1 = todo abierto): se abre a partir de ~22 ºC."""
    return min(1.0, max(0.0, (_interior_sin_ventilar(zona, momento_utc) - 22) / 8))


def temperatura_interior(zona: str, momento_utc: datetime) -> float:
    cfg = ZONAS[zona]
    dentro = _interior_sin_ventilar(zona, momento_utc)
    if dentro > 25:                           # se abren las ventanas
        dentro = 25 + (dentro - 25) * 0.35
    if cfg["calefaccion"] is not None and dentro < cfg["calefaccion"]:
        dentro = cfg["calefaccion"] + (dentro - cfg["calefaccion"]) * 0.3
    return dentro


def humedad_interior(zona: str, momento_utc: datetime) -> float:
    """Más humedad que fuera: el cultivo transpira (sobre todo de día) y está cerrado."""
    t = temperatura_interior(zona, momento_utc)
    sol = radiacion_exterior(zona, momento_utc)
    rocio = _rocio(zona, momento_utc) + 0.5 + 7.0 * min(sol / 500, 1)
    # Por encima de ~97 % el agua se condensa en el plástico: la humedad no sube más
    return min(97.0, 100 * _presion_vapor(min(rocio, t)) / _presion_vapor(t))


def luminosidad_interior(zona: str, momento_utc: datetime) -> float:
    return radiacion_exterior(zona, momento_utc) * transmision_luz(momento_utc.month) * LUX_POR_WM2


def humedad_suelo(zona: str, momento_utc: datetime) -> float:
    """% de agua en volumen: sube con cada riego por goteo y baja poco a poco."""
    cfg = ZONAS[zona]
    local = _hora_local(momento_utc)
    # Buscamos el último riego que se hizo (hacia atrás, hasta 4 días)
    for dias_atras in range(0, 5):
        dia = local.date() - timedelta(days=dias_atras)
        if dia.toordinal() % cfg["riego_cada_dias"] != 0:
            continue
        if tiempo_del_dia(zona, dia)["fallo_riego"]:
            continue
        for hora in sorted(cfg["riego_horas"], reverse=True):
            riego = datetime(dia.year, dia.month, dia.day, hora)
            if riego <= local:
                horas = (local - riego).total_seconds() / 3600
                rango = cfg["suelo_lleno"] - cfg["suelo_seco"]
                return cfg["suelo_seco"] + rango * math.exp(-horas / cfg["suelo_tau_h"])
    return cfg["suelo_seco"] - 3  # varios días sin regar: se seca de más


# ---------------------------------------------------------------- otros sensores

CO2_EXTERIOR = 420.0  # ppm
# Cuánto se nota el cultivo en el CO₂ según lo cerrado que está el campo
EFECTO_CO2 = {"invernadero": 1.0, "vivero": 1.0, "tunel": 0.4, "malla": 0.1}
CE_ABONADO = {"costa": 2.3, "vega": 1.7}  # dS/m justo después de regar con abono


def co2(zona: str, momento_utc: datetime, tipo_campo: str = "invernadero") -> float:
    """CO₂ en ppm: sube de noche (respiración) y baja de día (fotosíntesis) si está cerrado."""
    sol = radiacion_exterior(zona, momento_utc)
    respiracion = 130 * (1 - min(sol / 150, 1))
    fotosintesis = 120 * min(sol / 450, 1)
    cerrado = 1 - 0.8 * ventanas_abiertas(zona, momento_utc)
    efecto = EFECTO_CO2.get(tipo_campo, 0.08)
    return CO2_EXTERIOR + (respiracion - fotosintesis) * cerrado * efecto


def temperatura_suelo(zona: str, momento_utc: datetime, tipo_campo: str = "invernadero") -> float:
    """A 10 cm: la media del aire del último día, con poca oscilación y 3 h de retraso."""
    def aire(m: datetime) -> float:
        return _temperatura_campo(zona, m, tipo_campo)
    media = sum(aire(momento_utc - timedelta(hours=h)) for h in range(0, 24, 3)) / 8
    return media + 0.3 * (aire(momento_utc - timedelta(hours=3)) - media)


def conductividad(zona: str, momento_utc: datetime, suelo: float, tipo_campo: str) -> float:
    """CE (dS/m) del suelo: al secarse, las sales del abonado se concentran."""
    if tipo_campo == "aire_libre_secano":
        return 0.5 * (15 / max(suelo, 5)) ** 0.5  # sin riego ni abonado: pocas sales
    return CE_ABONADO[zona] * (ZONAS[zona]["suelo_lleno"] / max(suelo, 5)) ** 0.9


def mojado_hoja(humedad: float) -> float:
    """% de la hoja mojada: empieza a mojarse por encima de ~88 % de humedad."""
    return min(100.0, max(0.0, (humedad - 88) / 7 * 100))


def viento(zona: str, momento_utc: datetime) -> float:
    """Viento exterior (km/h): el de cada día, más fuerte por la tarde."""
    dia = _solar(momento_utc).date()
    rnd = random.Random(f"viento-{zona}-{dia.isoformat()}")
    base = rnd.uniform(4, 14) + (3 if zona == "costa" else 0)
    if rnd.random() < 0.06:  # día de temporal
        base = rnd.uniform(28, 38)
    h = _hora_solar(momento_utc)
    return base * (0.55 + 0.75 * max(0.0, math.sin(math.pi * (h - 9) / 12)))


# ---------------------------------------------------------------- lo que miden los sensores


def _temperatura_campo(zona: str, momento_utc: datetime, tipo_campo: str) -> float:
    """Temperatura del aire donde está el sensor, según el tipo de campo."""
    if tipo_campo in ("invernadero", "vivero"):
        return temperatura_interior(zona, momento_utc)
    fuera = temperatura_exterior(zona, momento_utc)
    if tipo_campo == "tunel":
        return fuera + (temperatura_interior(zona, momento_utc) - fuera) * 0.6
    if tipo_campo == "malla":
        return fuera + (0.8 if radiacion_exterior(zona, momento_utc) > 0 else 0.3)
    return fuera


def lecturas(zona: str, momento_utc: datetime, tipo_campo: str = "invernadero") -> dict[str, float]:
    """Lo que medirían todos los sensores del campo (sin el error de medida)."""
    valores = _lecturas_basicas(zona, momento_utc, tipo_campo)
    valores.update({
        "co2": round(co2(zona, momento_utc, tipo_campo), 0),
        "temperatura_suelo": round(temperatura_suelo(zona, momento_utc, tipo_campo), 2),
        "conductividad": round(conductividad(zona, momento_utc, valores["humedad_suelo"], tipo_campo), 2),
        "mojado_hoja": round(mojado_hoja(valores["humedad_ambiental"]), 0),
        "viento": round(viento(zona, momento_utc), 1),
    })
    return valores


def _lecturas_basicas(zona: str, momento_utc: datetime, tipo_campo: str) -> dict[str, float]:
    """Temperatura, humedades y luz del campo (sin el error de medida).

    - invernadero / vivero: dentro del plástico (modelo completo de arriba).
    - tunel: túnel bajo de plástico, a medio camino entre invernadero y aire libre.
    - malla: malla de sombreo; casi la temperatura de fuera, menos luz y algo más de humedad.
    - aire_libre_regadio: el tiempo de fuera, con riego por goteo.
    - aire_libre_secano: el tiempo de fuera, sin riego (suelo más seco).
    """
    if tipo_campo in ("invernadero", "vivero"):
        return {
            "temperatura": round(temperatura_interior(zona, momento_utc), 2),
            "humedad_ambiental": round(humedad_interior(zona, momento_utc), 2),
            "humedad_suelo": round(humedad_suelo(zona, momento_utc), 2),
            "luminosidad": round(luminosidad_interior(zona, momento_utc), 0),
        }
    fuera_t = temperatura_exterior(zona, momento_utc)
    fuera_h = humedad_exterior(zona, momento_utc)
    luz = radiacion_exterior(zona, momento_utc) * LUX_POR_WM2
    if tipo_campo == "tunel":
        dentro = temperatura_interior(zona, momento_utc)
        return {
            "temperatura": round(fuera_t + (dentro - fuera_t) * 0.6, 2),
            "humedad_ambiental": round(min(97.0, (fuera_h + humedad_interior(zona, momento_utc)) / 2), 2),
            "humedad_suelo": round(humedad_suelo(zona, momento_utc), 2),
            "luminosidad": round(luz * 0.75, 0),
        }
    if tipo_campo == "malla":
        return {
            "temperatura": round(fuera_t + (0.8 if luz > 0 else 0.3), 2),
            "humedad_ambiental": round(min(100.0, fuera_h + 4), 2),
            "humedad_suelo": round(humedad_suelo(zona, momento_utc), 2),
            "luminosidad": round(luz * 0.65, 0),
        }
    suelo = humedad_suelo(zona, momento_utc)
    if tipo_campo == "aire_libre_secano":
        suelo = 9 + (suelo - ZONAS[zona]["suelo_seco"]) * 0.25  # sin riego: mucho más seco
    return {
        "temperatura": round(fuera_t, 2),
        "humedad_ambiental": round(fuera_h, 2),
        "humedad_suelo": round(suelo, 2),
        "luminosidad": round(luz, 0),
    }
