"""El integrador de la muestra privada de Transfermarkt (`scripts/medir_transfermarkt_muestra.py`).

Los lectores de cada tipo de página tienen sus propias pruebas; aquí se comprueba lo que añade el integrador: clasificar la página, asignarle una liga, medir «con / total»
por dato, el veredicto de la matriz y los archivos que escribe. Todo es sintético (clubes, jugadores y cifras inventados) y las páginas son solo un `<title>`.
"""

from __future__ import annotations

import ast
import csv
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "medir_transfermarkt_muestra.py"


@pytest.fixture()
def med():
    spec = importlib.util.spec_from_file_location("medir_tm_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pagina(titulo: str) -> str:
    return f"<html><head><title>{titulo}</title></head><body></body></html>"


def jugador_ficha(n: int, posicion="Defensa central", valor=100_000, edad=22) -> dict:
    return {"orden": n, "dorsal": n, "nombre": f"Jugador {n}", "jugador_id": 100 + n, "edad": edad, "posicion": posicion, "nacionalidades": ["País Uno"], "valor_eur": valor, "capitan": False}


def equipo(titulares: int = 11, **extra) -> dict:
    base = {"lado": "local", "club": "Club Falso", "club_id": 1, "formacion_escrita": None, "entrenador": "Técnico Uno", "hay_coordenadas": False,
            "titulares": [jugador_ficha(n) for n in range(1, titulares + 1)], "suplentes": [jugador_ficha(20)]}
    base.update(extra)
    return base


def jugador_plantilla(n: int, **extra) -> dict:
    base = {"jugador_id": 100 + n, "nombre": f"Jugador {n}", "dorsal": n, "posicion": "Portero", "fecha_nacimiento": "2000-01-02", "edad": 26, "nacionalidades": ["Perú"],
            "altura_cm": 180, "pie": "derecho", "fichado": None, "club_anterior": None, "importe_anterior_texto": None, "importe_anterior_eur": None, "contrato_hasta": None, "valor_eur": None}
    base.update(extra)
    return base


@pytest.mark.parametrize("titulo, tipo", [
    ("Club Falso - Club Otro, 01/01/2020 - Liga 2 - Estadística | Transfermarkt", "ficha"),
    ("Club Falso - Club Otro, 01/01/2020 - Liga 2 Playoffs - Estadística | Transfermarkt", "ficha"),
    ("Club Falso - Plantilla detallada 2026 (Vista en detalle) | Transfermarkt", "plantilla"),
    ("Jugador Uno - Perfil del jugador 2026 | Transfermarkt", "perfil"),
    ("Club Falso - Fichajes 25/26 | Transfermarkt", "traspasos"),
    ("Liga 3 2026 | Transfermarkt", "inicio"),
    ("Liga 1 Apertura 2026 | Transfermarkt", "inicio"),
    ("Ligas Nacionales & Competiciones de Copa | Transfermarkt", "competiciones"),
    ("Un momento | Transfermarkt", "desconocido"),
    ("", "desconocido"),
])
def test_clasificar(med, titulo, tipo) -> None:
    assert med.clasificar(titulo) == tipo


@pytest.mark.parametrize("titulo, archivo, liga", [
    ("Club Falso - Club Otro, 01/01/2020 - Liga 2 - Estadística | Transfermarkt", "05-x.html", "Liga 2"),
    ("Club Falso - Club Otro, 01/01/2020 - Liga 2 Playoffs - Estadística | Transfermarkt", "21-x.html", "Liga 2"),
    ("Liga 1 Apertura 2026 | Transfermarkt", "02-liga-1-inicio.html", "Liga 1"),
    ("Club Falso - Plantilla detallada 2026 | Transfermarkt", "16-liga-3-plantilla-club-falso.html", "Liga 3"),   # el título no la nombra: la da el archivo
    ("Jugador Uno - Perfil del jugador 2026 | Transfermarkt", "17-perfil-jugador-uno.html", "sin liga"),
    ("Club Falso - Club Otro, 01/01/2020 - Liga 2 - Estadística | Transfermarkt", "11-liga-3-partido-x.html", "Liga 2"),   # si título y archivo discrepan, manda el título
])
def test_liga_de(med, titulo, archivo, liga) -> None:
    assert med.liga_de(titulo, archivo) == liga


def test_medir_ficha_cuenta_equipos_y_titulares(med) -> None:
    ficha = {"equipos": [equipo(), equipo(titulares=10, formacion_escrita="4-3-3", hay_coordenadas=True, entrenador=None, suplentes=[])]}

    medidas = med.medir_ficha(ficha)

    assert medidas["equipo con 11 titulares"] == (1, 2)
    assert medidas["equipo con formación escrita"] == (1, 2)
    assert medidas["equipo con coordenadas"] == (1, 2)
    assert medidas["equipo con entrenador"] == (1, 2)
    assert medidas["equipo con suplentes"] == (1, 2)
    assert medidas["titular con posición"] == (21, 21)


def test_medir_ficha_distingue_lo_que_falta_por_titular(med) -> None:
    sin_valor = equipo()
    sin_valor["titulares"][0] = jugador_ficha(1, posicion=None, valor=None, edad=None)
    sin_valor["titulares"][1] = jugador_ficha(2, valor=0)   # 0 € es un dato presente; ausente es None

    medidas = med.medir_ficha({"equipos": [sin_valor]})

    assert medidas["titular con posición"] == (10, 11)
    assert medidas["titular con valor"] == (10, 11)
    assert medidas["titular con edad"] == (10, 11)


def test_medir_plantilla_cuenta_por_jugador(med) -> None:
    plantilla = {"jugadores": [jugador_plantilla(1, valor_eur=50_000, nacionalidades=["Perú", "País Dos"]), jugador_plantilla(2), jugador_plantilla(3, pie=None, altura_cm=None)]}

    medidas = med.medir_plantilla(plantilla)

    assert medidas["jugador con valor"] == (1, 3)
    assert medidas["jugador con doble nacionalidad"] == (1, 3)
    assert medidas["jugador con nacionalidad"] == (3, 3)
    assert medidas["jugador con pie"] == (2, 3)
    assert medidas["jugador con altura"] == (2, 3)


def test_medir_perfil_cuenta_una_pagina(med) -> None:
    perfil = {"jugador_id": 1, "fecha_nacimiento": None, "nacionalidades": ["Perú"], "posiciones_secundarias": [], "valor_eur": 0, "pie": ""}

    medidas = med.medir_perfil(perfil)

    assert medidas["perfil con id"] == (1, 1)
    assert medidas["perfil con nacionalidad"] == (1, 1)
    assert medidas["perfil con fecha de nacimiento"] == (0, 1)
    assert medidas["perfil con posiciones secundarias"] == (0, 1)
    assert medidas["perfil con pie"] == (0, 1)
    assert medidas["perfil con agente"] == (0, 1)   # una clave que el lector no devolvió cuenta como ausente
    assert medidas["perfil sin rótulos desconocidos"] == (1, 1)
    assert med.medir_perfil(dict(perfil, rotulos_sin_leer=["Rótulo Nuevo"]))["perfil sin rótulos desconocidos"] == (0, 1)


def test_medir_traspasos_cuenta_llegadas_salidas_y_movimientos(med) -> None:
    movimiento = {"jugador_id": 1, "nombre": "Jugador Uno", "edad": 20, "nacionalidades": ["Perú"], "posicion": None, "club_contraparte": "Club Otro", "club_contraparte_id": 2, "valor_eur": None, "importe_texto": "libre"}
    medidas = med.medir_traspasos({"llegadas": [movimiento, dict(movimiento, importe_texto=None)], "salidas": []})

    assert medidas["página con llegadas"] == (1, 1)
    assert medidas["página con salidas"] == (0, 1)
    assert medidas["movimiento con condición declarada"] == (1, 2)
    assert medidas["movimiento con importe en euros"] == (0, 2)
    assert medidas["movimiento con posición"] == (0, 2)


@pytest.mark.parametrize("con, total, esperado", [(3, 4, "sí"), (4, 4, "sí"), (2, 4, "parcial"), (1, 100, "parcial"), (0, 4, "no"), (0, 0, "no")])
def test_veredicto(med, con, total, esperado) -> None:
    assert med.veredicto(con, total) == esperado


def test_matriz_suma_las_paginas_de_la_misma_liga(med) -> None:
    paginas = [
        {"tipo": "plantilla", "liga": "Liga 1", "medidas": {"jugador con valor": (26, 30)}},
        {"tipo": "plantilla", "liga": "Liga 1", "medidas": {"jugador con valor": (4, 10)}},
        {"tipo": "plantilla", "liga": "Liga 3", "medidas": {"jugador con valor": (0, 28)}},
    ]

    filas = {(f["liga"]): f for f in med.matriz(paginas)}

    assert (filas["Liga 1"]["con"], filas["Liga 1"]["total"], filas["Liga 1"]["paginas"]) == (30, 40, 2)
    assert filas["Liga 1"]["veredicto"] == "sí" and filas["Liga 1"]["porcentaje"] == 75.0
    assert filas["Liga 3"]["veredicto"] == "no"


def test_un_perfil_toma_la_liga_de_la_plantilla_donde_aparece_su_jugador(med) -> None:
    paginas = [
        {"tipo": "plantilla", "liga": "Liga 2", "leido": {"jugadores": [jugador_plantilla(7)]}},
        {"tipo": "perfil", "liga": "sin liga", "leido": {"jugador_id": 107}},
        {"tipo": "perfil", "liga": "sin liga", "leido": {"jugador_id": 999}},
    ]

    med.liga_de_perfiles(paginas)

    assert [p["liga"] for p in paginas] == ["Liga 2", "Liga 2", "sin liga"]


def test_leer_muestra_y_main_escriben_el_informe_y_no_se_caen_con_un_lector_que_falla(med, tmp_path: Path, monkeypatch, capsys) -> None:
    muestra, salida = tmp_path / "muestra", tmp_path / "informe"
    muestra.mkdir()
    (muestra / "05-liga-2-partido-falso.html").write_bytes(pagina("Club Falso - Club Otro, 01/01/2020 - Liga 2 - Estadística | Transfermarkt").encode("utf-8"))
    (muestra / "15-liga-2-plantilla-falsa.html").write_bytes(pagina("Club Falso - Plantilla detallada 2026 | Transfermarkt").encode("utf-8"))
    (muestra / "99-rota.html").write_bytes(pagina("Club Falso - Fichajes 25/26 | Transfermarkt").encode("utf-8"))
    (muestra / "98-otra.html").write_bytes(pagina("Un momento | Transfermarkt").encode("utf-8"))

    def traspasos_roto(html: str) -> dict:
        raise ValueError("traspasos no reconocido: simulado")

    monkeypatch.setitem(med.LECTORES, "ficha", (lambda html: {"equipos": [equipo(), equipo()]}, med.medir_ficha))
    monkeypatch.setitem(med.LECTORES, "plantilla", (lambda html: {"jugadores": [jugador_plantilla(1), jugador_plantilla(2, valor_eur=1)]}, med.medir_plantilla))
    monkeypatch.setitem(med.LECTORES, "traspasos", (traspasos_roto, med.medir_traspasos))

    codigo = med.main(["--muestra", str(muestra), "--salida", str(salida)])

    assert codigo == 1   # hay una página con error y otra sin clasificar
    resumen = capsys.readouterr().out
    assert "99-rota.html: traspasos no reconocido: simulado" in resumen and "98-otra.html: tipo desconocido" in resumen
    with (salida / "matriz_dato_por_liga.csv").open(encoding="utf-8") as f:
        matriz = {(f_["tipo"], f_["dato"], f_["liga"]): f_ for f_ in csv.DictReader(f)}
    assert matriz[("ficha", "equipo con 11 titulares", "Liga 2")]["veredicto"] == "sí"
    assert matriz[("plantilla", "jugador con valor", "Liga 2")]["porcentaje"] == "50.0"
    assert matriz[("plantilla", "jugador con valor", "Liga 2")]["veredicto"] == "parcial"
    with (salida / "cobertura_por_pagina.csv").open(encoding="utf-8") as f:
        assert {fila["archivo"] for fila in csv.DictReader(f)} == {"05-liga-2-partido-falso.html", "15-liga-2-plantilla-falsa.html"}
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    assert "| 99-rota.html | traspasos | sin liga | — | error: traspasos no reconocido: simulado |" in informe
    assert "## plantilla" in informe


def test_una_muestra_sin_errores_sale_con_cero(med, tmp_path: Path, monkeypatch) -> None:
    muestra = tmp_path / "muestra"
    muestra.mkdir()
    (muestra / "02-liga-1-inicio.html").write_bytes(pagina("Liga 1 Apertura 2026 | Transfermarkt").encode("utf-8"))
    monkeypatch.setitem(med.LECTORES, "inicio", (lambda html: {"clubes": [{"club_id": 1, "nombre": "Club Falso", "jugadores": 25, "edad_media": 24.5, "extranjeros": 3, "valor_medio_eur": None, "valor_total_eur": None}], "partidos": []}, med.medir_inicio))

    assert med.main(["--muestra", str(muestra), "--salida", str(tmp_path / "informe")]) == 0


def test_el_integrador_no_importa_nada_de_red() -> None:
    arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    importados = {a.name.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.Import) for a in n.names}
    importados |= {n.module.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom) and n.module}

    assert not importados & {"requests", "urllib", "urllib3", "http", "socket", "httpx", "aiohttp", "selenium", "playwright"}


