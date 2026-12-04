# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Conocimiento agronómico: límites de cada cultivo y riesgo de enfermedades.

Son valores ORIENTATIVOS para cultivo protegido en Granada, pensados para avisar a tiempo,
no para sustituir al técnico. Conviene que los revise el equipo de la parte agraria.

- Límites: cada categoría del catálogo tiene unos rangos de temperatura, humedad ambiente y
  humedad del suelo; los cultivos principales tienen los suyos propios. Si en un campo hay
  varios cultivos, se usa la parte en la que coinciden todos.
- Enfermedades: se cuentan las horas de las últimas 24 h con las condiciones que favorecen
  cada hongo (por ejemplo, la botritis con humedad de 90 % o más y entre 15 y 25 ºC).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Callable

Rango = tuple[float, float]
Limites = dict[str, Rango]  # tipo de sensor -> (mínimo, máximo)

# Tipos de sensor a los que se aplican los límites del cultivo (la luz no tiene)
TIPOS = ("temperatura", "humedad_ambiental", "humedad_suelo")


def _l(t: Rango, h: Rango, s: Rango | None = None) -> Limites:
    limites = {"temperatura": t, "humedad_ambiental": h}
    if s is not None:
        limites["humedad_suelo"] = s
    return limites


# Por categoría del catálogo: temperatura (ºC), humedad ambiente (%) y humedad del suelo (%)
POR_CATEGORIA: dict[str, Limites] = {
    "Hortalizas de fruto": _l((12, 32), (50, 90), (20, 40)),
    "Hortalizas de hoja y tallo": _l((5, 25), (55, 90), (22, 40)),
    "Coles": _l((3, 25), (60, 90), (22, 40)),
    "Raíces y tubérculos": _l((5, 28), (50, 90), (18, 35)),
    "Bulbos": _l((5, 28), (45, 85), (18, 35)),
    "Legumbres": _l((8, 30), (50, 85), (18, 35)),
    "Cereales y pseudocereales": _l((2, 30), (40, 85), (15, 35)),
    "Subtropicales": _l((10, 32), (50, 85), (20, 38)),
    "Cítricos": _l((5, 35), (45, 85), (18, 35)),
    "Frutales de hueso": _l((0, 35), (40, 85), (18, 35)),
    "Frutales de pepita y otros": _l((0, 35), (40, 85), (18, 35)),
    "Frutos rojos": _l((5, 28), (55, 85), (22, 40)),
    "Frutos secos": _l((0, 38), (35, 80), (15, 35)),
    "Olivo y vid": _l((0, 38), (35, 80), (12, 32)),
    "Aromáticas y medicinales": _l((8, 32), (40, 85), (15, 35)),
    "Flores y ornamentales": _l((12, 28), (55, 85), (22, 40)),
    "Industriales y forrajes": _l((5, 35), (40, 85), (15, 35)),
    "Setas": _l((12, 22), (80, 95)),
}

# Cultivos con necesidades propias (lo que no se pone se toma de su categoría)
POR_CULTIVO: dict[str, Limites] = {
    "Tomate": _l((10, 30), (50, 90)),
    "Tomate cherry": _l((10, 30), (50, 90)),
    "Pimiento": _l((14, 32), (50, 85)),
    "Berenjena": _l((15, 32), (50, 80)),
    "Pepino": _l((15, 32), (60, 92)),
    "Calabacín": _l((12, 32), (55, 85)),
    "Melón": _l((15, 34), (50, 80)),
    "Sandía": _l((15, 35), (50, 80)),
    "Judía verde": _l((12, 30), (60, 85)),
    "Lechuga": _l((6, 24), (55, 90)),
    "Espinaca": _l((4, 22), (55, 90)),
    "Fresa": _l((8, 28), (60, 85)),
    "Aguacate": _l((8, 32), (50, 85)),
    "Mango": _l((12, 35), (50, 85)),
    "Chirimoya": _l((10, 30), (60, 85)),
    "Papaya": _l((15, 33), (60, 85)),
    "Plátano": _l((15, 35), (60, 90)),
    "Clavel": _l((10, 26), (55, 85)),
    "Rosa": _l((14, 28), (55, 85)),
    "Albahaca": _l((12, 30), (50, 85)),
}

NOMBRES_TIPO = {
    "temperatura": "Temperatura",
    "humedad_ambiental": "Humedad ambiente",
    "humedad_suelo": "Humedad del suelo",
}


def limites_cultivo(nombre: str, categoria: str) -> Limites:
    """Límites recomendados de un cultivo: los suyos propios y, si faltan, los de su categoría."""
    base = dict(POR_CATEGORIA.get(categoria, {}))
    base.update(POR_CULTIVO.get(nombre, {}))
    return base


def combinar(cultivos: list[tuple[str, str]]) -> tuple[Limites, list[str]]:
    """Límites para un campo con varios cultivos: la parte en la que coinciden todos.

    Recibe [(nombre, categoría), ...]. Devuelve (límites, tipos en conflicto). Un tipo está en
    conflicto si los cultivos piden rangos que no se solapan (p. ej. setas y melón): entonces no
    se recomienda nada para ese tipo y el técnico decide.
    """
    resultado: Limites = {}
    conflictos: list[str] = []
    for tipo in TIPOS:
        rangos = [lim[tipo] for n, c in cultivos if tipo in (lim := limites_cultivo(n, c))]
        if not rangos:
            continue
        bajo, alto = max(r[0] for r in rangos), min(r[1] for r in rangos)
        if bajo < alto:
            resultado[tipo] = (float(bajo), float(alto))
        else:
            conflictos.append(tipo)
    return resultado, conflictos


