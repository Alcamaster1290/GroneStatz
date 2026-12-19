from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES
from gronestats.web_bundle.validate import validate_bundle


def _write_minimal_bundle(path: Path, *, schema_version: str = SCHEMA_VERSION) -> None:
    """Un bundle con todas las tablas del esquema y una fila cada una."""
    path.mkdir(parents=True, exist_ok=True)
    for index, (name, spec) in enumerate(TABLES.items()):
        pd.DataFrame([{column: index for column in spec.columns}]).to_parquet(path / f"{name}.parquet", index=False)
    (path / "manifest.json").write_text(json.dumps({"schema_version": schema_version, "release_id": "test"}), encoding="utf-8")


def test_a_complete_bundle_has_no_errors(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path)

    assert validate_bundle(tmp_path) == []


def test_a_missing_table_is_reported_by_name(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path)
    (tmp_path / "standings.parquet").unlink()

    errors = validate_bundle(tmp_path)

    assert any("standings" in error and "falta" in error for error in errors)


def test_a_missing_column_is_reported_with_table_and_column(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path)
    matches = pd.read_parquet(tmp_path / "matches.parquet").drop(columns=["estadio"])
    matches.to_parquet(tmp_path / "matches.parquet", index=False)

    errors = validate_bundle(tmp_path)

    assert any("matches" in error and "estadio" in error for error in errors)


def test_a_duplicated_key_is_reported(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path)
    matches = pd.read_parquet(tmp_path / "matches.parquet")
    pd.concat([matches, matches], ignore_index=True).to_parquet(tmp_path / "matches.parquet", index=False)

    errors = validate_bundle(tmp_path)

    assert any("matches" in error and "clave" in error for error in errors)


def test_another_major_schema_version_is_rejected(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path, schema_version="2.0.0")

    errors = validate_bundle(tmp_path)

    assert any("schema_version" in error for error in errors)


def test_a_missing_manifest_is_reported(tmp_path: Path) -> None:
    _write_minimal_bundle(tmp_path)
    (tmp_path / "manifest.json").unlink()

    assert any("manifest" in error for error in validate_bundle(tmp_path))


# --- constructor del bundle, sobre entradas sintéticas ------------------------------------------------------------------

import pytest

from gronestats.analysis.match_forecast import COLUMNS as FORECAST_COLUMNS
from gronestats.web_bundle.build import build_web_bundle, match_forecast_errors
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture()
def built(tmp_path: Path):
    inputs = make_web_inputs(tmp_path / "inputs")
    out = tmp_path / "web"
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    return inputs, out, release


def _table(release: Path, name: str) -> pd.DataFrame:
    return pd.read_parquet(release / f"{name}.parquet")


def test_the_built_release_passes_the_schema_and_current_points_to_it(built) -> None:
    _, out, release = built

    assert validate_bundle(release) == []
    assert validate_bundle(out / "current") == []
    assert json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == release.name


def test_matches_only_keep_the_two_short_tournaments_with_a_parsed_date(built) -> None:
    _, _, release = built
    matches = _table(release, "matches")

    assert set(matches["tournament"]) == {"Apertura", "Clausura"}
    assert set(matches["season"]) == set(SEASONS)
    assert matches["date"].notna().all() and str(matches["date"].dtype).startswith("datetime64")


def test_the_venue_corrections_of_the_reference_folder_replace_the_venue_of_those_matches(tmp_path: Path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")
    pd.DataFrame(
        [
            {"season": 2026, "match_id": 2026010, "home": "Alfa", "away": "Beta", "estadio_fuente": "Estadio Alfa", "ciudad_fuente": "Ciudad Alfa", "estadio": "Estadio Beta", "ciudad": "Ciudad Beta", "regla": "prueba"},
            {"season": 2026, "match_id": 2026011, "home": "Gama", "away": "Delta", "estadio_fuente": "Estadio Gama", "ciudad_fuente": "Ciudad Gama", "estadio": None, "ciudad": None, "regla": "sin dato"},
        ]
    ).to_csv(inputs.analytics_dir / "correcciones_sede.csv", index=False, encoding="utf-8-sig")
    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "web", seasons=SEASONS, images_dir=inputs.images_dir)
    matches = _table(release, "matches").set_index("match_id")

    assert (matches.loc[2026010, "estadio"], matches.loc[2026010, "ciudad"]) == ("Estadio Beta", "Ciudad Beta")
    assert pd.isna(matches.loc[2026011, "estadio"]) and pd.isna(matches.loc[2026011, "ciudad"])
    assert matches.loc[2026020, "estadio"] == "Estadio Alfa" and matches.loc[2025010, "estadio"] == "Estadio Alfa"  # el resto no cambia
    assert validate_bundle(release) == []


