"""`match_incidents` y los minutos de SofaScore en el bundle (`player_stints.source = "sofascore"`).

Sobre las entradas sintéticas (`tests/fixtures/web_inputs.py`): jugadores 11/12 (Alfa), 21/22 (Beta), 31/32 (Gama), 41/42 (Delta): el 1 titular con 90 minutos y el 2 suplente con 20.
Los incidentes de 2026 se escriben aquí: cobertura PARCIAL a propósito (solo dos de los partidos con incidentes; el de Gama-Delta conserva la ficha de DeChalaca).
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from gronestats.web_bundle.build import build_web_bundle, read_incidents
from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def sub(minute, out, into, home, added=None, cls="regular"):
    return {"type": "substitution", "class": cls, "minute": minute, "added_time": added, "is_home": home, "player_id": None, "player_name": None, "player_in_id": into, "player_out_id": out, "assist_id": None}


def card(minute, player, cls, home):
    return {"type": "card", "class": cls, "minute": minute, "added_time": None, "is_home": home, "player_id": player, "player_name": "X", "player_in_id": None, "player_out_id": None, "assist_id": None}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("incidents")
    inputs = make_web_inputs(root / "inputs")
    first, _, third = inputs.played[2026][0], inputs.played[2026][1], inputs.played[2026][2]
    records = [
        {"match_id": first, "incidents": [card(1, 11, "yellow", True)]},  # primera línea del partido: la última manda
        {"match_id": first, "incidents": [card(30, 11, "yellow", True), sub(45, 11, 12, True, added=8, cls="injury"), card(88, 21, "red", False)]},
        {"match_id": third, "incidents": [sub(70, 11, 12, True), card(-5, None, "yellow", True), card(70, 31, "yellowRed", False), card(20, 31, "yellow", False),
                                          {"type": "goal", "class": "regular", "minute": 10, "added_time": None, "is_home": True, "player_id": 11, "player_name": "A", "player_in_id": None, "player_out_id": None, "assist_id": 12}]},
        {"match_id": 999999999, "incidents": [card(10, 11, "yellow", True)]},  # partido que no está en el bundle: no se publica
    ]
    (inputs.data_dir / "2026" / "raw" / "incidents.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records) + "esto no es json\n", encoding="utf-8")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    current = out / "current"
    return {
        "stints": pd.read_parquet(current / "player_stints.parquet"), "incidents": pd.read_parquet(current / "match_incidents.parquet"),
        "manifest": json.loads((current / "manifest.json").read_text(encoding="utf-8")), "pending": pd.read_csv(current / "stints_pendientes.csv", encoding="utf-8-sig"),
        "played": inputs.played, "data_dir": inputs.data_dir,
    }


def row(world, match_id: int, player_id: int) -> pd.Series:
    frame = world["stints"]
    found = frame[(frame["season"] == 2026) & (frame["match_id"] == match_id) & (frame["player_id"] == player_id)]
    assert len(found) == 1
    return found.iloc[0]


def test_the_schema_version_and_the_new_table() -> None:
    assert SCHEMA_VERSION == "1.12.0" and "match_incidents" in TABLES and TABLES["match_incidents"].key == ("season", "match_id", "seq")


def test_a_match_with_several_lines_takes_the_last_and_bad_lines_are_skipped(world) -> None:
    read = read_incidents(world["data_dir"], 2026)
    first = world["played"][2026][0]
    assert [item["minute"] for item in read[first]] == [30, 45, 88]
    assert read_incidents(world["data_dir"], 2025) == {}


def test_match_incidents_keeps_everything_with_effective_minute_and_team(world) -> None:
    table = world["incidents"]
    first, third = world["played"][2026][0], world["played"][2026][2]
    assert list(table.columns) == list(TABLES["match_incidents"].columns)
    assert set(table["match_id"]) == {first, third}  # el partido ajeno no se publica
    changed = table[(table["match_id"] == first) & (table["type"] == "substitution")].iloc[0]
    assert (changed["minute"], changed["added_time"], changed["effective_minute"], changed["team_id"], changed["player_in_id"], changed["player_out_id"]) == (45, 8, 53, 1, 12, 11)
    red = table[(table["match_id"] == first) & (table["class"] == "red")].iloc[0]
    assert (red["team_id"], red["is_home"], red["player_id"]) == (2, False, 21)  # visita = away_id de matches
    staff = table[(table["match_id"] == third) & (table["minute"] == -5)].iloc[0]
    assert pd.isna(staff["player_id"]) and staff["team_id"] == 1 and pd.isna(staff["effective_minute"]) and staff["minute"] == -5 and bool(staff["is_staff"])  # el minuto crudo se conserva; el efectivo es nulo
    assert not table[table["player_id"].notna()]["is_staff"].any() and not table[table["type"] != "card"]["is_staff"].any()
    goal = table[table["type"] == "goal"].iloc[0]
    assert goal["assist_id"] == 12 and pd.isna(goal["added_time"])


def test_the_match_with_incidents_uses_sofascore_by_player_id_and_overrides_the_sheet(world) -> None:
    first = world["played"][2026][0]  # tiene ficha de DeChalaca y también incidentes: manda SofaScore
    out, into = row(world, first, 11), row(world, first, 12)
    assert (out["source"], out["minute_out"], out["exit_reason"], out["yellows"]) == ("sofascore", 53, "cambio", 1)
    assert (into["source"], into["minute_in"], into["minute_out"]) == ("estimado", 53, 73)  # entra al 53' pero SofaScore le da 20 minutos: ningún incidente lo saca, su salida se estima
    sent_off = row(world, first, 21)
    assert (sent_off["source"], sent_off["minute_out"], sent_off["exit_reason"], bool(sent_off["review"])) == ("sofascore", 88, "expulsion", False)


def test_partial_coverage_a_match_without_incidents_stays_with_the_sheet_or_the_estimate(world) -> None:
    second = world["played"][2026][1]  # Gama-Delta: sin incidentes, con ficha
    assert set(world["stints"][(world["stints"]["season"] == 2026) & (world["stints"]["match_id"] == second)]["source"]) == {"dechalaca"}
    assert set(world["stints"][world["stints"]["season"] == 2025]["source"]) == {"estimado"}
    fourth = world["played"][2026][3]
    assert set(world["stints"][(world["stints"]["season"] == 2026) & (world["stints"]["match_id"] == fourth)]["source"]) == {"estimado"}


def test_a_team_is_resolved_by_its_own_side_of_the_incidents(world) -> None:
    third = world["played"][2026][2]  # Alfa (local) - Gama (visita)
    home_out, home_in = row(world, third, 11), row(world, third, 12)
    assert (home_out["minute_out"], bool(home_out["review"])) == (70, True)  # el titular de 90 minutos no puede salir al 70'
    assert (home_in["minute_in"], home_in["source"], bool(home_in["review"])) == (70, "sofascore", False)
    away = row(world, third, 31)
    assert (away["minute_out"], away["exit_reason"], away["yellows"]) == (70, "expulsion", 2)  # amarilla y segunda amarilla
    assert row(world, third, 11)["yellows"] == 0  # la tarjeta del cuerpo técnico no es de nadie
    estimated = row(world, third, 32)  # Gama no tiene cambio: 20 minutos sin entrada en los incidentes -> estimado
    assert (estimated["source"], estimated["minute_in"]) == ("estimado", 70) and estimated["yellows"] == 0


def test_reds_by_player_in_sofascore_rows_and_derived_from_the_exit_in_sheet_rows(world) -> None:
    first, second, third, fourth = world["played"][2026][:4]
    assert (row(world, first, 21)["reds"], row(world, first, 11)["reds"]) == (1, 0)
    assert (row(world, third, 31)["reds"], row(world, third, 31)["yellows"]) == (1, 2)  # yellowRed + la amarilla previa
    assert row(world, third, 11)["reds"] == 0
    sheet = row(world, second, 31)  # Gama-Delta sigue con la ficha: con ficha y sin expulsión son 0
    assert (sheet["source"], sheet["reds"]) == ("dechalaca", 0)
    assert pd.isna(row(world, fourth, 21)["reds"])  # sin incidentes ni ficha no se sabe


def test_the_manifest_counts_sofascore_rows_and_the_notes_are_apart_from_the_pendings(world) -> None:
    summary = world["manifest"]["stints"]
    stints = world["stints"]
    assert summary["sofascore"] == int((stints["source"] == "sofascore").sum()) and summary["partidos_con_incidentes"] == 2
    assert summary["notas_incidentes"] == int((world["pending"]["kind"] == "incidente").sum()) >= 1
    assert summary["pendientes"] == int((~world["pending"]["kind"].isin(["corregida", "incidente"])).sum())
    assert world["manifest"]["schema_version"] == SCHEMA_VERSION == "1.12.0" and world["manifest"]["tables"]["match_incidents"] == len(world["incidents"])