def test_un_equipo_con_mas_de_once_titulares_no_cuenta_como_completo(med) -> None:
    assert med.medir_ficha({"equipos": [equipo(titulares=12), equipo(titulares=11)]})["equipo con 11 titulares"] == (1, 2)


def test_medir_ficha_cuenta_la_nacionalidad_por_titular(med) -> None:
    sin_bandera = equipo()
    sin_bandera["titulares"][0] = dict(sin_bandera["titulares"][0], nacionalidades=[])

    assert med.medir_ficha({"equipos": [sin_bandera]})["titular con nacionalidad"] == (10, 11)


def test_medir_plantilla_cuenta_solo_los_importes_de_fichaje_con_cifra(med) -> None:
    plantilla = {"jugadores": [jugador_plantilla(1, importe_anterior_texto="321 mil €", importe_anterior_eur=321_000), jugador_plantilla(2, importe_anterior_texto="Libre"), jugador_plantilla(3)]}

    assert med.medir_plantilla(plantilla)["jugador con importe de fichaje en euros"] == (1, 3)


def test_los_guiones_y_las_interrogaciones_no_cuentan_como_condicion_declarada_en_traspasos(med) -> None:
    base = {"jugador_id": 1, "nombre": "Jugador Uno", "edad": 20, "nacionalidades": ["País Uno"], "posicion": "Portero", "club_contraparte": "Club Otro", "club_contraparte_id": 2, "valor_eur": None}
    movimientos = [dict(base, importe_texto=texto) for texto in ("Libre", "Cesión", "-", "?", "", None)]

    medidas = med.medir_traspasos({"llegadas": movimientos, "salidas": []})

    assert medidas["movimiento con condición declarada"] == (2, 6)
    assert medidas["movimiento con importe en euros"] == (0, 6)


