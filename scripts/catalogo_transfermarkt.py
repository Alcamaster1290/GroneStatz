"""Catálogo privado de las competiciones peruanas de Transfermarkt, cruzado con lo que GroneStatz ya publica. Solo lee un TSV local: no descarga nada ni abre ninguna red.

Uso privado (plan `docs/superpowers/plans/2026-12-21-transfermarkt-referencia-privada.md`, tarea T7). La entrada es la lista «Ligas Nacionales & Competiciones de Copa» de Perú que
Alvaro pasó a TSV a mano (`gronestats/data/transfermarkt/muestra/01-competiciones-peru.tsv`) y la salida queda en la misma carpeta ignorada por git: nada de esto se versiona, se publica ni
se nombra en la web. Las pruebas usan filas sintéticas.

Qué se decide por fila. `nivel` sale de la sección y del nombre (lo histórico manda: Liguillas, Descentralizado y Torneo de Verano; luego copas por sección; luego playoffs, grupos,
promociones y fases finales; y por último la categoría). `en_gronestats` y `equivalencia` comparan el nombre con lo que la web ya tiene: Liga 1 (Apertura, Clausura, Acumulada y la fase
final de llaves, `gronestats/web_bundle/schema.py` y `build.py`; temporadas 2022-2026 según `docs/recursos-dashboard/definicion-del-campeonato.md`) y Liga 2 (2023-2026) y Liga 3
(2025-2026) con sus fases y grupos (`gronestats/web_bundle/competitions_schema.py` y `docs/recursos-dashboard/datos-de-apoyo/competiciones_estructura.csv`). Lo que no se puede decidir
con esa evidencia queda en «no» o «parcial» con el motivo en `notas`. El cruce es por concepto: no se sabe qué temporadas cubre cada competición de Transfermarkt.

    py -3.11 scripts/catalogo_transfermarkt.py                                   # TSV de la muestra -> gronestats/data/transfermarkt/catalogo_competiciones.csv
    py -3.11 scripts/catalogo_transfermarkt.py --entrada X.tsv --salida Y.csv    # otras rutas (las pruebas)
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARPETA = ROOT / "gronestats" / "data" / "transfermarkt"
ENTRADA = CARPETA / "muestra" / "01-competiciones-peru.tsv"
SALIDA = CARPETA / "catalogo_competiciones.csv"

ENTRADA_COLUMNAS = ("seccion", "codigo", "slug", "nombre", "clubes", "jugadores", "valor_total")
COLUMNAS = (
    "codigo", "slug", "nombre", "seccion", "nivel", "clubes", "jugadores", "valor_total_eur", "tiene_datos", "url", "en_gronestats", "equivalencia", "notas",
)
URL = "https://www.transfermarkt.es/{slug}/startseite/wettbewerb/{codigo}"   # solo se escribe como texto: el módulo no la abre

# «12,34 M€», «275 mil €», «900 €»: coma decimal y la unidad antes del euro
VALOR = re.compile(r"^(?P<numero>\d+(?:,\d+)?)\s*(?P<unidad>M|mil)?\s*€$")
MULTIPLICADOR = {None: 1, "mil": 1_000, "M": 1_000_000}

HISTORICAS = ("liguilla", "descentralizado", "torneo de verano")   # formatos de Liga 1 anteriores a los datos de GroneStatz
FASES = ("playoff", "gr.", "grupo", "promocion", "definicion", "fase final")


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para comparar nombres y secciones."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return " ".join(sin_tildes.lower().split())


def valor_en_euros(texto: str) -> int | None:
    """El valor total en euros enteros; None si viene vacío o con un guion. Un formato que no se reconoce falla en vez de adivinar."""
    limpio = texto.strip()
    if limpio in ("", "-"):
        return None
    encontrado = VALOR.match(limpio)
    if not encontrado:
        raise ValueError(f"valor total no reconocido: {texto!r}")
    try:
        numero = Decimal(encontrado["numero"].replace(",", "."))
    except InvalidOperation as error:   # no debería pasar tras la expresión, pero el mensaje queda claro
        raise ValueError(f"valor total no reconocido: {texto!r}") from error
    return int(numero * MULTIPLICADOR[encontrado["unidad"]])


def url_competicion(slug: str, codigo: str) -> str:
    return URL.format(slug=slug, codigo=codigo)


def nivel(seccion: str, nombre: str) -> str:
    """primera, segunda, tercera, fase_de_ascenso_o_descenso, copa, supercopa, copa_de_la_liga o historica. Una sección desconocida falla: no se inventa un nivel."""
    sec, nom = normalizar(seccion), normalizar(nombre)
    if any(clave in nom for clave in HISTORICAS):
        return "historica"
    if "supercopa" in sec:
        return "supercopa"
    if "copa de la liga" in sec:
        return "copa_de_la_liga"
    if "copa" in sec:
        return "copa"
    if "promocion" in sec or any(clave in nom for clave in FASES):
        return "fase_de_ascenso_o_descenso"
    for prefijo, categoria in (("primera", "primera"), ("segunda", "segunda"), ("tercera", "tercera")):
        if sec.startswith(prefijo):
            return categoria
    raise ValueError(f"sección sin nivel conocido: {seccion!r} ({nombre!r})")


def cruce(nombre: str, nivel_: str) -> tuple[str, str, str]:
    """(en_gronestats, equivalencia, notas) por el nombre de la competición. Cada «si» sale de una fase o un torneo que el código de la web ya construye."""
    nom = normalizar(nombre)
    if nivel_ == "historica":
        return "no", "Ninguna: formato histórico de la primera división", "Anterior a 2022; GroneStatz no tiene temporadas de Liga 1 antes de 2022"
    if nivel_ in ("copa", "supercopa", "copa_de_la_liga"):
        return "no", "Ninguna: GroneStatz no publica copas", "Solo hay ligas (1, 2 y 3); la Copa Perú está planeada aparte y no es esta competición"
    if "promocion" in nom:
        return "no", "Ninguna: la promoción entre categorías no se publica", (
            "La fuente de Liga 1 trae «Relegation/Promotion Playoffs» y no entran (definicion-del-campeonato.md); las promociones de ascenso a Liga 2 y 3 quedan para "
            "después (ligas-2-y-3-web.md)"
        )
    liga = re.search(r"liga ([123])\b", nom)
    numero = liga.group(1) if liga else None
    if numero == "1":
        if "clausura final" in nom:
            return "no", "Ninguna: el Clausura de 2022-2026 no tuvo final propia", "Sin evidencia de una final del Clausura en las temporadas de GroneStatz; parece de un formato anterior"
        if "apertura" in nom:
            return "si", "Liga 1, Torneo Apertura (2022-2026)", ""
        if "clausura" in nom:
            return "si", "Liga 1, Torneo Clausura (2022-2026)", ""
        if "playoff" in nom:
            return "si", "Liga 1, fase final de llaves por el título (desde 2025 también por el subcampeonato)", ""
    if numero == "2":
        if "definicion del descenso" in nom:
            return "no", "Ninguna identificada", (
                "GroneStatz tiene los grupos de descenso de Liga 2 2024-2026, pero no un partido o serie de definición del descenso: sin evidencia para cruzarlo"
            )
        if "campeonato" in nom:
            return "si", "Liga 2, grupos de campeonato (Grupo A y B 2024, Campeonato A y B 2025, Campeonato A, B y C 2026)", ""
        if "descenso" in nom:
            return "si", "Liga 2, grupos de descenso (Grupo descenso 2024, Descenso 2025, Descenso A y B 2026)", ""
        if "playoff" in nom:
            return "si", "Liga 2, play-offs (reducido 2023-2024 y definiciones 2025-2026, con el segundo ascenso y el repechaje)", ""
        if nom == "liga 2":
            return "si", "Liga 2 (2023-2026), todas sus fases", ""
    if numero == "3":
        if "fase final" in nom:
            return "si", "Liga 3, fase final (Grupos A a D, 2025-2026)", ""
        if "playoff" in nom:
            return "si", "Liga 3, play-offs (cuartos, semifinales y final, 2025-2026)", ""
        if nom == "liga 3":
            return "si", "Liga 3 (2025-2026), todas sus fases", ""
    return "no", "Ninguna identificada", "Sin evidencia en el código ni en docs/ de una competición o fase equivalente"


def _entero(texto: str) -> str:
    """Cuenta de clubes o jugadores tal cual, o vacío; un texto que no es entero falla."""
    limpio = texto.strip()
    if limpio and not limpio.isdigit():
        raise ValueError(f"se esperaba un entero: {texto!r}")
    return limpio


def leer_tsv(entrada: Path) -> list[dict[str, str]]:
    if not entrada.is_file():
        raise FileNotFoundError(f"no existe el TSV de competiciones: {entrada} (lo guarda Alvaro a mano en gronestats/data/transfermarkt/muestra/)")
    with entrada.open(encoding="utf-8-sig", newline="") as handle:
        lector = csv.DictReader(handle, delimiter="\t")
        faltan = [columna for columna in ENTRADA_COLUMNAS if columna not in (lector.fieldnames or ())]
        if faltan:
            raise ValueError(f"al TSV {entrada} le faltan columnas: {', '.join(faltan)}")
        return [{clave: (valor or "") for clave, valor in fila.items() if clave in ENTRADA_COLUMNAS} for fila in lector]


def construir(entrada: Path, salida: Path) -> list[dict[str, str]]:
    """Lee el TSV, arma una fila del catálogo por competición (en el orden de entrada) y escribe el CSV en UTF-8. Devuelve las filas escritas."""
    filas = []
    for fila in leer_tsv(entrada):
        nivel_ = nivel(fila["seccion"], fila["nombre"])
        clubes, jugadores = _entero(fila["clubes"]), _entero(fila["jugadores"])
        valor = valor_en_euros(fila["valor_total"])
        en_gronestats, equivalencia, notas = cruce(fila["nombre"], nivel_)
        filas.append({
            "codigo": fila["codigo"].strip(), "slug": fila["slug"].strip(), "nombre": fila["nombre"].strip(), "seccion": fila["seccion"].strip(), "nivel": nivel_,
            "clubes": clubes, "jugadores": jugadores, "valor_total_eur": "" if valor is None else str(valor),
            "tiene_datos": "si" if clubes and jugadores else "no",
            "url": url_competicion(fila["slug"].strip(), fila["codigo"].strip()),
            "en_gronestats": en_gronestats, "equivalencia": equivalencia, "notas": notas,
        })
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", encoding="utf-8", newline="") as handle:
        escritor = csv.DictWriter(handle, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    return filas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--entrada", type=Path, default=ENTRADA, help="TSV de competiciones guardado a mano")
    parser.add_argument("--salida", type=Path, default=SALIDA, help="CSV del catálogo (carpeta ignorada por git)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")   # type: ignore[attr-defined]
    try:
        filas = construir(args.entrada, args.salida)
    except (FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    cuenta = {clave: sum(fila["en_gronestats"] == clave for fila in filas) for clave in ("si", "parcial", "no")}
    print(f"{len(filas)} competiciones -> {args.salida} (en GroneStatz: {cuenta['si']} sí, {cuenta['parcial']} parcial, {cuenta['no']} no)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
