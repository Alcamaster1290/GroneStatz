from __future__ import annotations

from pathlib import Path

from gronestats.scrapers.dechalaca.index_scraper import parse_index
from gronestats.scrapers.dechalaca.competitions import liga3_2025

FIXTURE = Path("tests/fixtures/dechalaca/index_fase_regional.html")
COMP = liga3_2025()
BASE_URL = {p.key: p.url for p in COMP.phases}["fase-regional"]


def test_parse_index_encuentra_partido_de_alianza_lima_b() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)

    by_id = {m.match_id: m for m in matches}
    assert "alianza-lima-b-boys-b" in by_id
    m = by_id["alianza-lima-b-boys-b"]
    assert m.local == "Alianza Lima B"
    assert m.visitante == "Boys B"
    assert m.goles_local == 3
    assert m.goles_visitante == 0
    assert m.fase == "fase-regional"
    assert m.url.endswith("/liga3-2025-fase-regional/alianza-lima-b-boys-b")


def test_parse_index_solo_devuelve_equipos_objetivo() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)

    assert matches, "debe encontrar al menos un partido objetivo"
    for m in matches:
        texto = f"{m.local} {m.visitante}".lower()
        assert ("alianza lima b" in texto) or ("universitario b" in texto)


def test_parse_index_no_duplica_partidos() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    matches = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)
    ids = [m.match_id for m in matches]
    assert len(ids) == len(set(ids))


def test_parse_index_sin_filtro_devuelve_todos_los_partidos() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    todos = parse_index(html, fase="fase-regional", base_url=BASE_URL)
    objetivo = parse_index(html, fase="fase-regional", base_url=BASE_URL, teams=COMP.teams)
    assert len(todos) > len(objetivo) > 0
    assert {m.match_id for m in objetivo} <= {m.match_id for m in todos}


def test_page_links_devuelve_las_paginas_siguientes_en_orden() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    pages = page_links(FIXTURE.read_text(encoding="utf-8"), BASE_URL)

    assert [p.rsplit("/", 1)[-1] for p in pages] == [f"pagina-{n}-50" for n in range(2, 7)]


def test_page_links_ignora_las_mayusculas_del_slug() -> None:
    """Regresión: Liga 1 2024 enlaza `liga1-2024-Apertura/pagina-2-50` y el catálogo dice `liga1-2024-apertura`; se perdían las páginas 2 a 4."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2024-Apertura/pagina-{n}-50">{n}</a>' for n in (2, 3, 4))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2024-apertura")

    assert pages == [f"https://dechalaca.com/fichas/liga1-2024-Apertura/pagina-{n}-50" for n in (2, 3, 4)]


def test_page_links_sigue_un_paginador_sin_sufijo_de_tamano() -> None:
    """Regresión: el índice de Liga 1 2023 Apertura enlaza `pagina-2` ... `pagina-18` (de a 10 partidos), no `pagina-2-50`; solo se leía la primera página."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2023-Apertura/pagina-{n}">{n}</a>' for n in (18, 2, 10))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2023-apertura")

    assert [p.rsplit("/", 1)[-1] for p in pages] == ["pagina-2", "pagina-10", "pagina-18"]


def test_page_links_sigue_el_paginador_de_la_carpeta_general_de_la_competicion() -> None:
    """Regresión: el índice de Liga 1 2025 Apertura pagina con `liga1-2025/pagina-2-50` (la carpeta general), y ahí están el resto de sus fichas."""
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    html = "".join(f'<a href="https://dechalaca.com/fichas/liga1-2025/pagina-{n}-50">{n}</a>' for n in (2, 3, 4))

    pages = page_links(html, "https://dechalaca.com/fichas/liga1-2025-apertura")

    assert [p.rsplit("/", 1)[-1] for p in pages] == ["pagina-2-50", "pagina-3-50", "pagina-4-50"]


def test_page_links_no_sigue_paginadores_de_otras_competiciones() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import page_links

    otros = ("liga2-2025-fase-grupos", "liga1-2026", "liga1-20250", "liga1-2025-clausura")
    html = "".join(f'<a href="https://dechalaca.com/fichas/{folder}/pagina-2-50">2</a>' for folder in otros)

    assert page_links(html, "https://dechalaca.com/fichas/liga1-2025-apertura") == []