def test_team_level_is_completed_from_the_reference_even_if_a_season_lacks_it(built) -> None:
    _, _, release = built
    teams = _table(release, "teams").set_index("team_id")

    assert teams.loc[3, "level"] == "Promedio"  # 2025 no lo trae, 2026 sí
    assert teams.loc[4, "level"] == "Descenso"  # ninguna temporada lo trae: sale de la referencia
    assert teams["level"].notna().all()


def _write_colors_workbook(inputs, rows: list[tuple[int, object]]) -> None:
    folder = inputs.data_dir.parent / "master_data"
    folder.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(folder / "BD Alkagrone 2025.xlsx") as writer:
        pd.DataFrame({"ID_Equipo": [team for team, _ in rows], "Nombre_Corto": ["x"] * len(rows), "Color": [color for _, color in rows]}).to_excel(writer, sheet_name="Equipos", index=False)


def test_the_team_color_comes_from_the_base_excel_over_the_seasons_and_fills_the_clubs_that_had_none(tmp_path: Path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")
    _write_colors_workbook(inputs, [(1, "#123456"), (4, "#ABCDEF"), (99, "#ffffff")])  # 1 y 4 existen; 99 no es de ningún club del bundle

    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "web", seasons=SEASONS, images_dir=inputs.images_dir)
    teams = _table(release, "teams").set_index("team_id")

    assert teams.loc[1, "color"] == "#123456"  # el Excel gana a lo que traía la temporada (#112548)
    assert teams.loc[4, "color"] == "#abcdef"  # en minúsculas, como el resto
    assert teams.loc[2, "color"] == "#aa0000" and teams.loc[3, "color"] == "#007a33"  # los que el Excel no menciona conservan el de la temporada
    assert 99 not in teams.index  # el Excel no inventa clubes


def test_a_value_of_the_excel_that_is_not_a_hex_color_is_ignored(tmp_path: Path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")
    _write_colors_workbook(inputs, [(1, "rojo"), (2, None), (3, "#12345")])

    release = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "web", seasons=SEASONS, images_dir=inputs.images_dir)
    teams = _table(release, "teams").set_index("team_id")

    assert teams.loc[1, "color"] == "#112548" and teams.loc[2, "color"] == "#aa0000" and teams.loc[3, "color"] == "#007a33"


def test_players_carry_the_photo_file_only_when_it_exists(built) -> None:
    _, _, release = built
    players = _table(release, "players").set_index("player_id")

    assert players.loc[11, "photo"] == "11.png"
    assert pd.isna(players.loc[12, "photo"])


def test_standings_are_built_per_round_and_the_last_one_matches_the_matches(built) -> None:
    inputs, _, release = built
    standings = _table(release, "standings")
    matches = _table(release, "matches")
    final = standings[(standings["season"] == 2025) & (standings["tournament"] == "Clausura") & (standings["round_number"] == 3)].set_index("team_id")
    clausura = matches[(matches["season"] == 2025) & (matches["tournament"] == "Clausura")]

    points = {team: 0 for team in (1, 2, 3, 4)}
    for row in clausura.itertuples():
        for team, scored, conceded in ((row.home_id, row.home_score, row.away_score), (row.away_id, row.away_score, row.home_score)):
            points[team] += 3 if scored > conceded else 1 if scored == conceded else 0
    assert {team: int(final.loc[team, "pts"]) for team in points} == points
    assert sorted(final["pos"]) == [1, 2, 3, 4]
    first_round = standings[(standings["season"] == 2025) & (standings["tournament"] == "Clausura") & (standings["round_number"] == 1)]
    assert first_round["pj"].max() == 1  # tras la fecha 1 nadie jugó más de un partido


