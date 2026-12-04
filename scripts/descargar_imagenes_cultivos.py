# SPDX-License-Identifier: GPL-3.0-or-later
# Agronova - Copyright (C) 2026 Equipo Agronova (EFA El Soto)
"""Descarga UNA VEZ una foto libre de cada cultivo del catálogo desde Wikimedia Commons.

Las fotos se guardan en assets/cultivos/<slug>.jpg (400 x 300 px) y se suben al
repositorio, así la app no necesita internet para mostrarlas. Los autores y las
licencias quedan en docs/CREDITOS_IMAGENES.md (obligatorio por las licencias CC).

Uso:  python scripts/descargar_imagenes_cultivos.py             # solo las que falten
      python scripts/descargar_imagenes_cultivos.py --todas     # vuelve a bajarlas todas
      python scripts/descargar_imagenes_cultivos.py Okra Dalia  # rehace esas
"""

from __future__ import annotations

import html
import io
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, unquote

import httpx
from PIL import Image, ImageOps

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from agronova.catalogo import CULTIVOS, slug  # noqa: E402

DESTINO = RAIZ / "assets" / "cultivos"
CREDITOS_JSON = DESTINO / "creditos.json"
CREDITOS_MD = RAIZ / "docs" / "CREDITOS_IMAGENES.md"
# Wikimedia pide que los programas se identifiquen con un contacto (su política de robots)
CABECERAS = {"User-Agent": "AgronovaCatalogo/1.0 (https://github.com/ivanb12/agronova; proyecto educativo de FP)"}
LICENCIAS_LIBRES = ("cc by", "cc-by", "cc0", "public domain", "dominio público", "pd")


def resumen(cliente: httpx.Client, idioma: str, titulo: str) -> dict | None:
    url = f"https://{idioma}.wikipedia.org/api/rest_v1/page/summary/{quote(titulo.replace(' ', '_'))}"
    r = cliente.get(url, follow_redirects=True)
    if r.status_code != 200:
        return None
    datos = r.json()
    if datos.get("type") == "disambiguation" or "originalimage" not in datos:
        return None
    return datos


def info_commons(cliente: httpx.Client, archivo: str) -> dict | None:
    r = cliente.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "titles": f"File:{archivo}",
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 600,
    })
    paginas = r.json().get("query", {}).get("pages", {})
    for pagina in paginas.values():
        if "imageinfo" in pagina:
            return pagina["imageinfo"][0]
    return None


