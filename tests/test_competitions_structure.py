from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle import competitions_structure as cst
from tests.fixtures.competitions_inputs import L3_FIRST_DAY, SEASON, make_competition_inputs

HEADER = "liga,temporada,fase,grupo,vueltas,club,evidencia\n"


def _structure(tmp_path: Path, rows: list[str], alias: Path | None = None) -> cst.Structure:
    path = tmp_path / "estructura.csv"
    path.write_text(HEADER + "".join(rows), encoding="utf-8-sig")
    return cst.load_structure(path, alias)


def _row(grupo: str, club: str, *, liga: str = "liga-2", fase: str = "fase-regional", vueltas: int = 2, evidencia: str = "Wikipedia") -> str:
    return f"{liga},2025,{fase},{grupo},{vueltas},{club},{evidencia}\n"


def _matches(*rows: tuple) -> pd.DataFrame:
    """(fase, match_key, local, visitante) de Liga 2 2025."""
    return pd.DataFrame([{"liga": "liga-2", "season": 2025, "fase": f, "match_key": k, "local": h, "visitante": a} for f, k, h, a in rows])


# --- cargadores ----------------------------------------------------------

def test_los_cargadores_devuelven_vacio_si_no_hay_archivo(tmp_path: Path) -> None:
    for missing in (None, tmp_path / "no.csv"):
        assert cst.load_structure(missing) == cst.Structure((), ())
        assert cst.load_match_exceptions(missing) == {}
        assert cst.load_adjustments(missing).empty and list(cst.load_adjustments(missing).columns) == cst.ADJUSTMENT_COLUMNS
        assert cst.load_gap_rules(missing) == []


def test_la_estructura_se_lee_con_alias_vueltas_y_tipo_de_grupo(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)

    structure = cst.load_structure(inputs.support_dir / "competiciones_estructura.csv", inputs.alias_path)

    assert structure.errors == () and len(structure.groups) == 7
    by_key = {(g.liga, g.phase, g.key): g for g in structure.groups}
    group2 = by_key[("liga-2", "fase-regional", "grupo-2")]
    assert group2.clubs == ("Épsilon FC", "Zeta FC", "Eta FC") and group2.legs == 1 and group2.kind == "tabla"   # `Eta` se resolvió con el alias
    final = by_key[("liga-2", "definiciones", "final")]
    assert final.kind == "serie" and final.legs == 2 and final.n_expected == 2
    assert by_key[("liga-2", "fase-regional", "grupo-1")].n_expected == 12 and group2.n_expected == 3                # 4 clubes ida y vuelta; 3 clubes una rueda
    assert by_key[("liga-2", "fase-regional", "grupo-1")].club_keys >= {"alfa-fc", "delta-fc"}


def test_vueltas_inconsistentes_o_fuera_de_rango_son_error(tmp_path: Path) -> None:
    rows = [_row("Grupo 1", "A", vueltas=2), _row("Grupo 1", "B", vueltas=1), _row("Grupo 1", "C", vueltas=2)]
    assert any("vueltas" in e and "Grupo 1" in e for e in _structure(tmp_path, rows).errors)
    assert any("vueltas" in e for e in _structure(tmp_path, [_row("Grupo 1", c, vueltas=3) for c in "ABC"]).errors)


def test_un_grupo_de_un_solo_club_y_un_club_repetido_en_el_grupo_son_error(tmp_path: Path) -> None:
    assert any("al menos dos clubes" in e for e in _structure(tmp_path, [_row("Grupo 1", "A")]).errors)
    assert any("repetido" in e for e in _structure(tmp_path, [_row("Grupo 1", "A"), _row("Grupo 1", "A"), _row("Grupo 1", "B")]).errors)