def test_official_adjustments_apply_only_to_the_last_round_and_the_accumulated_table_exists(built) -> None:
    _, _, release = built
    standings = _table(release, "standings")
    apertura = standings[(standings["season"] == 2026) & (standings["tournament"] == "Apertura") & (standings["team_id"] == 4)].set_index("round_number")
    accumulated = standings[(standings["season"] == 2026) & (standings["tournament"] == "Acumulada")]

    matches = _table(release, "matches")

    def match_points(up_to_round: int) -> int:
        played = matches[(matches["season"] == 2026) & (matches["tournament"] == "Apertura") & (matches["round_number"] <= up_to_round) & matches["home_score"].notna()]
        total = 0
        for row in played.itertuples():
            if 4 not in (row.home_id, row.away_id):
                continue
            scored, conceded = (row.home_score, row.away_score) if row.home_id == 4 else (row.away_score, row.home_score)
            total += 3 if scored > conceded else 1 if scored == conceded else 0
        return total

    assert apertura.loc[2, "pts"] == match_points(2)  # la sanción de -3 no se aplica a las fechas intermedias
    assert apertura.loc[3, "pts"] == match_points(3) - 3  # sí a la última
    assert len(accumulated) == 4 and (accumulated["round_number"] == 0).all()


def test_shots_carry_the_xg_and_the_lineups_keep_both_flags(built) -> None:
    _, _, release = built
    shots = _table(release, "shot_events")
    lineups = _table(release, "lineups")

    assert shots["xg"].notna().all() and (shots["xg"] > 0).all()
    assert {"minute", "x", "y", "is_goal"} <= set(shots.columns)
    assert {"consistent", "defenders_ok"} <= set(lineups.columns)
    assert (~lineups["defenders_ok"]).sum() == 1


def test_coverage_counts_expected_matches_without_annulled_or_postponed_ones(built) -> None:
    inputs, _, release = built
    coverage = _table(release, "data_coverage").set_index(["season", "kind"])

    assert coverage.loc[(2025, "detail"), "expected"] == len(inputs.played[2025])
    assert coverage.loc[(2025, "detail"), "missing"] == 0
    assert coverage.loc[(2025, "momentum"), "present"] < coverage.loc[(2025, "momentum"), "expected"]
    assert (coverage["expected"] - coverage["present"] == coverage["missing"]).all()


def test_coverage_classifies_every_gap_with_the_scrape_ledger(built) -> None:
    _, _, release = built
    coverage = _table(release, "data_coverage").set_index(["season", "kind"])
    momentum = coverage.loc[(2025, "momentum")]

    # de los 5 momentum que faltan: uno dio 404, uno error, uno bloqueo y dos nunca se pidieron
    assert (momentum["missing_from_source"], momentum["failed"], momentum["blocked"], momentum["pending"]) == (1, 1, 1, 2)
    assert momentum["missing"] == 5
    states = coverage["missing_from_source"] + coverage["pending"] + coverage["failed"] + coverage["blocked"]
    assert (states == coverage["missing"]).all()  # cada hueco cae en un solo estado
    assert coverage.loc[(2026, "heatmaps"), "pending"] == coverage.loc[(2026, "heatmaps"), "missing"]  # sin registro: nunca se pidió


def test_team_cards_come_from_the_all_period_team_stats_and_omitted_reds_are_zero(built) -> None:
    inputs, _, release = built
    cards = _table(release, "team_cards")
    first = inputs.played[2025][0]
    second = inputs.played[2025][1]
    first_rows = cards[cards["match_id"] == first].set_index("team_id")

    assert first_rows.loc[1, "yellow"] == 2 and first_rows.loc[2, "yellow"] == 1  # el periodo 1ST no se suma
    assert first_rows.loc[1, "red"] == 1 and first_rows.loc[2, "red"] == 0
    assert cards[cards["match_id"] == second]["red"].tolist() == [0, 0]  # la roja se omite cuando no la hay
    assert len(cards[cards["season"] == 2025]) == 6  # 3 partidos con estadísticas de equipo; los demás no tienen fila (no se inventan ceros)


def test_manifest_lists_the_schema_version_tables_and_models(built) -> None:
    _, out, release = built
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["tables"]["matches"] == len(_table(release, "matches"))
    assert {"xg", "elo"} <= set(manifest["models"])
    assert manifest["data_as_of"] and manifest["built_at"]
    assert _table(release, "model_runs")["model"].tolist().count("xg") == 1


def test_a_second_build_keeps_the_release_log_and_replaces_current(tmp_path: Path) -> None:
    inputs = make_web_inputs(tmp_path / "inputs")
    out = tmp_path / "web"
    first = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir, release_id="20260101_000001")
    second = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir, release_id="20260101_000002")

    log = pd.read_parquet(out / "current" / "release_log.parquet")
    assert log["release_id"].tolist() == [first.name, second.name]
    assert json.loads((out / "current" / "manifest.json").read_text(encoding="utf-8"))["release_id"] == second.name