def limpiar(texto: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", texto or "")).strip()


# Palabras que indican que el artículo trata de una planta (y no de una ciudad o un cantante)
PALABRAS_PLANTA = ("planta", "fruto", "fruta", "hortaliza", "verdura", "especie", "cultivo",
                   "variedad", "árbol", "arbusto", "hierba", "cereal", "legumbre", "flor", "hongo",
                   "seta", "tubérculo", "raíz", "semilla", "grano", "género", "cultivar", "familia",
                   "plant", "fruit", "vegetable", "species", "tree", "herb", "cereal", "flower")


# Revisadas a mano: la foto automática no era buena (mapa, foto repetida...), así que se fija
# el archivo de Wikimedia Commons que se ha elegido mirando las fotos.
ARCHIVOS_ELEGIDOS: dict[str, str] = {
    "Pepinillo": "Whole pickled cucumbers in a glass bowl.jpg",
    "Repollo": "Brassica oleracea 2011 G1.jpg",
    "Romanesco": "Romanesco broccoli (Brassica oleracea).jpg",
    "Colinabo": "Brassica oleracea var. gongylodes (kohlrabi).jpg",
    "Nectarino": "Nectarines 3.jpg",
    "Esparto": "Stipa tenacissima kz03.jpg",
    "Grelos": "Grelos al febrer.jpg",
    "Babaco": "Babaco.jpg",
    "Grosella espinosa": "Grosella espinosa (Ribes uva-crispa), Múnich, Alemania, 2012-06-07, DD 01.jpg",
    "Berza": "Collard-Greens-Bundle.jpg",
}

# Si aun así no hay una foto buena, se usa el emoji
DESCARTADAS: set[str] = set()

# Variedades que comparten especie: se buscan por su artículo propio en inglés
TITULOS_EN = {
    "Tomate cherry": ["Cherry tomato"], "Romanesco": ["Romanesco broccoli"],
    "Brócoli": ["Broccoli"], "Coliflor": ["Cauliflower"], "Repollo": ["Cabbage"],
    "Lombarda": ["Red cabbage"], "Coles de Bruselas": ["Brussels sprout"], "Kale": ["Kale"],
    "Colinabo": ["Kohlrabi"], "Pak choi": ["Bok choy"], "Col china": ["Napa cabbage"],
    "Lechuga iceberg": ["Iceberg lettuce"], "Lechuga": ["Lettuce"], "Escarola": ["Endive"],
    "Endibia": ["Belgian endive"], "Acelga": ["Chard"], "Remolacha": ["Beetroot"],
    "Remolacha azucarera": ["Sugar beet"], "Judía verde": ["Green bean"], "Alubia": ["Common bean"],
    "Maíz dulce": ["Sweet corn"], "Maíz": ["Maize"], "Trigo duro": ["Durum wheat"],
    "Nectarino": ["Nectarine"], "Paraguayo": ["Donut peach"], "Melocotonero": ["Peach"],
    "Uva de mesa": ["Table grape"], "Vid de vinificación": ["Grapevine"], "Cebolleta": ["Scallion"],
    "Chalota": ["Shallot"], "Pimiento": ["Bell pepper"], "Guindilla": ["Chili pepper"],
    "Melón": ["Melon"], "Sandía": ["Watermelon"], "Rábano": ["Radish"], "Calabacín": ["Zucchini"],
    "Calabaza": ["Pumpkin"], "Pepino": ["Cucumber"], "Berenjena": ["Eggplant"], "Mora": ["Blackberry"],
    "Rosa": ["Rose"], "Crisantemo": ["Chrysanthemum"], "Petunia": ["Petunia"], "Okra": ["Okra"],
    "Feijoa": ["Feijoa"], "Pino piñonero": ["Pine nut"], "Césped": ["Lawn"],
    "Cactus y suculentas": ["Cactus"], "Lima": ["Key lime"], "Clementino": ["Clementine"],
    "Pimiento de Padrón": ["Padrón pepper"], "Jalapeño": ["Jalapeño"], "Pepinillo": ["Gherkin"],
    "Calabaza confitera": ["Butternut squash"], "Lechuga romana": ["Romaine lettuce"],
    "Achicoria": ["Chicory"], "Berza": ["Collard (plant)"], "Bimi": ["Broccolini"],
    "Grelos": ["Turnip greens", "Rapini"], "Apionabo": ["Celeriac"], "Caupí": ["Cowpea"],
    "Judía azuki": ["Adzuki bean"], "Menta piperita": ["Peppermint"], "Hierba luisa": ["Lemon verbena"],
    "Hierba limón": ["Cymbopogon citratus"], "Anís": ["Anise"], "Alcaparra": ["Caper"],
    "Dalia": ["Dahlia"], "Pita": ["Agave americana"], "Café": ["Coffea arabica"],
    "Acebuche": ["Olea oleaster"], "Níscalo": ["Lactarius deliciosus"], "Boletus": ["Boletus edulis"],
}


def parece_planta(datos: dict) -> bool:
    texto = f"{datos.get('description', '')} {datos.get('extract', '')[:400]}".lower()
    return any(p in texto for p in PALABRAS_PLANTA)


def credito(info: dict, articulo: str) -> dict | None:
    """Datos de la foto si su licencia es libre; None si no lo es."""
    meta = info.get("extmetadata", {})
    licencia = limpiar(meta.get("LicenseShortName", {}).get("value", ""))
    if not licencia.lower().startswith(LICENCIAS_LIBRES):
        return None
    return {
        "url": info.get("thumburl") or info["url"],
        "licencia": licencia,
        "autor": limpiar(meta.get("Artist", {}).get("value", "Desconocido"))[:120],
        "pagina": info.get("descriptionurl", ""),
        "articulo": articulo,
    }


def buscar_en_commons(cliente: httpx.Client, consulta: str, cuantas: int = 1) -> list[dict]:
    """Busca fotos (jpg/png) con licencia libre directamente en Wikimedia Commons."""
    r = cliente.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"{consulta} filetype:bitmap", "gsrlimit": 15,
        "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "iiurlwidth": 600,
    })
    paginas = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    fotos = []
    for pagina in paginas:
        info = (pagina.get("imageinfo") or [{}])[0]
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        foto = credito(info, f"commons:{pagina['title']}")
        if foto:
            fotos.append(foto)
            if len(fotos) == cuantas:
                break
    return fotos


