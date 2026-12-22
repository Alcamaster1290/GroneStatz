from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

import pandas as pd
import pytest

from gronestats.web_bundle import competitions_build as cb
from gronestats.web_bundle import competitions_validate as cv
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES, COMPETITIONS_SCHEMA_VERSION
from tests.fixtures.competitions_inputs import L2_FIRST_DAY, PENALTY_SEASON, SEASON, _L2, make_competition_inputs, match_key_of

# Delta FC, retirado, no jugó 6 partidos del Grupo 1 de Liga 2: el release los cuenta como W.O. 3-0 para sus rivales (antes eran huecos)
WO_MATCHES = 6


def _write_minimal_competitions_bundle(path: Path) -> Path:
    """Un release coherente con una fila por tabla (dos clubes, un grupo de tabla y un partido con su hoja)."""
    path.mkdir(parents=True, exist_ok=True)
    key = {"liga": "liga-2", "season": SEASON}
    rows = {
        "competitions": [{**key, "name": "Liga 2 2025", "n_clubs": 2, "n_matches": 1, "n_with_sheet": 1, "data_as_of": "2025-05-01"}],
        "phases": [{**key, "phase": "general", "name": "Fase regular", "ordinal": 1, "n_matches": 1, "first_date": "2025-05-01", "last_date": "2025-05-01"}],
        "groups": [{**key, "phase": "general", "group_key": "unico", "name": "Único", "kind": "tabla", "legs": 1, "ordinal": 1, "n_clubs": 2, "n_matches": 1, "n_expected": 1}],
        "group_teams": [{**key, "phase": "general", "group_key": "unico", "club_key": club} for club in ("a", "b")],
        "teams": [{"club_key": club, "name": club.upper(), "color": "#b91c1c"} for club in ("a", "b")],
        "matches": [{
            "match_id": 1, "slug": "2025-05-01-a-b", **key, "phase": "general", "group_key": "unico", "match_key": "2025-05-01|a|b", "date": "2025-05-01", "home_key": "a", "away_key": "b",
            "home_score": 1, "away_score": 0, "walkover": False, "has_sheet": True, "date_ok": True, "venue": "E", "referee": "R", "source_id": "a-b", "source_url": "u",
        }],
        "goals": [{"match_id": 1, "seq": 1, "club_key": "a", "scorer_club_key": "a", "player_key": "p a", "player": "P A", "minute": 10, "own_goal": False}],
        "lineups": [{"match_id": 1, "club_key": "a", "player_key": "p a", "player": "P A", "shirt": 9, "starter": True, "played": True, "minute_in": None, "minute_out": 70, "minutes": 70, "rating": 12.0, "seq": 0}],
        "cards": [{"match_id": 1, "seq": 1, "club_key": "b", "player_key": "p b", "player": "P B", "kind": "amarilla", "minute": 30}],
        "coaches": [{"coach_key": "dt a", "name": "DT A"}],
        "coach_matches": [{"match_id": 1, "club_key": "a", "coach_key": "dt a"}],
        "standings": [
            {**key, "phase": "general", "group_key": "unico", "club_key": "a", "pos": 1, "pj": 1, "pg": 1, "pe": 0, "pp": 0, "gf": 1, "gc": 0, "dg": 1, "pts": 3, "adj_pts": None, "adj_note": None},
            {**key, "phase": "general", "group_key": "unico", "club_key": "b", "pos": 2, "pj": 1, "pg": 0, "pe": 0, "pp": 1, "gf": 0, "gc": 1, "dg": -1, "pts": 0, "adj_pts": None, "adj_note": None},
        ],
        "known_gaps": [{**key, "phase": "general", "group_key": "unico", "kind": "partido_faltante", "category": "retiro", "home_key": "b", "away_key": "a", "match_id": None, "scope": "pareja", "reason": "x", "source": "y"}],
        "player_ids": [{**key, "club_key": "a", "player_key": "p a", "player_id": 4001, "confidence": "alta"}],
        "release_log": [{"release_id": "r1", "built_at": "2025-05-02T00:00:00", "matches": 1, "data_as_of": "2025-05-01"}],
    }
    for name, table in rows.items():
        cb._typed(pd.DataFrame(table, columns=list(COLUMN_TYPES[name])), name).to_parquet(path / f"{name}.parquet", index=False)
    manifest = {"release_id": "r1", "schema_version": COMPETITIONS_SCHEMA_VERSION, "built_at": "2025-05-02T00:00:00", "data_as_of": "2025-05-01", "draft": False,
                "seasons": {"liga-2": [SEASON]}, "tables": {n: len(t) for n, t in rows.items()}, "inputs": {}, "gaps": {"retiro": 1}, "unverified": {"structure": 0, "adjustments": 0},
                "warnings": [], "source": {"name": "DeChalaca", "url": "https://dechalaca.com"}}
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


def _edit(path: Path, name: str, change: Callable[[pd.DataFrame], pd.DataFrame]) -> None:
    frame = pd.read_parquet(path / f"{name}.parquet")
    cb._typed(change(frame), name).to_parquet(path / f"{name}.parquet", index=False)