def test_stats_that_sofascore_omits_for_players_who_played_become_zero_but_cards_stay_missing(built) -> None:
    _, _, release = built
    player_match = _table(release, "player_match")
    played = player_match[player_match["minutesplayed"] > 0]

    assert played[["goals", "assists", "saves"]].notna().all().all()  # un nulo de quien jugó es un cero omitido
    assert player_match["yellowcards"].isna().all() and player_match["redcards"].isna().all()  # las tarjetas no se inventan


def test_team_stat_values_fill_omitted_zeros_only_in_matches_with_detail_and_keep_totals(built) -> None:
    inputs, _, release = built
    values = _table(release, "team_stat_values")
    season = values[values["season"] == 2025]
    played = inputs.played[2025]
    first, fourth = played[0], played[3]

    def get(key: str, match_id: int) -> dict[int, float]:
        rows = season[(season["key"] == key) & (season["match_id"] == match_id)]
        return dict(zip(rows["team_id"], rows["value"]))

    assert get("passes", first) == {1: 400, 2: 300}
    assert get("redCards", first) == {1: 1, 2: 0} and get("redCards", played[1]) == {3: 0, 4: 0}  # la roja se omite cuando no hubo ninguna: 0 en los partidos con estadísticas
    assert season[season["key"] == "redCards"]["match_id"].nunique() == 3  # el cuarto partido no trae estadísticas de equipo: sin filas, no ceros
    assert season[season["match_id"] == fourth]["key"].tolist() == ["xgOwn"] * 2  # solo el xG propio, que sale de los tiros
    assert "hitWoodwork" not in set(season["key"])  # una clave que la temporada no registró no existe, no vale 0
    aerial = season[(season["key"] == "aerialDuelsPercentage") & (season["match_id"] == first)].set_index("team_id")
    assert (aerial.loc[1, "value"], aerial.loc[1, "total"], aerial.loc[2, "value"]) == (6, 22, 16)  # aciertos e intentos
    assert season[(season["key"] == "passes")]["total"].isna().all()
    assert (season.groupby(["match_id", "team_id", "key"]).size() == 1).all()


def test_the_own_xg_is_the_sum_of_the_team_shots_and_matches_team_match_stats(built) -> None:
    _, _, release = built
    values = _table(release, "team_stat_values")
    own = values[values["key"] == "xgOwn"].set_index(["season", "match_id", "team_id"])["value"]
    stats = _table(release, "team_match_stats").set_index(["season", "match_id", "team_id"])["xg"]

    assert len(own) == len(_table(release, "shot_events").groupby(["season", "match_id", "team_id"]))
    assert own.loc[stats.index].tolist() == pytest.approx(stats.tolist())


def test_a_match_without_detail_keeps_missing_data_instead_of_zeros(tmp_path: Path) -> None:
    from gronestats.web_bundle.build import build_team_stat_values

    folder = tmp_path / "2026" / "dashboard" / "current"
    folder.mkdir(parents=True)
    rows = []
    for match_id in range(1, 10):  # 1-8 con detalle (hay «passes»); el 9 solo trae lo básico
        rows += [{"MATCH_ID": match_id, "KEY": "cornerKicks", "PERIOD": "ALL", "HOMEVALUE": 4.0, "AWAYVALUE": 2.0}]
        if match_id < 9:
            rows += [{"MATCH_ID": match_id, "KEY": "passes", "PERIOD": "ALL", "HOMEVALUE": 400.0, "AWAYVALUE": 300.0}]
    rows += [{"MATCH_ID": match_id, "KEY": "interceptionWon", "PERIOD": "ALL", "HOMEVALUE": 5.0, "AWAYVALUE": 6.0} for match_id in (1, 2)]  # 2 de 8 con detalle (25 %): la temporada la registra
    rows += [{"MATCH_ID": 1, "KEY": "punches", "PERIOD": "ALL", "HOMEVALUE": 1.0, "AWAYVALUE": 0.0}]  # 1 de 8 (12,5 %): por debajo del mínimo, no se considera registrada
    rows += [{"MATCH_ID": 1, "KEY": "penaltySaves", "PERIOD": "ALL", "HOMEVALUE": 1.0, "AWAYVALUE": 0.0}]  # también 1 de 8, pero es un evento raro: basta una vez
    frame = pd.DataFrame(rows).assign(HOMETOTAL=float("nan"), AWAYTOTAL=float("nan"))
    frame.to_parquet(folder / "team_stats.parquet", index=False)
    matches = pd.DataFrame({"match_id": range(1, 10), "home_id": 1, "away_id": 2})
    shots = pd.DataFrame(columns=["season", "match_id", "team_id", "xg"])

    result = build_team_stat_values(tmp_path, [2026], matches, shots)

    def column(key: str) -> pd.Series:
        return result[result["key"] == key].set_index(["match_id", "team_id"])["value"]

    interceptions = column("interceptionWon")
    assert interceptions.loc[(1, 1)] == 5 and interceptions.loc[(3, 1)] == 0 and interceptions.loc[(8, 2)] == 0  # omitidas en partidos con detalle: 0
    assert 9 not in set(interceptions.reset_index()["match_id"])  # el partido 9 no tiene detalle: no hay dato
    assert set(result[result["match_id"] == 9]["key"]) == {"cornerKicks"}
    assert len(column("punches")) == 2  # poco registrada: solo el partido donde apareció (ambos equipos), sin ceros inventados
    assert len(column("penaltySaves")) == 16 and column("penaltySaves").loc[(5, 1)] == 0  # evento raro: 0 en los 8 partidos con detalle


