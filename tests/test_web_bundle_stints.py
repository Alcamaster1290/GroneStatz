"""Tabla `player_stints` del bundle de Liga 1: minutos de entrada y salida de cada jugador, exactos (fichas de DeChalaca) o estimados.

Sobre las entradas sintéticas (`tests/fixtures/web_inputs.py`): cada equipo lleva un titular (dorsal 1, 90 minutos) y un suplente (dorsal 2, 20 minutos).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from gronestats.web_bundle.build import build_web_bundle
from gronestats.web_bundle.schema import SCHEMA_VERSION, TABLES
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("stints")
    inputs = make_web_inputs(root / "inputs")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    current = out / "current"
    return {
        "stints": pd.read_parquet(current / "player_stints.parquet"),
        "player_match": pd.read_parquet(current / "player_match.parquet"),
        "manifest": json.loads((current / "manifest.json").read_text(encoding="utf-8")),
        "pending": pd.read_csv(current / "stints_pendientes.csv", encoding="utf-8-sig"),
        "played": inputs.played,
    }


def row(world, match_id: int, player_id: int, season: int = 2026) -> pd.Series:
    frame = world["stints"]
    found = frame[(frame["season"] == season) & (frame["match_id"] == match_id) & (frame["player_id"] == player_id)]
    assert len(found) == 1, f"{match_id}/{player_id}: {len(found)} filas"
    return found.iloc[0]


def test_the_table_is_in_the_schema_with_one_row_per_player_who_played(world) -> None:
    assert "player_stints" in TABLES and SCHEMA_VERSION == "1.12.0" and world["manifest"]["schema_version"] == "1.12.0"
    played = world["player_match"]
    played = played[played["minutesplayed"].fillna(0) > 0]
    stints = world["stints"]
    assert len(stints) == len(played) and not stints.duplicated(["season", "match_id", "player_id"]).any()
    assert list(stints.columns) == list(TABLES["player_stints"].columns)


def test_exact_minutes_come_from_the_sheet_where_it_pairs_by_shirt_number_and_club_alias(world) -> None:
    first = world["played"][2026][0]  # Alfa-Beta; en la ficha, Beta se llama «Beta FC»
    starter, sub = row(world, first, 11), row(world, first, 12)

    assert (starter["source"], starter["is_starter"], starter["minute_in"], starter["minutes"], bool(starter["review"])) == ("dechalaca", True, 0, 90, False)
    assert pd.isna(starter["minute_out"]) and pd.isna(starter["exit_reason"])
    assert (sub["source"], sub["is_starter"], sub["minute_in"], sub["minutes"]) == ("dechalaca", False, 70, 20)  # el minuto de la ficha, no el de restar a 90 (que da lo mismo aquí)
    assert row(world, first, 22)["minute_in"] == 70


def test_a_red_card_is_the_exit_of_a_player_the_sheet_does_not_substitute(world) -> None:
    sent_off = row(world, world["played"][2026][0], 21)  # Beta FC: roja al 88'
    assert (sent_off["minute_in"], sent_off["minute_out"], sent_off["exit_reason"], bool(sent_off["review"])) == (0, 88, "expulsion", False)


def test_the_yellow_cards_of_the_sheet_reach_the_player_who_got_them(world) -> None:
    first = world["played"][2026][0]
    assert row(world, first, 11)["yellows"] == 1  # «Jugador Uno, Alfa»: amarilla al 30'
    assert row(world, first, 21)["yellows"] == 0  # con ficha y sin tarjetas amarillas son cero, no un dato que falta


def test_reds_follow_the_same_rule_as_yellows_zero_with_a_sheet_and_null_without(world) -> None:
    first, third = world["played"][2026][0], world["played"][2026][2]
    assert (row(world, first, 21)["reds"], row(world, first, 11)["reds"]) == (1, 0)  # la expulsión de la ficha
    assert pd.isna(row(world, third, 11)["reds"]) and pd.isna(row(world, third, 11)["yellows"])  # sin ficha: nulo, no cero


def test_a_sheet_that_contradicts_sofascore_is_published_but_marked_to_check(world) -> None:
    second = world["played"][2026][1]  # Gama-Delta
    leaves, enters = row(world, second, 31), row(world, second, 32)

    assert (leaves["source"], leaves["minute_out"], leaves["exit_reason"], bool(leaves["review"])) == ("dechalaca", 80, "cambio", True)  # la ficha lo saca al 80', SofaScore le da 90 minutos
    assert (enters["minute_in"], bool(enters["review"])) == (60, True)  # entra al 60' y SofaScore le da 20 minutos
    assert not row(world, second, 41)["review"] and not row(world, second, 42)["review"]


def test_a_match_without_a_sheet_is_estimated_and_says_so(world) -> None:
    third = world["played"][2026][2]  # Alfa-Gama: sin ficha
    starter, sub = row(world, third, 11), row(world, third, 12)

    assert (starter["source"], starter["minute_in"]) == ("estimado", 0) and pd.isna(starter["minute_out"])
    assert (sub["source"], sub["minute_in"], sub["is_starter"]) == ("estimado", 70, False)  # 90 − 20
    assert pd.isna(starter["yellows"]) and pd.isna(sub["yellows"])  # sin ficha no se sabe si vio tarjeta: nulo, no cero


def test_a_starter_without_the_flag_is_inferred_only_when_he_played_the_ninety(world) -> None:
    later = world["played"][2026][3]  # sin posición media: no se sabe quién fue titular
    assert (bool(row(world, later, 21)["is_starter"]), row(world, later, 21)["minute_in"]) == (True, 0)  # 90 minutos solo los juega un titular
    unknown = row(world, later, 22)  # 20 minutos: titular o suplente, no se adivina
    assert pd.isna(unknown["is_starter"]) and pd.isna(unknown["minute_in"]) and unknown["source"] == "estimado"


def test_a_season_without_sheets_is_all_estimated(world) -> None:
    assert set(world["stints"][world["stints"]["season"] == 2025]["source"]) == {"estimado"}


def test_what_does_not_pair_is_reported_never_guessed(world) -> None:
    pending = world["pending"]
    sheet = pending[pending["kind"] == "ficha"]
    player = pending[pending["kind"] == "jugador"]

    assert list(sheet["motivo"]) == ["club sin alias: Club Raro"]
    assert list(player["motivo"]) == ["dorsal sin jugador en SofaScore"] and "Fantasma" in player.iloc[0]["detalle"]
    assert player.iloc[0]["match_id"] == world["played"][2026][1]
    assert set(pending.columns) >= {"season", "kind", "match_id", "team_id", "detalle", "motivo"}


def test_the_manifest_summarizes_the_quality_of_the_minutes(world) -> None:
    summary = world["manifest"]["stints"]
    stints = world["stints"]

    assert summary["exactas"] == int((stints["source"] == "dechalaca").sum()) == 8  # los ocho jugadores de las dos fichas que cruzan
    assert summary["estimadas"] == len(stints) - 8
    assert summary["revisar"] == int(stints["review"].sum()) == 2 and summary["pendientes"] == 2 and summary["corregidas"] == 0