def test_un_club_solo_puede_estar_en_un_grupo_tabla_por_fase_pero_en_varias_series(tmp_path: Path) -> None:
    tablas = [_row("Grupo 1", c) for c in "ABC"] + [_row("Grupo 2", c) for c in "CDE"]
    assert any("más de un grupo" in e and "C" in e for e in _structure(tmp_path, tablas).errors)
    series = [_row("Semifinal 1", c, fase="definiciones") for c in "AB"] + [_row("Final", c, fase="definiciones") for c in "AC"]
    assert _structure(tmp_path, series).errors == ()


def test_una_liga_o_temporada_desconocida_es_error(tmp_path: Path) -> None:
    assert any("liga" in e for e in _structure(tmp_path, [_row("G", "A", liga="liga-9")]).errors)
    path = tmp_path / "estructura.csv"
    path.write_text(HEADER + "liga-2,dos mil,fase-regional,G,2,A,x\n", encoding="utf-8")
    assert any("temporada" in e for e in cst.load_structure(path).errors)


def test_las_filas_sin_verificar_se_cuentan_por_grupo(tmp_path: Path) -> None:
    rows = [_row("Grupo 1", "A"), _row("Grupo 1", "B", evidencia="sin verificar: resumen de Wikipedia"), _row("Grupo 1", "C", evidencia="Sin verificar")]

    (group,) = _structure(tmp_path, rows).groups

    assert group.unverified == 2


