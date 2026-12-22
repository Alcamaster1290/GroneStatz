"""El catálogo privado de competiciones de Transfermarkt (`scripts/catalogo_transfermarkt.py`).

Los datos de Transfermarkt no se versionan: aquí todo es sintético (códigos `ZZ..`, nombres y cifras inventados) y se escribe en `tmp_path`. Lo que se prueba es la lectura del TSV
local, la conversión de valores, la URL, el nivel, el cruce con lo que GroneStatz publica y que el módulo no puede ir a la red.
"""

from __future__ import annotations

import ast
import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "catalogo_transfermarkt.py"
CABECERA = ("seccion", "codigo", "slug", "nombre", "clubes", "jugadores", "valor_total")


@pytest.fixture(scope="module")
def cat():
    spec = importlib.util.spec_from_file_location("catalogo_transfermarkt_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def escribir_tsv(path: Path, filas: list[tuple[str, ...]]) -> Path:
    lineas = ["\t".join(CABECERA)] + ["\t".join(fila) for fila in filas]
    path.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return path


def leer_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


# --- valores ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("texto", "esperado"), [
    ("12,34 M€", 12_340_000),
    ("7 M€", 7_000_000),
    ("0,5 M€", 500_000),
    ("275 mil €", 275_000),
    ("12,5 mil €", 12_500),
    ("  48,10 M€ ", 48_100_000),
    ("900 €", 900),
])
def test_valor_en_euros(cat, texto, esperado):
    assert cat.valor_en_euros(texto) == esperado


@pytest.mark.parametrize("texto", ["", "   ", "-"])
def test_valor_vacio_es_none(cat, texto):
    assert cat.valor_en_euros(texto) is None


@pytest.mark.parametrize("texto", ["muchos €", "12 M$", "1,2,3 M€", "M€"])
def test_valor_raro_falla_con_el_texto(cat, texto):
    with pytest.raises(ValueError, match="valor"):
        cat.valor_en_euros(texto)


# --- url y nivel -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_url(cat):
    assert cat.url_competicion("liga-ficticia", "ZZ01") == "https://www.transfermarkt.es/liga-ficticia/startseite/wettbewerb/ZZ01"


@pytest.mark.parametrize(("seccion", "nombre", "esperado"), [
    ("Primera categoría", "Liga 1 Torneo Ficticio", "primera"),
    ("Segunda categoría", "Liga 2", "segunda"),
    ("Tercera categoría", "Liga 3", "tercera"),
    ("Copa Nacional", "Copa Ficticia", "copa"),
    ("Supercopa nacional", "Supercopa Ficticia", "supercopa"),
    ("Copa de la Liga", "Copa de la Liga Ficticia", "copa_de_la_liga"),
    ("Promociones ascenso/permanencia", "Liga 2 Playoffs", "fase_de_ascenso_o_descenso"),
    ("Promociones ascenso/permanencia", "Liga 3 - Fase final", "fase_de_ascenso_o_descenso"),
    ("Primera categoría", "Liga 1 Playoffs", "fase_de_ascenso_o_descenso"),
    ("Segunda categoría", "Liga 2 - Gr. ficticio", "fase_de_ascenso_o_descenso"),
    ("Primera categoría", "Liga 1 Liguilla Z", "historica"),
    ("Primera categoría", "Torneo Descentralizado (1900 - 1901)", "historica"),
    ("Primera categoría", "Torneo de Verano (- 1900)", "historica"),
    ("Promociones ascenso/permanencia", "Torneo de Verano Playoff (- 1900)", "historica"),   # lo histórico manda sobre el playoff
])
def test_nivel(cat, seccion, nombre, esperado):
    assert cat.nivel(seccion, nombre) == esperado


def test_nivel_desconocido_falla(cat):
    with pytest.raises(ValueError, match="Sección Inventada"):
        cat.nivel("Sección Inventada", "Torneo Raro")


# --- cruce con GroneStatz --------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("nombre", "nivel", "esperado"), [
    ("Liga 1 Apertura", "primera", "si"),
    ("Liga 1 Clausura", "primera", "si"),
    ("Liga 1 Clausura Final", "fase_de_ascenso_o_descenso", "no"),
    ("Liga 1 Playoffs", "fase_de_ascenso_o_descenso", "si"),
    ("Liga 2", "segunda", "si"),
    ("Liga 2 - Gr. campeonato", "fase_de_ascenso_o_descenso", "si"),
    ("Liga 2 - Gr. descenso", "fase_de_ascenso_o_descenso", "si"),
    ("Liga 2 Playoffs", "fase_de_ascenso_o_descenso", "si"),
    ("Definición del descenso de Liga 2", "fase_de_ascenso_o_descenso", "no"),
    ("Liga 3", "tercera", "si"),
    ("Liga 3 - Fase final", "fase_de_ascenso_o_descenso", "si"),
    ("Liga 3 Playoffs", "fase_de_ascenso_o_descenso", "si"),
    ("Promoción de ascenso a Liga 1", "fase_de_ascenso_o_descenso", "no"),
    ("Promoción de ascenso a Liga 2", "fase_de_ascenso_o_descenso", "no"),
    ("Copa Ficticia", "copa", "no"),
    ("Supercopa Ficticia", "supercopa", "no"),
    ("Copa de la Liga Ficticia", "copa_de_la_liga", "no"),
    ("Liga 1 Liguilla Z", "historica", "no"),
    ("Liga 4 Inventada", "primera", "no"),
])
def test_cruce(cat, nombre, nivel, esperado):
    en_gronestats, equivalencia, notas = cat.cruce(nombre, nivel)
    assert en_gronestats == esperado
    assert equivalencia   # siempre se dice en palabras, también cuando es «no»
    if esperado != "si":
        assert notas   # un «parcial» o «no» se explica