def test_parse_index_quita_el_prefijo_walk_over_del_club_y_marca_el_partido() -> None:
    """Regresión: «WALK OVER: Corazón de León» quedaba como un club distinto de Corazón de León."""
    base = "https://dechalaca.com/fichas/liga3-2026-fase-regional"
    html = (
        f'<a href="{base}/corazon-de-leon-sporting-company">WALK OVER: Corazón de León 0 - Sporting Company 3</a>'
        f'<a href="{base}/alianza-lima-b-boys-b">FINAL: Alianza Lima B 3 - Boys B 0</a>'
    )

    matches = {m.match_id: m for m in parse_index(html, fase="fase-regional", base_url=base)}

    wo, normal = matches["corazon-de-leon-sporting-company"], matches["alianza-lima-b-boys-b"]
    assert (wo.local, wo.visitante, wo.goles_local, wo.goles_visitante, wo.walkover) == ("Corazón de León", "Sporting Company", 0, 3, True)
    assert normal.walkover is False


def test_parse_index_quita_tambien_el_prefijo_finalizado() -> None:
    """Regresión: «FINALIZADO: Patriotas FC» quedaba como un club distinto de Patriotas FC."""
    base = "https://dechalaca.com/fichas/liga3-2025-fase-regional"
    html = f'<a href="{base}/patriotas-fc-huaral">FINALIZADO: Patriotas FC 1 - Huaral 1</a>'

    (m,) = parse_index(html, fase="fase-regional", base_url=base)

    assert (m.local, m.visitante, m.walkover) == ("Patriotas FC", "Huaral", False)


FASE_L2 = "https://dechalaca.com/fichas/liga2-2026-fase-regional"


def _indice(*enlaces: tuple[str, str]) -> str:
    return "<html><body>" + "".join(f'<a href="{href}">{texto}</a>' for href, texto in enlaces) + "</body></html>"


def test_parse_index_reconoce_cualquier_guion_en_el_marcador() -> None:
    """Liga 3 2026 escribe `UDA 0 – Ecosem Pasco 0` (guion largo) y el lector solo conocía el corto: 10 partidos se perdían."""
    html = _indice((FASE_L2 + "/uda-–-ecosem-pasco", "FINAL: UDA 0 – Ecosem Pasco 0"), (FASE_L2 + "/a-b", "A 1 — B 2"), (FASE_L2 + "/c-d", "C 3 − D 4"))

    matches = parse_index(html, fase="fase-regional", base_url=FASE_L2)

    assert [(m.local, m.goles_local, m.visitante, m.goles_visitante) for m in matches] == [("UDA", 0, "Ecosem Pasco", 0), ("A", 1, "B", 2), ("C", 3, "D", 4)]


def test_parse_index_lee_el_marcador_de_un_partido_definido_por_penales() -> None:
    """Liga 2 2026 escribe `Mannucci 2(3) - Comercio 2(1)` (los penales entre paréntesis pegados al marcador) y el lector lo descartaba: la vuelta del Repechaje no entraba."""
    html = _indice((FASE_L2 + "/mannucci-comercio", "FINAL: Mannucci 2(3) - Comercio 2(1)"), (FASE_L2 + "/a-b", "FINAL: A 1 (4) – B 1 (5)"))

    matches = parse_index(html, fase="definiciones", base_url=FASE_L2)

    assert [(m.match_id, m.local, m.goles_local, m.visitante, m.goles_visitante) for m in matches] == [("mannucci-comercio", "Mannucci", 2, "Comercio", 2), ("a-b", "A", 1, "B", 1)]