def test_player_season_totals_agree_with_player_match_and_shots_and_leave_unrecorded_stats_null(built) -> None:
    _, _, release = built
    season = _table(release, "player_season")
    player_match = _table(release, "player_match")
    shots = _table(release, "shot_events")
    rows = season[season["season"] == 2026].set_index("player_id")
    match_rows = player_match[(player_match["season"] == 2026) & (player_match["player_id"] == 11)]

    assert list(season.columns) == list(TABLES["player_season"].columns)
    assert len(rows) == 8 and set(rows["role"]) == {"F"}
    assert rows.loc[11, "minutes"] == match_rows["minutesplayed"].sum() and rows.loc[11, "matches"] == len(match_rows)
    assert rows.loc[11, "goals"] == match_rows["goals"].sum() and rows.loc[11, "goals_timed"] == rows.loc[11, "goals"]
    player_shots = shots[(shots["season"] == 2026) & (shots["player_id"] == 11)]
    assert rows.loc[11, "shots"] == len(player_shots) and rows.loc[11, "xg"] == pytest.approx(player_shots["xg"].sum())
    assert rows.loc[11, "key_passes"] == 1 * rows.loc[11, "matches"]  # el equipo 1 aporta un pase clave por partido
    assert rows.loc[12, "key_passes"] == 0  # el suplente trae detalle (toques) y no trae la clave: un cero omitido
    assert rows.loc[11, "age"] == pytest.approx(25.5, abs=0.1) and rows.loc[12, "age"] == pytest.approx(24.5, abs=0.1) and rows.loc[11, "height"] == 176
    assert season[["tackles", "xa", "saves", "goals_conceded"]].isna().all().all()  # la fuente no trae esas columnas: dato ausente, no ceros


def test_percentiles_compare_only_players_with_enough_minutes_in_their_role_and_season(built) -> None:
    _, _, release = built
    percentiles = _table(release, "player_percentiles")
    mine = percentiles[(percentiles["season"] == 2026) & (percentiles["metric"] == "key_passes_p90")].set_index("player_id")

    assert sorted(mine.index) == [11, 21, 31, 41]  # los suplentes juegan 20 minutos por partido: no llegan a los 450
    assert mine["pool"].eq(4).all() and mine["role"].eq("F").all()
    assert mine.loc[41, "value"] == pytest.approx(4.0) and mine.loc[41, "percentile"] == 87.5 and mine.loc[11, "percentile"] == 12.5
    assert not percentiles["metric"].isin(["tackles_p90", "xa_p90"]).any()  # esas métricas no se registraron


def test_similar_players_never_include_the_player_and_come_from_the_same_pool(built) -> None:
    _, _, release = built
    similarity = _table(release, "player_similarity")
    first = similarity[(similarity["season"] == 2026) & (similarity["player_id"] == 11)].sort_values("rank")

    assert first["rank"].tolist() == [1, 2, 3]  # el grupo tiene cuatro jugadores: tres vecinos
    assert set(first["neighbor_id"]) == {21, 31, 41} and first["similarity"].between(0, 100).all()
    assert not (similarity["player_id"] == similarity["neighbor_id"]).any()


