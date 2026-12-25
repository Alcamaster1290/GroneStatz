"""Partidos programados (SofaScore) que la API superpone a las llaves: `gronestats/api/upcoming.py`."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from gronestats.api.upcoming import Upcoming

COLUMNS = ["liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "home_name", "away_id", "away_name", "round", "round_name", "tournament_name", "venue", "fetched_at"]


def _row(match_id: int, home: int, away: int, kickoff: str, status: str = "notstarted", liga: str = "liga-1", season: int = 2026, round_name: str | None = None) -> dict:
    return {"liga": liga, "season": season, "source_match_id": match_id, "kickoff_utc": kickoff, "status": status, "home_id": home, "home_name": f"T{home}", "away_id": away, "away_name": f"T{away}",
            "round": None, "round_name": round_name, "tournament_name": "Liga 1", "venue": "Estadio", "fetched_at": "2026-12-04T12:00:00+00:00"}


def _write(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "fixtures.parquet"
    frame = pd.DataFrame(rows, columns=COLUMNS)
    frame["season"] = frame["season"].astype("Int64")
    frame.to_parquet(path, index=False)
    return path


def test_sin_archivo_no_hay_partidos_y_no_falla(tmp_path: Path) -> None:
    upcoming = Upcoming(tmp_path / "no-existe.parquet")

    assert upcoming.pair("liga-1", 2026, 1, 2) == []
    assert upcoming.version == "0"


def test_la_hora_sale_en_hora_de_lima_y_ordenada(tmp_path: Path) -> None:
    path = _write(tmp_path, [_row(2, 2, 1, "2026-12-13T20:30:00+00:00"), _row(1, 1, 2, "2026-12-04T01:00:00+00:00")])

    legs = Upcoming(path).pair("liga-1", 2026, 1, 2)

    assert [leg["source_match_id"] for leg in legs] == [1, 2]
    assert legs[0]["kickoff"] == "2026-12-03T20:00:00-05:00"      # 01:00 UTC es el día anterior a las 8 p. m. en Lima
    assert legs[1]["kickoff"] == "2026-12-13T15:30:00-05:00" and (legs[1]["home_id"], legs[1]["away_id"]) == (2, 1)


def test_solo_cuentan_los_partidos_sin_jugar_o_en_juego_de_ese_par_y_esa_liga(tmp_path: Path) -> None:
    path = _write(tmp_path, [
        _row(1, 1, 2, "2026-12-04T20:00:00+00:00", "notstarted"),
        _row(2, 2, 1, "2026-11-29T20:00:00+00:00", "finished"),
        _row(3, 1, 3, "2026-12-08T20:00:00+00:00", "notstarted"),
        _row(4, 1, 2, "2026-12-09T20:00:00+00:00", "inprogress"),
        _row(5, 1, 2, "2026-12-10T20:00:00+00:00", "canceled"),
        _row(6, 1, 2, "2026-12-11T20:00:00+00:00", "notstarted", liga="liga-2"),
        _row(7, 1, 2, "2026-12-12T20:00:00+00:00", "notstarted", season=2025),
    ])

    assert [leg["source_match_id"] for leg in Upcoming(path).pair("liga-1", 2026, 1, 2)] == [1, 4]
    assert [leg["source_match_id"] for leg in Upcoming(path).pair("liga-2", 2026, 2, 1)] == [6]


def test_un_equipo_con_su_fase_sirve_para_una_llave_con_un_lado_por_definir(tmp_path: Path) -> None:
    """La final contra Alianza Lima: el rival aún no se sabe en la llave, pero SofaScore ya puede tener las fechas de la `Final`."""
    path = _write(tmp_path, [_row(1, 9, 5, "2026-12-13T20:30:00+00:00", round_name="Final"), _row(2, 9, 7, "2026-12-05T20:00:00+00:00", round_name="Round 20")])

    legs = Upcoming(path).with_team("liga-1", 2026, 9, round_contains="final")

    assert [leg["source_match_id"] for leg in legs] == [1]


def test_la_version_cambia_cuando_cambia_la_descarga(tmp_path: Path) -> None:
    path = _write(tmp_path, [_row(1, 1, 2, "2026-12-04T20:00:00+00:00")])
    first = Upcoming(path).version
    rows = [_row(1, 1, 2, "2026-12-04T20:00:00+00:00")]
    rows[0]["fetched_at"] = "2026-12-04T18:00:00+00:00"
    path = _write(tmp_path, rows)

    assert Upcoming(path).version != first


def test_un_archivo_roto_se_ignora_con_el_aviso_y_no_tumba_la_api(tmp_path: Path) -> None:
    path = tmp_path / "fixtures.parquet"
    path.write_bytes(b"no es parquet")

    upcoming = Upcoming(path)

    assert upcoming.pair("liga-1", 2026, 1, 2) == []
    assert upcoming.error is not None


# --- superponer a una llave ---------------------------------------------------------------------------------------------------------------

def _tie(stage: str, a: int | None, b: int | None, legs: list[dict]) -> dict:
    team = lambda team_id: {"team_id": team_id, "name": f"T{team_id}"} if team_id is not None else None  # noqa: E731
    return {"id": stage.lower(), "stage": stage, "a": team(a), "b": team(b), "legs": legs}


def _leg(number: int, score: dict | None = None, source: str | None = None) -> dict:
    return {"number": number, "date": "2026-11-29T15:00:00" if score else None, "score": score, "source": source, "status": "finished" if score else None, "home": None, "away": None}


def test_la_vuelta_sin_jugar_recibe_su_fecha_y_la_ida_jugada_no_se_toca(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    upcoming = Upcoming(_write(tmp_path, [_row(1, 1, 2, "2026-12-05T01:00:00+00:00")]))
    ties = [_tie("Semifinal", 1, 2, [_leg(1, {"home": 0, "away": 0}, "real"), _leg(2)])]

    schedule_legs(ties, upcoming, "liga-1", 2026)

    assert ties[0]["legs"][0].get("kickoff") is None
    assert ties[0]["legs"][1]["kickoff"] == "2026-12-04T20:00:00-05:00" and ties[0]["legs"][1]["kickoff_status"] == "notstarted"


def test_la_final_con_un_lado_por_definir_toma_las_fechas_de_su_fase(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    upcoming = Upcoming(_write(tmp_path, [
        _row(1, 9, 5, "2026-12-10T20:00:00+00:00", round_name="Final"), _row(2, 5, 9, "2026-12-13T20:30:00+00:00", round_name="Final"), _row(3, 9, 7, "2026-12-06T20:00:00+00:00", round_name="Round 20"),
    ]))
    ties = [_tie("Final", 9, None, [_leg(1), _leg(2)])]

    schedule_legs(ties, upcoming, "liga-1", 2026)

    assert [leg["kickoff"] for leg in ties[0]["legs"]] == ["2026-12-10T15:00:00-05:00", "2026-12-13T15:30:00-05:00"]


def test_una_llave_sin_nada_programado_queda_como_estaba(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    ties = [_tie("Final", None, None, [_leg(1), _leg(2)])]

    schedule_legs(ties, Upcoming(tmp_path / "no-existe.parquet"), "liga-1", 2026)

    assert all("kickoff" not in leg for leg in ties[0]["legs"])


def test_si_se_vuelve_a_bajar_el_archivo_la_api_lo_recoge_sin_reiniciar(tmp_path: Path) -> None:
    import os

    path = _write(tmp_path, [_row(1, 1, 2, "2026-12-04T20:00:00+00:00")])
    upcoming = Upcoming(path)
    assert [leg["source_match_id"] for leg in upcoming.pair("liga-1", 2026, 1, 2)] == [1]

    rows = [_row(1, 1, 2, "2026-12-04T20:00:00+00:00"), _row(2, 2, 1, "2026-12-13T20:30:00+00:00")]
    rows[0]["fetched_at"] = rows[1]["fetched_at"] = "2026-12-04T22:00:00+00:00"
    _write(tmp_path, rows)
    os.utime(path, (path.stat().st_atime + 5, path.stat().st_mtime + 5))   # el sistema de archivos puede dejar la misma hora de modificación en dos escrituras seguidas

    assert [leg["source_match_id"] for leg in upcoming.pair("liga-1", 2026, 1, 2)] == [1, 2]
    assert upcoming.version == "2026-12-04T22:00:00+00:00"


# --- fechas puestas a mano (lo que SofaScore todavía no lista) ---------------------------------------------------------------------------

def test_una_fecha_manual_completa_la_vuelta_que_sofascore_no_trae(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    (tmp_path / "manual.csv").write_text(
        "liga,season,tie,leg,kickoff,venue,fuente\nliga-1,2026,final,2,2026-12-13T15:30:00-05:00,Estadio Alejandro Villanueva,confirmado por la FPF\n", encoding="utf-8")
    upcoming = Upcoming(_write(tmp_path, []), manual=tmp_path / "manual.csv")
    ties = [_tie("Final", 9, None, [_leg(1), _leg(2)])]

    schedule_legs(ties, upcoming, "liga-1", 2026)

    assert "kickoff" not in ties[0]["legs"][0]
    assert ties[0]["legs"][1]["kickoff"] == "2026-12-13T15:30:00-05:00" and ties[0]["legs"][1]["kickoff_source"] == "manual" and ties[0]["legs"][1]["venue"] == "Estadio Alejandro Villanueva"


def test_lo_de_sofascore_manda_sobre_lo_manual(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    (tmp_path / "manual.csv").write_text("liga,season,tie,leg,kickoff,venue,fuente\nliga-1,2026,semifinal,2,2026-12-09T20:00:00-05:00,,borrador\n", encoding="utf-8")
    upcoming = Upcoming(_write(tmp_path, [_row(1, 1, 2, "2026-12-05T01:30:00+00:00")]), manual=tmp_path / "manual.csv")
    ties = [_tie("Semifinal", 1, 2, [_leg(1, {"home": 0, "away": 0}, "real"), _leg(2)])]

    schedule_legs(ties, upcoming, "liga-1", 2026)

    assert ties[0]["legs"][1]["kickoff"] == "2026-12-04T20:30:00-05:00" and ties[0]["legs"][1].get("kickoff_source") != "manual"


# --- segunda fuente (ESPN) y hora sin confirmar ------------------------------------------------------------------------------------------

ESPN_COLUMNS = COLUMNS + ["time_valid", "source"]


def _espn_row(match_id: int, home: int | None, away: int | None, kickoff: str, *, time_valid: bool, round_name: str, leg: int) -> dict:
    row = _row(match_id, home, away, kickoff, round_name=round_name)
    row.update({"round": leg, "time_valid": time_valid, "source": "espn", "home_name": "TBD" if home is None else f"T{home}", "away_name": "TBD" if away is None else f"T{away}"})
    return row


def _write_espn(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "fixtures_espn.parquet"
    frame = pd.DataFrame(rows, columns=ESPN_COLUMNS)
    for column in ("season", "home_id", "away_id", "round", "source_match_id"):
        frame[column] = frame[column].astype("Int64")
    frame["time_valid"] = frame["time_valid"].astype("boolean")
    frame.to_parquet(path, index=False)
    return path


def test_la_final_con_rival_por_definir_sale_de_espn_con_la_hora_sin_confirmar(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    _write_espn(tmp_path, [
        _espn_row(1, None, 9, "2026-12-08T20:00:00+00:00", time_valid=False, round_name="Playoff Finals - 2nd Stage", leg=1),
        _espn_row(2, 9, None, "2026-12-13T20:00:00+00:00", time_valid=False, round_name="Playoff Finals - 2nd Stage", leg=2),
        _espn_row(3, 7, 9, "2026-12-04T20:00:00+00:00", time_valid=True, round_name="Playoff Semifinals - 1st Stage", leg=2),   # «Semifinals» no es «Final»
    ])
    upcoming = Upcoming(tmp_path / "fixtures.parquet")
    ties = [_tie("Final", 9, None, [_leg(1), _leg(2)])]

    schedule_legs(ties, upcoming, "liga-1", 2026)

    assert [leg["kickoff"] for leg in ties[0]["legs"]] == ["2026-12-08T15:00:00-05:00", "2026-12-13T15:00:00-05:00"]
    assert [leg["kickoff_time_confirmed"] for leg in ties[0]["legs"]] == [False, False]


def test_si_un_partido_esta_en_las_dos_fuentes_manda_sofascore(tmp_path: Path) -> None:
    from gronestats.api.upcoming import schedule_legs

    _write(tmp_path, [_row(1, 1, 2, "2026-12-05T01:30:00+00:00")])
    _write_espn(tmp_path, [_espn_row(7, 1, 2, "2026-12-05T01:00:00+00:00", time_valid=False, round_name="Playoff Semifinals - 1st Stage", leg=2)])
    ties = [_tie("Semifinal", 1, 2, [_leg(1, {"home": 0, "away": 0}, "real"), _leg(2)])]

    schedule_legs(ties, Upcoming(tmp_path / "fixtures.parquet"), "liga-1", 2026)

    leg = ties[0]["legs"][1]
    assert leg["kickoff"] == "2026-12-04T20:30:00-05:00" and leg["kickoff_time_confirmed"] is True


def test_with_team_distingue_final_de_semifinal(tmp_path: Path) -> None:
    path = _write(tmp_path, [_row(1, 9, 5, "2026-12-10T20:00:00+00:00", round_name="Semifinal"), _row(2, 9, 5, "2026-12-13T20:00:00+00:00", round_name="Final")])

    assert [leg["source_match_id"] for leg in Upcoming(path).with_team("liga-1", 2026, 9, round_contains="final")] == [2]
    assert [leg["source_match_id"] for leg in Upcoming(path).with_team("liga-1", 2026, 9, round_contains="semifinal")] == [1]


def test_lo_manual_corrige_una_hora_provisional_pero_no_una_confirmada(tmp_path: Path) -> None:
    """ESPN deja la final a las 15:00 con la hora provisional; la hora publicada por un medio (a mano) la corrige. Una hora confirmada por la fuente no se toca."""
    from gronestats.api.upcoming import schedule_legs

    _write_espn(tmp_path, [
        _espn_row(1, None, 9, "2026-12-08T20:00:00+00:00", time_valid=False, round_name="Playoff Finals - 2nd Stage", leg=1),
        _espn_row(2, 9, None, "2026-12-13T20:00:00+00:00", time_valid=False, round_name="Playoff Finals - 2nd Stage", leg=2),
    ])
    (tmp_path / "manual.csv").write_text("liga,season,tie,leg,kickoff,venue,fuente\nliga-1,2026,final,2,2026-12-13T17:00:00-05:00,Estadio Alejandro Villanueva,Depor 2026-12-04\n", encoding="utf-8")
    ties = [_tie("Final", 9, None, [_leg(1), _leg(2)])]

    schedule_legs(ties, Upcoming(tmp_path / "fixtures.parquet"), "liga-1", 2026)

    ida, vuelta = ties[0]["legs"]
    assert ida["kickoff"] == "2026-12-08T15:00:00-05:00" and ida["kickoff_time_confirmed"] is False   # sin dato manual: queda la fecha de ESPN, sin hora
    assert vuelta["kickoff"] == "2026-12-13T17:00:00-05:00" and vuelta["kickoff_time_confirmed"] is True and vuelta["kickoff_source"] == "manual" and vuelta["venue"] == "Estadio Alejandro Villanueva"