def _manifest(path: Path, **changes: object) -> None:
    data = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    data.update(changes)
    (path / "manifest.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture()
def bundle(tmp_path: Path) -> Path:
    return _write_minimal_competitions_bundle(tmp_path / "release")


def _errors(path: Path, **kw) -> list[str]:
    return cv.check_competitions(path, **kw).errors


def test_un_release_coherente_no_tiene_errores_ni_avisos(bundle: Path) -> None:
    report = cv.check_competitions(bundle)
    assert report.errors == [] and report.warnings == [] and cv.validate_competitions(bundle) == []


# --- estructurales: siempre errores -------------------------------------

def test_sin_manifest_o_con_otra_version_mayor_falla(bundle: Path) -> None:
    _manifest(bundle, schema_version="2.0.0")
    assert any("incompatible" in e for e in _errors(bundle))
    (bundle / "manifest.json").unlink()
    assert any("manifest.json: no existe" in e for e in _errors(bundle))


def test_una_version_menor_posterior_es_compatible(bundle: Path) -> None:
    _manifest(bundle, schema_version="1.4.0")
    assert _errors(bundle) == []


def test_falta_una_tabla_o_una_columna(bundle: Path) -> None:
    (bundle / "cards.parquet").unlink()
    assert any("cards: falta la tabla" in e for e in _errors(bundle))
    _write_minimal_competitions_bundle(bundle)
    pd.read_parquet(bundle / "teams.parquet").drop(columns=["color"]).to_parquet(bundle / "teams.parquet", index=False)
    assert any("teams: faltan columnas" in e for e in _errors(bundle))


def test_claves_unicas(bundle: Path) -> None:
    _edit(bundle, "teams", lambda f: pd.concat([f, f.iloc[[0]]]))
    assert any("teams" in e and "repiten la clave" in e for e in _errors(bundle))


def test_slug_y_match_key_unicos_por_liga_y_temporada(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: pd.concat([f, f.assign(match_id=2)]))
    errors = _errors(bundle)
    assert any("slug repetido" in e for e in errors) and any("match_key repetido" in e for e in errors)


def test_local_y_visitante_distintos(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: f.assign(away_key="a"))
    assert any("local y visitante" in e for e in _errors(bundle))


def test_un_partido_en_un_grupo_que_no_existe(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: f.assign(group_key="otro"))
    assert any("matches" in e and "grupo" in e for e in _errors(bundle))


def test_un_grupo_sin_fase_y_una_fase_sin_competicion(bundle: Path) -> None:
    _edit(bundle, "groups", lambda f: f.assign(phase="otra"))
    assert any("groups" in e and "fase" in e for e in _errors(bundle))
    _write_minimal_competitions_bundle(bundle)
    _edit(bundle, "phases", lambda f: f.assign(season=1999))
    assert any("phases" in e and "competición" in e for e in _errors(bundle))


def test_group_teams_apunta_a_grupos_y_clubes_que_existen(bundle: Path) -> None:
    _edit(bundle, "group_teams", lambda f: f.assign(club_key=["a", "zzz"]))
    assert any("group_teams" in e and "zzz" in e for e in _errors(bundle))


def test_el_local_y_el_visitante_deben_estar_en_los_clubes_del_grupo(bundle: Path) -> None:
    _edit(bundle, "group_teams", lambda f: f.assign(club_key=["a", "c"]))
    _edit(bundle, "teams", lambda f: pd.concat([f, f.iloc[[0]].assign(club_key="c")]))
    assert any("no es de su grupo" in e for e in _errors(bundle))


@pytest.mark.parametrize("table", ["goals", "lineups", "cards", "coach_matches"])
def test_las_tablas_hijas_apuntan_a_un_partido_que_existe(bundle: Path, table: str) -> None:
    _edit(bundle, table, lambda f: f.assign(match_id=99))
    assert any(e.startswith(f"{table}:") and "partido" in e for e in _errors(bundle))


@pytest.mark.parametrize("table", ["goals", "lineups", "cards", "coach_matches"])
def test_el_club_de_las_tablas_hijas_juega_ese_partido(bundle: Path, table: str) -> None:
    _edit(bundle, table, lambda f: f.assign(club_key="z"))
    assert any(e.startswith(f"{table}:") and "no juega" in e for e in _errors(bundle))


def _lists(bundle: Path, home: list[object], away: list[object]) -> None:
    """Sustituye las alineaciones del partido por una lista de `a` con esos `seq` y otra de `b` con los suyos (un jugador por `seq`; `None` es un `seq` nulo)."""
    def change(frame: pd.DataFrame) -> pd.DataFrame:
        base = frame.iloc[0].to_dict()
        rows = [{**base, "club_key": club, "player_key": f"p {club} {index}", "seq": seq} for club, seqs in (("a", home), ("b", away)) for index, seq in enumerate(seqs)]
        return pd.DataFrame(rows, columns=list(frame.columns))

    _edit(bundle, "lineups", change)
    _edit(bundle, "player_ids", lambda f: f.assign(player_key="p a 0"))   # el jugador con id sigue alineado: estas pruebas son de `seq`


def test_el_lugar_en_la_lista_admite_huecos_y_se_repite_entre_clubes_y_partidos(bundle: Path) -> None:
    """Un hueco en `seq` es una fila repetida que `dedupe_lineups` quitó; y cada club cuenta desde 0 en su partido."""
    _lists(bundle, [0, 3, 7, 12], [0, 1, 2])
    report = cv.check_competitions(bundle)
    assert report.errors == [] and report.warnings == []


@pytest.mark.parametrize("home, text", [([0, 1, 1], "repiten"), ([0, 1, None], "sin `seq`"), ([0, -1, 2], "negativo")])
def test_un_seq_repetido_nulo_o_negativo_es_error_siempre_tambien_en_borrador(bundle: Path, home: list[object], text: str) -> None:
    _lists(bundle, home, [0, 1])
    strict, draft = cv.check_competitions(bundle, strict=True), cv.check_competitions(bundle, strict=False)

    assert any("lineups" in e and "seq" in e and text in e for e in strict.errors), strict.errors
    assert any("lineups" in e and "seq" in e and text in e for e in draft.errors), "borrador: es un error estructural, no de contenido"
    assert len([e for e in strict.errors if "seq" in e]) == 1                               # una sola queja por problema


def test_un_seq_fraccionario_es_error(bundle: Path) -> None:
    frame = pd.read_parquet(bundle / "lineups.parquet").assign(seq=0.5)
    frame.to_parquet(bundle / "lineups.parquet", index=False)                                # un parquet escrito a mano con decimales (el constructor nunca los produce)
    assert any("seq" in e and "entero" in e for e in cv.check_competitions(bundle).errors)


def test_los_seq_repetidos_se_cuentan_por_club_y_partido(bundle: Path) -> None:
    _lists(bundle, [0, 0, 0, 1, 1], [0, 1])
    errors = [e for e in cv.check_competitions(bundle).errors if "seq" in e and "repiten" in e]
    assert len(errors) == 1 and errors[0].startswith("lineups: 3 ")                         # dos del 0 y uno del 1 sobran en `a`; `b` no repite nada


# --- ids de jugador (esquema 1.7.0): siempre errores, el constructor nunca los produce ---------------------------------------------------------

def test_sin_player_ids_el_release_no_cumple_el_esquema_1_7_0(bundle: Path) -> None:
    """El constructor siempre la escribe (vacía si no hay CSV): un release 1.7.0 sin la tabla está incompleto. Que la API lea releases 1.6.0 sin ella es otra regla (`check_release`)."""
    (bundle / "player_ids.parquet").unlink()
    assert any("player_ids: falta la tabla" in e for e in _errors(bundle))


def test_una_tabla_player_ids_vacia_es_valida(bundle: Path) -> None:
    _edit(bundle, "player_ids", lambda f: f.iloc[0:0])
    report = cv.check_competitions(bundle)
    assert report.errors == [] and report.warnings == []


def test_player_ids_no_repite_su_clave(bundle: Path) -> None:
    _edit(bundle, "player_ids", lambda f: pd.concat([f, f.assign(player_id=4002, confidence="media")]))
    assert any(e.startswith("player_ids:") and "repiten la clave" in e for e in _errors(bundle))


@pytest.mark.parametrize("value, text", [(0, "positivo"), (-5, "positivo"), (None, "sin `player_id`")])
def test_player_id_es_un_entero_positivo_y_no_nulo(bundle: Path, value: object, text: str) -> None:
    _edit(bundle, "player_ids", lambda f: f.assign(player_id=value))
    errors = [e for e in _errors(bundle) if e.startswith("player_ids:")]
    assert len(errors) == 1 and "player_id" in errors[0] and text in errors[0], errors


def test_un_player_id_con_decimales_es_error(bundle: Path) -> None:
    pd.read_parquet(bundle / "player_ids.parquet").assign(player_id=4001.5).to_parquet(bundle / "player_ids.parquet", index=False)   # escrito a mano: el constructor nunca produce decimales
    assert any(e.startswith("player_ids:") and "player_id" in e and "entero" in e for e in _errors(bundle))


@pytest.mark.parametrize("value", ["baja", "Alta", "", None])
def test_la_confianza_es_alta_o_media(bundle: Path, value: object) -> None:
    _edit(bundle, "player_ids", lambda f: f.assign(confidence=value))
    errors = [e for e in _errors(bundle) if e.startswith("player_ids:")]
    assert len(errors) == 1 and "confidence" in errors[0] and "alta" in errors[0] and "media" in errors[0], errors


@pytest.mark.parametrize("column, value", [("club_key", "b"), ("player_key", "p z"), ("season", 2024), ("liga", "liga-3")])
def test_cada_fila_de_player_ids_tiene_su_alineacion_en_el_paquete(bundle: Path, column: str, value: object) -> None:
    """La alineación se busca por la clave entera (liga, temporada, club, jugador) uniendo `lineups` con `matches`: cambiar cualquiera de las cuatro la rompe."""
    _edit(bundle, "player_ids", lambda f: f.assign(**{column: value}))
    errors = [e for e in _errors(bundle) if e.startswith("player_ids:")]
    assert len(errors) == 1 and "alineación" in errors[0] and errors[0].startswith("player_ids: 1 "), errors


def test_un_suplente_que_no_jugo_cuenta_como_alineado(bundle: Path) -> None:
    _edit(bundle, "lineups", lambda f: f.assign(played=False, starter=False, minute_in=None, minutes=None))
    assert not [e for e in _errors(bundle) if e.startswith("player_ids:")]


def test_los_errores_de_player_ids_no_se_degradan_en_borrador(bundle: Path) -> None:
    _edit(bundle, "player_ids", lambda f: f.assign(club_key="b", confidence="baja", player_id=0))
    draft = cv.check_competitions(bundle, strict=False)
    assert len([e for e in draft.errors if e.startswith("player_ids:")]) == 3 and not [w for w in draft.warnings if "player_ids" in w]


def test_coach_matches_apunta_a_un_tecnico_que_existe(bundle: Path) -> None:
    _edit(bundle, "coach_matches", lambda f: f.assign(coach_key="nadie"))
    assert any("coach_matches" in e and "técnico" in e for e in _errors(bundle))


def test_known_gaps_apunta_a_un_partido_que_existe(bundle: Path) -> None:
    _edit(bundle, "known_gaps", lambda f: f.assign(match_id=77))
    assert any("known_gaps" in e and "partido" in e for e in _errors(bundle))


def test_n_clubs_y_n_matches_del_grupo_son_coherentes(bundle: Path) -> None:
    _edit(bundle, "groups", lambda f: f.assign(n_clubs=5, n_matches=4))
    errors = _errors(bundle)
    assert any("n_clubs" in e for e in errors) and any("n_matches" in e for e in errors)


def test_standings_tiene_un_club_por_cada_club_de_un_grupo_tabla_y_ninguno_en_series(bundle: Path) -> None:
    _edit(bundle, "standings", lambda f: f.iloc[:1])
    assert any("standings" in e and "falta" in e for e in _errors(bundle))
    _write_minimal_competitions_bundle(bundle)
    _edit(bundle, "groups", lambda f: f.assign(kind="serie"))
    assert any("standings" in e and "serie" in e for e in _errors(bundle))


def test_una_pareja_repetida_mas_de_las_vueltas_es_error(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: pd.concat([f, f.assign(match_id=2, slug="otro", match_key="otra", home_key="b", away_key="a")]))
    _edit(bundle, "groups", lambda f: f.assign(n_matches=2))
    assert any("pareja repetida" in e for e in _errors(bundle))
    # con ida y vuelta, local y visitante cambiados son dos partidos distintos y no se repite nada
    _edit(bundle, "groups", lambda f: f.assign(legs=2))
    assert not any("pareja repetida" in e for e in _errors(bundle))


# --- de contenido: error en estricto, aviso en borrador -------------------

def _both(path: Path, text: str) -> None:
    assert any(text in e for e in cv.check_competitions(path, strict=True).errors), "estricto"
    draft = cv.check_competitions(path, strict=False)
    assert not any(text in e for e in draft.errors) and any(text in w for w in draft.warnings), "borrador"


def test_goles_por_club_distintos_del_marcador(bundle: Path) -> None:
    _edit(bundle, "goals", lambda f: f.iloc[0:0])
    _both(bundle, "goles")


def test_un_walkover_o_un_partido_sin_hoja_no_se_compara_con_sus_goles(bundle: Path) -> None:
    _edit(bundle, "goals", lambda f: f.iloc[0:0])
    _edit(bundle, "matches", lambda f: f.assign(has_sheet=False))
    assert not any("goles" in e for e in _errors(bundle))
    _write_minimal_competitions_bundle(bundle)
    _edit(bundle, "goals", lambda f: f.iloc[0:0])
    _edit(bundle, "matches", lambda f: f.assign(walkover=True))
    assert not any("goles" in e for e in _errors(bundle))


def test_el_autogol_cuenta_para_el_club_acreditado(bundle: Path) -> None:
    _edit(bundle, "goals", lambda f: f.assign(scorer_club_key="b", own_goal=True))
    assert _errors(bundle) == []


def test_nota_fuera_de_0_20(bundle: Path) -> None:
    _edit(bundle, "lineups", lambda f: f.assign(rating=21.5))
    _both(bundle, "nota")


def test_entrada_posterior_a_la_salida(bundle: Path) -> None:
    _edit(bundle, "lineups", lambda f: f.assign(minute_in=80, minute_out=70))
    _both(bundle, "minuto de entrada")


def test_un_release_sin_las_columnas_de_penales_es_estructuralmente_incompleto(bundle: Path) -> None:
    """Un release anterior a la 1.3.0 no tiene `home_pens` ni `away_pens`: la API (que comprueba lo mismo al abrirlo) lo rechaza y hay que reconstruirlo."""
    pd.read_parquet(bundle / "matches.parquet").drop(columns=["home_pens", "away_pens"]).to_parquet(bundle / "matches.parquet", index=False)
    assert any("matches: faltan columnas" in e and "home_pens" in e and "away_pens" in e for e in _errors(bundle))


def test_una_tanda_valida_o_sin_tanda_no_da_errores(bundle: Path) -> None:
    assert pd.read_parquet(bundle / "matches.parquet")[["home_pens", "away_pens"]].isna().all().all()                      # sin tanda: ambos nulos
    _edit(bundle, "matches", lambda f: f.assign(home_pens=4, away_pens=3))
    assert cv.check_competitions(bundle).errors == [] and cv.check_competitions(bundle).warnings == []
    _edit(bundle, "matches", lambda f: f.assign(home_pens=0, away_pens=3))                                                   # 0 es un valor, no un nulo
    assert cv.check_competitions(bundle).errors == []


@pytest.mark.parametrize(
    ("home", "away", "text"),
    [
        (4, pd.NA, "un solo lado"), (pd.NA, 3, "un solo lado"),
        (-1, 3, "negativ"), (4, -3, "negativ"),
        (3, 3, "empatad"), (0, 0, "empatad"),
    ],
)
def test_una_tanda_incompleta_negativa_o_empatada_bloquea_el_estricto_y_es_aviso_en_borrador(bundle: Path, home: object, away: object, text: str) -> None:
    _edit(bundle, "matches", lambda f: f.assign(home_pens=pd.array([home], dtype="Int64"), away_pens=pd.array([away], dtype="Int64")))
    strict = cv.check_competitions(bundle, strict=True).errors
    draft = cv.check_competitions(bundle, strict=False)
    assert [e for e in strict if "penales" in e and text in e] and not [e for e in draft.errors if "penales" in e]
    assert [w for w in draft.warnings if "penales" in w and text in w]


def test_cada_regla_de_penales_cuenta_solo_los_partidos_que_la_incumplen(bundle: Path) -> None:
    def two(frame: pd.DataFrame) -> pd.DataFrame:
        second = frame.iloc[[0]].assign(match_id=2, slug="2025-05-08-a-b", match_key="2025-05-08|a|b", home_pens=pd.array([3], dtype="Int64"), away_pens=pd.array([3], dtype="Int64"))
        return pd.concat([frame.assign(home_pens=pd.array([5], dtype="Int64"), away_pens=pd.array([4], dtype="Int64")), second], ignore_index=True)

    _edit(bundle, "matches", two)
    _edit(bundle, "groups", lambda f: f.assign(n_matches=2))
    errors = [e for e in cv.check_competitions(bundle).errors if "penales" in e]
    assert errors == ["1 partidos con la tanda de penales empatada"]


@pytest.mark.parametrize(
    ("columns", "text"),
    [
        ({"field_home_score": 1, "field_away_score": 1, "official_home_score": 0, "official_away_score": pd.NA}, "a medias"),      # una de las cuatro nula
        ({"field_home_score": 1, "field_away_score": pd.NA, "official_home_score": pd.NA, "official_away_score": pd.NA}, "a medias"),
        ({"field_home_score": 1, "field_away_score": 1, "official_home_score": 0, "official_away_score": -3}, "negativo"),
        ({"field_home_score": 0, "field_away_score": 3, "official_home_score": 0, "official_away_score": 3}, "igual al oficial"),   # no hay nada que anular
    ],
)
def test_un_resultado_oficial_a_medias_negativo_o_igual_al_de_cancha_bloquea_el_estricto_y_es_aviso_en_borrador(bundle: Path, columns: dict, text: str) -> None:
    _edit(bundle, "matches", lambda f: f.assign(**{name: pd.array([value], dtype="Int64") for name, value in columns.items()}))
    strict = cv.check_competitions(bundle, strict=True).errors
    draft = cv.check_competitions(bundle, strict=False)
    assert [e for e in strict if text in e] and not [e for e in draft.errors if text in e]
    assert [w for w in draft.warnings if text in w]


def test_un_resultado_oficial_completo_y_distinto_no_es_un_problema(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: f.assign(field_home_score=pd.array([1], dtype="Int64"), field_away_score=pd.array([1], dtype="Int64"), official_home_score=pd.array([0], dtype="Int64"), official_away_score=pd.array([3], dtype="Int64")))
    errors = cv.check_competitions(bundle, strict=True).errors
    assert not [e for e in errors if "oficial" in e or "cancha" in e]


def test_huecos_sin_explicar(bundle: Path) -> None:
    _edit(bundle, "known_gaps", lambda f: f.assign(category="sin_explicar"))
    _both(bundle, "sin explicar")


def test_filas_de_estructura_sin_verificar(bundle: Path) -> None:
    _manifest(bundle, unverified={"structure": 3, "adjustments": 0})
    _both(bundle, "sin verificar")


def test_el_modo_borrador_no_degrada_los_errores_estructurales(bundle: Path) -> None:
    _edit(bundle, "matches", lambda f: f.assign(away_key="a"))
    assert any("local y visitante" in e for e in cv.check_competitions(bundle, strict=False).errors)


def test_un_release_casi_vacio_con_dtypes_fijos_es_valido(tmp_path: Path) -> None:
    path = tmp_path / "empty"
    path.mkdir()
    for name in COLUMN_TYPES:
        cb._typed(pd.DataFrame(), name).to_parquet(path / f"{name}.parquet", index=False)
    (path / "manifest.json").write_text(json.dumps({"schema_version": COMPETITIONS_SCHEMA_VERSION, "unverified": {"structure": 0, "adjustments": 0}}), encoding="utf-8")
    assert cv.check_competitions(path).errors == []


# --- ensamblado, publicación y CLI ---------------------------------------

def _explain_quality_error(inputs) -> None:
    """Añade al CSV de huecos la regla que explica el error de calidad del fixture (el estricto exige cero `sin_explicar`)."""
    key = match_key_of(_L2[7], L2_FIRST_DAY, 7)
    with (inputs.support_dir / "competiciones_huecos.csv").open("a", encoding="utf-8", newline="") as fh:
        fh.write(f"liga-2,{SEASON},partido,,,,,{key},no_disponible_en_origen,el origen no lista al goleador,fixture\n")


def _seasons() -> dict[str, tuple[int, ...]]:
    return {"liga-2": (SEASON,), "liga-3": (SEASON,)}


def test_el_borrador_se_publica_con_avisos_y_marca_draft(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    release = cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="r1", draft=True)
    manifest = json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))
    assert release == out / "releases" / "r1" and manifest["draft"] is True and manifest["release_id"] == "r1"
    assert manifest["tables"]["matches"] == 21 + WO_MATCHES and manifest["seasons"] == {"liga-2": [SEASON], "liga-3": [SEASON]}
    assert any("sin explicar" in w for w in manifest["warnings"]) and "retiro" not in manifest["gaps"]   # los 6 partidos del retirado ya no son hueco: son W.O. 3-0
    assert manifest["source"]["name"] == "DeChalaca" and set(manifest["inputs"]) >= {"competiciones_estructura.csv", "dechalaca_alias_clubes.csv"}
    assert cv.check_competitions(out / "current", strict=False).errors == []
    log = pd.read_parquet(out / "current" / "release_log.parquet")
    assert list(log["release_id"]) == ["r1"] and int(log["matches"].iloc[0]) == 21 + WO_MATCHES