def test_temporada_de(med) -> None:
    assert med.temporada_de("ficha", {"fecha": "2023-09-20"}) == "2023"
    assert med.temporada_de("ficha", {"fecha": None}) == "?"
    assert med.temporada_de("plantilla", {"temporada": "2026"}) == "2026"
    assert med.temporada_de("traspasos", {"temporada": "25/26"}) == "25/26"
    assert med.temporada_de("perfil", {"jugador_id": 1}) == "—"
    assert med.temporada_de("ficha", None) == "—"


def test_la_matriz_por_temporada_separa_las_temporadas_de_una_misma_liga(med) -> None:
    paginas = [
        {"tipo": "ficha", "liga": "Liga 2", "temporada": "2023", "medidas": {"titular con valor": (0, 22)}},
        {"tipo": "ficha", "liga": "Liga 2", "temporada": "2026", "medidas": {"titular con valor": (22, 22)}},
    ]

    por_liga = med.matriz(paginas)
    por_temporada = {f["temporada"]: f for f in med.matriz(paginas, por_temporada=True)}

    assert [(f["con"], f["total"], f["paginas"]) for f in por_liga] == [(22, 44, 2)]
    assert por_temporada["2023"]["veredicto"] == "no" and por_temporada["2026"]["veredicto"] == "sí"


