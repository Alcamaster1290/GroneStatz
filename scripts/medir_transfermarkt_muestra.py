"""Mide qué datos trae cada página de la muestra privada de Transfermarkt y los resume por liga.

Solo lee la carpeta local (`gronestats/data/transfermarkt/muestra/`, ignorada por git) con los lectores `tm_lector_partidos` y `tm_lector_jugadores`; no abre la red. Escribe en
`gronestats/data/transfermarkt/informe/` (también ignorada): `cobertura_por_pagina.csv`, `matriz_dato_por_liga.csv` e `informe.md`.

Cada dato se mide como «registros que lo traen / registros posibles» (un titular, un jugador de plantilla, un equipo de la ficha, un movimiento de traspaso, una página de perfil).
Regla de la matriz: «sí» si lo trae al menos el 75 % de los registros de esa liga, «parcial» si lo trae alguno, «no» si ninguno.

    py -3.11 scripts/medir_transfermarkt_muestra.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tm_lector_jugadores as jugadores   # noqa: E402 (necesita el sys.path de arriba)
import tm_lector_partidos as partidos   # noqa: E402
from tm_comun import SIN_DATO   # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CARPETA = ROOT / "gronestats" / "data" / "transfermarkt"
MUESTRA = CARPETA / "muestra"
INFORME = CARPETA / "informe"

UMBRAL_SI = 0.75
MUESTRA_MINIMA = (2, 20)   # una celda con menos páginas o menos registros que esto se marca «muestra mínima»
LIGAS = ("Liga 1", "Liga 2", "Liga 3", "sin liga")
ALCANCE = ("«Formación escrita» y «coordenadas» se midieron solo en la pestaña de alineaciones de cada ficha; la ficha principal del partido no está en la muestra. "
           "Cada liga mezcla las páginas que haya de ella (otras temporadas, fases o torneos): el detalle por temporada está en `matriz_dato_por_liga_y_temporada.csv`.")
TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
LIGA_EN_TEXTO = re.compile(r"liga[ -]([123])\b", re.I)


def titulo_de(html: str) -> str:
    encontrado = TITULO.search(html)
    return " ".join(encontrado.group(1).split()) if encontrado else ""


def clasificar(titulo: str) -> str:
    """ficha, plantilla, perfil, traspasos, inicio, competiciones o desconocido, según el título de la página."""
    if "Estadística" in titulo:
        return "ficha"
    if "Plantilla detallada" in titulo:
        return "plantilla"
    if "Perfil del jugador" in titulo:
        return "perfil"
    if "Fichajes" in titulo:
        return "traspasos"
    if titulo.startswith("Ligas Nacionales"):
        return "competiciones"
    if re.match(r"^Liga \d", titulo):
        return "inicio"
    return "desconocido"


def liga_de(titulo: str, archivo: str) -> str:
    """La liga por el título y, si no la nombra, por el nombre del archivo; si tampoco, «sin liga»."""
    for texto in (titulo, archivo):
        encontrado = LIGA_EN_TEXTO.search(texto)
        if encontrado:
            return f"Liga {encontrado.group(1)}"
    return "sin liga"


def temporada_de(tipo: str, leido: dict | None) -> str:
    """El año de la ficha (por su fecha) o la temporada que declara la página; «—» si no la trae (los perfiles)."""
    if not leido:
        return "—"
    if tipo == "ficha":
        return (leido.get("fecha") or "?")[:4]
    return leido.get("temporada") or "—"


def _con(valores) -> tuple[int, int]:
    valores = list(valores)
    return sum(1 for v in valores if v), len(valores)


def medir_ficha(ficha: dict) -> dict[str, tuple[int, int]]:
    equipos = ficha["equipos"]
    titulares = [j for e in equipos for j in e["titulares"]]
    return {
        "equipo con 11 titulares": _con(len(e["titulares"]) == 11 for e in equipos),
        "equipo con suplentes": _con(e["suplentes"] for e in equipos),
        "equipo con entrenador": _con(e["entrenador"] for e in equipos),
        "equipo con formación escrita": _con(e["formacion_escrita"] for e in equipos),
        "equipo con coordenadas": _con(e["hay_coordenadas"] for e in equipos),
        "titular con posición": _con(j["posicion"] for j in titulares),
        "titular con nacionalidad": _con(j["nacionalidades"] for j in titulares),
        "titular con id": _con(j["jugador_id"] for j in titulares),
        "titular con edad": _con(j["edad"] is not None for j in titulares),
        "titular con valor": _con(j["valor_eur"] is not None for j in titulares),
        "titular con dorsal": _con(j["dorsal"] is not None for j in titulares),
    }


def medir_plantilla(plantilla: dict) -> dict[str, tuple[int, int]]:
    js = plantilla["jugadores"]
    return {
        "jugador con id": _con(j["jugador_id"] for j in js),
        "jugador con posición": _con(j["posicion"] for j in js),
        "jugador con fecha de nacimiento": _con(j["fecha_nacimiento"] for j in js),
        "jugador con edad": _con(j["edad"] is not None for j in js),
        "jugador con nacionalidad": _con(j["nacionalidades"] for j in js),
        "jugador con doble nacionalidad": _con(len(j["nacionalidades"]) > 1 for j in js),
        "jugador con altura": _con(j["altura_cm"] for j in js),
        "jugador con pie": _con(j["pie"] for j in js),
        "jugador con dorsal": _con(j["dorsal"] is not None for j in js),
        "jugador con fecha de fichaje": _con(j["fichado"] for j in js),
        "jugador con club anterior": _con(j["club_anterior"] for j in js),
        "jugador con importe de fichaje en euros": _con(j["importe_anterior_eur"] is not None for j in js),
        "jugador con fin de contrato": _con(j["contrato_hasta"] for j in js),
        "jugador con valor": _con(j["valor_eur"] is not None for j in js),
    }


def medir_perfil(perfil: dict) -> dict[str, tuple[int, int]]:
    campos = {
        "perfil con id": "jugador_id", "perfil con fecha de nacimiento": "fecha_nacimiento", "perfil con lugar de nacimiento": "lugar_nacimiento",
        "perfil con nacionalidad": "nacionalidades", "perfil con altura": "altura_cm", "perfil con pie": "pie", "perfil con posición principal": "posicion_principal",
        "perfil con posiciones secundarias": "posiciones_secundarias", "perfil con valor": "valor_eur", "perfil con fecha del valor": "valor_fecha",
        "perfil con club actual": "club_actual", "perfil con fin de contrato": "contrato_hasta", "perfil con fecha de fichaje": "fichado", "perfil con agente": "agente",
    }
    medidas = {nombre: (1 if perfil.get(clave) not in (None, "", []) else 0, 1) for nombre, clave in campos.items()}
    medidas["perfil sin rótulos desconocidos"] = (0 if perfil.get("rotulos_sin_leer") else 1, 1)   # un rótulo nuevo del sitio aparece aquí en vez de pasar como «dato ausente»
    return medidas


def medir_traspasos(traspasos: dict) -> dict[str, tuple[int, int]]:
    movimientos = traspasos["llegadas"] + traspasos["salidas"]
    return {
        "página con llegadas": _con([traspasos["llegadas"]]),
        "página con salidas": _con([traspasos["salidas"]]),
        "movimiento con id": _con(m["jugador_id"] for m in movimientos),
        "movimiento con edad": _con(m["edad"] is not None for m in movimientos),
        "movimiento con nacionalidad": _con(m["nacionalidades"] for m in movimientos),
        "movimiento con posición": _con(m["posicion"] for m in movimientos),
        "movimiento con club de la otra parte": _con(m["club_contraparte"] for m in movimientos),
        "movimiento con condición declarada": _con(m["importe_texto"] not in (None, *SIN_DATO) for m in movimientos),   # «Libre», «Cesión»…: no es una cifra
        "movimiento con importe en euros": _con(m["valor_eur"] is not None for m in movimientos),
    }


def medir_inicio(inicio: dict) -> dict[str, tuple[int, int]]:
    clubes = inicio["clubes"]
    return {
        "página con clubes": _con([clubes]),
        "página con partidos": _con([inicio["partidos"]]),
        "club con jugadores": _con(c["jugadores"] is not None for c in clubes),
        "club con edad media": _con(c["edad_media"] is not None for c in clubes),
        "club con extranjeros": _con(c["extranjeros"] is not None for c in clubes),
        "club con valor total": _con(c["valor_total_eur"] is not None for c in clubes),
        "partido con fecha": _con(p["fecha"] for p in inicio["partidos"]),
    }


LECTORES = {
    "ficha": (partidos.leer_ficha, medir_ficha),
    "plantilla": (jugadores.leer_plantilla, medir_plantilla),
    "perfil": (jugadores.leer_perfil, medir_perfil),
    "traspasos": (jugadores.leer_traspasos, medir_traspasos),
    "inicio": (jugadores.leer_inicio_liga, medir_inicio),
}


def liga_de_perfiles(paginas: list[dict]) -> None:
    """Un perfil no nombra la liga: se la da la plantilla en la que aparece su jugador."""
    ligas_por_jugador: dict[int, set[str]] = defaultdict(set)
    for pagina in paginas:
        if pagina["tipo"] == "plantilla" and pagina["leido"]:
            for jugador in pagina["leido"]["jugadores"]:
                ligas_por_jugador[jugador["jugador_id"]].add(pagina["liga"])
    for pagina in paginas:
        if pagina["tipo"] == "perfil" and pagina["leido"]:
            ligas = ligas_por_jugador.get(pagina["leido"]["jugador_id"], set())
            if len(ligas) == 1:   # si sale en plantillas de ligas distintas, no se adivina
                pagina["liga"] = next(iter(ligas))


def leer_muestra(carpeta: Path) -> list[dict]:
    """Una entrada por página .html: archivo, tipo, liga, el resultado del lector (o su error) y las mediciones."""
    paginas = []
    for archivo in sorted(carpeta.glob("*.html")):
        html = archivo.read_bytes().decode("utf-8")
        titulo = titulo_de(html)
        pagina = {"archivo": archivo.name, "titulo": titulo, "tipo": clasificar(titulo), "liga": liga_de(titulo, archivo.name), "temporada": "—", "leido": None, "error": None, "medidas": {}}
        if pagina["tipo"] in LECTORES:
            leer, medir = LECTORES[pagina["tipo"]]
            try:
                pagina["leido"] = leer(html)
                pagina["medidas"] = medir(pagina["leido"])
                pagina["temporada"] = temporada_de(pagina["tipo"], pagina["leido"])
            except ValueError as error:
                pagina["error"] = str(error)
        paginas.append(pagina)
    liga_de_perfiles(paginas)
    return paginas


def veredicto(con: int, total: int) -> str:
    if total == 0 or con == 0:
        return "no"
    return "sí" if con / total >= UMBRAL_SI else "parcial"


def matriz(paginas: list[dict], *, por_temporada: bool = False) -> list[dict]:
    """Suma «con / total» por (tipo, dato, liga), o por (tipo, dato, liga, temporada), y le pone el veredicto y si la muestra es mínima."""
    suma: dict[tuple[str, str, str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    for pagina in paginas:
        for dato, (con, total) in pagina["medidas"].items():
            celda = suma[(pagina["tipo"], dato, pagina["liga"], pagina.get("temporada", "—") if por_temporada else "")]
            celda[0] += con
            celda[1] += total
            celda[2] += 1
    filas = []
    for (tipo, dato, liga, temporada), (con, total, n_paginas) in sorted(suma.items(), key=lambda kv: (kv[0][0], kv[0][1], LIGAS.index(kv[0][2]), kv[0][3])):
        fila = {"tipo": tipo, "dato": dato, "liga": liga, "paginas": n_paginas, "con": con, "total": total, "porcentaje": round(100 * con / total, 1) if total else 0.0,
                "veredicto": veredicto(con, total), "muestra": "mínima" if n_paginas < MUESTRA_MINIMA[0] or total < MUESTRA_MINIMA[1] else "suficiente"}
        if por_temporada:
            fila["temporada"] = temporada
        filas.append(fila)
    return filas


def escribir_csv(ruta: Path, columnas: tuple[str, ...], filas: list[dict]) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as salida:
        escritor = csv.DictWriter(salida, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas)


def _celda(fila: dict | None) -> str:
    if fila is None:
        return "—"
    marca = ", muestra mínima" if fila["muestra"] == "mínima" else ""
    return f"{fila['veredicto']} ({fila['con']}/{fila['total']}, {fila['paginas']} pág.{marca})"


def informe_md(paginas: list[dict], filas: list[dict], filas_temporada: list[dict] | None = None) -> str:
    lineas = ["# Cobertura de la muestra privada de Transfermarkt", "",
              f"Páginas leídas: {len(paginas)}. Regla: «sí» si lo trae al menos el {UMBRAL_SI:.0%} de los registros de esa liga, «parcial» si lo trae alguno, «no» si ninguno. "
              f"«Muestra mínima»: menos de {MUESTRA_MINIMA[0]} páginas o menos de {MUESTRA_MINIMA[1]} registros (una plantilla suelta es un solo club de la liga).", "", ALCANCE, "",
              "## Páginas", "", "| archivo | tipo | liga | temporada | estado |", "|---|---|---|---|---|"]
    for p in paginas:
        estado = f"error: {p['error']}" if p["error"] else ("sin lector" if p["tipo"] not in LECTORES else "leída")
        lineas.append(f"| {p['archivo']} | {p['tipo']} | {p['liga']} | {p.get('temporada', '—')} | {estado} |")
    por_tipo: dict[str, list[dict]] = defaultdict(list)
    for fila in filas:
        por_tipo[fila["tipo"]].append(fila)
    for tipo, filas_tipo in por_tipo.items():
        ligas = [liga for liga in LIGAS if any(f["liga"] == liga for f in filas_tipo)]
        lineas += ["", f"## {tipo}", "", "| dato | " + " | ".join(ligas) + " |", "|---|" + "---|" * len(ligas)]
        for dato in dict.fromkeys(f["dato"] for f in filas_tipo):
            celdas = [_celda(next((f for f in filas_tipo if f["dato"] == dato and f["liga"] == liga), None)) for liga in ligas]
            lineas.append(f"| {dato} | " + " | ".join(celdas) + " |")
    fichas = [f for f in (filas_temporada or []) if f["tipo"] == "ficha"]
    if fichas:
        columnas = list(dict.fromkeys((f["liga"], f["temporada"]) for f in fichas))
        lineas += ["", "## ficha, por liga y temporada", "", "| dato | " + " | ".join(f"{liga} {temporada}" for liga, temporada in columnas) + " |", "|---|" + "---|" * len(columnas)]
        for dato in dict.fromkeys(f["dato"] for f in fichas):
            celdas = [_celda(next((f for f in fichas if f["dato"] == dato and (f["liga"], f["temporada"]) == c), None)) for c in columnas]
            lineas.append(f"| {dato} | " + " | ".join(celdas) + " |")
    return "\n".join(lineas) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--muestra", type=Path, default=MUESTRA, help="carpeta con las páginas .html guardadas")
    parser.add_argument("--salida", type=Path, default=INFORME, help="carpeta donde se escribe el informe")
    args = parser.parse_args(argv)
    paginas = leer_muestra(args.muestra)
    filas, filas_temporada = matriz(paginas), matriz(paginas, por_temporada=True)
    args.salida.mkdir(parents=True, exist_ok=True)
    escribir_csv(args.salida / "cobertura_por_pagina.csv", ("archivo", "tipo", "liga", "temporada", "dato", "con", "total"),
                 [{"archivo": p["archivo"], "tipo": p["tipo"], "liga": p["liga"], "temporada": p["temporada"], "dato": dato, "con": con, "total": total}
                  for p in paginas for dato, (con, total) in p["medidas"].items()])
    columnas = ("tipo", "dato", "liga", "paginas", "con", "total", "porcentaje", "veredicto", "muestra")
    escribir_csv(args.salida / "matriz_dato_por_liga.csv", columnas, filas)
    escribir_csv(args.salida / "matriz_dato_por_liga_y_temporada.csv", columnas[:3] + ("temporada",) + columnas[3:], filas_temporada)
    (args.salida / "informe.md").write_text(informe_md(paginas, filas, filas_temporada), encoding="utf-8")
    errores = [p for p in paginas if p["error"] or p["tipo"] == "desconocido"]
    print(f"{len(paginas)} páginas, {len(filas)} celdas de la matriz, {len(errores)} con error o sin clasificar -> {args.salida}")
    for p in errores:
        print(f"  {p['archivo']}: {p['error'] or 'tipo desconocido'}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