def test_una_serie_empatada_con_tanda_llega_del_curado_hasta_la_api(tmp_path: Path) -> None:
    """Punta a punta con el constructor: `penales_*` del curado, `home_pens` y `away_pens` del release y el club que pasa en la serie que sirve la API."""
    from gronestats.api import competitions as api
    from gronestats.api.competitions_store import CompetitionRelease

    inputs = make_competition_inputs(tmp_path, penalties=True)
    out = tmp_path / "out"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons={"liga-2": (PENALTY_SEASON,)}, release_id="r1", draft=True)
    report = cv.check_competitions(out / "current", strict=False)
    assert report.errors == [] and not [w for w in report.warnings if "penales" in w]       # las tandas del curado cumplen las reglas nuevas
    groups = {g["group"]: g for phase in api.season_view(CompetitionRelease(out / "current", allow_draft=True), "liga-2", PENALTY_SEASON)["phases"] for g in phase["groups"]}

    serie = groups["serie-con-tanda"]
    assert [(a["club"]["key"], a["goals"]) for a in serie["aggregate"]] == [("lambda-fc", 2), ("mu-fc", 2)]                  # el global es solo de goles
    assert serie["complete"] is True and serie["leader"]["key"] == "lambda-fc" and serie["definition"] == "por penales (4–3)"   # gana el visitante de la vuelta
    assert [(m["home_pens"], m["away_pens"]) for m in serie["matches"]] == [(None, None), (3, 4)]
    final = groups["final-unica"]
    assert final["leader"]["key"] == "nu-fc" and final["definition"] == "por penales (5–4)" and (final["matches"][0]["home_pens"], final["matches"][0]["away_pens"]) == (5, 4)
    sin = groups["serie-sin-tanda"]
    assert sin["complete"] is True and sin["leader"] is None and sin["definition"] == api.UNDEFINED_SERIES


