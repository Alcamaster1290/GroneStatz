from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle import competitions_build as cb
from gronestats.web_bundle import competitions_validate as cv
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES, PALETTE
from tests.fixtures.competitions_inputs import L2_MATCHES, L3_MATCHES, PENALTY_SEASON, SEASON, make_competition_inputs


def _tables(tmp_path: Path, mutate=None) -> cb.MatchTables:
    inputs = make_competition_inputs(tmp_path)
    sources = [cb.load_source(inputs.data_root, liga, SEASON) for liga in ("liga-2", "liga-3")]
    if mutate:
        mutate(sources)
    return cb.build_match_tables(sources, cb.club_aliases(inputs.alias_path))


def _match(tables: cb.MatchTables, liga: str, home: str, away: str) -> pd.Series:
    frame = tables.tables["matches"]
    rows = frame[(frame["liga"] == liga) & (frame["home_key"] == home) & (frame["away_key"] == away)]
    assert len(rows) == 1, (home, away)
    return rows.iloc[0]


# --- identidad -----------------------------------------------------------

def test_match_id_es_estable_y_distinto_por_liga_y_temporada() -> None:
    a = cb.match_id_of("liga-2", 2025, "2025-04-05|a|b")
    assert a == cb.match_id_of("liga-2", 2025, "2025-04-05|a|b")
    assert len({a, cb.match_id_of("liga-3", 2025, "2025-04-05|a|b"), cb.match_id_of("liga-2", 2026, "2025-04-05|a|b")}) == 3
    assert 0 < a < 2**48


def test_una_colision_de_match_id_aborta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cb, "match_id_of", lambda liga, season, match_key: 7)
    with pytest.raises(ValueError, match="colisión"):
        _tables(tmp_path)


def test_un_match_key_repetido_en_la_temporada_aborta(tmp_path: Path) -> None:
    def duplicate(sources: list[cb.Source]) -> None:
        frame = sources[0].matches
        sources[0].matches = pd.concat([frame, frame.iloc[[0]].assign(match_uid="otro")], ignore_index=True)

    with pytest.raises(ValueError, match="repetido"):
        _tables(tmp_path, duplicate)


def test_slug_con_fecha_sin_fecha_y_sufijo_si_se_repite(tmp_path: Path) -> None:
    def blur(sources: list[cb.Source]) -> None:
        frame = sources[0].matches.copy()
        frame.loc[0, "fecha_iso"] = None                                   # sin fecha
        frame.loc[2, ["fecha_iso", "local", "visitante"]] = [frame.loc[1, "fecha_iso"], frame.loc[1, "local"], frame.loc[1, "visitante"]]   # mismo slug que la fila 1
        frame.loc[2, "match_key"] = frame.loc[1, "match_key"] + "#2"
        sources[0].matches = frame

    tables = _tables(tmp_path, blur).tables["matches"]
    assert "sin-fecha-alfa-fc-beta-fc" in set(tables["slug"])
    assert "2025-04-12-beta-fc-alfa-fc" in set(tables["slug"]) and "2025-04-12-beta-fc-alfa-fc-2" in set(tables["slug"])
    assert tables["slug"].is_unique or tables.groupby(["liga", "season"])["slug"].apply(lambda s: s.is_unique).all()


def test_slug_normal_lleva_fecha_y_claves(tmp_path: Path) -> None:
    matches = _tables(tmp_path).tables["matches"]
    assert _match(_tables(tmp_path), "liga-2", "alfa-fc", "beta-fc")["slug"] == "2025-04-05-alfa-fc-beta-fc"
    assert len(matches) == L2_MATCHES + L3_MATCHES


def test_club_key_igual_entre_temporadas_y_ligas_y_teams_unico_con_color_estable(tmp_path: Path) -> None:
    assert cb.club_key("Épsilon FC") == "epsilon-fc" and cb.club_key("Juan Aurich") == "juan-aurich"
    tables = _tables(tmp_path).tables
    teams = tables["teams"]
    assert teams["club_key"].is_unique and {"alfa-fc", "pegaso-fc", "eta-fc"} <= set(teams["club_key"])
    assert set(teams["color"]) <= set(PALETTE)
    assert cb.club_color("alfa-fc") == cb.club_color("alfa-fc") == teams.set_index("club_key").loc["alfa-fc", "color"]
    assert set(tables["matches"]["home_key"]) | set(tables["matches"]["away_key"]) <= set(teams["club_key"])


def test_el_alias_unifica_la_grafia_del_club_en_los_partidos(tmp_path: Path) -> None:
    def rename(sources: list[cb.Source]) -> None:
        sources[0].matches = sources[0].matches.replace({"Eta FC": "Eta"})

    tables = _tables(tmp_path, rename).tables
    assert "eta" not in set(tables["teams"]["club_key"]) and "eta-fc" in set(tables["teams"]["club_key"])


# --- partidos ------------------------------------------------------------

def test_has_sheet_walkover_y_date_ok_se_derivan(tmp_path: Path) -> None:
    built = _tables(tmp_path)
    no_sheet = _match(built, "liga-2", "beta-fc", "gamma-fc")
    walkover = _match(built, "liga-2", "gamma-fc", "beta-fc")
    ok = _match(built, "liga-2", "alfa-fc", "beta-fc")
    assert (not no_sheet["has_sheet"]) and (not no_sheet["walkover"])
    assert (not walkover["has_sheet"]) and walkover["walkover"] and (walkover["home_score"], walkover["away_score"]) == (0, 3)
    assert ok["has_sheet"] and (not ok["walkover"]) and ok["date_ok"]
    assert ok["venue"] == "Estadio Alfa" and ok["referee"] == "Árbitro, Uno" and ok["source_url"].startswith("https://dechalaca.com/")
    assert ok["source_id"] == "alfa-fc-beta-fc" and ok["date"] == "2025-04-05"


def test_date_ok_falso_si_la_fecha_no_cuadra_con_el_dia_o_falta(tmp_path: Path) -> None:
    def weekday(sources: list[cb.Source]) -> None:
        frame = sources[0].matches.copy()
        frame["dia_semana_ok"] = frame["dia_semana_ok"].astype(object)
        frame.loc[0, "dia_semana_ok"] = False
        frame.loc[1, "dia_semana_ok"] = True
        frame.loc[2, "fecha_iso"] = None
        sources[0].matches = frame

    built = _tables(tmp_path, weekday)
    matches = built.tables["matches"]
    assert not _match(built, "liga-2", "alfa-fc", "beta-fc")["date_ok"]
    assert matches.set_index("match_key").loc["2025-04-12|beta fc|alfa fc", "date_ok"]
    assert matches["date"].isna().sum() == 1 and not matches[matches["date"].isna()].iloc[0]["date_ok"]


# --- penales -------------------------------------------------------------

def _penalty_tables(tmp_path: Path) -> cb.MatchTables:
    inputs = make_competition_inputs(tmp_path, penalties=True)
    return cb.build_match_tables([cb.load_source(inputs.data_root, "liga-2", PENALTY_SEASON)], cb.club_aliases(inputs.alias_path))


def test_sin_las_columnas_de_penales_en_el_curado_la_tabla_las_trae_nulas(tmp_path: Path) -> None:
    """Las temporadas que no se reprocesaron no tienen `penales_local` ni `penales_visitante`: el constructor no falla y las deja como Int64 nulo."""
    inputs = make_competition_inputs(tmp_path)
    assert not {"penales_local", "penales_visitante"} & set(cb.load_source(inputs.data_root, "liga-2", SEASON).matches.columns)
    matches = _tables(tmp_path / "otra").tables["matches"]
    assert len(matches) == L2_MATCHES + L3_MATCHES
    for column in ("home_pens", "away_pens"):
        assert str(matches[column].dtype) == "Int64" and matches[column].isna().all()


