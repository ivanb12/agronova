# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Datos de ejemplo: campos, sensores, usuarios y error de medida de los sensores.

Los valores de los sensores salen del modelo de clima de clima.py (sin internet).
"""

from __future__ import annotations

import random

# Dos invernaderos en zonas con clima muy distinto (GeoJSON: [longitud, latitud]):
# - Carchuna (Motril), en la Costa Tropical: inviernos suaves, tomate cherry.
# - Chauchina, en la Vega de Granada: heladas en invierno, lechuga.
PARCELAS = [
    {
        "id": 1, "name": "Invernadero Carchuna", "location": "Carchuna, Motril (Granada)",
        "crop": "Tomate cherry", "zona": "costa", "field_type": "invernadero",
        "geometry": {"type": "Polygon", "coordinates": [[
            [-3.4436, 36.7051], [-3.4418, 36.7053], [-3.4416, 36.7041],
            [-3.4434, 36.7039], [-3.4436, 36.7051],
        ]]},
    },
    {
        "id": 2, "name": "Invernadero El Soto", "location": "Chauchina (Granada)",
        "crop": "Lechuga", "zona": "vega", "field_type": "invernadero",
        "geometry": {"type": "Polygon", "coordinates": [[
            [-3.7712, 37.1986], [-3.7698, 37.1986], [-3.7698, 37.1979],
            [-3.7712, 37.1979], [-3.7712, 37.1986],
        ]]},
    },
]

# Usuarios de ejemplo para la demo: (usuario, contraseña, rol).
# Son credenciales de prueba; en una instalación real hay que cambiarlas.
USUARIOS = [
    ("admin", "admin", "admin"),  # cuenta principal para la demo: todos los permisos
    ("agricultor", "agricultor123", "agricultor"),
    ("tecnico", "tecnico123", "tecnico"),
]

# id, parcela, tipo, unidad, descripción, umbral bajo, umbral alto
# Todos los sensores están DENTRO del invernadero. Umbrales aproximados
# (revisar con los compañeros de agraria):
# - Tomate: por debajo de ~10 ºC deja de crecer; por encima de ~32 ºC cuaja mal.
# - Lechuga: aguanta el frío, pero por debajo de ~2 ºC se hiela; con > 28 ºC se espiga.
# - Humedad del suelo en % de agua en volumen: por debajo de ~18-20 % la planta pasa sed;
#   por encima de ~40 % hay encharcamiento.
# - Humedad ambiente > 95 % mucho rato favorece hongos (botritis, mildiu); < 35 % estresa
#   a la planta (en un día soleado con las ventanas abiertas es normal bajar a ~40 %).
SENSORES = [
    ("t001", 1, "temperatura", "ºC", "Temperatura interior", 10.0, 32.0),
    ("hs001", 1, "humedad_suelo", "%", "Humedad suelo (% vol.)", 20.0, 40.0),
    ("l001", 1, "luminosidad", "lx", "Luz interior", None, None),
    ("ha001", 1, "humedad_ambiental", "%", "Humedad interior", 35.0, 95.0),
    ("t002", 2, "temperatura", "ºC", "Temperatura interior", 2.0, 28.0),
    ("hs002", 2, "humedad_suelo", "%", "Humedad suelo (% vol.)", 18.0, 40.0),
    ("l002", 2, "luminosidad", "lx", "Luz interior", None, None),
    ("ha002", 2, "humedad_ambiental", "%", "Humedad interior", 35.0, 95.0),
    # Sensores más completos (versión 2):
    # - CO₂: por debajo de ~300 ppm la planta hace menos fotosíntesis.
    # - Temperatura del suelo: el tomate quiere las raíces por encima de ~12-14 ºC; la
    #   lechuga aguanta más frío.
    # - Conductividad (CE): tomate 2-3,5 dS/m; lechuga más sensible a la sal (< 2,5).
    # - Mojado de hoja: sin alertas; sirve para afinar el riesgo de hongos.
    # - Viento exterior: con más de ~45 km/h peligra el plástico.
    ("co001", 1, "co2", "ppm", "CO₂ interior", 300.0, 1500.0),
    ("ts001", 1, "temperatura_suelo", "ºC", "Temperatura del suelo (10 cm)", 12.0, 30.0),
    ("ce001", 1, "conductividad", "dS/m", "Conductividad del suelo", 1.5, 3.5),
    ("mh001", 1, "mojado_hoja", "%", "Mojado de hoja", None, None),
    ("v001", 1, "viento", "km/h", "Viento en la estación exterior", None, 45.0),
    ("co002", 2, "co2", "ppm", "CO₂ interior", 300.0, 1500.0),
    ("ts002", 2, "temperatura_suelo", "ºC", "Temperatura del suelo (10 cm)", 5.0, 25.0),
    ("ce002", 2, "conductividad", "dS/m", "Conductividad del suelo", 1.0, 2.5),
    ("v002", 2, "viento", "km/h", "Viento en la estación exterior", None, 45.0),
]

# Pequeño error de medida de un sensor real (desviación típica) para que los datos
# no salgan "perfectos" como los de un modelo matemático.
RUIDO = {"temperatura": 0.15, "humedad_ambiental": 0.8, "humedad_suelo": 0.2, "luminosidad": 0.02,
         "co2": 6.0, "temperatura_suelo": 0.08, "conductividad": 0.03, "mojado_hoja": 0.0, "viento": 1.5}
# Tipos que no pueden bajar de 0 y cuántos decimales llevan
SIN_NEGATIVOS = {"co2", "conductividad", "mojado_hoja", "viento"}
DECIMALES = {"co2": 0, "mojado_hoja": 0, "conductividad": 2}


def con_ruido(tipo: str, valor: float) -> float:
    """Añade el error de medida típico de un sensor (relativo en la luminosidad)."""
    sigma = RUIDO.get(tipo, 0)
    if tipo == "luminosidad":
        return round(max(0.0, valor * (1 + random.gauss(0, sigma))), 0)
    valor = valor + random.gauss(0, sigma)
    if tipo.startswith("humedad") or tipo == "mojado_hoja":
        valor = min(max(valor, 0.0), 100.0)  # un porcentaje no puede salir de 0-100
    elif tipo in SIN_NEGATIVOS:
        valor = max(valor, 0.0)
    return round(valor, DECIMALES.get(tipo, 1))


# Incidencias de muestra para que el histórico tenga alertas creíbles y variadas.
# Cada una fuerza poco a poco un sensor hacia un valor durante un rato:
#   (campo, tipo de sensor, empieza (días atrás, hora local) o "hace N h",
#    duración en horas, valor al que llega, ¿ya revisada?, causa)
INCIDENCIAS = [
    (2, "temperatura", (4, 4), 3, 0.6, True,
     "Se apagó la calefacción antiheladas de madrugada."),
    (1, "temperatura", (2, 13), 2, 34.5, True,
     "El motor de las ventanas cenitales se quedó atascado."),
    (2, "humedad_suelo", "hace 30", 27, 14.0, False,
     "Gotero obstruido en el sector 2: dos riegos sin agua."),
    (1, "humedad_ambiental", "hace 10", 5, 97.5, False,
     "Noche fría y sin ventilar: el plástico gotea por condensación."),
]


# Lo plantado en cada campo de ejemplo: (campo, cultivo del catálogo, hace cuántos días, variedad)
PLANTACIONES = [
    (1, "Tomate cherry", 85, "Cherry pera"),
    (1, "Albahaca", 60, "Genovesa (entre líneas, atrae polinizadores)"),
    (2, "Lechuga", 42, "Romana"),
    (2, "Espinaca", 25, "Gigante de invierno"),
]
