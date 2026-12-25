"""Simulación de pretemporada (``analysis/preseason.py``) con clubes y partidos inventados: fuerza, ascendidos, plantilla, simulación sin calendario, ajuste y reglas del paquete."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gronestats.analysis import preseason as ps
from gronestats.analysis.title_race import EloParams
from gronestats.web_bundle.validate import validate_bundle

PARAMS = EloParams(k=20, home=70, altitude=60, regression=0.0, draw_max=0.32, initial=1450)


def _match(season: int, day: str, match_id: int, home, away, hs: int, as_: int, *, tour: str = "Apertura", awarded: bool = False) -> dict:
    return {"season": season, "tour": tour, "date": pd.Timestamp(day), "match_id": match_id, "home_id": home, "away_id": away, "home_score": hs, "away_score": as_,
            "awarded": awarded, "altitude_edge": 0.0}


def _seasons(rows: list[tuple[str, int, str]]) -> pd.DataFrame:
    return pd.DataFrame([{"liga": liga, "season": season, "club_id": club, "club_key": None, "team_id": int(club) if club.isdigit() else None, "name": f"Club {club}", "n_matches": 10}
                         for liga, season, club in rows])


# --- fuerza de pretemporada ---------------------------------------------------------------------------------------------------------------------------------------


def test_cada_origen_tiene_su_formula_de_fuerza() -> None:
    clubs = [
        ps.Club("a", 1, "liga-1", 100.0, 30, None), ps.Club("b", 2, "liga-1", -100.0, 10, None),
        ps.Club("c", 3, "liga-2", 80.0, 20, None), ps.Club("d", None, "sin-historia", 0.0, 0, None),
    ]
    params = ps.PreseasonParams(regression=0.2, history_k=10, promoted_offset=-90, promoted_gamma=0.5)
    ratings = ps.preseason_ratings(clubs, params)
    assert ratings[0] == pytest.approx(1500 + 0.8 * 30 / 40 * 100)  # vuelve a la media entre temporadas y por tener poca historia
    assert ratings[1] == pytest.approx(1500 - 0.8 * 10 / 20 * 100)  # con menos partidos, vuelve más
    assert ratings[2] == pytest.approx(1500 - 90 + 0.5 * 0.8 * 20 / 30 * 80)  # ascendido: descuento más la mitad de lo que destacó en la Liga 2
    assert ratings[3] == pytest.approx(1500 - 90)  # sin historia: el ascendido medio


def test_la_regresion_a_la_media_acerca_a_todos_y_mas_a_quien_tiene_poca_historia() -> None:
    clubs = [ps.Club("a", 1, "liga-1", 200.0, 170, None), ps.Club("b", 2, "liga-1", 200.0, 17, None)]
    flat = ps.preseason_ratings(clubs, ps.PreseasonParams(regression=0.0, history_k=0.0))
    pulled = ps.preseason_ratings(clubs, ps.PreseasonParams(regression=0.3, history_k=17.0))
    assert list(flat) == [1700.0, 1700.0]
    assert 1500 < pulled[1] < pulled[0] < 1700


def test_el_elo_no_mueve_con_adjudicados_ni_ve_lo_posterior_al_corte() -> None:
    frame = pd.DataFrame([
        _match(2025, "2025-02-01", 1, 1, 2, 3, 0), _match(2025, "2025-02-08", 2, 2, 1, 3, 0, awarded=True), _match(2026, "2026-02-01", 3, 2, 1, 5, 0),
    ])
    ratings, counts = ps.run_elo(frame, PARAMS, pd.Timestamp("2026-01-01"))
    assert ratings[1] > 1450 > ratings[2]  # solo el primer partido: el adjudicado no cuenta y el de 2026 es posterior
    assert counts == {1: 1, 2: 1}


VENUES = pd.DataFrame({"estadio": ["Estadio"], "ciudad": ["Lima"], "altitud_msnm": [150.0]})


def _bundle_matches(rows: list[tuple]) -> pd.DataFrame:
    """Partidos con la forma de ``matches`` y ``final_matches`` del paquete: (temporada, torneo, id, local, visita, goles del local, goles de la visita, fecha)."""
    return pd.DataFrame([
        {"season": season, "tournament": tour, "round_number": 1, "match_id": match_id, "status": None, "home_id": home, "away_id": away, "home_score": hs, "away_score": as_, "date": day,
         "estadio": "Estadio", "ciudad": "Lima"}
        for season, tour, match_id, home, away, hs, as_, day in rows
    ])


def test_la_fase_final_mueve_el_elo_como_un_torneo_aparte_sin_tocar_al_apertura() -> None:
    league = _bundle_matches([(2026, "Apertura", 1, 1, 2, 1, 0, "2026-03-01 15:00"), (2026, "Clausura", 2, 2, 1, 0, 0, "2026-09-01 15:00")])
    finals = _bundle_matches([(2026, "Grand Final", 3, 1, 2, 3, 0, "2026-12-06 15:00"), (2026, "Grand Final", 4, 2, 1, 0, 1, "2026-12-13 15:00")])
    seasons = _seasons([("liga-1", 2026, "1"), ("liga-1", 2026, "2")])

    with_finals, league_only = ps.make_history(league, VENUES, seasons, None, finals), ps.make_history(league, VENUES, seasons)

    assert set(with_finals.liga1["tour"]) == {"Apertura", "Clausura", ps.FINAL_TOURNAMENT} and set(league_only.liga1["tour"]) == {"Apertura", "Clausura"}
    assert ps.has_played(with_finals, 2026) and ps.with_first_tournament(with_finals, [2026]) == [2026]   # los torneos que entrenan y el que se simula siguen siendo el Apertura
    full, counts = ps.run_elo(with_finals.liga1, PARAMS, None)
    partial, _ = ps.run_elo(league_only.liga1, PARAMS, None)
    assert full[1] > partial[1] and full[2] < partial[2] and counts == {1: 4, 2: 4}   # el club 1 ganó las dos finales


def test_un_partido_de_fase_final_que_ya_esta_en_los_partidos_no_se_cuenta_dos_veces() -> None:
    league = _bundle_matches([(2026, "Apertura", 1, 1, 2, 1, 0, "2026-03-01 15:00")])
    history = ps.make_history(league, VENUES, _seasons([("liga-1", 2026, "1"), ("liga-1", 2026, "2")]), None, league)
    assert len(history.liga1) == 1


def test_la_historia_publicada_trae_la_fase_final_si_el_paquete_la_tiene(tmp_path: Path) -> None:
    league = _bundle_matches([(2026, "Apertura", 1, 1, 2, 1, 0, "2026-03-01 15:00")])
    finals = _bundle_matches([(2026, "Grand Final", 3, 1, 2, 3, 0, "2026-12-06 15:00")]).drop(columns=["tournament"])
    league.to_parquet(tmp_path / "matches.parquet")
    VENUES.to_parquet(tmp_path / "venues.parquet")
    _seasons([("liga-1", 2026, "1"), ("liga-1", 2026, "2")]).to_parquet(tmp_path / "club_seasons.parquet")
    for name in ("standings", "club_movements"):
        pd.DataFrame({"x": [1]}).to_parquet(tmp_path / f"{name}.parquet")
    assert set(ps.load_history(tmp_path, tmp_path / "sin-competiciones")[0].liga1["tour"]) == {"Apertura"}   # sin la tabla, como antes
    finals.to_parquet(tmp_path / "final_matches.parquet")
    assert set(ps.load_history(tmp_path, tmp_path / "sin-competiciones")[0].liga1["tour"]) == {"Apertura", ps.FINAL_TOURNAMENT}


def test_un_ascendido_trae_su_fuerza_de_la_liga_2_y_no_su_elo_viejo_de_liga_1() -> None:
    # el club 3 arrasó en la Liga 1 2024, bajó, perdió todo en la Liga 2 2025 y vuelve a la Liga 1 2026
    l1 = [_match(2024, f"2024-02-{day:02d}", day, 3, rival, 4, 0) for day, rival in ((1, 1), (2, 2), (3, 1), (4, 2))]
    l1 += [_match(2025, "2025-02-01", 10, 1, 2, 1, 1), _match(2026, "2026-02-01", 20, 1, 3, 0, 0)]
    l2 = pd.DataFrame([
        {"season": 2025, "date": f"2025-04-{day:02d}", "match_id": 100 + day, "home_id": rival, "away_id": "3", "home_score": 2, "away_score": 0, "awarded": False}
        for day, rival in ((1, "5"), (2, "6"), (3, "5"), (4, "6"))
    ])
    seasons = _seasons([("liga-1", 2024, c) for c in ("1", "2", "3")] + [("liga-1", 2025, c) for c in ("1", "2")] + [("liga-2", 2025, c) for c in ("3", "5", "6")])
    history = ps.History(pd.DataFrame(l1), l2, seasons, {1: 100.0})
    clubs = {club.club_id: club for club in ps.build_clubs(history, PARAMS, 2026, ["1", "2", "3"])}
    assert clubs["3"].source == "liga-2" and clubs["3"].deviation < 0 and clubs["3"].matches == 4
    assert clubs["1"].source == "liga-1" and clubs["1"].altitude == 100.0 and clubs["2"].altitude is None
    assert clubs["1"].deviation == pytest.approx(-clubs["2"].deviation)  # los de Liga 1 se miden contra su propia media


def test_la_plantilla_siguiente_sale_de_la_anterior_y_los_movimientos() -> None:
    seasons = _seasons([("liga-1", 2026, c) for c in ("1", "2", "3", "4")])
    movements = pd.DataFrame([
        {"club_id": "3", "liga": "liga-1", "season": 2026, "tipo": "descenso", "momento": "fin_de_temporada", "desde_liga": "liga-1", "hacia_liga": "liga-2"},
        {"club_id": "7", "liga": "liga-2", "season": 2026, "tipo": "ascenso", "momento": "fin_de_temporada", "desde_liga": "liga-2", "hacia_liga": "liga-1"},
        {"club_id": "4", "liga": "liga-1", "season": 2027, "tipo": "suspendido", "momento": "antes_del_torneo", "desde_liga": "liga-1", "hacia_liga": "liga-1"},
        {"club_id": "9", "liga": "liga-1", "season": 2027, "tipo": "suspendido", "momento": "antes_del_torneo", "desde_liga": "liga-2", "hacia_liga": "liga-1"},
    ])
    members, suspended = ps.next_participants(seasons, movements, "liga-1", 2027)
    assert members == ["1", "2", "4", "7"]  # el suspendido que ya jugaba se queda; el que no, no entra
    assert suspended == ["4", "9"]


# --- simulación sin calendario --------------------------------------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def simulation() -> ps.TableSimulation:
    return ps.simulate_table(np.array([1700.0, 1600, 1500, 1500, 1400, 1300]), [None, 3000.0, None, 0.0, 0.0, None], PARAMS, sigma=60, n_sim=3000, seed=11)


def test_cada_replica_es_una_tabla_coherente(simulation: ps.TableSimulation) -> None:
    n, pairs = 6, 15
    assert np.array_equal(simulation.points.sum(axis=1), 3 * pairs - simulation.draws)  # 3 por partido con ganador, 2 por empate
    assert simulation.points.max() <= 3 * (n - 1) and simulation.points.min() >= 0
    assert np.allclose(simulation.goal_diff.sum(axis=1), 0)
    assert all(sorted(row) == list(range(1, n + 1)) for row in simulation.positions)  # cada puesto, una vez
    order = np.lexsort((-simulation.goal_diff[0], -simulation.points[0]))
    assert list(simulation.points[0][order]) == sorted(simulation.points[0], reverse=True)


def test_las_probabilidades_de_puesto_suman_1_por_club_y_por_puesto(simulation: ps.TableSimulation) -> None:
    matrix = simulation.position_probabilities()
    assert np.allclose(matrix.sum(axis=0), 1) and np.allclose(matrix.sum(axis=1), 1)
    frame, same = ps.summarize([ps.Club(str(i), i, "liga-1", 0.0, 10, None) for i in range(6)], np.zeros(6), simulation)
    assert np.allclose(frame["p_first"], matrix[:, 0]) and np.allclose(same, matrix)
    assert (frame["points_low"] <= frame["points_mean"]).all() and (frame["points_mean"] <= frame["points_high"]).all()
    assert np.allclose(frame["p_top_half"] + frame["p_bottom_half"], 1)  # con 6 clubes, las dos mitades cubren todo


def test_el_mas_fuerte_termina_mejor_y_la_semilla_reproduce(simulation: ps.TableSimulation) -> None:
    mean = simulation.positions.mean(axis=0)
    assert mean[0] < mean[2] < mean[5]
    again = ps.simulate_table(np.array([1700.0, 1600, 1500, 1500, 1400, 1300]), [None, 3000.0, None, 0.0, 0.0, None], PARAMS, sigma=60, n_sim=3000, seed=11)
    assert np.array_equal(again.positions, simulation.positions)


def test_la_localia_se_sortea_y_la_altura_pesa() -> None:
    equal = ps.simulate_table(np.full(4, 1500.0), [None] * 4, PARAMS, sigma=0, n_sim=20000, seed=3).position_probabilities()
    assert np.allclose(equal[:, 0], 0.25, atol=0.015)  # iguales y sin calendario: nadie tiene más partidos de local
    high = ps.simulate_table(np.full(4, 1500.0), [3500.0, 0.0, 0.0, 0.0], PARAMS, sigma=0, n_sim=20000, seed=3).position_probabilities()
    assert high[0, 0] > 0.3 > high[1, 0]


# --- ajuste y métricas ----------------------------------------------------------------------------------------------------------------------------------------------


def _case(promoted_wins: bool) -> ps.Case:
    clubs = [ps.Club("1", 1, "liga-1", 0.0, 100, None), ps.Club("2", 2, "liga-1", 0.0, 100, None), ps.Club("9", 9, "sin-historia", 0.0, 0, None)]
    home, away, outcome = [], [], []
    for repeat in range(10):
        for rival in (0, 1):
            home.append(2 if repeat % 2 else rival)
            away.append(rival if repeat % 2 else 2)
            outcome.append((0 if repeat % 2 else 2) if promoted_wins else (2 if repeat % 2 else 0))
    position = np.array([2, 3, 1]) if promoted_wins else np.array([1, 2, 3])
    return ps.Case(2025, clubs, np.array(home), np.array(away), np.zeros(len(home)), np.array(outcome), position, np.array([1.0, 0.0, 6.0]))


def test_el_descuento_del_ascendido_se_aprende_de_los_ascendidos_anteriores() -> None:
    losing = ps.fit_preseason([_case(False)], PARAMS, n_sim=500)
    winning = ps.fit_preseason([_case(True)], PARAMS, n_sim=500)
    assert losing.promoted_offset == min(ps.GRID["promoted_offset"])
    assert winning.promoted_offset == max(ps.GRID["promoted_offset"])
    assert losing.sigma in ps.SIGMA_GRID and ps.fit_preseason([], PARAMS) == ps.PreseasonParams()


def test_metricas_de_referencia() -> None:
    perfect = np.eye(4)
    assert ps.ranked_probability_score(perfect, np.array([1, 2, 3, 4])) == 0
    assert ps.brier_first(np.full(4, 0.25), np.array([1, 2, 3, 4])) == pytest.approx(3 / 4)
    assert ps.spearman(np.array([1, 2, 3]), np.array([3, 2, 1])) == pytest.approx(-1)
    assert ps.spearman(np.full(3, 2.0), np.array([1, 2, 3])) == 0.0


# --- reglas del paquete ---------------------------------------------------------------------------------------------------------------------------------------------


def _tables(n: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    matrix = np.full((n, n), 1 / n)
    clubs = [str(i) for i in range(n)]
    forecast = pd.DataFrame([{
        "liga": "liga-1", "season": 2027, "tournament": "Apertura", "club_id": club, "team_id": i, "name": f"Club {club}", "source": "liga-1", "in_dispute": False, "rating": 1500.0,
        "points_mean": 4.0, "points_low": 2.0, "points_high": 6.0, "position_mean": 2.0, "p_first": 1 / n, "p_top_half": 1 / n, "p_bottom_half": 1 / n, "n_clubs": n, "n_sim": 100,
        "format": ps.FORMAT, "model_version": ps.MODEL_VERSION,
    } for i, club in enumerate(clubs)])[ps.FORECAST_COLUMNS]
    positions = pd.DataFrame([{"liga": "liga-1", "season": 2027, "tournament": "Apertura", "club_id": club, "position": place + 1, "probability": matrix[i, place]}
                              for i, club in enumerate(clubs) for place in range(n)])[ps.POSITION_COLUMNS]
    return forecast, positions


def test_las_reglas_aceptan_tablas_coherentes_y_rechazan_las_rotas() -> None:
    forecast, positions = _tables()
    assert ps.preseason_errors(forecast, positions) == []
    assert any("una fila por club y puesto" in e for e in ps.preseason_errors(forecast, positions.iloc[1:]))
    skewed = positions.assign(probability=np.where(positions["position"] == 1, 0.5, positions["probability"]))
    assert any("no suman 1" in e for e in ps.preseason_errors(forecast, skewed))
    assert any("p_first" in e for e in ps.preseason_errors(forecast.assign(p_first=0.2), positions))
    assert any("fuera de su rango" in e for e in ps.preseason_errors(forecast.assign(points_high=99.0), positions))


def _preseason_errors(folder: Path) -> list[str]:
    """Solo los errores de las tablas opcionales: la carpeta no trae las demás tablas del contrato."""
    return [error for error in validate_bundle(folder) if "preseason" in error or "opcionales" in error]


def test_las_tablas_opcionales_van_juntas_y_se_validan_si_estan(tmp_path: Path) -> None:
    (tmp_path / "manifest.json").write_text(json.dumps({"schema_version": "1.26.0"}), encoding="utf-8")
    assert _preseason_errors(tmp_path) == []  # sin ellas, nada que decir: un release anterior sigue valiendo
    forecast, positions = _tables()
    forecast.to_parquet(tmp_path / "preseason_forecast.parquet", index=False)
    assert any("van juntas" in e for e in _preseason_errors(tmp_path))
    positions.to_parquet(tmp_path / "preseason_positions.parquet", index=False)
    assert _preseason_errors(tmp_path) == []
    forecast.assign(p_first=0.9).to_parquet(tmp_path / "preseason_forecast.parquet", index=False)
    assert any(e.startswith("preseason: ") and "p_first" in e for e in _preseason_errors(tmp_path))


# --- revisión en frío (2026-12-22): fugas, torneos completos, reglas nuevas y mutantes ------------------------------------------------------------------------------------


def _world(seed: int = 5, alter_from: int | None = None, alter_seed: int = 99) -> tuple[ps.History, pd.DataFrame]:
    """Cuatro clubes de Liga 1 en 2023-2026, ida y vuelta en el Apertura y en el Clausura, con marcadores al azar (``seed``). Con ``alter_from``, los marcadores de esa temporada
    y las siguientes se vuelven a sortear con ``alter_seed`` (lo que una predicción de esa temporada no debe ver)."""
    rng, other = np.random.default_rng(seed), np.random.default_rng(alter_seed)
    rows, match_id = [], 0
    for season in range(2023, 2027):
        for tour, month in (("Apertura", 2), ("Clausura", 8)):
            for leg in range(2):
                for home, away in ((1, 2), (3, 4), (1, 3), (2, 4), (1, 4), (2, 3)):
                    match_id += 1
                    goals = rng.integers(0, 4, size=2)
                    if alter_from is not None and season >= alter_from:
                        goals = other.integers(0, 4, size=2)
                    h, a = (home, away) if leg == 0 else (away, home)
                    rows.append(_match(season, f"{season}-{month:02d}-{1 + match_id % 27:02d}", match_id, h, a, int(goals[0]), int(goals[1]), tour=tour))
    frame = pd.DataFrame(rows)
    table = []
    for (season, tour), group in frame.groupby(["season", "tour"]):
        points = {team: 0 for team in (1, 2, 3, 4)}
        for row in group.itertuples():
            points[row.home_id] += 3 if row.home_score > row.away_score else 1 if row.home_score == row.away_score else 0
            points[row.away_id] += 3 if row.away_score > row.home_score else 1 if row.home_score == row.away_score else 0
        ranked = sorted(points, key=lambda team: (-points[team], team))
        table += [{"season": season, "tournament": tour, "round_number": 6, "team_id": team, "pos": ranked.index(team) + 1, "pts": points[team], "pj": 6} for team in points]
    seasons = _seasons([("liga-1", season, str(team)) for season in range(2023, 2027) for team in (1, 2, 3, 4)])
    return ps.History(frame, pd.DataFrame(columns=["season", "date", "match_id", "home_id", "away_id", "home_score", "away_score", "awarded"]), seasons, {1: 3000.0}), pd.DataFrame(table)


def test_alterar_la_temporada_simulada_y_las_siguientes_no_mueve_la_prediccion() -> None:
    clubs = ["1", "2", "3", "4"]
    history, standings = _world()
    before = ps.predict(history, PARAMS, standings, 2025, clubs, n_sim=500)
    for alter_seed in (1, 2):
        history, standings = _world(alter_from=2025, alter_seed=alter_seed)
        after = ps.predict(history, PARAMS, standings, 2025, clubs, n_sim=500)
        assert after.params == before.params
        assert [club.deviation for club in after.clubs] == [club.deviation for club in before.clubs]
        assert np.array_equal(after.ratings, before.ratings) and np.array_equal(after.simulation.points, before.simulation.points)


def test_solo_entrenan_los_aperturas_completos_y_anteriores() -> None:
    history, _ = _world()
    assert ps.training_seasons(history, 2026) == [2023, 2024, 2025]
    unfinished = history.liga1.copy()
    unfinished.loc[(unfinished["season"] == 2025) & (unfinished["tour"] == "Apertura") & (unfinished["match_id"] % 2 == 0), ["home_score", "away_score"]] = np.nan
    half = ps.History(unfinished, history.liga2, history.club_seasons, history.altitudes)
    assert ps.training_seasons(half, 2026) == [2023, 2024]  # un Apertura a medias no es caso
    assert ps.has_played(half, 2025) and not ps.has_played(ps.History(history.liga1[history.liga1["season"] < 2026], history.liga2, history.club_seasons, {}), 2026)


def test_no_se_simula_como_pretemporada_un_torneo_que_ya_tiene_partidos() -> None:
    history, standings = _world()
    with pytest.raises(ValueError, match="ya tiene partidos jugados"):
        ps.build_preseason_forecast(history, PARAMS, standings, pd.DataFrame(columns=["club_id", "liga", "season", "tipo", "momento", "desde_liga", "hacia_liga"]), 2026, n_sim=100)


def test_por_omision_solo_se_simula_la_siguiente_a_una_temporada_terminada() -> None:
    from gronestats.web_bundle.build import default_preseason_season

    matches = pd.DataFrame({"season": [2026, 2026, 2027], "tournament": ["Apertura", "Clausura", "Apertura"], "status": ["finished", "finished", "notstarted"],
                            "home_score": [1.0, 2.0, np.nan], "away_score": [0.0, 2.0, np.nan]})
    assert default_preseason_season(matches[matches["season"] == 2026]) == 2027
    assert default_preseason_season(matches) is None  # el Apertura 2027 a medias: ni 2028 ni un torneo incompleto como base
    assert default_preseason_season(matches.iloc[:0]) is None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda f, p: (f.assign(p_top_half=1.7), p), "fuera de 0 a 1"),
        (lambda f, p: (f.assign(p_top_half=0.5), p), "p_top_half o p_bottom_half"),
        (lambda f, p: (f.assign(p_bottom_half=0.0), p), "p_top_half o p_bottom_half"),
        (lambda f, p: (f.assign(position_mean=99.0), p), "puesto esperado"),
        (lambda f, p: (f.assign(position_mean=1.0), p), "puesto esperado"),
        (lambda f, p: (f.assign(n_sim=0), p), "n_sim"),
        (lambda f, p: (f.assign(rating=np.nan), p), "no finitos"),
        (lambda f, p: (f, p.assign(probability=np.where(p["position"] == 1, 1.2, p["probability"]))), "fuera de 0 a 1"),
    ],
)
def test_cada_regla_nueva_rechaza_su_caso(change, message: str) -> None:
    forecast, positions = _tables()
    forecast = forecast.assign(p_top_half=1 / 3, p_bottom_half=1 / 3)  # con 3 clubes, cada mitad es un puesto
    assert ps.preseason_errors(forecast, positions) == []
    broken, places = change(forecast, positions)
    assert any(message in error for error in ps.preseason_errors(broken, places))


def test_una_temporada_con_partidos_jugados_no_vale_como_pretemporada() -> None:
    forecast, positions = _tables()
    forecast = forecast.assign(p_top_half=1 / 3, p_bottom_half=1 / 3)
    played = ps.played_tournaments(pd.DataFrame({"season": [2027], "tournament": ["Apertura"], "home_score": [1.0], "away_score": [0.0]}))
    assert any("ya tiene partidos jugados" in e for e in ps.preseason_errors(forecast, positions, played=played))
    assert ps.preseason_errors(forecast, positions, played=ps.played_tournaments(pd.DataFrame({"season": [2026], "tournament": ["Apertura"], "home_score": [1.0], "away_score": [0.0]}))) == []


def test_el_rango_de_puntos_es_el_del_10_al_90(simulation: ps.TableSimulation) -> None:
    frame, _ = ps.summarize([ps.Club(str(i), i, "liga-1", 0.0, 10, None) for i in range(6)], np.zeros(6), simulation)
    assert np.allclose(frame["points_low"], np.percentile(simulation.points, 10, axis=0))
    assert np.allclose(frame["points_high"], np.percentile(simulation.points, 90, axis=0))


def test_rps_con_un_valor_conocido() -> None:
    # dos clubes a medias: acumulada 0,5 en el puesto 1; lo observado es 1 y 0 -> (0,25 + 0,25) / 2 clubes, entre n - 1 = 1
    assert ps.ranked_probability_score(np.full((2, 2), 0.5), np.array([1, 2])) == pytest.approx(0.25)
    # tres clubes iguales, el primero termina 1.º: (4/9 + 1/9) / 2 para él
    assert ps.ranked_probability_score(np.full((3, 3), 1 / 3), np.array([1, 2, 3])) == pytest.approx(((4 / 9 + 1 / 9) + (1 / 9 + 1 / 9) + (1 / 9 + 4 / 9)) / 2 / 3)


def test_el_ajuste_elige_la_sigma_de_menor_rps() -> None:
    case = _case(False)
    fitted = ps.fit_preseason([case], PARAMS, n_sim=500)
    rps = {
        sigma: ps.ranked_probability_score(ps.simulate_table(ps.preseason_ratings(case.clubs, fitted), [None] * 3, PARAMS, sigma=sigma, n_sim=500, seed=ps.SEED).position_probabilities(), case.position)
        for sigma in ps.SIGMA_GRID
    }
    assert fitted.sigma == min(rps, key=rps.get) and len(set(rps.values())) > 1


def test_a_igualdad_de_puntos_desempata_la_diferencia_de_gol(simulation: ps.TableSimulation) -> None:
    checked = 0
    for points, diff, place in zip(simulation.points[:500], simulation.goal_diff[:500], simulation.positions[:500]):
        for a, b in itertools.combinations(range(len(points)), 2):
            if points[a] == points[b] and diff[a] != diff[b]:
                checked += 1
                assert (place[a] < place[b]) == (diff[a] > diff[b])
    assert checked > 50
