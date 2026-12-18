"""
Copia en WebP las imágenes de pokemon-card.com que usa el catálogo japonés de la app, para servirlas
desde https://cdn.deckndex.app/externas/pokemon-card/ en vez de enlazarlas directo.

  https://www.pokemon-card.com/assets/images/card_images/<ruta>.jpg
      -> externas/pokemon-card/<ruta>.webp

Lee las URL de deckndex-data (catalogo-propio/ja y tcgdex/ja/detalles). Solo baja las que faltan,
con pocas descargas a la vez y una pausa entre cada una. Las que fallan quedan en
externas/pokemon-card-errores.csv (id de la carta, URL, error); las que bajan pero se repiten
byte a byte entre cartas distintas (posible imagen de relleno) quedan en
externas/pokemon-card-repetidas.csv.

Uso: python scripts/copiar_pokemon_card.py <deckndex-data> [hilos] [carpeta extra ...]

Las carpetas extra (ej. shared/src/androidMain/assets/tcg/cartas_ja del repo de la app, que tiene
más cartas que catalogo-propio) se recorren buscando las URL en cualquier .json.
"""
import csv
import glob
import hashlib
import io
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIJO = "https://www.pokemon-card.com/assets/images/card_images/"
CARPETA = os.path.join(RAIZ, "externas", "pokemon-card")
AGENTE = "DeckAndDex-copia/1.0 (+https://deckndex.app)"
PAUSA_SEG = 0.3
CALIDAD = 75


def destino(url):
    relativa = urllib.parse.unquote(url[len(PREFIJO):]).split("?")[0]
    if ".." in relativa.split("/"):
        return None
    return os.path.join(CARPETA, *os.path.splitext(relativa)[0].split("/")) + ".webp"


def urls_del_catalogo(datos):
    por_url = defaultdict(list)
    archivos = glob.glob(os.path.join(datos, "catalogo-propio", "ja", "*.json"))
    archivos += glob.glob(os.path.join(datos, "tcgdex", "ja", "detalles", "*.json"))
    for f in archivos:
        d = json.load(open(f, encoding="utf-8"))
        cartas = d.get("cartas", d)
        for c in (cartas.values() if isinstance(cartas, dict) else cartas):
            if isinstance(c, dict) and (c.get("image") or "").startswith(PREFIJO):
                por_url[c["image"]].append(c.get("id", ""))
    return por_url


def urls_de_carpeta(carpeta, por_url):
    patron = re.compile(re.escape(PREFIJO) + r'[^"\\s]+')
    for f in glob.glob(os.path.join(carpeta, "**", "*.json"), recursive=True):
        for url in patron.findall(open(f, encoding="utf-8").read()):
            por_url[url].append(os.path.basename(f))


def main():
    datos = sys.argv[1]
    hilos = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    por_url = urls_del_catalogo(datos)
    for extra in sys.argv[3:]:
        urls_de_carpeta(extra, por_url)
    pendientes = [u for u in por_url if destino(u) and not os.path.exists(destino(u))]
    print(f"{len(por_url)} imágenes en el catálogo, {len(pendientes)} por bajar", flush=True)

    errores, hashes, cerrojo = [], defaultdict(list), threading.Lock()
    hechas = [0]

    def bajar(url):
        ruta = destino(url)
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pedido, timeout=30) as r:
                crudo = r.read()
                tipo = r.headers.get("Content-Type", "")
            if not tipo.startswith("image/") or not crudo:
                raise ValueError(f"no es una imagen ({tipo})")
            imagen = Image.open(io.BytesIO(crudo))
            imagen.load()
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            imagen.convert("RGBA" if imagen.mode in ("RGBA", "LA", "P") else "RGB").save(
                ruta + ".tmp", "WEBP", quality=CALIDAD, method=4)
            os.replace(ruta + ".tmp", ruta)
            with cerrojo:
                hashes[hashlib.sha1(crudo).hexdigest()].append(url)
        except Exception as e:
            with cerrojo:
                errores.append((";".join(por_url[url]), url, str(e)[:200]))
        with cerrojo:
            hechas[0] += 1
            if hechas[0] % 500 == 0:
                print(f"{hechas[0]}/{len(pendientes)} ({len(errores)} con error)", flush=True)
        time.sleep(PAUSA_SEG)

    with ThreadPoolExecutor(hilos) as ex:
        list(ex.map(bajar, pendientes))

    with open(os.path.join(RAIZ, "externas", "pokemon-card-errores.csv"), "a", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(errores)
    with open(os.path.join(RAIZ, "externas", "pokemon-card-repetidas.csv"), "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        for h, urls in hashes.items():
            if len(urls) > 1:
                for u in urls:
                    w.writerow([h[:12], ";".join(por_url[u]), u])
    print(f"Listo: {len(pendientes) - len(errores)} bajadas, {len(errores)} con error.", flush=True)


if __name__ == "__main__":
    main()
