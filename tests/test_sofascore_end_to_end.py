"""Punta a punta: la salida REAL de la ingesta (``sofascore_results.main`` con un transporte simulado) entra al constructor de competiciones con los datos de apoyo reales.

Copia los `curated` reales de DeChalaca a ``tmp_path`` (solo lectura del repo), escribe ahí la carpeta ``sofascore/`` de Liga 2 2026 con dos partidos de la vuelta de los play-offs
y publica en estricto en ``tmp_path``. Ningún paso toca la red ni el release real.
"""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gronestats.processing import sofascore_results as sr
from gronestats.web_bundle import competitions_build as cb
from gronestats.web_bundle.competitions_schema import DEFAULT_SEASONS, LIGAS
from tests.test_sofascore_results import Fake, event, league_routes

API = sr.API
NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
USMP, ADA = (5282, "Universidad San Martín de Porres"), (511207, "Asociación Deportiva Agropecuaria")
MANNUCCI, COMERCIO = (252245, "Carlos A. Mannucci"), (48431, "Unión Comercio")


def _ts(*args: int) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp())


def _person(player_id: int, name: str) -> dict:
    return {"id": player_id, "name": name, "shortName": name}


def _side(team_id: int, first_id: int) -> dict:
    """Once titulares y tres suplentes; el primer suplente entra por el segundo titular al 70'."""
    players = [{"player": _person(first_id + n, f"Jugador {team_id} {n}"), "position": "M", "shirtNumber": n + 1, "teamId": team_id, "substitute": n >= 11,
                "statistics": {"minutesPlayed": 90 if n < 11 else 0}} for n in range(14)]
    players[1]["statistics"]["minutesPlayed"], players[11]["statistics"]["minutesPlayed"] = 70, 20
    return {"formation": "4-4-2", "players": players}


def _routes() -> dict:
    complete = event(1001, ts=_ts(2026, 12, 6, 20), home=USMP, away=ADA, score=(2, 0), rnd={"name": "Preliminary"}, tournament="Liga 2, Playoffs")
    waiting = event(1002, ts=_ts(2026, 12, 9, 1), home=MANNUCCI, away=COMERCIO, score=(1, 1), rnd={"name": "Preliminary"}, tournament="Liga 2, Playoffs")
    routes = league_routes([complete, waiting])
    routes[f"{API}/event/1001/incidents"] = {"incidents": [
        {"incidentType": "goal", "incidentClass": "regular", "time": 12, "isHome": True, "player": _person(50000, "Jugador 5282 0")},
        {"incidentType": "card", "incidentClass": "yellow", "time": 40, "isHome": False, "player": _person(60003, "Jugador 511207 3")},
        {"incidentType": "substitution", "time": 70, "isHome": True, "playerIn": {"id": 50011}, "playerOut": {"id": 50001}},
        {"incidentType": "substitution", "time": 70, "isHome": False, "playerIn": {"id": 60011}, "playerOut": {"id": 60001}},
        {"incidentType": "goal", "incidentClass": "penalty", "time": 90, "addedTime": 2, "isHome": True, "player": _person(50011, "Jugador 5282 11")},
    ]}
    routes[f"{API}/event/1001/lineups"] = {"confirmed": True, "home": _side(USMP[0], 50000), "away": _side(ADA[0], 60000)}
    routes[f"{API}/event/1002/incidents"] = {"incidents": [
        {"incidentType": "goal", "incidentClass": "regular", "time": 30, "isHome": True, "player": _person(70000, "Uno")},
        {"incidentType": "goal", "incidentClass": "regular", "time": 80, "isHome": False, "player": _person(80000, "Dos")},
    ]}
    return routes                                             # las alineaciones de 1002 no existen todavía: 404, queda «vacio» en el libro


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("punta_a_punta")
    data = root / "data"
    for liga, years in DEFAULT_SEASONS.items():
        for year in years:
            shutil.copytree(cb.curated_dir(cb.DATA_ROOT, liga, year), cb.curated_dir(data, liga, year))
    code = sr.main(["--tournament", "liga-2=10297", "--year", "2026", "--data-dir", str(data), "--pause", "0"], transport=Fake(_routes()), now=NOW)
    assert code == 0 and (data / LIGAS["liga-2"] / "2026" / "sofascore" / "events.parquet").exists()
    return root, cb.assemble_competitions(data, cb.SUPPORT_DIR)


def test_el_partido_completo_entra_en_su_grupo_con_su_hoja(built) -> None:
    _, assembly = built
    matches = assembly.tables["matches"]
    row = matches[matches["source_id"] == "sofascore-1001"]
    assert len(row) == 1
    match = row.iloc[0]
    assert (match["liga"], match["phase"], match["group_key"], match["date"]) == ("liga-2", "definiciones", "final", "2026-12-06")
    assert (match["home_key"], match["away_key"], match["home_score"], match["away_score"], bool(match["has_sheet"])) == ("universidad-san-martin", "ada-jaen", 2, 0, True)
    goals = assembly.tables["goals"][lambda g: g["match_id"] == match["match_id"]]
    assert list(goals["minute"]) == [12, 92] and set(goals["club_key"]) == {"universidad-san-martin"}
    lineups = assembly.tables["lineups"][lambda l: l["match_id"] == match["match_id"]]
    assert len(lineups) == 28 and int(lineups["played"].sum()) == 24


def test_el_partido_incompleto_queda_esperando_detalles(built) -> None:
    _, assembly = built
    assert not (assembly.tables["matches"]["source_id"] == "sofascore-1002").any()
    assert any("esperando detalles" in w and "Carlos A. Mannucci" in w for w in assembly.warnings)


def test_el_release_estricto_se_publica(built) -> None:
    root, assembly = built
    assert assembly.problems == []
    release = cb.write_release(assembly, root / "out", release_id="punta-a-punta")
    assert (release / "matches.parquet").exists()