def test_los_penales_del_curado_pasan_a_la_tabla_con_la_orientacion_local_visitante(tmp_path: Path) -> None:
    built = _penalty_tables(tmp_path)
    matches = built.tables["matches"]
    leg = _match(built, "liga-2", "mu-fc", "lambda-fc")          # la vuelta: la tanda 3-4 la gana el visitante (lambda-fc)
    assert (leg["home_score"], leg["away_score"], leg["home_pens"], leg["away_pens"]) == (1, 0, 3, 4)
    single = _match(built, "liga-2", "nu-fc", "xi-fc")
    assert (single["home_score"], single["away_score"], single["home_pens"], single["away_pens"]) == (1, 1, 5, 4)
    assert str(matches["home_pens"].dtype) == str(matches["away_pens"].dtype) == "Int64"
    without = matches[~matches["slug"].isin([leg["slug"], single["slug"]])]
    assert len(matches) == 5 and len(without) == 3 and without["home_pens"].isna().all() and without["away_pens"].isna().all()   # sin tanda: nulo, no 0


def test_la_tanda_no_cambia_el_resto_de_las_tablas(tmp_path: Path) -> None:
    with_pens, plain = _penalty_tables(tmp_path / "a"), _tables(tmp_path / "b")
    assert list(with_pens.tables["matches"].columns) == list(plain.tables["matches"].columns) == list(COLUMN_TYPES["matches"])
    assert with_pens.tables["goals"].empty and list(with_pens.tables["goals"].columns) == list(COLUMN_TYPES["goals"])


def test_una_sola_de_las_dos_columnas_en_el_curado_se_lee_sin_fallar(tmp_path: Path) -> None:
    """El contrato exige las dos juntas, pero el constructor no cae si llega una sola: la otra queda nula y la validación del release bloquea la tanda a medias."""
    def only_home(sources: list[cb.Source]) -> None:
        frame = sources[0].matches.copy()
        frame["penales_local"] = pd.array([4] + [pd.NA] * (len(frame) - 1), dtype="Int64")
        sources[0].matches = frame

    matches = _tables(tmp_path, only_home).tables["matches"]
    assert int(matches["home_pens"].notna().sum()) == 1 and matches["away_pens"].isna().all()


def test_un_partido_con_tanda_movido_a_una_temporada_sin_las_columnas_conserva_sus_penales(tmp_path: Path) -> None:
    """Origen reprocesado (con `penales_*`) y destino sin reprocesar (sin ellas): el partido movido lleva su tanda y los del destino quedan nulos."""
    from gronestats.web_bundle.competitions_structure import MatchAction

    inputs = make_competition_inputs(tmp_path, penalties=True)
    origin, destination = (cb.load_source(inputs.data_root, "liga-2", season) for season in (PENALTY_SEASON, SEASON))
    key = origin.matches.loc[origin.matches["local"] == "Nu FC", "match_key"].iloc[0]
    out, errors, counts = cb.apply_match_actions([origin, destination], [MatchAction("liga-2", PENALTY_SEASON, key, "mover", "liga-2", SEASON, "", "", "prueba")])
    assert errors == [] and counts["moved"] == 1

    matches = cb.build_match_tables(out, cb.club_aliases(inputs.alias_path)).tables["matches"]
    moved = matches[(matches["home_key"] == "nu-fc") & (matches["season"] == SEASON)].iloc[0]
    assert (moved["home_pens"], moved["away_pens"]) == (5, 4)
    assert int(matches["home_pens"].notna().sum()) == 2                    # la vuelta de la serie con tanda, que se quedó en 2023, y el partido movido
    assert matches[matches["season"] == SEASON].drop(moved.name)["home_pens"].isna().all()


def test_los_walkovers_agregados_y_el_ensamblado_conservan_el_tipo_de_los_penales(tmp_path: Path) -> None:
    """`add_walkovers` pega partidos sin tanda: las columnas siguen siendo Int64 y esas filas, nulas."""
    inputs = make_competition_inputs(tmp_path, penalties=True)
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons={"liga-2": (SEASON, PENALTY_SEASON), "liga-3": (SEASON,)})
    matches = assembly.tables["matches"]
    assert matches["walkover"].astype(bool).sum() == 7                     # el de oficio del fixture y los seis de Delta FC, retirado
    assert str(matches["home_pens"].dtype) == str(matches["away_pens"].dtype) == "Int64"
    assert int(matches["home_pens"].notna().sum()) == int(matches["away_pens"].notna().sum()) == 2
    assert matches.loc[matches["walkover"].astype(bool), ["home_pens", "away_pens"]].isna().all().all()


# --- goles, alineaciones, tarjetas ---------------------------------------