def buscar_foto(cliente: httpx.Client, nombre: str, cientifico: str) -> dict | None:
    """Busca primero por el nombre común (suele traer foto del producto) y, si no, por la especie.

    Si ningún artículo de Wikipedia tiene una foto libre, la busca directamente en Commons.
    """
    if nombre in ARCHIVOS_ELEGIDOS:
        info = info_commons(cliente, ARCHIVOS_ELEGIDOS[nombre])
        return credito(info, f"commons:File:{ARCHIVOS_ELEGIDOS[nombre]}") if info else None
    especie = " ".join(cientifico.replace("×", "").split()[:2])
    intentos = [("en", t, False) for t in TITULOS_EN.get(nombre, [])]
    intentos += [("en", cientifico, False), ("es", nombre, True), ("en", especie, False),
                 ("es", cientifico, False), ("es", especie, False)]
    for idioma, titulo, comprobar in intentos:
        datos = resumen(cliente, idioma, titulo)
        if not datos or (comprobar and not parece_planta(datos)):
            continue
        archivo = unquote(datos["originalimage"]["source"].split("?")[0].split("/")[-1])
        info = info_commons(cliente, archivo)
        foto = credito(info, f"{idioma}:{datos.get('title', titulo)}") if info else None
        if foto:
            return foto
    fotos = buscar_en_commons(cliente, especie)
    return fotos[0] if fotos else None


def guardar(cliente: httpx.Client, url: str, destino: Path) -> None:
    imagen = Image.open(io.BytesIO(cliente.get(url, follow_redirects=True).content))
    imagen = ImageOps.fit(ImageOps.exif_transpose(imagen).convert("RGB"), (400, 300))
    imagen.save(destino, "JPEG", quality=82, optimize=True)


def escribir_creditos(creditos: dict) -> None:
    lineas = [
        "# Créditos de las imágenes de cultivos",
        "",
        "Fotos de [Wikimedia Commons](https://commons.wikimedia.org), con licencias libres.",
        "Se descargaron una vez con `scripts/descargar_imagenes_cultivos.py`, recortadas a",
        "400 × 300 px, y se guardan en `assets/cultivos/`.",
        "",
        "| Cultivo | Autor | Licencia | Original |",
        "|---|---|---|---|",
    ]
    for nombre in sorted(creditos):
        c = creditos[nombre]
        autor = c["autor"].replace("|", "/").replace("\n", " ")
        lineas.append(f"| {nombre} | {autor} | {c['licencia']} | [ver]({c['pagina']}) |")
    CREDITOS_MD.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    todas = "--todas" in sys.argv
    solo = [a for a in sys.argv[1:] if not a.startswith("--")]  # nombres concretos a rehacer
    creditos = json.loads(CREDITOS_JSON.read_text(encoding="utf-8")) if CREDITOS_JSON.exists() else {}
    sin_foto = []
    with httpx.Client(headers=CABECERAS, timeout=20) as cliente:
        for nombre, _cat, _emoji, cientifico in CULTIVOS:
            if nombre in DESCARTADAS:
                continue
            archivo = DESTINO / f"{slug(nombre)}.jpg"
            if solo and nombre not in solo:
                continue
            if archivo.exists() and not todas and not solo and nombre in creditos:
                continue
            try:
                foto = buscar_foto(cliente, nombre, cientifico)
                if foto is None:
                    sin_foto.append(nombre)
                    print(f"  sin foto libre: {nombre}")
                    continue
                guardar(cliente, foto["url"], archivo)
                creditos[nombre] = foto
                print(f"  ok: {nombre}  ({foto['licencia']})")
            except (httpx.HTTPError, OSError, ValueError) as e:
                sin_foto.append(nombre)
                print(f"  error en {nombre}: {e}")
            time.sleep(0.15)  # sin prisa: es un servicio gratuito
    CREDITOS_JSON.write_text(json.dumps(creditos, ensure_ascii=False, indent=1), encoding="utf-8")
    escribir_creditos(creditos)
    print(f"\nFotos: {len(creditos)} de {len(CULTIVOS)}. Sin foto (se usará el emoji): {len(sin_foto)}")
    if sin_foto:
        print("  " + ", ".join(sin_foto))


if __name__ == "__main__":
    main()