# ---------------------------------------------------------------- enfermedades


def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


@dataclass(frozen=True)
class Enfermedad:
    clave: str
    nombre: str
    condiciones: str  # explicación corta de qué la favorece
    favorable: Callable[[float, float], bool]  # (temperatura, humedad) -> bool
    horas_medio: float  # horas favorables en 24 h para riesgo medio...
    horas_alto: float  # ...y para riesgo alto
    cultivos: tuple[str, ...]  # trozos del nombre de los cultivos a los que afecta
    consejo_medio: str
    consejo_alto: str


ENFERMEDADES = (
    Enfermedad(
        "botritis", "Botritis (podredumbre gris)", "humedad de 90 % o más con 15–25 ºC",
        lambda t, h: h >= 90 and 15 <= t <= 25, 3, 6,
        ("tomate", "pimiento", "berenjena", "pepino", "calabac", "fresa", "judia", "lechuga", "vid",
         "uva", "rosa", "clavel", "gerbera", "frambuesa", "arandano", "kiwi", "albahaca"),
        "Ha habido algunas horas de humedad alta: ventila temprano y vigila tallos y frutos.",
        "Ventila a primera hora, no riegues por la tarde y retira las hojas y frutos con moho gris.",
    ),
    Enfermedad(
        "mildiu", "Mildiu", "humedad de 90 % o más con 10–22 ºC durante muchas horas",
        lambda t, h: h >= 90 and 10 <= t <= 22, 4, 8,
        ("lechuga", "tomate", "patata", "pepino", "melon", "sandia", "calabaza", "calabac", "cebolla",
         "vid", "uva", "espinaca", "albahaca", "guisante"),
        "Noches húmedas y templadas: evita mojar las hojas y revisa el envés.",
        "Evita mojar las hojas y ventila. Busca manchas amarillas arriba y pelusilla gris debajo, "
        "y consulta a tu técnico un tratamiento preventivo.",
    ),
    Enfermedad(
        "oidio", "Oídio (cenicilla)", "ambiente templado (20–30 ºC) y no muy húmedo (50–80 %)",
        lambda t, h: 20 <= t <= 30 and 50 <= h <= 80, 8, 14,
        ("calabac", "pepino", "melon", "sandia", "calabaza", "tomate", "pimiento", "berenjena", "fresa",
         "vid", "uva", "rosa", "mango", "manzano", "melocot", "guisante"),
        "Buen tiempo para el oídio: revisa si aparecen manchas blancas como polvo en las hojas.",
        "Muchas horas favorables al oídio: revisa el haz de las hojas y consulta con tu técnico "
        "un tratamiento con azufre.",
    ),
)


HOJA_MOJADA = 50  # % de mojado a partir del cual se considera que la hoja está mojada


def humedad_efectiva(humedad: float, mojado: float | None) -> float:
    """Con la hoja mojada los hongos germinan aunque el aire no llegue al 90 %.

    Si el campo tiene sensor de mojado de hoja y marca hoja mojada, se cuenta como
    humedad de al menos 90 % para la botritis y el mildiu (y deja de contar para el
    oídio, al que el agua sobre la hoja no le favorece).
    """
    if mojado is not None and mojado >= HOJA_MOJADA:
        return max(humedad, 90.0)
    return humedad


def riesgo_enfermedades(
    puntos: list[tuple[float, float]], horas_por_punto: float, cultivos: list[str]
) -> list[dict]:
    """Riesgo de cada enfermedad según las lecturas de las últimas 24 h.

    `puntos` son pares (temperatura, humedad ambiente), uno por tramo de `horas_por_punto` horas.
    Devuelve una lista ordenada (primero el riesgo más alto) con: clave, nombre, nivel
    (bajo | medio | alto), horas favorables, condiciones, consejo y los cultivos del campo a
    los que afecta.
    """
    orden = {"alto": 0, "medio": 1, "bajo": 2}
    resultado = []
    for e in ENFERMEDADES:
        horas = sum(horas_por_punto for t, h in puntos if e.favorable(t, h))
        nivel = "alto" if horas >= e.horas_alto else "medio" if horas >= e.horas_medio else "bajo"
        afectados = [c for c in cultivos if any(trozo in _sin_tildes(c) for trozo in e.cultivos)]
        resultado.append({
            "clave": e.clave,
            "nombre": e.nombre,
            "nivel": nivel,
            "horas": horas,
            "condiciones": e.condiciones,
            "consejo": {"alto": e.consejo_alto, "medio": e.consejo_medio}.get(
                nivel, "Sin riesgo destacable en las últimas 24 horas."),
            "afecta": afectados,
        })
    # Primero el riesgo más alto y, a igualdad, lo que afecta a lo plantado
    resultado.sort(key=lambda r: (orden[r["nivel"]], not r["afecta"]))
    return resultado