def test_team_match_stats_use_the_all_period_drop_repeated_groups_and_add_the_own_xg(built) -> None:
    inputs, _, release = built
    stats = _table(release, "team_match_stats")
    shots = _table(release, "shot_events")
    first = inputs.played[2025][0]
    rows = stats[stats["match_id"] == first].set_index("team_id")  # partido 1 contra 2: local el equipo 1

    assert (rows.loc[1, "possession"], rows.loc[2, "possession"]) == (60, 40)  # el periodo 1ST (50-50) no cuenta
    assert (rows.loc[1, "shots"], rows.loc[2, "shots"]) == (10, 8)  # la clave viene repetida en dos grupos: una sola fila por equipo
    assert (rows.loc[1, "shots_on_target"], rows.loc[1, "corners"], rows.loc[2, "saves"]) == (4, 5, 2)
    own = shots[(shots["match_id"] == first) & (shots["team_id"] == 1)]["xg"].sum()
    assert rows.loc[1, "xg"] == pytest.approx(own)  # xG propio: suma de los tiros del equipo en el partido
    assert len(stats[stats["season"] == 2025]) == 6  # 3 partidos con estadísticas de equipo y dos filas cada uno
    assert stats["possession"].notna().all()


def test_match_momentum_drops_invalid_minutes_averages_repeated_ones_and_keeps_the_decimal_stoppage_blocks(built) -> None:
    inputs, _, release = built
    momentum = _table(release, "match_momentum")
    first = momentum[(momentum["season"] == 2025) & (momentum["match_id"] == inputs.played[2025][0])].set_index("minute")["value"]

    assert first.to_dict() == {1.0: 5, 2.0: -4, 45.5: 4}  # el minuto -14 no se publica y el 2 repetido (-3 y -5) queda en su promedio
    assert momentum["minute"].dtype == "float64" and (momentum["minute"] >= 0).all()
    assert momentum.groupby(["season", "match_id"])["minute"].apply(lambda minutes: minutes.is_unique).all()
    assert set(momentum["match_id"]) == {match_id for season in SEASONS for match_id in inputs.played[season][::2]}  # los partidos sin impulso no tienen filas


def test_average_positions_keep_starters_and_subs_without_coordinates_gaps_or_repeats(built) -> None:
    inputs, _, release = built
    positions = _table(release, "average_positions")
    first = positions[(positions["season"] == 2025) & (positions["match_id"] == inputs.played[2025][0])]
    teams = _table(release, "matches").set_index("match_id").loc[inputs.played[2025][0], ["home_id", "away_id"]]
    home = int(teams["home_id"])
    starter = first[first["player_id"] == home * 10 + 1].iloc[0]

    assert 999 not in set(positions["player_id"])  # sin coordenadas no hay punto que dibujar
    assert len(first) == 4 and set(first["team_id"]) == {home, int(teams["away_id"])} and first["is_starter"].tolist().count(True) == 2
    assert (starter["average_x"], starter["points_count"]) == (50.0 + home, 40)  # el repetido (3 toques) no desplaza al de más toques
    assert positions["is_starter"].dtype.name == "boolean"
    assert positions.duplicated(["season", "match_id", "player_id"]).sum() == 0


def test_title_odds_cover_each_tournament_and_the_accumulated_table_and_every_round_adds_up_to_one(built) -> None:
    _, _, release = built
    odds = _table(release, "title_odds")

    assert set(odds["tournament"]) == {"Apertura", "Clausura", "Acumulada"} and set(odds["season"]) == {2025, 2026}
    assert odds.groupby(["season", "tournament", "round"])["p_title"].sum().tolist() == pytest.approx([1.0] * odds.groupby(["season", "tournament", "round"]).ngroups)
    rounds = odds.groupby(["season", "tournament"])["round"].agg(["min", "max"]).to_dict("index")
    assert rounds[(2026, "Apertura")] == {"min": 0, "max": 3} and rounds[(2026, "Acumulada")] == {"min": 0, "max": 6}  # la acumulada cuenta las fechas del Apertura y las del Clausura
    assert odds["round"].dtype.name == "Int64" and (odds["p_title"].between(0, 1)).all()