def test_el_minuto_float_o_nulo_pasa_a_int64_y_el_autogol_acredita_al_otro_club(tmp_path: Path) -> None:
    built = _tables(tmp_path)
    goals = built.tables["goals"]
    assert str(goals["minute"].dtype) == "Int64" and goals["minute"].isna().sum() == 1
    own = _match(built, "liga-2", "alfa-fc", "gamma-fc")
    row = goals[(goals["match_id"] == own["match_id"])].iloc[0]
    assert bool(row["own_goal"]) and row["club_key"] == "alfa-fc" and row["scorer_club_key"] == "gamma-fc"
    normal = goals[(goals["match_id"] == _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"])]
    assert (normal["club_key"] == normal["scorer_club_key"]).all() and list(normal["seq"]) == [1, 2, 3][: len(normal)]


def test_played_y_minutes_segun_el_diseno(tmp_path: Path) -> None:
    built = _tables(tmp_path)
    lineups = built.tables["lineups"]
    match = _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"]
    alfa = lineups[(lineups["match_id"] == match) & (lineups["club_key"] == "alfa-fc")].set_index("shirt")
    assert list(alfa["starter"]) == [True, True, False, False] and list(alfa["played"]) == [True, True, True, False]
    assert alfa.loc[1, "minutes"] == 90 and alfa.loc[2, "minutes"] == 70      # titular sin salida = 90; con salida = esa
    assert alfa.loc[3, "minutes"] == 20                                         # suplente: 90 - 70
    assert pd.isna(alfa.loc[4, "minutes"]) and pd.isna(alfa.loc[4, "rating"]) and alfa.loc[1, "rating"] == 12.0
    assert pd.isna(alfa.loc[1, "minute_in"]) and alfa.loc[3, "minute_in"] == 70 and alfa.loc[2, "minute_out"] == 70
    assert str(lineups["shirt"].dtype) == "Int64" and alfa.loc[1, "player"] == "Jugador Alfa1"


def test_seq_es_el_lugar_del_jugador_en_la_lista_de_su_club_en_el_orden_de_la_fuente(tmp_path: Path) -> None:
    def reverse(sources: list[cb.Source]) -> None:   # la fuente no viene ordenada por dorsal: `seq` debe seguir a la fuente y no a otro orden
        sources[0].lineups = sources[0].lineups.iloc[::-1].reset_index(drop=True)

    built = _tables(tmp_path, reverse)
    lineups = built.tables["lineups"]
    match = _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"]
    assert str(lineups["seq"].dtype) == "Int64" and lineups["seq"].notna().all()
    for club in ("alfa-fc", "beta-fc"):
        mine = lineups[(lineups["match_id"] == match) & (lineups["club_key"] == club)]
        assert sorted(mine["seq"]) == [0, 1, 2, 3]                                   # cada club cuenta desde 0 en ese partido
        assert list(mine.set_index("seq").sort_index()["shirt"]) == [4, 3, 2, 1]     # la fuente se invirtió: el dorsal 4 era la primera fila del club


def test_seq_cuenta_titulares_y_suplentes_juntos_y_no_se_mezcla_entre_partidos(tmp_path: Path) -> None:
    built = _tables(tmp_path)
    lineups = built.tables["lineups"]
    for (match, club), rows in lineups.groupby(["match_id", "club_key"]):
        assert sorted(rows["seq"]) == list(range(len(rows))), (match, club)           # 0..n-1 sin repetir, aunque haya titulares y suplentes
    alfa = lineups[(lineups["match_id"] == _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"]) & (lineups["club_key"] == "alfa-fc")].set_index("seq")
    assert list(alfa.sort_index()["starter"]) == [True, True, False, False]


def test_seq_une_las_grafias_de_un_mismo_club_en_un_partido(tmp_path: Path) -> None:
    def respell(sources: list[cb.Source]) -> None:   # la mitad de la lista de «Eta FC» dice «Eta» (alias del mismo club)
        lineups = sources[0].lineups
        rows = lineups.index[lineups["equipo"] == "Eta FC"]
        uid = lineups.loc[rows[0], "match_uid"]
        mine = [i for i in rows if lineups.loc[i, "match_uid"] == uid]
        lineups.loc[mine[1::2], "equipo"] = "Eta"

    built = _tables(tmp_path, respell)
    lineups = built.tables["lineups"]
    eta = lineups[lineups["club_key"] == "eta-fc"]
    assert not eta.duplicated(["match_id", "seq"]).any()                              # una sola lista por club y partido: ningún lugar se repite
    for _, rows in eta.groupby("match_id"):
        assert sorted(rows["seq"]) == list(range(len(rows)))


def test_seq_conserva_el_lugar_original_tras_quitar_una_alineacion_repetida(tmp_path: Path) -> None:
    def repeat(sources: list[cb.Source]) -> None:
        matches, lineups = sources[0].matches, sources[0].lineups
        uid = matches.loc[(matches["local"] == "Alfa FC") & (matches["visitante"] == "Beta FC"), "match_uid"].iloc[0]
        first = lineups.index[(lineups["match_uid"] == uid) & (lineups["equipo"] == "Alfa FC")][0]
        copy = lineups.loc[[first]].assign(dorsal=1.0)        # la copia, al final de la lista, lleva el dorsal habitual (1) y la fila original uno raro: se queda la copia
        lineups.loc[first, "dorsal"] = 99.0
        sources[0].lineups = pd.concat([lineups, copy], ignore_index=True)

    built = _tables(tmp_path, repeat)
    lineups = built.tables["lineups"]
    assert any("alineaciones repetidas" in note for note in built.notes)
    match = _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"]
    mine = lineups[(lineups["match_id"] == match) & (lineups["club_key"] == "alfa-fc")].set_index("player_key")
    assert len(mine) == 4 and mine["seq"].is_unique
    assert mine.loc["alfa1 jugador", "seq"] == 4 and sorted(mine["seq"]) == [1, 2, 3, 4]   # el lugar es el de la fila que se conservó (la copia, la quinta de la lista), no se renumera


def test_seq_no_cambia_por_filas_de_partidos_que_no_se_enlazan(tmp_path: Path) -> None:
    clean = _tables(tmp_path / "a").tables["lineups"]
    assert "seq" in clean.columns and clean["seq"].notna().all()

    def orphans(sources: list[cb.Source]) -> None:   # una ficha sin partido (se descarta en `link`) intercalada al principio de la fuente
        lineups = sources[0].lineups
        stray = lineups.iloc[:3].assign(match_uid="ficha-sin-partido")
        sources[0].lineups = pd.concat([stray, lineups], ignore_index=True)

    noisy = _tables(tmp_path / "b", orphans).tables["lineups"]
    pd.testing.assert_frame_equal(clean, noisy)


def test_un_partido_sin_hoja_no_tiene_alineacion_ni_goles(tmp_path: Path) -> None:
    built = _tables(tmp_path)
    for name in ("lineups", "goals", "cards"):
        assert not built.tables[name]["match_id"].isin([_match(built, "liga-2", "gamma-fc", "beta-fc")["match_id"]]).any()


def test_una_alineacion_repetida_se_deja_una_vez_y_se_anota(tmp_path: Path) -> None:
    def duplicate(sources: list[cb.Source]) -> None:
        sources[0].lineups = pd.concat([sources[0].lineups, sources[0].lineups.iloc[[0]]], ignore_index=True)

    built = _tables(tmp_path, duplicate)
    assert not built.tables["lineups"].duplicated(["match_id", "club_key", "player_key"]).any()
    assert any("alineaciones repetidas" in note for note in built.notes)


def test_tarjetas_con_tipo_y_minuto(tmp_path: Path) -> None:
    cards = _tables(tmp_path).tables["cards"]
    assert set(cards["kind"]) == {"amarilla", "roja"} and (cards["kind"] == "roja").sum() == 1
    assert cards.groupby("match_id")["seq"].apply(lambda s: list(s) == list(range(1, len(s) + 1))).all()


# --- técnicos ------------------------------------------------------------

def test_coach_matches_descarta_cadenas_vacias_y_el_nombre_es_el_display_mas_frecuente(tmp_path: Path) -> None:
    def coaches(sources: list[cb.Source]) -> None:
        frame = sources[0].matches.copy()
        frame.loc[0, "dt_visitante_key"] = ""                       # sin técnico conocido
        frame.loc[0, "dt_visitante_display"] = ""
        alfa = frame["dt_local_key"] == "juan perez"
        frame.loc[alfa.idxmax(), "dt_local_display"] = "J. Pérez"
        sources[0].matches = frame

    built = _tables(tmp_path, coaches)
    cm, names = built.tables["coach_matches"], built.tables["coaches"].set_index("coach_key")["name"]
    first = _match(built, "liga-2", "alfa-fc", "beta-fc")["match_id"]
    assert not ((cm["match_id"] == first) & (cm["club_key"] == "beta-fc")).any()
    assert (cm["coach_key"] != "").all() and names["juan perez"] == "Juan Pérez"
    assert cm["coach_key"].isin(names.index).all() and not cm.duplicated(["match_id", "club_key"]).any()


# --- tablas vacías y orden ----------------------------------------------

def test_las_tablas_vacias_conservan_sus_dtypes() -> None:
    built = cb.build_match_tables([], {})
    for name in ("matches", "goals", "lineups", "cards", "coaches", "coach_matches", "teams"):
        frame = built.tables[name]
        assert len(frame) == 0 and list(frame.columns) == list(COLUMN_TYPES[name]), name
        assert {c: str(t) for c, t in frame.dtypes.items()} == {c: ("float64" if t == "float64" else t) for c, t in COLUMN_TYPES[name].items()}, name


def test_el_resultado_es_determinista(tmp_path: Path) -> None:
    first, second = _tables(tmp_path / "a"), _tables(tmp_path / "b")
    for name, frame in first.tables.items():
        pd.testing.assert_frame_equal(frame, second.tables[name])


# --- fases, grupos y posiciones (T6) -------------------------------------

from gronestats.analysis import standings as analysis_standings  # noqa: E402
from gronestats.web_bundle import competitions_structure as cst  # noqa: E402


def _structured(tmp_path: Path, adjustments: pd.DataFrame | None = None, mutate_groups=None) -> tuple[cb.MatchTables, cb.StructureTables, list[cst.Group]]:
    inputs = make_competition_inputs(tmp_path)
    built = _tables_from(inputs)
    structure = cst.load_structure(inputs.support_dir / "competiciones_estructura.csv", inputs.alias_path)
    groups = list(structure.groups)
    if mutate_groups:
        groups = mutate_groups(groups)
    exceptions = cst.load_match_exceptions(inputs.support_dir / "competiciones_partidos.csv")
    matches, errors = cb.assign_matches(built, groups, exceptions)
    assert errors == ()
    adjust = cst.load_adjustments(inputs.support_dir / "competiciones_ajustes_tabla.csv", inputs.alias_path) if adjustments is None else adjustments
    return built, cb.build_structure_tables(matches, groups, adjust), groups


def _tables_from(inputs) -> cb.MatchTables:
    sources = [cb.load_source(inputs.data_root, liga, SEASON) for liga in ("liga-2", "liga-3")]
    return cb.build_match_tables(sources, cb.club_aliases(inputs.alias_path))


def test_phases_y_groups_con_orden_tipo_vueltas_y_partidos_esperados(tmp_path: Path) -> None:
    _, built, _ = _structured(tmp_path)
    phases = built.phases[built.phases["liga"] == "liga-2"].set_index("phase")
    assert list(phases.sort_values("ordinal").index) == ["fase-regional", "fase-grupos", "definiciones"]
    assert list(phases["name"].loc[["fase-regional", "fase-grupos", "definiciones"]]) == ["Fase regional", "Fase de grupos", "Play-offs"]
    assert phases.loc["fase-regional", "n_matches"] == 9 and phases.loc["fase-regional", "first_date"] == "2025-04-05"
    groups = built.groups[built.groups["liga"] == "liga-2"].set_index(["phase", "group_key"])
    assert groups.loc[("fase-regional", "grupo-1"), ["kind", "legs", "n_clubs", "n_matches", "n_expected"]].tolist() == ["tabla", 2, 4, 6, 12]
    assert groups.loc[("fase-regional", "grupo-2"), ["kind", "legs", "n_expected", "n_matches"]].tolist() == ["tabla", 1, 3, 3]
    assert groups.loc[("definiciones", "final"), ["kind", "n_expected", "n_matches"]].tolist() == ["serie", 2, 2]
    assert groups.loc[("definiciones", "semifinal-b"), ["kind", "n_expected", "n_matches"]].tolist() == ["serie", 2, 1]
    assert len(built.group_teams[(built.group_teams["liga"] == "liga-2") & (built.group_teams["group_key"] == "grupo-1")]) == 4
    assert "eta-fc" in set(built.group_teams["club_key"])


def test_un_slug_de_fase_desconocido_se_humaniza_y_avisa() -> None:
    assert cb.phase_name("fase-final") == ("Fase final", False)
    assert cb.phase_name("fase-rara-uno") == ("Fase rara uno", True)


def test_standings_con_orden_ajustes_y_club_sin_partidos(tmp_path: Path) -> None:
    _, built, _ = _structured(tmp_path)
    table = built.standings
    grupo1 = table[(table["liga"] == "liga-2") & (table["group_key"] == "grupo-1")].sort_values("pos")
    assert list(grupo1["club_key"]) == ["alfa-fc", "beta-fc", "gamma-fc", "delta-fc"]
    assert grupo1.iloc[0][["pj", "pg", "pe", "pp", "gf", "gc", "dg", "pts"]].tolist() == [4, 3, 1, 0, 6, 2, 4, 10]
    assert grupo1.iloc[1]["pts"] == 5                                      # el de oficio (0-3) cuenta
    assert grupo1.iloc[3][["pj", "pts"]].tolist() == [0, 0]                # Delta FC: retirado, aparece con ceros
    assert grupo1["adj_pts"].isna().all() and grupo1["adj_note"].isna().all()
    camp = table[(table["liga"] == "liga-2") & (table["group_key"] == "campeonato-a")].sort_values("pos").set_index("club_key")
    assert list(camp.index) == ["alfa-fc", "epsilon-fc", "beta-fc"]
    assert camp.loc["alfa-fc", ["pts", "adj_pts"]].tolist() == [6, 2] and "bonificación" in camp.loc["alfa-fc", "adj_note"]
    assert camp.loc["beta-fc", ["pts", "adj_pts"]].tolist() == [-2, -2] and pd.isna(camp.loc["epsilon-fc", "adj_pts"])
    assert camp.loc["epsilon-fc", "pts"] == 4


def test_el_orden_desempata_por_diferencia_goles_y_nombre(tmp_path: Path) -> None:
    def trim(groups: list[cst.Group]) -> list[cst.Group]:
        return groups

    _, built, _ = _structured(tmp_path, adjustments=pd.DataFrame(columns=cst.ADJUSTMENT_COLUMNS), mutate_groups=trim)
    liga3 = built.standings[(built.standings["liga"] == "liga-3") & (built.standings["group_key"] == "grupo-1")].sort_values("pos")
    # Pegaso 6 pts; Quimera 1 pt (2-2 y 0-1); Ranger 1 pt: misma diferencia (-1) y goles (2): gana el nombre (quimera < ranger)
    assert list(liga3["club_key"]) == ["pegaso-fc", "quimera-fc", "ranger-fc"] and list(liga3["pts"]) == [6, 1, 1]
    assert (liga3["adj_pts"].isna()).all()


def test_las_series_no_generan_filas_de_standings(tmp_path: Path) -> None:
    _, built, _ = _structured(tmp_path)
    assert not built.standings["group_key"].isin(["final", "semifinal-b"]).any()
    assert len(built.standings) == 4 + 3 + 3 + 3 + 3


def test_un_ajuste_sobre_un_club_ajeno_al_grupo_es_error(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    built = _tables_from(inputs)
    groups = list(cst.load_structure(inputs.support_dir / "competiciones_estructura.csv", inputs.alias_path).groups)
    matches, _ = cb.assign_matches(built, groups, cst.load_match_exceptions(inputs.support_dir / "competiciones_partidos.csv"))
    bad = pd.DataFrame([{"liga": "liga-2", "season": SEASON, "phase": "fase-grupos", "group_key": "campeonato-a", "club": "Zeta FC", **{c: 0 for c in ("pj", "pg", "pe", "pp", "gf", "gc")}, "puntos": -3, "motivo": "x", "fuente": "y"}])
    result = cb.build_structure_tables(matches, groups, bad)
    assert any("Zeta FC" in e and "ajeno" in e for e in result.errors)
    assert not (result.standings["pts"] == -3).any()


def test_tournament_table_recibe_ids_enteros_marcadores_y_ajustes_del_grupo_y_el_id_no_se_filtra(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    real = analysis_standings.tournament_table

    def spy(matches, adjustments=None, **kwargs):
        calls.append((matches.copy(), adjustments.copy(), kwargs))
        return real(matches, adjustments, **kwargs)

    monkeypatch.setattr(cb, "tournament_table", spy)
    _, built, _ = _structured(tmp_path)
    assert calls and all(pd.api.types.is_integer_dtype(m["home_id"]) and m["home_score"].notna().all() and m["away_score"].notna().all() for m, _, _ in calls)
    assert all(set(a["team_id"]) <= set(range(1, 10)) and set(a["season"]) == {0} and set(a["tournament"]) == {"g"} for _, a, _ in calls)
    assert all(kwargs == {"season": 0, "tournament": "g"} for _, _, kwargs in calls)
    assert "team_id" not in built.standings.columns and list(built.standings.columns) == list(COLUMN_TYPES["standings"])
    campeonato = next(a for m, a, _ in calls if (a["points"] != 0).any())
    assert sorted(campeonato["points"]) == [-2, 0, 0, 0, 2]   # 3 filas de ceros (una por club) y los 2 ajustes de ESE grupo


def test_las_tablas_de_estructura_vacias_conservan_dtypes() -> None:
    built = cb.build_structure_tables(cb.build_match_tables([], {}).tables["matches"], [], pd.DataFrame(columns=cst.ADJUSTMENT_COLUMNS))
    for name in ("phases", "groups", "group_teams", "standings"):
        frame = getattr(built, name)
        assert len(frame) == 0 and {c: str(t) for c, t in frame.dtypes.items()} == dict(COLUMN_TYPES[name]), name


# --- known_gaps (T7) -------------------------------------------------------

def _rule(**kw) -> cst.GapRule:
    base = dict(liga="liga-2", season=SEASON, tipo="pareja", phase="", group_key="", club="", rival="", match_key="", category="retiro", reason="r", evidence="e")
    return cst.GapRule(**{**base, **kw})


def _quality(*rows: tuple) -> pd.DataFrame:
    """(severity, match_id, check, detail) de Liga 2 2025."""
    return pd.DataFrame([{"liga": "liga-2", "season": SEASON, "severity": s, "match_id": m, "check": c, "detail": d} for s, m, c, d in rows], columns=["liga", "season", "severity", "match_id", "check", "detail"])


def _game(home: str, away: str, group: str = "grupo-1", sheet: bool = True, walkover: bool = False, mid: int = 1) -> dict:
    return {"match_id": mid, "liga": "liga-2", "season": SEASON, "phase": "fase-regional", "group_key": group, "match_key": f"k{mid}", "home_key": home, "away_key": away,
            "has_sheet": sheet, "walkover": walkover}


def _gaps(groups, games, rules=(), quality=None) -> pd.DataFrame:
    frame = cb._typed(pd.DataFrame(games), "matches")
    return cb.build_known_gaps(groups, frame, list(rules), _quality() if quality is None else quality)


def _g(name: str, clubs: tuple[str, ...], legs: int, phase: str = "fase-regional") -> cst.Group:
    return cst.Group("liga-2", SEASON, phase, name, legs, clubs)


def test_ida_y_vuelta_espera_parejas_ordenadas_y_una_rueda_no_ordenadas() -> None:
    two = _gaps([_g("Grupo 1", ("A", "B", "C"), 2)], [_game("a", "b", mid=1), _game("b", "a", mid=2), _game("a", "c", mid=3)])
    missing = {(r.home_key, r.away_key) for r in two.itertuples() if r.kind == "partido_faltante"}
    assert missing == {("c", "a"), ("b", "c"), ("c", "b")}
    one = _gaps([_g("Grupo 1", ("A", "B", "C"), 1)], [_game("b", "a", mid=1), _game("c", "a", mid=2)])
    assert {frozenset((r.home_key, r.away_key)) for r in one.itertuples()} == {frozenset(("b", "c"))}


def test_una_serie_de_ida_y_vuelta_con_un_solo_partido_deja_un_hueco() -> None:
    gaps = _gaps([_g("Semifinal", ("A", "B"), 2, "definiciones")], [{**_game("a", "b"), "phase": "definiciones", "group_key": "semifinal"}])
    assert len(gaps) == 1 and (gaps.iloc[0]["home_key"], gaps.iloc[0]["away_key"]) == ("b", "a") and gaps.iloc[0]["group_key"] == "semifinal"


def test_un_partido_repetido_no_es_hueco() -> None:
    gaps = _gaps([_g("Grupo 1", ("A", "B", "C"), 1)], [_game("a", "b", mid=1), _game("a", "b", mid=2)])
    assert {frozenset((r.home_key, r.away_key)) for r in gaps.itertuples()} == {frozenset(("a", "c")), frozenset(("b", "c"))}


def test_la_regla_mas_especifica_gana_y_por_defecto_es_sin_explicar() -> None:
    groups = [_g("Grupo 1", ("A", "B", "C"), 1)]
    games = [_game("a", "b")]
    by_club = _rule(club="C", category="retiro", reason="se retiró")
    by_pair = _rule(club="C", rival="A", category="descalificacion", reason="descalificado ante A")
    gaps = _gaps(groups, games, [by_club, by_pair]).set_index(["home_key", "away_key"])
    assert gaps.loc[("a", "c"), "category"] == "descalificacion" and gaps.loc[("b", "c"), "category"] == "retiro"
    assert gaps.loc[("b", "c"), "reason"] == "se retiró" and gaps.loc[("b", "c"), "source"] == "e"
    assert list(_gaps(groups, games)["category"]) == ["sin_explicar", "sin_explicar"]
    scoped = _gaps(groups, games, [_rule(club="C", group_key="grupo-9")])        # otra fase o grupo: no aplica
    assert set(scoped["category"]) == {"sin_explicar"}


def test_por_jugar_por_regla_de_grupo() -> None:
    gaps = _gaps([_g("Final", ("A", "B"), 2, "definiciones")], [], [_rule(phase="definiciones", group_key="final", category="por_jugar", reason="se juega después")])
    assert len(gaps) == 2 and set(gaps["category"]) == {"por_jugar"}


def test_hoja_faltante_salvo_walkover_y_la_regla_por_partido_la_explica() -> None:
    groups = [_g("Grupo 1", ("A", "B"), 1)]
    sheetless = _gaps(groups, [_game("a", "b", sheet=False)])
    assert list(sheetless["kind"]) == ["hoja_faltante"] and sheetless.iloc[0]["category"] == "sin_explicar" and sheetless.iloc[0]["match_id"] == 1
    assert _gaps(groups, [_game("a", "b", sheet=False, walkover=True)]).empty
    explained = _gaps(groups, [_game("a", "b", sheet=False)], [_rule(tipo="partido", match_key="k1", category="no_disponible_en_origen", reason="sin hoja")])
    assert explained.iloc[0]["category"] == "no_disponible_en_origen" and explained.iloc[0]["reason"] == "sin hoja"


def test_un_error_de_calidad_es_hueco_y_un_aviso_no() -> None:
    groups = [_g("Grupo 1", ("A", "B"), 1)]
    gaps = _gaps(groups, [_game("a", "b")], quality=_quality(("error", 1, "marcador_distinto", "A: marcador 1, goles listados 0"), ("warn", 1, "dorsal_repetido", "x")))
    assert list(gaps["kind"]) == ["error_calidad"] and gaps.iloc[0]["match_id"] == 1 and "marcador 1" in gaps.iloc[0]["reason"] and gaps.iloc[0]["category"] == "sin_explicar"
    assert gaps.iloc[0]["phase"] == "fase-regional" and gaps.iloc[0]["group_key"] == "grupo-1"


def test_known_gaps_vacio_conserva_dtypes() -> None:
    gaps = _gaps([], [])
    assert gaps.empty and {c: str(t) for c, t in gaps.dtypes.items()} == dict(COLUMN_TYPES["known_gaps"])


def test_el_fixture_completo_da_los_huecos_esperados(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    built = _tables_from(inputs)
    groups = list(cst.load_structure(inputs.support_dir / "competiciones_estructura.csv", inputs.alias_path).groups)
    matches, _ = cb.assign_matches(built, groups, cst.load_match_exceptions(inputs.support_dir / "competiciones_partidos.csv"))
    sources = [cb.load_source(inputs.data_root, liga, SEASON) for liga in ("liga-2", "liga-3")]
    gaps = cb.build_known_gaps(groups, matches, cst.load_gap_rules(inputs.support_dir / "competiciones_huecos.csv", inputs.alias_path), cb.quality_frame(sources, built.uid_to_id))
    counts = gaps.groupby(["kind", "category"]).size().to_dict()
    assert counts == {("partido_faltante", "retiro"): 6, ("partido_faltante", "por_jugar"): 1, ("hoja_faltante", "no_disponible_en_origen"): 1, ("error_calidad", "sin_explicar"): 1}


def test_filas_repetidas_del_quality_report_no_duplican_huecos() -> None:
    groups = [_g("Grupo 1", ("A", "B"), 1)]
    error = ("error", 1, "jugador_fuera_de_alineacion", "gol de X (A)")
    gaps = _gaps(groups, [_game("a", "b")], quality=_quality(error, error, ("error", 1, "fecha", "fecha ilegible")))
    assert list(gaps["reason"].sort_values()) == ["fecha: fecha ilegible", "jugador_fuera_de_alineacion: gol de X (A)"]
    assert (gaps["category"] == "sin_explicar").sum() == 2


# --- desempate de la tabla ---------------------------------------------------

def _standing_order(results: list[tuple[str, str, int, int]]) -> list[str]:
    group = _g("Grupo 1", ("A", "B", "C", "D"), 1)
    games = pd.DataFrame([{**_game(h, a, mid=i + 1), "home_score": gh, "away_score": ga} for i, (h, a, gh, ga) in enumerate(results)])
    frame = cb._typed(games, "matches")
    table = cb.build_structure_tables(frame, [group], pd.DataFrame(columns=cst.ADJUSTMENT_COLUMNS)).standings.sort_values("pos")
    return list(table["club_key"])


def test_el_orden_es_puntos_luego_diferencia_luego_goles_a_favor() -> None:
    # Mismos puntos (3): b tiene mejor diferencia (+3 contra +1) aunque a hizo más goles (7 contra 4): gana b.
    order = _standing_order([("a", "d", 7, 5), ("c", "a", 1, 0), ("b", "d", 4, 0), ("c", "b", 1, 0)])
    assert order.index("b") < order.index("a")
    # Mismos puntos y misma diferencia (+2): gana quien hizo más goles (b, 4 contra 3), aunque a vaya antes por nombre.
    order = _standing_order([("a", "d", 3, 0), ("c", "a", 1, 0), ("b", "d", 4, 1), ("c", "b", 1, 0)])
    assert order.index("b") < order.index("a")
    # Por puntos manda sobre todo lo demás: c gana dos y queda primero.
    assert order[0] == "c"


# --- ids de SofaScore (escudos) ------------------------------------------

def test_attach_team_ids_pone_el_id_y_deja_nulo_al_club_sin_id(tmp_path: Path) -> None:
    teams = cb.build_teams(["Alfa FC", "Beta FC"])
    ids = tmp_path / "competiciones_escudos.csv"
    ids.write_text("club_key,team_id,club,fuente\nalfa-fc,245083,Alfa FC,sofascore\nclub-ajeno,9,Ajeno,sofascore\n", encoding="utf-8")

    out = cb.attach_team_ids(teams, cb.load_club_ids(ids))

    by_key = out.set_index("club_key")["team_id"]
    assert by_key["alfa-fc"] == 245083 and pd.isna(by_key["beta-fc"])
    assert str(out["team_id"].dtype) == "Int64"


def test_load_club_ids_sin_archivo_no_da_ids_y_rechaza_un_id_repetido(tmp_path: Path) -> None:
    assert cb.load_club_ids(tmp_path / "no-existe.csv") == {}
    repetido = tmp_path / "ids.csv"
    repetido.write_text("club_key,team_id\na,1\nb,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        cb.load_club_ids(repetido)


def test_una_filial_comparte_el_id_del_club_principal_solo_si_lo_declara(tmp_path: Path) -> None:
    """Las filiales «B» de clubes de Liga 1 usan el escudo del principal: mismo id, y la fila lo dice en `filial_de`. Sin esa marca, un id repetido sigue siendo un error."""
    ok = tmp_path / "ok.csv"
    ok.write_text("club_key,team_id,club,filial_de\nuniversitario-b,2305,Universitario B,Universitario\nuniversitario,2305,Universitario,\n", encoding="utf-8")
    assert cb.load_club_ids(ok) == {"universitario-b": 2305, "universitario": 2305}

    mal = tmp_path / "mal.csv"
    mal.write_text("club_key,team_id,club,filial_de\nuniversitario-b,2305,Universitario B,\nuniversitario,2305,Universitario,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        cb.load_club_ids(mal)


def test_attach_team_ids_lleva_tambien_el_id_del_escudo_de_una_filial(tmp_path: Path) -> None:
    teams = cb.build_teams(["Alfa FC", "Alfa B"])
    ids = tmp_path / "competiciones_escudos.csv"
    ids.write_text("club_key,team_id,crest_id,club,filial_de\nalfa-fc,10,,Alfa FC,\nalfa-b,99,10,Alfa B,Alfa FC\n", encoding="utf-8")

    out = cb.attach_team_ids(teams, cb.load_club_ids(ids), cb.load_crest_ids(ids)).set_index("club_key")

    assert out.loc["alfa-b", "team_id"] == 99 and out.loc["alfa-b", "crest_id"] == 10
    assert out.loc["alfa-fc", "team_id"] == 10 and pd.isna(out.loc["alfa-fc", "crest_id"])


# --- alineaciones repetidas: se conserva la fila con el dorsal habitual ---------------------------------------------------------------------

def _rows(*items: tuple[int, int | None]) -> pd.DataFrame:
    """(partido, dorsal) del mismo jugador del mismo club."""
    return pd.DataFrame([{"match_id": match, "club_key": "pirata-fc", "player_key": "carrillo leonardo", "dorsal": shirt, "n": index} for index, (match, shirt) in enumerate(items)])


def test_ante_un_duplicado_se_conserva_la_fila_con_el_dorsal_habitual_del_jugador() -> None:
    """Caso real (Pirata 2024): `Carrillo, Leonardo` con el 6 en 14 partidos y, en uno, dos filas: el 3 (que no usa nunca más) y el 6."""
    frame = _rows((1, 6), (2, 6), (3, 6), (4, 3), (4, 6))

    kept, dropped = cb.dedupe_lineups(frame)

    assert dropped == 1 and len(kept) == 4
    assert kept[kept["match_id"] == 4]["dorsal"].tolist() == [6]


def test_sin_historia_de_dorsal_se_conserva_la_primera_fila() -> None:
    frame = _rows((4, 3), (4, 6))

    kept, dropped = cb.dedupe_lineups(frame)

    assert dropped == 1 and kept["dorsal"].tolist() == [3]


def test_sin_duplicados_no_cambia_nada() -> None:
    frame = _rows((1, 6), (2, 6))

    kept, dropped = cb.dedupe_lineups(frame)

    assert dropped == 0 and kept.equals(frame)


# --- W.O. 3-0: un club retirado o descalificado pierde 3-0 los partidos que le faltaban --------------------------------------------------------

def _frame(games: list[dict]) -> pd.DataFrame:
    return cb._typed(pd.DataFrame(games), "matches")


def test_los_partidos_de_un_retirado_se_cuentan_3_0_para_el_rival_y_ya_no_son_hueco() -> None:
    groups = [_g("Grupo 1", ("A", "B", "C"), 2)]
    games = _frame([_game("a", "b", mid=1), _game("b", "a", mid=2)])
    rules = [_rule(club="C", category="retiro")]

    out = cb.add_walkovers(games, groups, rules)

    added = out[out["match_id"].isin(set(out["match_id"]) - {1, 2})]
    scores = {(r.home_key, r.away_key): (r.home_score, r.away_score) for r in added.itertuples()}
    assert scores == {("a", "c"): (3, 0), ("c", "a"): (0, 3), ("b", "c"): (3, 0), ("c", "b"): (0, 3)}
    assert added["walkover"].all() and not added["has_sheet"].any() and added["date"].isna().all()
    assert out["match_id"].is_unique and added["slug"].is_unique and added["match_key"].is_unique and added["slug"].notna().all()
    assert (added["phase"] == "fase-regional").all() and (added["group_key"] == "grupo-1").all()
    gaps = cb.build_known_gaps(groups, out, rules, _quality())
    assert not (gaps["kind"] == "partido_faltante").any()


def test_solo_los_retiros_y_las_descalificaciones_dan_w_o() -> None:
    groups = [_g("Grupo 1", ("A", "B", "C"), 1)]
    games = _frame([_game("a", "b", mid=1)])
    for category in ("no_disponible_en_origen", "por_jugar", "descenso_administrativo"):
        assert len(cb.add_walkovers(games, groups, [_rule(club="C", category=category)])) == 1, category
    assert len(cb.add_walkovers(games, groups, [_rule(club="C", category="descalificacion")])) == 3


def test_si_los_dos_clubes_estan_fuera_no_hay_ganador_y_no_se_inventa_el_partido() -> None:
    groups = [_g("Grupo 1", ("A", "B", "C"), 1)]
    games = _frame([_game("a", "b", mid=1)])
    rules = [_rule(club="B", category="retiro"), _rule(club="C", category="descalificacion")]

    out = cb.add_walkovers(games, groups, rules)

    assert set(zip(out["home_key"], out["away_key"])) == {("a", "b"), ("a", "c")}      # A-C lo gana A; B-C no lo gana nadie


def test_la_regla_por_grupo_manda_y_sin_reglas_no_cambia_nada() -> None:
    groups = [_g("Grupo 1", ("A", "B", "C"), 1), _g("Grupo 2", ("A", "B", "C"), 1)]
    games = _frame([_game("a", "b", mid=1)])
    assert cb.add_walkovers(games, groups, []).equals(games)
    only_g2 = [_rule(club="C", category="retiro", group_key="grupo-2")]
    out = cb.add_walkovers(games, groups, only_g2)
    assert len(out[out["group_key"] == "grupo-2"]) == 2 and set(out[out["group_key"] == "grupo-2"]["away_key"]) == {"c"}   # en el grupo 2 solo A-C y B-C son de C; A-B sigue faltando


# --- ids de jugador (fotos) -----------------------------------------------

IDS_HEADER = "liga,season,club_key,player_key,player,sofascore_player_id,evidence,incidents,confidence"


def _ids_csv(path: Path, *rows: str, bom: bool = True) -> Path:
    """El CSV de ids como lo deja `scripts/ids_jugadores_competiciones.py`: utf-8 con BOM y fines de línea de Windows."""
    text = "\r\n".join([IDS_HEADER, *rows]) + "\r\n"
    path.write_bytes(text.encode("utf-8-sig" if bom else "utf-8"))
    return path


def _only_ids(frame: pd.DataFrame) -> list[tuple]:
    return [(r.liga, int(r.season), r.club_key, r.player_key, int(r.player_id), r.confidence) for r in frame.itertuples()]


def _dtypes(frame: pd.DataFrame) -> dict[str, str]:
    return {name: str(kind) for name, kind in frame.dtypes.items()}


def test_sin_el_csv_de_ids_la_tabla_sale_vacia_con_sus_tipos_y_sin_errores(tmp_path: Path) -> None:
    frame, errors = cb.load_player_ids(tmp_path / "no-existe.csv")
    assert errors == [] and len(frame) == 0 and list(frame.columns) == list(COLUMN_TYPES["player_ids"])
    assert _dtypes(frame) == COLUMN_TYPES["player_ids"]


def test_el_csv_de_ids_se_lee_con_bom_y_fines_de_linea_de_windows(tmp_path: Path) -> None:
    path = _ids_csv(tmp_path / cb.PLAYER_IDS_FILE, "liga-2,2026,alfa-fc,alfa1 jugador,Jugador Alfa1,974117,gol|tarjeta,4,alta", "liga-2,2026,beta-fc,beta2 jugador,Jugador Beta2,2633845,cambio|nombre,4,media")
    frame, errors = cb.load_player_ids(path)
    assert errors == []
    assert _only_ids(frame) == [("liga-2", 2026, "alfa-fc", "alfa1 jugador", 974117, "alta"), ("liga-2", 2026, "beta-fc", "beta2 jugador", 2633845, "media")]
    assert _dtypes(frame) == COLUMN_TYPES["player_ids"]
    sin_bom, _ = cb.load_player_ids(_ids_csv(tmp_path / "sin_bom.csv", "liga-2,2026,alfa-fc,alfa1 jugador,x,5,gol,1,alta", bom=False))
    assert _only_ids(sin_bom) == [("liga-2", 2026, "alfa-fc", "alfa1 jugador", 5, "alta")]   # también sin BOM


@pytest.mark.parametrize("row, fragment", [
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,abc,gol,1,alta", "sofascore_player_id"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,0,gol,1,alta", "sofascore_player_id"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,-7,gol,1,alta", "sofascore_player_id"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,12.5,gol,1,alta", "sofascore_player_id"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,²,gol,1,alta", "sofascore_player_id"),   # «²».isdigit() es True pero int() lo rechaza: no debe reventar la carga
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,٣,gol,1,alta", "sofascore_player_id"),   # dígito arábigo: solo valen los ASCII
    ("liga-2,²,alfa-fc,alfa1 jugador,x,5,gol,1,alta", "season"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,,gol,1,alta", "sofascore_player_id"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,5,gol,1,baja", "confidence"),
    ("liga-2,2026,alfa-fc,alfa1 jugador,x,5,gol,1,", "confidence"),
    ("liga-9,2026,alfa-fc,alfa1 jugador,x,5,gol,1,alta", "liga"),
    ("liga-2,dos mil,alfa-fc,alfa1 jugador,x,5,gol,1,alta", "season"),
    ("liga-2,2026,,alfa1 jugador,x,5,gol,1,alta", "club_key"),
    ("liga-2,2026,alfa-fc,,x,5,gol,1,alta", "player_key"),
])
def test_una_fila_de_ids_invalida_se_deja_fuera_y_se_informa_con_su_linea(tmp_path: Path, row: str, fragment: str) -> None:
    buena = "liga-2,2026,beta-fc,beta2 jugador,x,6,gol,1,alta"
    frame, errors = cb.load_player_ids(_ids_csv(tmp_path / cb.PLAYER_IDS_FILE, row, buena))
    assert _only_ids(frame) == [("liga-2", 2026, "beta-fc", "beta2 jugador", 6, "alta")]    # la buena pasa, la mala no
    assert len(errors) == 1 and fragment in errors[0] and "línea 2" in errors[0] and cb.PLAYER_IDS_FILE in errors[0]


def test_una_clave_repetida_en_el_csv_de_ids_conserva_la_primera_y_es_error(tmp_path: Path) -> None:
    frame, errors = cb.load_player_ids(_ids_csv(
        tmp_path / "ids.csv", "liga-2,2026,alfa-fc,alfa1 jugador,x,5,gol,1,alta", "liga-2,2026,alfa-fc,alfa1 jugador,x,9,gol,1,media", "liga-2,2025,alfa-fc,alfa1 jugador,x,5,gol,1,alta",
    ))
    assert _only_ids(frame) == [("liga-2", 2025, "alfa-fc", "alfa1 jugador", 5, "alta"), ("liga-2", 2026, "alfa-fc", "alfa1 jugador", 5, "alta")]   # el mismo id en dos temporadas es normal
    assert len(errors) == 1 and "repite" in errors[0] and "línea 3" in errors[0]


def test_un_csv_de_ids_sin_las_columnas_del_contrato_es_un_solo_error(tmp_path: Path) -> None:
    path = tmp_path / "ids.csv"
    path.write_text("liga,season,club_key,player_key\nliga-2,2026,a,b\n", encoding="utf-8")
    frame, errors = cb.load_player_ids(path)
    assert len(frame) == 0 and len(errors) == 1 and "sofascore_player_id" in errors[0] and "confidence" in errors[0]


def test_muchas_filas_malas_se_resumen_sin_inundar_el_informe(tmp_path: Path) -> None:
    malas = [f"liga-2,2026,club-{n},jugador {n},x,abc,gol,1,alta" for n in range(40)]
    _, errors = cb.load_player_ids(_ids_csv(tmp_path / "ids.csv", *malas))
    assert 1 < len(errors) <= 8 and "35 más" in errors[-1]


def _lineup(match_id: int, club: str, player: str) -> dict:
    return {"match_id": match_id, "club_key": club, "player_key": player, "played": True, "starter": True}


def test_las_filas_sin_alineacion_en_el_paquete_se_dejan_fuera_y_se_cuentan_por_temporada(tmp_path: Path) -> None:
    ids, _ = cb.load_player_ids(_ids_csv(
        tmp_path / "ids.csv",
        "liga-2,2025,alfa-fc,alfa1 jugador,x,1,gol,1,alta",        # alineado
        "liga-2,2025,alfa-fc,fantasma jugador,x,2,gol,1,alta",      # el club juega, el jugador no figura
        "liga-2,2025,beta-fc,alfa1 jugador,x,3,gol,1,alta",         # el jugador figura, pero en otro club
        "liga-2,2024,alfa-fc,alfa1 jugador,x,4,gol,1,media",        # la temporada que juega esa pareja es otra
        "liga-3,2025,alfa-fc,alfa1 jugador,x,5,gol,1,alta",         # otra liga
        "liga-3,2025,pegaso-fc,pegaso1 jugador,x,6,cambio,1,media",
    ))
    matches = pd.DataFrame({"match_id": [10, 20], "liga": ["liga-2", "liga-3"], "season": [2025, 2025]})
    lineups = pd.DataFrame([_lineup(10, "alfa-fc", "alfa1 jugador"), _lineup(10, "beta-fc", "beta2 jugador"), _lineup(20, "pegaso-fc", "pegaso1 jugador")])

    table, dropped = cb.build_player_ids(ids, lineups, matches)

    assert _only_ids(table) == [("liga-2", 2025, "alfa-fc", "alfa1 jugador", 1, "alta"), ("liga-3", 2025, "pegaso-fc", "pegaso1 jugador", 6, "media")]
    assert dropped == {("liga-2", 2025): 2, ("liga-2", 2024): 1, ("liga-3", 2025): 1}
    assert _dtypes(table) == COLUMN_TYPES["player_ids"]


def test_un_suplente_que_no_jugo_tiene_alineacion_y_conserva_su_id(tmp_path: Path) -> None:
    """«Alineación» es una fila de `lineups` (jugara o no): el id se infirió de la lista de la ficha y la API solo muestra la foto de quien tiene partidos."""
    ids, _ = cb.load_player_ids(_ids_csv(tmp_path / "ids.csv", "liga-2,2025,alfa-fc,alfa4 jugador,x,8,nombre,1,media"))
    matches = pd.DataFrame({"match_id": [10], "liga": ["liga-2"], "season": [2025]})
    banco = pd.DataFrame([{**_lineup(10, "alfa-fc", "alfa4 jugador"), "played": False, "starter": False}])
    table, dropped = cb.build_player_ids(ids, banco, matches)
    assert _only_ids(table) == [("liga-2", 2025, "alfa-fc", "alfa4 jugador", 8, "media")] and dropped == {}


def test_sin_filas_o_sin_alineaciones_la_tabla_sale_vacia_y_tipada() -> None:
    vacia, _ = cb.load_player_ids(Path("no-existe.csv"))
    table, dropped = cb.build_player_ids(vacia, pd.DataFrame(columns=["match_id", "club_key", "player_key"]), pd.DataFrame(columns=["match_id", "liga", "season"]))
    assert len(table) == 0 and dropped == {} and _dtypes(table) == COLUMN_TYPES["player_ids"]


def _write_ids(inputs, *rows: str) -> None:
    _ids_csv(inputs.support_dir / cb.PLAYER_IDS_FILE, *rows)


def _ids_world(tmp_path: Path):
    inputs = make_competition_inputs(tmp_path)
    _write_ids(
        inputs,
        "liga-2,2025,alfa-fc,alfa1 jugador,Jugador Alfa1,1001,gol|tarjeta,4,alta",
        "liga-2,2025,beta-fc,beta2 jugador,Jugador Beta2,1002,cambio|nombre,2,media",
        "liga-2,2025,alfa-fc,fantasma jugador,Fantasma,1003,gol,1,alta",     # no figura en ninguna alineación
        "liga-2,2026,alfa-fc,alfa1 jugador,Jugador Alfa1,1001,gol,1,alta",   # temporada que este paquete no trae
        "liga-3,2025,pegaso-fc,jugador pegaso1,Jugador Pegaso1,1005,gol,1,alta",   # `person_key` ordena las palabras: «jugador pegaso1» y no «pegaso1 jugador»
    )
    return inputs, {"liga-2": (SEASON,), "liga-3": (SEASON,)}


def test_el_ensamblado_trae_los_ids_con_alineacion_y_avisa_de_los_que_deja_fuera(tmp_path: Path) -> None:
    inputs, seasons = _ids_world(tmp_path)
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons=seasons)

    assert _only_ids(assembly.tables["player_ids"]) == [
        ("liga-2", 2025, "alfa-fc", "alfa1 jugador", 1001, "alta"), ("liga-2", 2025, "beta-fc", "beta2 jugador", 1002, "media"), ("liga-3", 2025, "pegaso-fc", "jugador pegaso1", 1005, "alta"),
    ]
    assert not any("ids de jugador" in p for p in assembly.problems)   # dejar filas fuera es un aviso, no un error
    assert sorted(w for w in assembly.warnings if "ids de jugador" in w) == [
        "Liga 2 2025: ids de jugador sin alineación en el paquete, dejados fuera: 1 (competiciones_jugadores_ids.csv)",
        "Liga 2 2026: ids de jugador sin alineación en el paquete, dejados fuera: 1 (competiciones_jugadores_ids.csv)",
    ]
    assert cb.PLAYER_IDS_FILE in assembly.inputs and cb.PLAYER_IDS_FILE in cb.SUPPORT_FILES   # el digest del CSV queda en el manifiesto


def test_el_ensamblado_sin_el_csv_de_ids_trae_la_tabla_vacia_y_ningun_aviso_de_ids(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons={"liga-2": (SEASON,), "liga-3": (SEASON,)})
    table = assembly.tables["player_ids"]
    assert len(table) == 0 and _dtypes(table) == COLUMN_TYPES["player_ids"]
    assert not any("ids de jugador" in w for w in assembly.warnings + assembly.problems) and cb.PLAYER_IDS_FILE not in assembly.inputs


def test_un_csv_de_ids_con_una_fila_mala_es_un_problema_del_ensamblado(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    _write_ids(inputs, "liga-2,2025,alfa-fc,alfa1 jugador,x,0,gol,1,alta")
    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons={"liga-2": (SEASON,), "liga-3": (SEASON,)})
    assert any("sofascore_player_id" in p for p in assembly.problems) and len(assembly.tables["player_ids"]) == 0


def test_el_release_con_ids_valida_se_escribe_con_la_tabla_y_cuenta_sus_filas(tmp_path: Path) -> None:
    inputs, seasons = _ids_world(tmp_path)
    out = tmp_path / "out"
    release = cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons=seasons, release_id="r1", draft=True)   # borrador: el hueco sin explicar del fixture no es de este caso

    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.7.0" and manifest["tables"]["player_ids"] == 3
    assert sum("ids de jugador" in w for w in manifest["warnings"]) == 2 and cb.PLAYER_IDS_FILE in manifest["inputs"]
    assert cv.check_competitions(release, strict=False).errors == []
    assert _only_ids(pd.read_parquet(release / "player_ids.parquet"))[0] == ("liga-2", 2025, "alfa-fc", "alfa1 jugador", 1001, "alta")


def test_el_release_sin_ids_es_valido_y_la_tabla_va_vacia(tmp_path: Path) -> None:
    inputs = make_competition_inputs(tmp_path)
    out = tmp_path / "out"
    release = cb.build_competitions_bundle(inputs.data_root, inputs.support_dir, out, seasons={"liga-2": (SEASON,), "liga-3": (SEASON,)}, release_id="r1", draft=True)
    assert json.loads((release / "manifest.json").read_text(encoding="utf-8"))["tables"]["player_ids"] == 0
    assert len(pd.read_parquet(release / "player_ids.parquet")) == 0 and cv.check_competitions(release, strict=False).errors == []