@pytest.mark.parametrize("n_paginas, total, muestra", [(1, 1, "mínima"), (1, 19, "mínima"), (1, 20, "mínima"), (2, 4, "mínima"), (2, 40, "suficiente")])
def test_una_celda_con_pocos_datos_se_marca_como_muestra_minima(med, n_paginas, total, muestra) -> None:
    por_pagina = total // n_paginas
    paginas = [{"tipo": "perfil", "liga": "Liga 1", "temporada": "—", "medidas": {"perfil con id": (por_pagina, por_pagina)}} for _ in range(n_paginas)]

    assert med.matriz(paginas)[0]["muestra"] == muestra


def test_un_jugador_en_plantillas_de_ligas_distintas_no_da_liga_a_su_perfil(med) -> None:
    paginas = [
        {"tipo": "plantilla", "liga": "Liga 1", "leido": {"jugadores": [jugador_plantilla(7)]}},
        {"tipo": "plantilla", "liga": "Liga 2", "leido": {"jugadores": [jugador_plantilla(7)]}},
        {"tipo": "perfil", "liga": "sin liga", "leido": {"jugador_id": 107}},
    ]

    med.liga_de_perfiles(paginas)

    assert paginas[2]["liga"] == "sin liga"


def test_el_informe_declara_su_alcance_y_las_muestras_minimas(med) -> None:
    paginas = [{"archivo": "17-x.html", "tipo": "perfil", "liga": "Liga 1", "temporada": "—", "error": None, "medidas": {"perfil con id": (1, 1)}}]

    informe = med.informe_md(paginas, med.matriz(paginas), med.matriz(paginas, por_temporada=True))

    assert "pestaña de alineaciones" in informe
    assert "sí (1/1, 1 pág., muestra mínima)" in informe