def test_parse_index_guarda_los_penales_de_la_tanda_y_un_partido_sin_tanda_los_deja_vacios() -> None:
    html = _indice(
        (FASE_L2 + "/mannucci-comercio", "FINAL: Mannucci 2(3) - Comercio 2(1)"),
        (FASE_L2 + "/a-b", "FINAL: A 1 (4) – B 1 (5)"),   # con espacios y guion largo
        (FASE_L2 + "/c-d", "FINAL: C 2 - D 1"),
    )

    matches = {m.match_id: m for m in parse_index(html, fase="definiciones", base_url=FASE_L2)}

    assert {k: (m.goles_local, m.goles_visitante, m.penales_local, m.penales_visitante) for k, m in matches.items()} == {
        "mannucci-comercio": (2, 2, 3, 1), "a-b": (1, 1, 4, 5), "c-d": (2, 1, None, None),
    }


def test_parse_index_no_inventa_el_otro_lado_si_solo_uno_trae_penales() -> None:
    """Un titular mal escrito (`A 1(4) - B 1`) conserva lo que dice y deja el resto vacío: la validación del registro lo avisa."""
    html = _indice((FASE_L2 + "/a-b", "FINAL: A 1(4) - B 1"))

    (m,) = parse_index(html, fase="definiciones", base_url=FASE_L2)

    assert (m.goles_local, m.goles_visitante, m.penales_local, m.penales_visitante) == (1, 1, 4, None)


def test_parse_other_folders_tambien_lee_los_penales() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import parse_other_folders

    html = _indice(("https://dechalaca.com/fichas/liga3-2026-fase-regional/a", "FINAL: Pirata 1(5) - Llacuabamba 1(4)"))

    (m,) = parse_other_folders(html, fase="definiciones", base_url=FASE_L2)

    assert (m.penales_local, m.penales_visitante) == (5, 4)


def test_parse_other_folders_devuelve_las_fichas_que_el_indice_lista_pero_cuelgan_de_otra_carpeta() -> None:
    """El sitio archiva algunas fichas bajo otra competición (`liga3-2026-fase-regional/...` para un partido de Liga 2) aunque el índice de la fase las lista."""
    from gronestats.scrapers.dechalaca.index_scraper import parse_other_folders

    html = _indice(
        (FASE_L2 + "/pirata-comercio", "Pirata 1 - Comercio 0"),   # de la carpeta de la fase: no es de este lector
        ("https://dechalaca.com/fichas/liga3-2026-fase-regional/en-vivo-pirata-0-llacuabamba-0", "Pirata 3 - Llacuabamba 1"),
        ("https://dechalaca.com/fichas/liga1-2026-apertura/santos-fc-bentin-tacna-heroica", "FINAL: Santos FC 2 – Bentín Tacna Heroica 1"),
        ("https://dechalaca.com/fichas/liga2-fase-2-2021-/", "Liga2 - Fase 2 2021"),                          # enlace del menú, sin marcador
        ("https://dechalaca.com/fichas/liga3-2026-fase-regional/pagina-2-50", "2"),                           # paginador
        ("https://dechalaca.com/noticias/seccion/otra", "Noticia 1 - Otra 2"),                                # no es una ficha
    )

    found = parse_other_folders(html, fase="fase-regional", base_url=FASE_L2)

    assert [(m.match_id, m.fase, m.local, m.goles_local, m.visitante, m.goles_visitante) for m in found] == [
        ("en-vivo-pirata-0-llacuabamba-0", "fase-regional", "Pirata", 3, "Llacuabamba", 1),
        ("santos-fc-bentin-tacna-heroica", "fase-regional", "Santos FC", 2, "Bentín Tacna Heroica", 1),
    ]
    assert found[0].url == "https://dechalaca.com/fichas/liga3-2026-fase-regional/en-vivo-pirata-0-llacuabamba-0"


def test_parse_other_folders_respeta_el_filtro_de_equipos() -> None:
    from gronestats.scrapers.dechalaca.index_scraper import parse_other_folders

    html = _indice(("https://dechalaca.com/fichas/liga3-2026-fase-regional/a", "Pirata 3 - Llacuabamba 1"), ("https://dechalaca.com/fichas/liga3-2026-fase-regional/b", "Cristal 1 - Boys 0"))

    assert [m.local for m in parse_other_folders(html, fase="f", base_url=FASE_L2, teams=("pirata",))] == ["Pirata"]
