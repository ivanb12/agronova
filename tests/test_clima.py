# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Pruebas de que el modelo de clima da valores creíbles para cada zona."""

from datetime import datetime, timedelta

import clima


def _semana(zona, inicio, funcion):
    """Valores cada hora durante 7 días."""
    return [funcion(zona, inicio + timedelta(hours=h)) for h in range(7 * 24)]


DIC = datetime(2026, 12, 1)
JUL = datetime(2026, 7, 1)


def test_motril_en_diciembre_es_suave_y_sin_heladas():
    fuera = _semana("costa", DIC, clima.temperatura_exterior)
    assert min(fuera) > 3 and max(fuera) < 25


def test_la_vega_es_mas_fria_que_la_costa_en_invierno():
    costa = _semana("costa", DIC, clima.temperatura_exterior)
    vega = _semana("vega", DIC, clima.temperatura_exterior)
    assert min(vega) < min(costa) - 3
    assert sum(vega) / len(vega) < sum(costa) / len(costa)


def test_la_vega_es_mas_calurosa_en_verano():
    assert max(_semana("vega", JUL, clima.temperatura_exterior)) > \
        max(_semana("costa", JUL, clima.temperatura_exterior))


def test_dentro_del_invernadero_hace_mas_calor_que_fuera():
    for zona in ("costa", "vega"):
        for h in range(7 * 24):
            m = DIC + timedelta(hours=h)
            assert clima.temperatura_interior(zona, m) >= clima.temperatura_exterior(zona, m)


def test_ventilacion_evita_que_se_cueza_en_verano():
    assert max(_semana("vega", JUL, clima.temperatura_interior)) < 42


def test_calefaccion_antiheladas_en_la_vega():
    assert min(_semana("vega", datetime(2026, 1, 10), clima.temperatura_interior)) > 0


def test_luz_de_dia_y_oscuridad_de_noche():
    noche = clima.luminosidad_interior("costa", datetime(2026, 12, 1, 2))
    mediodia = clima.luminosidad_interior("costa", datetime(2026, 6, 21, 12))
    assert noche == 0
    assert 20000 < mediodia < 80000  # el plástico y la cal filtran la luz


def test_humedades_dentro_de_rango():
    for zona in ("costa", "vega"):
        assert all(0 <= v <= 100 for v in _semana(zona, DIC, clima.humedad_interior))
        suelo = _semana(zona, DIC, clima.humedad_suelo)
        assert 15 < min(suelo) and max(suelo) < 40


def test_el_riego_sube_la_humedad_del_suelo():
    # Carchuna riega a las 10:00 (hora local = 09:00 UTC en invierno)
    antes = clima.humedad_suelo("costa", datetime(2026, 12, 2, 8, 45))
    despues = clima.humedad_suelo("costa", datetime(2026, 12, 2, 9, 15))
    assert despues > antes + 3 or clima.tiempo_del_dia("costa", datetime(2026, 12, 2).date())["fallo_riego"]


def test_mismo_momento_mismos_datos():
    m = datetime(2026, 12, 1, 12)
    assert clima.lecturas("vega", m) == clima.lecturas("vega", m)


def test_zona_por_coordenadas():
    assert clima.zona_por_coordenadas(36.70, -3.44) == "costa"   # Carchuna
    assert clima.zona_por_coordenadas(37.20, -3.77) == "vega"    # Chauchina


def test_tipo_de_campo_cambia_los_datos():
    m = datetime(2026, 12, 1, 12)  # mediodía de invierno
    invernadero = clima.lecturas("vega", m, "invernadero")
    aire = clima.lecturas("vega", m, "aire_libre_regadio")
    secano = clima.lecturas("vega", m, "aire_libre_secano")
    malla = clima.lecturas("vega", m, "malla")
    assert invernadero["temperatura"] > aire["temperatura"]       # el plástico calienta
    assert aire["luminosidad"] > malla["luminosidad"]              # la malla da sombra
    assert secano["humedad_suelo"] < aire["humedad_suelo"]         # sin riego, más seco