def test_cruce_sin_evidencia_no_es_si(cat):
    en_gronestats, _, notas = cat.cruce("Liga 4 Inventada", "primera")
    assert en_gronestats == "no" and "evidencia" in notas


# --- archivo completo ------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_construir_escribe_columnas_y_filas(cat, tmp_path):
    entrada = escribir_tsv(tmp_path / "comp.tsv", [
        ("Segunda categoría", "ZZ01", "liga-ficticia", "Liga 2", "11", "222", "3,33 M€"),
        ("Copa Nacional", "ZZ02", "copa-ficticia", "Copa Ficticia", "", "", ""),
    ])
    salida = tmp_path / "sub" / "catalogo.csv"
    filas = cat.construir(entrada, salida)
    assert len(filas) == 2
    leidas = leer_csv(salida)
    assert tuple(leidas[0].keys()) == cat.COLUMNAS
    primera, segunda = leidas
    assert primera["codigo"] == "ZZ01" and primera["nivel"] == "segunda"
    assert primera["clubes"] == "11" and primera["jugadores"] == "222"
    assert primera["valor_total_eur"] == "3330000"
    assert primera["tiene_datos"] == "si"
    assert primera["url"] == "https://www.transfermarkt.es/liga-ficticia/startseite/wettbewerb/ZZ01"
    assert primera["en_gronestats"] == "si"
    # la fila con columnas vacías: sin cifras, sin datos y sin inventar nada
    assert segunda["clubes"] == "" and segunda["jugadores"] == "" and segunda["valor_total_eur"] == ""
    assert segunda["tiene_datos"] == "no" and segunda["nivel"] == "copa" and segunda["en_gronestats"] == "no"


def test_tiene_datos_pide_clubes_y_jugadores(cat, tmp_path):
    entrada = escribir_tsv(tmp_path / "comp.tsv", [
        ("Tercera categoría", "ZZ03", "a", "Liga 3", "5", "", "1 M€"),
        ("Tercera categoría", "ZZ04", "b", "Liga 3", "", "40", ""),
        ("Tercera categoría", "ZZ05", "c", "Liga 3", "5", "40", ""),
    ])
    filas = cat.construir(entrada, tmp_path / "out.csv")
    assert [fila["tiene_datos"] for fila in filas] == ["no", "no", "si"]


def test_entrada_ausente_da_error_claro(cat, tmp_path):
    falta = tmp_path / "no-existe.tsv"
    with pytest.raises(FileNotFoundError, match="no-existe.tsv"):
        cat.construir(falta, tmp_path / "out.csv")
    assert not (tmp_path / "out.csv").exists()


def test_main_con_entrada_ausente_sale_con_codigo_2(cat, tmp_path, capsys):
    codigo = cat.main(["--entrada", str(tmp_path / "no-existe.tsv"), "--salida", str(tmp_path / "out.csv")])
    assert codigo == 2
    assert "no-existe.tsv" in capsys.readouterr().err


def test_main_escribe_la_salida(cat, tmp_path):
    entrada = escribir_tsv(tmp_path / "comp.tsv", [("Primera categoría", "ZZ06", "x", "Liga 1 Apertura", "2", "30", "275 mil €")])
    salida = tmp_path / "out.csv"
    assert cat.main(["--entrada", str(entrada), "--salida", str(salida)]) == 0
    assert leer_csv(salida)[0]["valor_total_eur"] == "275000"


def test_falta_una_columna(cat, tmp_path):
    entrada = tmp_path / "comp.tsv"
    entrada.write_text("seccion\tcodigo\tnombre\nPrimera categoría\tZZ07\tLiga 1 Apertura\n", encoding="utf-8")
    with pytest.raises(ValueError, match="slug"):
        cat.construir(entrada, tmp_path / "out.csv")


# --- sin red ---------------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_el_modulo_no_importa_nada_de_red():
    prohibidos = {"requests", "httpx", "urllib", "urllib3", "socket", "http", "aiohttp"}
    arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    importados = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert importados, "el análisis no encontró ningún import: la prueba no estaría mirando nada"
    assert not importados & prohibidos