def test_title_odds_points_of_the_last_round_include_the_sanction_and_match_the_official_table(built) -> None:
    _, _, release = built
    odds, standings = _table(release, "title_odds"), _table(release, "standings")
    final = odds[(odds["season"] == 2026) & (odds["tournament"] == "Apertura") & (odds["round"] == 3)].set_index("team_id")["points"]
    official = standings[(standings["season"] == 2026) & (standings["tournament"] == "Apertura") & (standings["round_number"] == 3)].set_index("team_id")["pts"]

    assert final.to_dict() == official.to_dict()  # la sanción de -3 del equipo 4 se ve en la última fecha, igual que en la tabla oficial


def test_the_manifest_counts_the_title_odds_rows(built) -> None:
    _, _, release = built
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))

    assert manifest["tables"]["title_odds"] == len(_table(release, "title_odds")) > 0


def test_player_pairs_are_teammates_in_both_directions_with_a_career_row(built) -> None:
    _, _, release = built
    pairs = _table(release, "player_pairs")
    players = _table(release, "player_match").drop_duplicates(["season", "player_id"]).set_index(["season", "player_id"])["team_id"]

    assert not pairs.empty and not pairs.duplicated(["season", "player_id", "mate_id"]).any()
    assert {0, 2025, 2026} <= set(pairs["season"])  # 0 es la carrera
    seasonal = pairs[pairs["season"] != 0]
    assert all(players[(season, player)] == players[(season, mate)] for season, player, mate in zip(seasonal["season"], seasonal["player_id"], seasonal["mate_id"]))  # nunca de equipos distintos
    mirror = pairs.merge(pairs, left_on=["season", "player_id", "mate_id"], right_on=["season", "mate_id", "player_id"], suffixes=("", "_r"))
    assert len(mirror) == len(pairs) and (mirror["n_with"] == mirror["n_with_r"]).all()  # cada pareja existe en las dos direcciones, con los mismos partidos
    assert pairs["share_of_player"].dropna().between(0, 1).all() and pairs["heat_overlap"].dropna().between(0, 1).all()


# --- predicción previa por partido (match_forecast, 2026-12-19) ---


def test_match_forecast_has_a_row_for_every_played_match_that_counts_and_its_probabilities_add_up(built) -> None:
    _, _, release = built
    forecast, matches = _table(release, "match_forecast"), _table(release, "matches")
    played = matches[matches["home_score"].notna() & matches["away_score"].notna() & (matches["status"].fillna("") != "annulled")]
    annulled = matches[matches["status"].fillna("") == "annulled"]

    assert list(forecast.columns) == FORECAST_COLUMNS and not forecast.empty
    assert set(played["match_id"]) <= set(forecast["match_id"]) and not set(annulled["match_id"]) & set(forecast["match_id"])
    assert (forecast[["p_home", "p_draw", "p_away"]].sum(axis=1) - 1).abs().max() < 1e-9
    assert forecast[["p_title_home_before", "p_title_away_before"]].stack().between(0, 1).all()
    assert forecast.loc[forecast["match_id"].isin(played["match_id"]), ["p_title_home_after", "p_title_away_after"]].notna().all().all()
    assert match_forecast_errors(forecast, matches) == []
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["tables"]["match_forecast"] == len(forecast)


def test_two_builds_of_the_same_data_give_the_same_forecast(built, tmp_path: Path) -> None:
    inputs, _, release = built
    again = build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, tmp_path / "web2", seasons=SEASONS, images_dir=inputs.images_dir)

    pd.testing.assert_frame_equal(_table(release, "match_forecast"), _table(again, "match_forecast"))


def test_the_forecast_check_names_the_played_match_without_a_row_and_the_rows_that_do_not_add_up(built) -> None:
    _, _, release = built
    forecast, matches = _table(release, "match_forecast"), _table(release, "matches")
    played = matches[matches["home_score"].notna() & matches["away_score"].notna() & (matches["status"].fillna("") != "annulled")]
    missing = int(played["match_id"].iloc[0])
    broken = forecast[forecast["match_id"] != missing].copy()
    broken.loc[broken.index[0], "p_draw"] += 0.2
    broken.loc[broken.index[1], "p_title_home_before"] = 1.5

    errors = match_forecast_errors(broken, matches)

    assert any(str(missing) in error and "sin fila" in error for error in errors)
    assert any("1X2" in error for error in errors) and any("título" in error for error in errors)