def test_las_excepciones_ajustes_y_reglas_de_hueco_se_leen_con_alias(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    support = inputs.support_dir

    exceptions = cst.load_match_exceptions(support / "competiciones_partidos.csv")
    assert exceptions == {("liga-3", SEASON, f"{L3_FIRST_DAY.replace(day=24).isoformat()}|pegaso fc|sirena fc"): ("fase-final", "grupo-a")}

    adjustments = cst.load_adjustments(support / "competiciones_ajustes_tabla.csv", inputs.alias_path)
    assert list(adjustments.columns) == cst.ADJUSTMENT_COLUMNS and len(adjustments) == 2
    assert adjustments.set_index("club")["puntos"].to_dict() == {"Alfa FC": 2, "Beta FC": -2}
    assert set(adjustments["group_key"]) == {"campeonato-a"}

    rules = cst.load_gap_rules(support / "competiciones_huecos.csv", inputs.alias_path)
    assert {(r.tipo, r.category) for r in rules} == {("pareja", "retiro"), ("pareja", "por_jugar"), ("partido", "no_disponible_en_origen")}
    retiro = next(r for r in rules if r.category == "retiro")
    assert (retiro.club, retiro.rival, retiro.phase, retiro.group_key) == ("Delta FC", "", "fase-regional", "grupo-1")


# --- asignación de partidos a grupos -------------------------------------

def test_cada_partido_cae_en_el_unico_grupo_de_su_fase_que_contiene_a_los_dos_clubes(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Grupo 1", c) for c in "ABC"] + [_row("Grupo 2", c) for c in "DEF"])
    matches = _matches(("fase-regional", "k1", "A", "B"), ("fase-regional", "k2", "E", "D"))

    result = cst.assign_groups(matches, structure.groups, {})

    assert result.errors == ()
    assert result.matches[["phase", "group_key"]].values.tolist() == [["fase-regional", "grupo-1"], ["fase-regional", "grupo-2"]]


def test_un_partido_fuera_de_grupo_o_con_un_club_sin_asignar_es_error(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Grupo 1", c) for c in "ABC"] + [_row("Grupo 2", c) for c in "DEF"])

    cruzado = cst.assign_groups(_matches(("fase-regional", "k1", "A", "D")), structure.groups, {})
    ajeno = cst.assign_groups(_matches(("fase-regional", "k2", "A", "Z")), structure.groups, {})
    otra_fase = cst.assign_groups(_matches(("fase-final", "k3", "A", "B")), structure.groups, {})

    assert any("fuera de su grupo" in e and "k1" not in e for e in cruzado.errors)
    assert any("fuera de su grupo" in e for e in ajeno.errors) and any("club sin asignar" in e and "Z" in e for e in ajeno.errors)
    assert any("fuera de su grupo" in e for e in otra_fase.errors)
    assert cruzado.matches["group_key"].isna().all()


def test_un_partido_que_cabe_en_dos_grupos_es_ambiguo(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Semifinal 1", c, fase="definiciones") for c in "AB"] + [_row("Semifinal 2", c, fase="definiciones") for c in "AB"])

    result = cst.assign_groups(_matches(("definiciones", "k1", "A", "B")), structure.groups, {})

    assert any("ambiguo" in e and "CSV de partidos" in e for e in result.errors)


def test_la_excepcion_por_match_key_mueve_el_partido_a_otra_fase_y_grupo(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    structure = cst.load_structure(inputs.support_dir / "competiciones_estructura.csv", inputs.alias_path)
    exceptions = cst.load_match_exceptions(inputs.support_dir / "competiciones_partidos.csv")
    key = f"{date(2025, 5, 24).isoformat()}|pegaso fc|sirena fc"
    matches = pd.DataFrame([{"liga": "liga-3", "season": SEASON, "fase": "fase-regional", "match_key": key, "local": "Pegaso FC", "visitante": "Sirena FC"}])

    sin_excepcion = cst.assign_groups(matches, structure.groups, {})
    con_excepcion = cst.assign_groups(matches, structure.groups, exceptions)

    assert any("fuera de su grupo" in e for e in sin_excepcion.errors)
    assert con_excepcion.errors == () and con_excepcion.matches[["phase", "group_key"]].values.tolist() == [["fase-final", "grupo-a"]]


def test_una_excepcion_hacia_un_grupo_que_no_existe_o_no_contiene_a_los_clubes_es_error(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Grupo 1", c) for c in "ABC"] + [_row("Grupo 2", c, fase="fase-final") for c in "ABD"])
    matches = _matches(("fase-regional", "k1", "A", "B"))

    sin_grupo = cst.assign_groups(matches, structure.groups, {("liga-2", 2025, "k1"): ("fase-final", "grupo-9")})
    sin_clubes = cst.assign_groups(matches, structure.groups, {("liga-2", 2025, "k1"): ("fase-regional", "grupo-2")})
    asignado = cst.assign_groups(matches, structure.groups, {("liga-2", 2025, "k1"): ("fase-final", "grupo-2")})

    assert any("excepción" in e and "grupo-9" in e for e in sin_grupo.errors)
    assert any("excepción" in e for e in sin_clubes.errors)
    assert asignado.errors == () and asignado.matches["phase"].tolist() == ["fase-final"]


# --- contraste con el calendario -----------------------------------------

def test_infer_components_junta_a_los_clubes_que_se_enfrentan() -> None:
    components = cst.infer_components([("A", "B"), ("B", "C"), ("D", "E")])

    assert components == [frozenset({"A", "B", "C"}), frozenset({"D", "E"})]


def test_el_contraste_senala_el_grupo_que_el_calendario_parte_y_el_club_sin_partidos(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Grupo 1", c) for c in "ABCDEF"])
    matches = _matches(("fase-regional", "k1", "A", "B"), ("fase-regional", "k2", "B", "C"), ("fase-regional", "k3", "D", "E"))
    assigned = cst.assign_groups(matches, structure.groups, {}).matches

    warnings = cst.contrast(structure.groups, assigned)

    assert any("Grupo 1" in w and "parte" in w for w in warnings)         # {A,B,C} y {D,E} no se enfrentan entre sí
    assert any("F" in w and "sin partidos" in w for w in warnings)


def test_el_contraste_no_se_aplica_a_las_fases_de_series(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Final", c, fase="definiciones") for c in "AB"] + [_row("Semifinal", c, fase="definiciones") for c in "CD"])
    assigned = cst.assign_groups(_matches(("definiciones", "k1", "A", "B")), structure.groups, {}).matches

    assert cst.contrast(structure.groups, assigned) == []


# --- acciones sobre partidos: mover entre ligas y excluir -----------------

ACTIONS_HEADER = "liga,temporada,match_key,fase,grupo,accion,liga_destino,temporada_destino,evidencia\n"


def _actions(tmp_path: Path, rows: list[str]) -> tuple[list[cst.MatchAction], list[str], dict]:
    path = tmp_path / "partidos.csv"
    path.write_text(ACTIONS_HEADER + "".join(rows), encoding="utf-8-sig")
    actions, errors = cst.load_match_actions(path)
    return actions, errors, cst.load_match_exceptions(path)


def test_sin_archivo_no_hay_acciones(tmp_path: Path) -> None:
    assert cst.load_match_actions(None) == ([], []) and cst.load_match_actions(tmp_path / "no.csv") == ([], [])


def test_una_fila_sin_accion_es_un_movimiento_dentro_de_la_temporada(tmp_path: Path) -> None:
    actions, errors, exceptions = _actions(tmp_path, ["liga-3,2025,k1,fase-final,Grupo A,,,,mal etiquetado\n"])
    assert errors == [] and (actions[0].action, actions[0].dest_liga, actions[0].dest_season) == ("mover", "liga-3", 2025)
    assert exceptions == {("liga-3", 2025, "k1"): ("fase-final", "grupo-a")}


def test_mover_a_otra_liga_indexa_la_excepcion_por_el_destino(tmp_path: Path) -> None:
    actions, errors, exceptions = _actions(tmp_path, ["liga-2,2025,k1,definiciones,Cuartos 3,mover,liga-3,2025,es la vuelta de los cuartos de Liga 3\n"])
    assert errors == [] and (actions[0].liga, actions[0].dest_liga, actions[0].dest_season) == ("liga-2", "liga-3", 2025)
    assert exceptions == {("liga-3", 2025, "k1"): ("definiciones", "cuartos-3")}


def test_mover_sin_fase_ni_grupo_deja_la_asignacion_automatica(tmp_path: Path) -> None:
    actions, errors, exceptions = _actions(tmp_path, ["liga-2,2025,k1,,,mover,liga-3,2025,evidencia\n"])
    assert errors == [] and exceptions == {} and actions[0].phase == ""


def test_excluir_no_genera_excepcion_y_exige_evidencia(tmp_path: Path) -> None:
    actions, errors, exceptions = _actions(tmp_path, ["liga-3,2025,k1,,,excluir,,,es de la Liga 1\n"])
    assert errors == [] and actions[0].action == "excluir" and exceptions == {}
    _, errors, _ = _actions(tmp_path, ["liga-3,2025,k1,,,excluir,,,\n"])
    assert any("evidencia" in e for e in errors)


def test_acciones_mal_formadas_son_error(tmp_path: Path) -> None:
    _, errors, _ = _actions(tmp_path, ["liga-3,2025,k1,,,borrar,,,x\n", "liga-9,2025,k2,,,excluir,,,x\n", "liga-2,2025,k3,f,g,mover,liga-9,2025,x\n", "liga-2,2025,k4,f,g,mover,liga-3,abc,x\n"])
    assert len(errors) == 4 and any("borrar" in e for e in errors) and any("liga-9" in e for e in errors)


# --- avisos legibles ------------------------------------------------------

def test_spanish_date_y_where() -> None:
    assert cst.spanish_date("2025-10-12") == "12 oct 2025" and cst.spanish_date("2025-01-05") == "5 ene 2025"
    assert cst.spanish_date(None) == cst.spanish_date("") == cst.spanish_date("2025-13-01") == cst.spanish_date("k1") == "sin fecha"
    assert cst.where("liga-2", 2025, "definiciones", "Cuartos 3") == "Liga 2 2025, Play-offs, «Cuartos 3»" and cst.where("liga-3", 2026) == "Liga 3 2026"
    assert cst.where("liga-3", 2025, "fase-rara") == "Liga 3 2025, fase rara"


def test_el_aviso_de_un_partido_fuera_de_grupo_se_lee_sin_identificadores_internos(tmp_path: Path) -> None:
    structure = _structure(tmp_path, [_row("Grupo 1", c, fase="definiciones") for c in "ABC"])
    matches = _matches(("definiciones", "2025-10-12|melgar b|defensor arguedas", "Melgar B", "Defensor Arguedas"))
    errors = cst.assign_groups(matches, structure.groups, {}).errors
    assert "Liga 2 2025, Play-offs: partido Melgar B – Defensor Arguedas, 12 oct 2025: partido fuera de su grupo (ningún grupo de la fase tiene a los dos clubes)" in errors
    assert not any("|" in e or "liga-2" in e or "definiciones" in e for e in errors)
    assert "Liga 2 2025, Play-offs: club sin asignar a ningún grupo (Melgar B)" in errors


# --- agregar: partidos jugados que la fuente no trae ------------------------

MANUAL_HEADER = ACTIONS_HEADER.rstrip("\n") + ",fecha,local,visitante,goles_local,goles_visitante\n"


def _manual(tmp_path: Path, rows: list[str]) -> tuple[list[cst.MatchAction], list[str], dict]:
    path = tmp_path / "partidos.csv"
    path.write_text(MANUAL_HEADER + "".join(rows), encoding="utf-8-sig")
    actions, errors = cst.load_match_actions(path)
    return actions, errors, cst.load_match_exceptions(path)


def test_agregar_lee_el_marcador_la_fecha_y_fija_el_grupo(tmp_path: Path) -> None:
    actions, errors, exceptions = _manual(tmp_path, ["liga-2,2024,,fase-zonal,Zona Norte,agregar,,,Wikipedia y prensa,2024-06-28,FC San Marcos,ADA Jaén,6,0\n"])
    a = actions[0]
    assert errors == [] and a.action == "agregar" and (a.date, a.home, a.away, a.home_goals, a.away_goals) == ("2024-06-28", "FC San Marcos", "ADA Jaén", 6, 0)
    assert a.match_key == "2024-06-28|fc san marcos|ada jaen"
    assert exceptions == {("liga-2", 2024, "2024-06-28|fc san marcos|ada jaen"): ("fase-zonal", "zona-norte")}


@pytest.mark.parametrize("row", [
    "liga-2,2024,,fase-zonal,Zona Norte,agregar,,,,2024-06-28,A,B,1,0\n",         # sin evidencia
    "liga-2,2024,,fase-zonal,Zona Norte,agregar,,,fuente,,A,B,1,0\n",             # sin fecha
    "liga-2,2024,,fase-zonal,Zona Norte,agregar,,,fuente,28/06/2024,A,B,1,0\n",   # fecha no ISO
    "liga-2,2024,,fase-zonal,Zona Norte,agregar,,,fuente,2024-06-28,A,B,,0\n",    # sin goles
    "liga-2,2024,,,,agregar,,,fuente,2024-06-28,A,B,1,0\n",                       # sin fase y grupo
])
def test_agregar_incompleto_es_un_error(tmp_path: Path, row: str) -> None:
    actions, errors, _ = _manual(tmp_path, [row])
    assert actions == [] and len(errors) == 1


def test_apply_agregar_suma_un_partido_sin_ficha_y_no_toca_el_resto() -> None:
    from gronestats.web_bundle import competitions_build as cb

    matches = pd.DataFrame({"match_uid": ["u1"], "match_id": ["x"], "fase": ["zonal"], "fecha": ["Sábado 07/05/2024"], "local": ["ADA Jaén"], "visitante": ["FC San Marcos"], "goles_local": [0], "goles_visitante": [2],
                            "arbitro": ["A"], "estadio": ["E"], "dt_local": [None], "dt_visitante": [None], "url": ["u"], "walkover": [False], "fecha_iso": ["2024-05-07"], "dia_semana_ok": [True],
                            "match_key": ["2024-05-07|ada jaen|fc san marcos"], "dt_local_key": [None], "dt_local_display": [None], "dt_visitante_key": [None], "dt_visitante_display": [None]})
    empty = pd.DataFrame(columns=["match_uid"])
    source = cb.Source("liga-2", 2024, matches, empty, empty, empty, empty, empty)
    action = cst.MatchAction("liga-2", 2024, "2024-06-28|fc san marcos|ada jaen", "agregar", "liga-2", 2024, "fase-zonal", "zona-norte", "fuente", "2024-06-28", "FC San Marcos", "ADA Jaén", 6, 0)
    out, errors, counts = cb.apply_match_actions([source], [action])
    frame = out[0].matches
    new = frame[frame["match_key"] == action.match_key].iloc[0]
    assert errors == [] and counts["added"] == 1 and len(frame) == 2
    assert (new["local"], new["visitante"], new["goles_local"], new["goles_visitante"], new["fecha_iso"], bool(new["walkover"])) == ("FC San Marcos", "ADA Jaén", 6, 0, "2024-06-28", False)
    assert new["match_uid"] not in set(out[0].lineups["match_uid"])      # sin ficha: no hay alineaciones
    again, errors, _ = cb.apply_match_actions(out, [action])             # un partido que ya existe no se duplica
    assert len(again[0].matches) == 2 and len(errors) == 1


# --- fechar: ponerle fecha a un partido que la fuente trae sin ella ----------

def test_fechar_lee_la_fecha_y_exige_evidencia(tmp_path: Path) -> None:
    actions, errors, _ = _manual(tmp_path, ["liga-2,2024,|ayacucho fc|deportivo binacional,,,fechar,,,Prensa: se jugó el 16-06-2024,2024-06-16,,,,\n"])
    a = actions[0]
    assert errors == [] and a.action == "fechar" and a.date == "2024-06-16" and a.match_key == "|ayacucho fc|deportivo binacional"


@pytest.mark.parametrize("row", [
    "liga-2,2024,|ayacucho fc|deportivo binacional,,,fechar,,,,2024-06-16,,,,\n",                 # sin evidencia
    "liga-2,2024,|ayacucho fc|deportivo binacional,,,fechar,,,fuente,,,,,\n",                     # sin fecha
    "liga-2,2024,|ayacucho fc|deportivo binacional,,,fechar,,,fuente,16/06/2024,,,,\n",           # fecha no ISO
    "liga-2,2024,,,,fechar,,,fuente,2024-06-16,,,,\n",                                            # sin match_key
])
def test_fechar_incompleto_es_un_error(tmp_path: Path, row: str) -> None:
    actions, errors, _ = _manual(tmp_path, [row])
    assert actions == [] and len(errors) == 1


def _undated_source():
    from gronestats.web_bundle import competitions_build as cb

    cols = ["match_uid", "match_id", "fase", "fecha", "local", "visitante", "goles_local", "goles_visitante", "arbitro", "estadio", "dt_local", "dt_visitante", "url", "walkover", "fecha_iso", "dia_semana_ok",
            "match_key", "dt_local_key", "dt_local_display", "dt_visitante_key", "dt_visitante_display"]
    rows = [
        ["u1", "x1", "zonal", None, "Ayacucho FC", "Deportivo Binacional", 1, 0, None, None, None, None, "", False, None, None, "|ayacucho fc|deportivo binacional", None, None, None, None],
        ["u2", "x2", "zonal", "Domingo 23/06/2024", "ADA Jaén", "FC San Marcos", 0, 2, "A", "E", None, None, "u", False, "2024-06-23", True, "2024-06-23|ada jaen|fc san marcos", None, None, None, None],
    ]
    empty = pd.DataFrame(columns=["match_uid"])
    return cb, cb.Source("liga-2", 2024, pd.DataFrame(rows, columns=cols), empty, empty, empty, empty, empty)


def test_apply_fechar_pone_la_fecha_y_recalcula_la_clave_sin_tocar_el_resto() -> None:
    cb, source = _undated_source()
    action = cst.MatchAction("liga-2", 2024, "|ayacucho fc|deportivo binacional", "fechar", "liga-2", 2024, "", "", "fuente", "2024-06-16")
    out, errors, counts = cb.apply_match_actions([source], [action])
    frame = out[0].matches.set_index("match_uid")
    assert errors == [] and counts["dated"] == 1 and len(frame) == 2
    assert frame.loc["u1", "fecha_iso"] == "2024-06-16" and frame.loc["u1", "match_key"] == "2024-06-16|ayacucho fc|deportivo binacional"
    assert (frame.loc["u1", "local"], frame.loc["u1", "visitante"], frame.loc["u1", "goles_local"], frame.loc["u1", "goles_visitante"]) == ("Ayacucho FC", "Deportivo Binacional", 1, 0)  # el marcador no cambia
    assert frame.loc["u2", "match_key"] == "2024-06-23|ada jaen|fc san marcos" and frame.loc["u2", "fecha_iso"] == "2024-06-23"


def test_apply_fechar_no_pisa_una_fecha_ni_inventa_un_partido() -> None:
    cb, source = _undated_source()
    dated = cst.MatchAction("liga-2", 2024, "2024-06-23|ada jaen|fc san marcos", "fechar", "liga-2", 2024, "", "", "fuente", "2024-06-24")
    missing = cst.MatchAction("liga-2", 2024, "|no existe|otro", "fechar", "liga-2", 2024, "", "", "fuente", "2024-06-24")
    out, errors, counts = cb.apply_match_actions([source], [dated, missing])
    assert len(errors) == 2 and counts["dated"] == 0
    assert out[0].matches.set_index("match_uid").loc["u2", "fecha_iso"] == "2024-06-23"  # la fecha que ya tenía no se toca


# --- agregar con walkover: un 3-0 administrativo sin partido ------------------

WO_HEADER = MANUAL_HEADER.rstrip("\n") + ",walkover\n"


def _wo(tmp_path: Path, rows: list[str]):
    path = tmp_path / "partidos.csv"
    path.write_text(WO_HEADER + "".join(rows), encoding="utf-8-sig")
    return cst.load_match_actions(path)


def test_agregar_lee_la_marca_walkover_opcional(tmp_path: Path) -> None:
    actions, errors = _wo(tmp_path, [
        "liga-3,2026,,fase-regional,Grupo 4,agregar,,,Prensa: no se jugó,2026-06-21,FBC Melgar B,Sporting Company,3,0,si\n",
        "liga-3,2026,,fase-regional,Grupo 4,agregar,,,Prensa: se jugó,2026-06-28,FBC Melgar B,Nacional FBC,2,1,\n",
    ])
    assert errors == [] and [a.walkover for a in actions] == [True, False]


def test_agregar_sin_la_columna_walkover_sigue_siendo_un_partido_jugado(tmp_path: Path) -> None:
    actions, errors, _ = _manual(tmp_path, ["liga-2,2024,,fase-zonal,Zona Norte,agregar,,,Wikipedia y prensa,2024-06-28,FC San Marcos,ADA Jaén,6,0\n"])
    assert errors == [] and actions[0].walkover is False


def test_apply_agregar_walkover_marca_el_partido_como_wo() -> None:
    from gronestats.web_bundle import competitions_build as cb

    cb_mod, source = _undated_source()
    action = cst.MatchAction("liga-2", 2024, "2024-06-28|fc san marcos|ada jaen", "agregar", "liga-2", 2024, "fase-zonal", "zona-norte", "fuente", "2024-06-28", "FC San Marcos", "ADA Jaén", 3, 0, walkover=True)
    out, errors, _ = cb.apply_match_actions([source], [action])
    new = out[0].matches[out[0].matches["match_key"] == action.match_key].iloc[0]
    assert errors == [] and bool(new["walkover"]) is True and (new["goles_local"], new["goles_visitante"]) == (3, 0)
