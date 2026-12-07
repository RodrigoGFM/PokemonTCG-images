"""
Copia a externas/ las imágenes de otros sitios que usa la app (lista en externas/lista.txt), con la
misma ruta que en el sitio original, para servirlas desde https://cdn.deckndex.app/externas/:

  https://archives.bulbagarden.net/media/upload/<ruta>          -> externas/bulbagarden/<ruta>
  https://images.wikidexcdn.net/mwuploads/wikidex/<ruta>        -> externas/wikidex/<ruta>

Solo baja las que faltan, de a una y despacio (no es una descarga masiva del sitio: son las
imágenes que la app ya mostraba enlazándolas directo). Los nombres se guardan sin codificar
(%C3%A1 -> á), que es como R2 los busca al recibir la URL codificada.
"""
import os
import sys
import time
import urllib.parse
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTA = os.path.join(RAIZ, "externas", "lista.txt")
ORIGENES = {
    "https://archives.bulbagarden.net/media/upload/": "bulbagarden",
    "https://images.wikidexcdn.net/mwuploads/wikidex/": "wikidex",
}
AGENTE = "DeckAndDex-copia/1.0 (+https://deckndex.app)"
PAUSA_SEG = 0.5


def destino(url):
    for prefijo, carpeta in ORIGENES.items():
        if url.startswith(prefijo):
            relativa = urllib.parse.unquote(url[len(prefijo):])
            if ".." in relativa.split("/"):
                return None
            return os.path.join(RAIZ, "externas", carpeta, *relativa.split("/"))
    return None


def main():
    urls = [l.strip() for l in open(LISTA, encoding="utf-8") if l.strip() and not l.startswith("#")]
    nuevas = fallidas = 0
    for url in urls:
        ruta = destino(url)
        if ruta is None:
            print(f"Sin carpeta para {url}")
            fallidas += 1
            continue
        if os.path.exists(ruta):
            continue
        try:
            pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pedido, timeout=30) as r:
                datos = r.read()
                tipo = r.headers.get("Content-Type", "")
            if not tipo.startswith("image/") or not datos:
                raise ValueError(f"no es una imagen ({tipo})")
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "wb") as f:
                f.write(datos)
            nuevas += 1
        except Exception as e:
            print(f"No se pudo bajar {url}: {e}")
            fallidas += 1
        time.sleep(PAUSA_SEG)
    print(f"{len(urls)} en la lista, {nuevas} bajadas ahora, {fallidas} con error.")
    # Falla la corrida solo si no se pudo bajar casi nada (sitio caído o bloqueo).
    if fallidas and fallidas > len(urls) // 2:
        sys.exit(1)


if __name__ == "__main__":
    main()
