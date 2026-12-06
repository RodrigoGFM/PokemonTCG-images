"""Genera data/indice_imagenes.json: qué cartas tienen imagen en data/All/ y con qué extensión.

La app lo baja una vez por día y con eso sabe si existe la imagen de una carta, sin preguntarle
a GitHub archivo por archivo (antes hacía hasta dos pedidos HEAD por cada carta sin imagen en
TCGdex). Usa `git ls-tree`, así que funciona aunque las imágenes no estén descargadas (clon
parcial o sparse).

Formato: {"version": 1, "cartas": {"<id de la carta>": "jpg" | "webp", ...}}. Si una carta tiene
las dos, gana jpg (el mismo orden en que la app las probaba).
"""
import json
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = "data/All/"
EXTENSIONES = ("jpg", "webp")
SALIDA = RAIZ / "data" / "indice_imagenes.json"


def main() -> None:
    archivos = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "HEAD", CARPETA],
        cwd=RAIZ, check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.splitlines()
    cartas: dict[str, str] = {}
    for ruta in archivos:
        nombre = ruta[len(CARPETA):]
        if "/" in nombre or "." not in nombre:
            continue
        carta, extension = nombre.rsplit(".", 1)
        if extension not in EXTENSIONES:
            continue
        if carta not in cartas or EXTENSIONES.index(extension) < EXTENSIONES.index(cartas[carta]):
            cartas[carta] = extension
    contenido = json.dumps({"version": 1, "cartas": dict(sorted(cartas.items()))},
                           ensure_ascii=False, separators=(",", ":"))
    SALIDA.write_text(contenido + "\n", encoding="utf-8")
    print(f"{len(cartas)} cartas con imagen -> {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