def test_el_estricto_falla_con_huecos_sin_explicar_y_no_toca_current(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="r1", draft=True)
    with pytest.raises(ValueError, match="sin explicar"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="r2")
    assert json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == "r1"
    assert not (out / "releases" / "r2").exists()


def test_el_estricto_publica_cuando_todo_esta_explicado(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _explain_quality_error(inputs)
    out = tmp_path / "out"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="r1")
    manifest = json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["draft"] is False and manifest["warnings"] == [] and "sin_explicar" not in manifest["gaps"]


def test_el_estricto_rechaza_filas_de_estructura_sin_verificar(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _explain_quality_error(inputs)
    path = inputs.support_dir / "competiciones_estructura.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("fixture", "sin verificar: resumen", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="sin verificar"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "out", seasons=_seasons(), release_id="r1")
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "out2", seasons=_seasons(), release_id="r1", draft=True)


def test_un_partido_fuera_de_grupo_aborta_en_estricto_y_se_omite_en_borrador(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _explain_quality_error(inputs)
    path = inputs.support_dir / "competiciones_estructura.csv"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines(keepends=True) if "Sirena FC" not in line]
    path.write_text("".join(lines), encoding="utf-8")
    with pytest.raises(ValueError, match="fuera de su grupo"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "strict", seasons=_seasons(), release_id="r1")
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "draft", seasons=_seasons(), release_id="r1", draft=True)
    manifest = json.loads((tmp_path / "draft" / "current" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["tables"]["matches"] == 19 + WO_MATCHES and any("fuera de su grupo" in w for w in manifest["warnings"])
    assert cv.check_competitions(tmp_path / "draft" / "current", strict=False).errors == []


def test_dos_construcciones_con_las_mismas_entradas_dan_tablas_identicas(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    for name in ("a", "b"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / name, seasons=_seasons(), release_id="r1", draft=True)
    for table in COLUMN_TYPES:
        if table != "release_log":
            pd.testing.assert_frame_equal(pd.read_parquet(tmp_path / "a" / "current" / f"{table}.parquet"), pd.read_parquet(tmp_path / "b" / "current" / f"{table}.parquet"))


def test_el_release_se_lee_con_duckdb_sin_comillas_y_las_tablas_vacias_conservan_tipo(tmp_path: Path) -> None:
    import duckdb

    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons={"liga-3": (SEASON,)}, release_id="r1", draft=True)
    con = duckdb.connect()
    for name in COLUMN_TYPES:
        con.execute(f"create view {name} as select * from read_parquet('{(out / 'current' / name).as_posix()}.parquet')")
    assert con.execute("select count(*) from standings where group_key = 'grupo-1' and liga = 'liga-3'").fetchone()[0] == 3
    assert con.execute("select count(*) from known_gaps where reason = 'x'").fetchone()[0] == 0


def test_cli_borrador_con_informes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    code = cb.main(["--draft", "--data-root", str(inputs.data_root), "--support-dir", str(inputs.support_dir), "--out", str(out), "--seasons", f"liga-2={SEASON},liga-3={SEASON}",
                    "--report-gaps", "--contrast"])
    text = capsys.readouterr().out
    assert code == 0 and (out / "current" / "manifest.json").exists()
    assert "partido_faltante" in text and "sin_explicar" in text and "release" in text


def test_cli_estricto_devuelve_codigo_distinto_de_cero_y_no_publica(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    code = cb.main(["--data-root", str(inputs.data_root), "--support-dir", str(inputs.support_dir), "--out", str(out), "--seasons", f"liga-2={SEASON},liga-3={SEASON}"])
    assert code == 1 and not (out / "current").exists() and "sin explicar" in capsys.readouterr().out


def test_parse_seasons() -> None:
    assert cb.parse_seasons("liga-2=2023-2026,liga-3=2025-2026") == {"liga-2": (2023, 2024, 2025, 2026), "liga-3": (2025, 2026)}
    assert cb.parse_seasons("liga-2=2024") == {"liga-2": (2024,)}
    with pytest.raises(ValueError):
        cb.parse_seasons("liga-9=2024")


def test_reusar_un_release_id_aborta_y_deja_intacto_el_release_existente(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="x", draft=True)
    before = {p.name: p.read_bytes() for p in (out / "releases" / "x").iterdir()}
    with pytest.raises(ValueError, match="ya existe"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="x", draft=True)
    assert {p.name: p.read_bytes() for p in (out / "releases" / "x").iterdir()} == before
    assert json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == "x"


# --- mover entre ligas y excluir (competiciones_partidos.csv) ---------------

ACTIONS_HEADER = "liga,temporada,match_key,fase,grupo,accion,liga_destino,temporada_destino,evidencia\n"
SIRENA_KEY = "2025-05-24|pegaso fc|sirena fc"       # la excepción que ya trae el fixture
ALFA_BETA_KEY = "2025-04-05|alfa fc|beta fc"        # partido de Liga 2 con hoja, 3 goles, alineaciones y tarjeta


def _set_actions(inputs, *rows: str) -> None:
    base = f"liga-3,{SEASON},{SIRENA_KEY},fase-final,Grupo A,,,,fixture\n"
    (inputs.support_dir / "competiciones_partidos.csv").write_text(ACTIONS_HEADER + base + "".join(rows), encoding="utf-8")


def _add_group(inputs, name: str, *clubs: str) -> None:
    with (inputs.support_dir / "competiciones_estructura.csv").open("a", encoding="utf-8", newline="") as fh:
        for club in clubs:
            fh.write(f"liga-3,{SEASON},fase-final,{name},1,{club},fixture\n")


def _draft(inputs, tmp_path: Path, name: str = "out") -> Path:
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / name, seasons=_seasons(), release_id="r1", draft=True)
    return tmp_path / name / "current"


def _read(path: Path, table: str) -> pd.DataFrame:
    return pd.read_parquet(path / f"{table}.parquet")


def test_mover_un_partido_a_otra_liga_lo_pasa_con_sus_goles_alineaciones_y_tarjetas(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _add_group(inputs, "Extra", "Alfa FC", "Beta FC")
    _set_actions(inputs, f"liga-2,{SEASON},{ALFA_BETA_KEY},fase-final,Extra,mover,liga-3,{SEASON},archivado en la liga equivocada\n")
    plain = _draft(make_competition_inputs(tmp_path / "plain"), tmp_path / "plain", "o")
    current = _draft(inputs, tmp_path)
    matches = _read(current, "matches")
    moved = matches[matches["match_key"] == ALFA_BETA_KEY]
    assert len(moved) == 1 and len(matches) == len(_read(plain, "matches")) == 21 + WO_MATCHES        # no se cuenta dos veces
    row = moved.iloc[0]
    assert (row["liga"], row["season"], row["phase"], row["group_key"]) == ("liga-3", SEASON, "fase-final", "extra")
    assert row["match_id"] == cb.match_id_of("liga-3", SEASON, ALFA_BETA_KEY) and row["slug"] == "2025-04-05-alfa-fc-beta-fc"
    for table, expected in (("goals", 3), ("lineups", 8), ("cards", 1)):
        assert int((_read(current, table)["match_id"] == row["match_id"]).sum()) == expected, table
    assert (matches["liga"] == "liga-2").sum() == 14 + WO_MATCHES and (matches["liga"] == "liga-3").sum() == 7
    assert cv.check_competitions(current, strict=False).errors == []                       # sin huérfanos en goals, lineups ni cards
    manifest = json.loads((current / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["match_actions"] == {"moved": 1, "excluded": 0, "added": 0, "dated": 0}


@pytest.mark.parametrize("target, text", [
    ("Nada", "grupo que no existe"),                 # el grupo destino no existe
    ("Grupo A", "no contiene a los dos clubes"),     # el destino existe pero no tiene a Alfa FC y Beta FC
])
def test_mover_a_un_grupo_destino_inexistente_o_sin_los_clubes_es_error_claro(tmp_path: Path, target: str, text: str) -> None:
    inputs = make_competition_inputs(tmp_path)
    _explain_quality_error(inputs)
    _set_actions(inputs, f"liga-2,{SEASON},{ALFA_BETA_KEY},fase-final,{target},mover,liga-3,{SEASON},x\n")
    with pytest.raises(ValueError, match=text):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "out", seasons=_seasons(), release_id="r1")


def test_mover_un_partido_que_no_existe_o_hacia_una_temporada_sin_datos_es_error(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _set_actions(inputs, f"liga-2,{SEASON},1999-01-01|a|b,fase-final,Grupo A,mover,liga-3,{SEASON},x\n", f"liga-2,{SEASON},{ALFA_BETA_KEY},fase-final,Grupo A,mover,liga-3,2030,x\n")
    problems = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=_seasons()).problems
    assert any("no existe" in p and "1999-01-01" in p for p in problems) and any("2030" in p and "destino" in p for p in problems)


def _add_foreign_match(inputs) -> str:
    """Un partido de Liga 3 de dos clubes que no están en ningún grupo, con alineaciones y goles (como el de la Liga 1 archivado por error)."""
    directory = cb.curated_dir(inputs.data_root, "liga-3", SEASON)
    matches = pd.read_parquet(directory / "matches.parquet")
    template = matches.iloc[0].to_dict()
    key = "2025-10-05|ajeno fc|pegaso fc"
    foreign = {**template, "match_uid": "definiciones-ajeno-pegaso", "match_id": "ajeno-pegaso", "fase": "definiciones", "local": "Ajeno FC", "visitante": "Pegaso FC", "match_key": key,
               "fecha_iso": "2025-10-05", "goles_local": 1, "goles_visitante": 0}
    pd.concat([matches, pd.DataFrame([foreign])], ignore_index=True).to_parquet(directory / "matches.parquet", index=False)
    for name, new_uid in (("lineups", "definiciones-ajeno-pegaso"), ("goals", "definiciones-ajeno-pegaso"), ("cards", "definiciones-ajeno-pegaso")):
        frame = pd.read_parquet(directory / f"{name}.parquet")
        copy = frame[frame["match_uid"] == frame["match_uid"].iloc[0]].assign(match_uid=new_uid)
        pd.concat([frame, copy], ignore_index=True).to_parquet(directory / f"{name}.parquet", index=False)
    return key


def test_un_partido_ajeno_es_fuera_de_grupo_salvo_que_se_excluya(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _explain_quality_error(inputs)
    key = _add_foreign_match(inputs)
    _set_actions(inputs)
    with pytest.raises(ValueError, match="fuera de su grupo"):
        cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, tmp_path / "a", seasons=_seasons(), release_id="r1")
    _set_actions(inputs, f"liga-3,{SEASON},{key},,,excluir,,,es de otra competición: juega un club que no es de la Liga 3, según la evidencia citada\n")
    out = tmp_path / "b"
    cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=_seasons(), release_id="r1")     # estricto: no falla por él
    current = out / "current"
    matches, teams = _read(current, "matches"), _read(current, "teams")
    assert len(matches) == 21 + WO_MATCHES and key not in set(matches["match_key"]) and "ajeno-fc" not in set(teams["club_key"])
    gaps = _read(current, "known_gaps")
    assert not gaps["home_key"].isin(["ajeno-fc"]).any() and not gaps["away_key"].isin(["ajeno-fc"]).any()
    assert cv.check_competitions(current).errors == []                                       # sin huérfanos
    manifest = json.loads((current / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["match_actions"] == {"moved": 0, "excluded": 1, "added": 0, "dated": 0} and manifest["warnings"] == []


def test_excluir_un_partido_que_no_existe_es_error(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _set_actions(inputs, f"liga-3,{SEASON},1999-01-01|a|b,,,excluir,,,x\n")
    assert any("no existe" in p for p in cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=_seasons()).problems)


def test_los_avisos_del_manifest_se_leen_sin_identificadores_internos(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    path = inputs.support_dir / "competiciones_estructura.csv"
    path.write_text("".join(line for line in path.read_text(encoding="utf-8").splitlines(keepends=True) if "Sirena FC" not in line), encoding="utf-8")
    current = _draft(inputs, tmp_path)
    warnings = json.loads((current / "manifest.json").read_text(encoding="utf-8"))["warnings"]
    assert warnings, "el fixture debe producir avisos"
    for warning in warnings:
        assert not re.search(r"liga-\d|known_gaps|sin_explicar|\||fase-|_", warning), warning        # ni slugs, ni tablas, ni claves, ni snake_case
    joined = "\n".join(warnings)
    assert "Liga 3 2025, Fase regional: partido Pegaso FC – Sirena FC, 24 may 2025: la excepción del CSV de partidos apunta a un grupo que no contiene a los dos clubes (Fase final, «grupo-a»)" in joined
    assert "partidos o errores de calidad sin explicar" in joined and "no caben en ningún grupo" in joined


def _break_the_sheet(bundle: Path) -> None:
    """El partido 1 trae un marcador que sus goles no cuadran y una entrada posterior a la salida."""
    _edit(bundle, "goals", lambda f: f.iloc[0:0])
    _edit(bundle, "lineups", lambda f: f.assign(minute_in=80, minute_out=70))


def _quality_gap(bundle: Path, category: str, match_id: int = 1) -> None:
    _edit(bundle, "known_gaps", lambda f: pd.concat([f, f.iloc[[0]].assign(kind="error_calidad", category=category, match_id=match_id, scope="partido", reason="hoja inconsistente en el origen")], ignore_index=True))


def test_un_error_de_calidad_explicado_excusa_los_avisos_de_contenido_de_ese_partido(bundle: Path) -> None:
    _break_the_sheet(bundle)
    assert any("goles" in e for e in _errors(bundle)) and any("minuto de entrada" in e for e in _errors(bundle))
    _quality_gap(bundle, "no_disponible_en_origen")
    errors = _errors(bundle)
    assert not any("goles" in e for e in errors) and not any("minuto de entrada" in e for e in errors)


def test_un_error_de_calidad_sin_explicar_no_excusa_nada(bundle: Path) -> None:
    _break_the_sheet(bundle)
    _quality_gap(bundle, "sin_explicar")
    errors = _errors(bundle)
    assert any("goles" in e for e in errors) and any("minuto de entrada" in e for e in errors) and any("sin explicar" in e for e in errors)


def test_el_error_explicado_de_otro_partido_no_excusa_a_este(bundle: Path) -> None:
    _break_the_sheet(bundle)
    _quality_gap(bundle, "no_disponible_en_origen", match_id=2)
    errors = _errors(bundle)
    assert any("goles" in e for e in errors) and any("minuto de entrada" in e for e in errors)
