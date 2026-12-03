"""API de minutos y tarjetas cuando hay incidentes de SofaScore (`source = "sofascore"`), sobre las entradas sintéticas.

Alfa-Beta (con ficha de DeChalaca) trae incidentes: el 11 sale al 53' (45'+8) por el 12 y ve una amarilla, el 21 es expulsado al 88'; Alfa-Gama trae incidentes solo de Alfa.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from gronestats.api.app import create_app
from gronestats.web_bundle.build import build_web_bundle
from tests.fixtures.web_inputs import SEASONS, make_web_inputs


def inc(kind, cls, minute, home, **extra):
    base = {"type": kind, "class": cls, "minute": minute, "added_time": None, "is_home": home, "player_id": None, "player_name": None, "player_in_id": None, "player_out_id": None, "assist_id": None}
    return {**base, **extra}


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("api_incident_stints")
    inputs = make_web_inputs(root / "inputs")
    first, third = inputs.played[2026][0], inputs.played[2026][2]
    records = [
        {"match_id": first, "incidents": [inc("card", "yellow", 30, True, player_id=11), inc("card", "red", -5, True, player_id=11), inc("substitution", "injury", 45, True, added_time=8, player_in_id=12, player_out_id=11), inc("card", "red", 88, False, player_id=21)]},
        {"match_id": third, "incidents": [inc("card", "yellow", 40, True, player_id=11), inc("card", "red", -5, False)]},  # la roja sin jugador es del cuerpo técnico
    ]
    (inputs.data_dir / "2026" / "raw" / "incidents.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    out = root / "web"
    build_web_bundle(inputs.data_dir, inputs.analytics_dir, inputs.analytics_dir, out, seasons=SEASONS, images_dir=inputs.images_dir)
    images = root / "images"
    (images / "players").mkdir(parents=True)
    (images / "teams").mkdir()
    return {"client": TestClient(create_app(bundle_dir=out, images_dir=images)), "played": inputs.played}


def test_the_stints_of_a_match_with_incidents_are_sofascore_and_exact(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][2026][0]}/stints").json()
    assert (body["sources"]["sofascore"], body["sources"]["dechalaca"], body["sources"]["estimado"]) == (2, 0, 2)  # el 22 de Beta no figura en ningún cambio y el 12 de Alfa entra al 53' con 20 minutos (sin salida en los incidentes): sus salidas se estiman
    assert body["players"]["away"][-1]["source"] == "estimado" and body["players"]["home"][0]["source"] == "sofascore"
    assert body["reds"] == [{"minute": 88, "side": "away", "player_id": 21}]
    change = next(item for item in body["changes"] if item["minute"] == 53)
    assert change["in"] == [12] and change["out"] == [11] and change["in"] == [12] and change["out"] == [11]


def test_a_mixed_match_keeps_each_source_in_the_count(world) -> None:
    body = world["client"].get(f"/v1/matches/{world['played'][2026][2]}/stints").json()  # Alfa con incidentes, Gama sin ellos (también sin ficha)
    assert body["sources"]["sofascore"] + body["sources"]["estimado"] == 4 and body["sources"]["sofascore"] >= 1


def test_the_cards_of_the_profile_come_from_the_incidents_and_the_staff_card_is_nobodys(world) -> None:
    client = world["client"]
    body = client.get("/v1/players/11", params={"season": 2026}).json()["season_stats"]
    assert (body["yellow_cards"], body["red_cards"]) == (2, 1)  # dos amarillas; y la roja −5 de un partido en que ya había salido en cambio es suya (red_cards suma `reds`)
    sent_off = client.get("/v1/players/21", params={"season": 2026}).json()["season_stats"]
    assert sent_off["red_cards"] == 1
    gama = client.get("/v1/players/31", params={"season": 2026}).json()["season_stats"]
    assert gama["red_cards"] == 0  # la roja del tercer partido es del cuerpo técnico visitante: no se atribuye
