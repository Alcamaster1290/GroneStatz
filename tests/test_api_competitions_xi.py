"""La ficha de un partido de Liga 2 o 3 trae, por jugador, su lugar en la lista del club (`seq`) y, en los titulares de un club con exactamente 11, la posición estimada (`est_x`, `est_y`).

Se llama a `match_detail` sobre un release escrito a mano (`tests/fixtures/competitions_bundle.py`) al que se le cambian las alineaciones del primer partido de Liga 2 2025 (Alfa FC-Beta FC).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from gronestats.analysis.xi_estimate import XI_TABLE
from gronestats.api.competitions import match_detail
from gronestats.api.competitions_store import CompetitionRelease
from tests.fixtures.competitions_bundle import _frame, write_competitions_bundle

SLUG = "2025-04-05-alfa-fc-beta-fc"
MATCH_ID = 100
OLD_KEYS = {"player_key", "player", "shirt", "starter", "played", "minute_in", "minute_out", "minutes", "rating", "goals", "own_goals", "yellow", "red"}


def _row(club: str, seq: int | None, *, starter: bool, shirt: int | None = None) -> dict:
    return {
        "match_id": MATCH_ID, "club_key": club, "player_key": f"{club} {seq}", "player": f"Jugador {club} {seq}", "shirt": shirt if shirt is not None else (50 - (seq or 0)), "starter": starter,
        "played": True, "minute_in": None if starter else 60, "minute_out": None, "minutes": 90 if starter else 30, "rating": 12.0, "seq": seq,
    }


def _release(root: Path, home: list[dict], away: list[dict]) -> CompetitionRelease:
    """Un release con las alineaciones del partido sustituidas por `home` y `away` (el dorsal va al revés que `seq`: la respuesta sale ordenada por dorsal, no por lugar)."""
    path = write_competitions_bundle(root)
    for folder in (path, root / "current"):
        table = pd.read_parquet(folder / "lineups.parquet")
        others = table[table["match_id"] != MATCH_ID].to_dict("records")
        _frame("lineups", others + home + away).to_parquet(folder / "lineups.parquet", index=False)
    return CompetitionRelease(path)


def _eleven(club: str, first: int = 0, skip: tuple[int, ...] = ()) -> list[dict]:
    """11 titulares con `seq` consecutivos desde `first`, salvo los de `skip` (huecos), y tres suplentes a continuación."""
    seqs = [s for s in range(first, first + 11 + len(skip)) if s not in skip]
    last = seqs[-1]
    return [_row(club, s, starter=True) for s in seqs] + [_row(club, last + n, starter=False) for n in (1, 2, 3)]


def _estimated(players: list[dict]) -> dict[int, tuple[float, float]]:
    return {p["seq"]: (p["est_x"], p["est_y"]) for p in players if p["est_x"] is not None}


def test_cada_jugador_trae_seq_y_la_posicion_estimada_de_los_titulares_de_un_club_con_once(tmp_path: Path) -> None:
    release = _release(tmp_path, _eleven("alfa-fc"), _eleven("beta-fc"))
    lineups = match_detail(release, "liga-2", 2025, SLUG)["lineups"]

    for side in ("home", "away"):
        players = lineups[side]
        assert len(players) == 14 and all(set(p) == OLD_KEYS | {"seq", "est_x", "est_y"} for p in players)
        starters = [p for p in players if p["starter"]]
        assert sorted(p["seq"] for p in starters) == list(range(11))
        assert _estimated(players) == {seq: XI_TABLE[seq] for seq in range(11)}                  # cada titular, en el par de su lugar (no en el de su fila de la respuesta)
        assert all(type(p["est_x"]) is float and type(p["est_y"]) is float for p in starters)
        assert min(starters, key=lambda p: p["est_x"])["seq"] == 0                                # el primero de la lista es el arquero: el más retrasado


def test_los_suplentes_traen_su_lugar_pero_nunca_posicion_estimada(tmp_path: Path) -> None:
    release = _release(tmp_path, _eleven("alfa-fc"), _eleven("beta-fc"))
    for players in match_detail(release, "liga-2", 2025, SLUG)["lineups"].values():
        subs = [p for p in players if not p["starter"]]
        assert sorted(p["seq"] for p in subs) == [11, 12, 13]
        assert all(p["est_x"] is None and p["est_y"] is None for p in subs)


def test_un_club_sin_exactamente_once_titulares_no_se_dibuja_y_el_rival_si(tmp_path: Path) -> None:
    away = [_row("beta-fc", s, starter=True) for s in range(10)] + [_row("beta-fc", s, starter=False) for s in (10, 11)]   # 10 titulares
    lineups = match_detail(_release(tmp_path, _eleven("alfa-fc"), away), "liga-2", 2025, SLUG)["lineups"]

    assert len(_estimated(lineups["home"])) == 11
    assert all(p["est_x"] is None and p["est_y"] is None for p in lineups["away"]) and sorted(p["seq"] for p in lineups["away"]) == list(range(12))   # `seq` sí, para todos


def test_doce_titulares_tampoco_se_dibujan(tmp_path: Path) -> None:
    twelve = [_row("alfa-fc", s, starter=True) for s in range(12)] + [_row("alfa-fc", 12, starter=False)]
    lineups = match_detail(_release(tmp_path, twelve, _eleven("beta-fc")), "liga-2", 2025, SLUG)["lineups"]

    assert all(p["est_x"] is None and p["est_y"] is None for p in lineups["home"]) and len(_estimated(lineups["away"])) == 11


def test_un_seq_nulo_en_un_titular_anula_al_club_entero(tmp_path: Path) -> None:
    home = _eleven("alfa-fc")
    home[4]["seq"] = None
    lineups = match_detail(_release(tmp_path, home, _eleven("beta-fc")), "liga-2", 2025, SLUG)["lineups"]

    assert all(p["est_x"] is None and p["est_y"] is None for p in lineups["home"])
    assert sum(p["seq"] is None for p in lineups["home"]) == 1 and len(_estimated(lineups["away"])) == 11   # el nulo se queda nulo (no se inventa 0) y el rival no depende


def test_un_hueco_en_seq_o_un_suplente_intercalado_no_mueven_a_nadie(tmp_path: Path) -> None:
    gap = _eleven("alfa-fc", skip=(5,))                                  # seq 0-4 y 6-11 (la fila 5 era una repetida que se quitó)
    between = [_row("beta-fc", s, starter=(s != 3)) for s in range(12)]  # un suplente en el lugar 3: los titulares son 0, 1, 2 y 4-11
    lineups = match_detail(_release(tmp_path, gap, between), "liga-2", 2025, SLUG)["lineups"]

    home, away = _estimated(lineups["home"]), _estimated(lineups["away"])
    assert sorted(home) == [0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11] and [home[s] for s in sorted(home)] == list(XI_TABLE)
    assert sorted(away) == [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11] and [away[s] for s in sorted(away)] == list(XI_TABLE)


def test_con_los_datos_de_hoy_cada_alineacion_trae_seq_y_sin_once_titulares_no_hay_posicion(tmp_path: Path) -> None:
    release = CompetitionRelease(write_competitions_bundle(tmp_path))      # el fixture trae 2 titulares y 2 suplentes por club
    lineups = match_detail(release, "liga-2", 2025, SLUG)["lineups"]

    for players in lineups.values():
        assert [p["seq"] for p in players] == [0, 1, 2, 3] and all(set(p) == OLD_KEYS | {"seq", "est_x", "est_y"} for p in players)
        assert all(p["est_x"] is None and p["est_y"] is None for p in players)


def test_el_resto_de_la_respuesta_no_cambia(tmp_path: Path) -> None:
    before = match_detail(CompetitionRelease(write_competitions_bundle(tmp_path / "a")), "liga-2", 2025, SLUG)
    after = match_detail(_release(tmp_path / "b", _eleven("alfa-fc"), _eleven("beta-fc")), "liga-2", 2025, SLUG)

    assert set(before) == set(after)
    for key in set(before) - {"lineups"}:
        assert before[key] == after[key], key


def test_el_orden_de_la_respuesta_sigue_siendo_titulares_primero_por_dorsal(tmp_path: Path) -> None:
    players = match_detail(_release(tmp_path, _eleven("alfa-fc"), _eleven("beta-fc")), "liga-2", 2025, SLUG)["lineups"]["home"]

    assert [p["starter"] for p in players] == [True] * 11 + [False] * 3
    assert [p["shirt"] for p in players[:11]] == sorted(p["shirt"] for p in players[:11])
