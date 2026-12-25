"""F3: el cruce de los ascensos de Liga 2 y 3 con el ganador de la serie que los decide (`crosscheck_movements`) y el cálculo de esos ganadores desde las tablas del paquete de competiciones."""

from __future__ import annotations

import pandas as pd
import pytest

from gronestats.analysis.club_movements import CSV_COLUMNS, CROSSCHECK_KIND, crosscheck_movements, load_movement_exceptions, movement_crosscheck_gaps, series_winners

SERIES_COLUMNS = ["liga", "season", "phase", "group_key", "name", "winner_id", "definition"]


def _movement(**changes) -> dict:
    base = {"club_id": "5282", "liga": "liga-2", "temporada": 2026, "tipo": "ascenso", "momento": "fin_de_temporada", "fecha": "", "desde_liga": "liga-2", "hacia_liga": "liga-1",
            "motivo": "Campeón de la Liga 2 2026", "partidos_afectados": "", "fuentes": "https://ejemplo.org", "confianza": "alta"}
    return base | changes


def _movements(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=list(CSV_COLUMNS))


def _series(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=SERIES_COLUMNS)


FINAL = ("liga-2", 2026, "definiciones", "final", "Final", "5282", None)
SECOND = ("liga-2", 2026, "definiciones", "final-por-el-segundo-ascenso", "Final por el segundo ascenso", "252245", None)
SEMI = ("liga-2", 2026, "definiciones", "semifinal-1", "Semifinal 1", "511207", None)


def test_promotions_that_match_their_series_leave_no_gap() -> None:
    moves = _movements(_movement(), _movement(club_id="252245", motivo="Ganó el partido por el segundo ascenso"))

    assert crosscheck_movements(moves, _series(FINAL, SECOND, SEMI)) == []


def test_a_promotion_of_a_club_that_won_no_deciding_series_is_a_gap() -> None:
    gaps = crosscheck_movements(_movements(_movement(club_id="511207")), _series(FINAL, SECOND, SEMI))  # ganó una semifinal, no la final ni el segundo ascenso

    reasons = [gap["reason"] for gap in gaps]
    assert any("511207" in reason and "no ganó" in reason for reason in reasons)
    assert {gap["kind"] for gap in gaps} == {CROSSCHECK_KIND} and all(gap["category"] != "sin_explicar" for gap in gaps)  # avisa, no bloquea el modo estricto


def test_the_winner_of_a_deciding_series_without_a_promotion_row_is_a_gap() -> None:
    gaps = crosscheck_movements(_movements(_movement()), _series(FINAL, SECOND))

    assert len(gaps) == 1 and "252245" in gaps[0]["reason"] and "ningún ascenso" in gaps[0]["reason"]
    assert (gaps[0]["liga"], gaps[0]["season"], gaps[0]["group_key"]) == ("liga-2", 2026, "final-por-el-segundo-ascenso")


def test_a_deciding_series_without_a_winner_is_a_gap_when_a_promotion_depends_on_it() -> None:
    undecided = ("liga-2", 2026, "definiciones", "final", "Final", None, "definición no registrada en el origen")

    gaps = crosscheck_movements(_movements(_movement(), _movement(club_id="252245")), _series(undecided, SECOND))

    assert any("sin ganador" in gap["reason"] and gap["group_key"] == "final" for gap in gaps)


def test_seasons_or_leagues_without_deciding_series_are_not_checked() -> None:
    liga1 = _movement(club_id="1", liga="liga-1", desde_liga="liga-1", hacia_liga="liga-2", tipo="descenso")
    old = _movement(club_id="63760", temporada=2022)  # Liga 2 2022 no está en el paquete

    assert crosscheck_movements(_movements(liga1, old), _series()) == []
    gaps = crosscheck_movements(_movements(liga1, old, _movement(), _movement(club_id="252245")), _series(FINAL, SECOND))
    assert gaps == []  # ni la fila de Liga 1 ni la de 2022 piden una serie que no existe


def test_an_accepted_exception_silences_its_gap_and_only_its_gap() -> None:
    # Liga 2 2024: los dos finalistas ascendían; el subcampeón perdió la final y aun así subió
    moves = _movements(_movement(club_id="306660", temporada=2024), _movement(club_id="511206", temporada=2024))
    final_2024 = ("liga-2", 2024, "reducido", "final", "Final", "306660", None)
    exceptions = pd.DataFrame([{"club_id": "511206", "liga": "liga-2", "season": 2024, "tipo": "ascenso", "motivo": "Ambos finalistas ascendían"}])

    assert len(crosscheck_movements(moves, _series(final_2024))) == 1
    assert crosscheck_movements(moves, _series(final_2024), exceptions) == []


def test_only_public_rows_are_checked() -> None:
    assert crosscheck_movements(_movements(_movement(club_id="511207", confianza="baja")), _series(FINAL, SECOND, SEMI)) == [
        gap for gap in crosscheck_movements(_movements(), _series(FINAL, SECOND, SEMI))
    ]


def test_the_exceptions_csv_loads_with_bom_and_crlf_and_needs_a_reason(tmp_path) -> None:
    path = tmp_path / "movimientos_excepciones.csv"
    path.write_bytes("﻿club_id,liga,season,tipo,motivo\r\n511206,liga-2,2024,ascenso,\"Ambos finalistas ascendían, por reglamento\"\r\n".encode("utf-8"))

    frame = load_movement_exceptions(path)

    assert frame.to_dict("records") == [{"club_id": "511206", "liga": "liga-2", "season": 2024, "tipo": "ascenso", "motivo": "Ambos finalistas ascendían, por reglamento"}]
    path.write_bytes("﻿club_id,liga,season,tipo,motivo\r\n511206,liga-2,2024,ascenso,\r\n".encode("utf-8"))
    with pytest.raises(ValueError, match="motivo"):
        load_movement_exceptions(path)
    assert load_movement_exceptions(tmp_path / "no-existe.csv").empty


# --- los ganadores, con la misma regla que la API (global y, si empata, penales) ---------------------------------------------------------------

def _tables(legs: list[tuple], n_expected: int, key: str = "final") -> dict[str, pd.DataFrame]:
    groups = pd.DataFrame([{"liga": "liga-2", "season": 2026, "phase": "definiciones", "group_key": key, "name": key.title(), "kind": "serie", "n_expected": n_expected}])
    group_teams = pd.DataFrame([{"liga": "liga-2", "season": 2026, "phase": "definiciones", "group_key": key, "club_key": club} for club in ("usm", "ada-jaen")])
    matches = pd.DataFrame([
        {"liga": "liga-2", "season": 2026, "phase": "definiciones", "group_key": key, "date": date, "home_key": home, "away_key": away, "home_score": hs, "away_score": as_, "home_pens": hp, "away_pens": ap}
        for date, home, away, hs, as_, hp, ap in legs
    ])
    teams = pd.DataFrame({"club_key": ["usm", "ada-jaen"], "team_id": [5282, 511207]})
    return {"groups": groups, "group_teams": group_teams, "matches": matches, "teams": teams}


def test_the_winner_is_the_global_leader_with_its_club_id() -> None:
    tables = _tables([("2026-11-29", "ada-jaen", "usm", 1, 0, None, None), ("2026-12-06", "usm", "ada-jaen", 4, 1, None, None)], 2)  # USM 4-2 en el global

    winners = series_winners(tables)

    assert winners[["group_key", "winner_id"]].to_dict("records") == [{"group_key": "final", "winner_id": "5282"}]


def test_a_tied_global_is_decided_by_penalties_and_an_incomplete_series_has_no_winner() -> None:
    tied = _tables([("2026-11-29", "ada-jaen", "usm", 1, 0, None, None), ("2026-12-06", "usm", "ada-jaen", 1, 0, 3, 4)], 2)
    open_series = _tables([("2026-11-29", "ada-jaen", "usm", 1, 0, None, None)], 2)

    assert series_winners(tied)["winner_id"].tolist() == ["511207"]
    assert series_winners(open_series)["winner_id"].tolist() == [None]


def _support(tmp_path, *rows: dict, exceptions: str | None = None):
    pd.DataFrame(list(rows), columns=list(CSV_COLUMNS)).to_csv(tmp_path / "movimientos_clubes.csv", index=False, encoding="utf-8-sig")
    if exceptions is not None:
        (tmp_path / "movimientos_excepciones.csv").write_bytes(("﻿club_id,liga,season,tipo,motivo\r\n" + exceptions).encode("utf-8"))
    return tmp_path


def test_the_build_helper_reads_the_support_csvs_and_returns_gap_rows(tmp_path) -> None:
    tables = _tables([("2026-11-29", "ada-jaen", "usm", 1, 0, None, None), ("2026-12-06", "usm", "ada-jaen", 4, 1, None, None)], 2)
    support = _support(tmp_path, _movement(club_id="511207"))

    gaps = movement_crosscheck_gaps(tables, support)

    assert sorted(gap["reason"].split(" ")[0] for gap in gaps) == ["511207", "5282"]  # ADA Jaén no ganó la final; USM la ganó y no tiene ascenso
    assert set(gaps[0]) == {"liga", "season", "phase", "group_key", "kind", "category", "home_key", "away_key", "match_id", "scope", "reason", "source"}
    silenced = _support(tmp_path, _movement(club_id="511207"), exceptions="511207,liga-2,2026,ascenso,prueba\r\n5282,liga-2,2026,ascenso,prueba\r\n")
    assert movement_crosscheck_gaps(tables, silenced) == []


def test_the_build_helper_never_stops_the_competitions_release(tmp_path) -> None:
    tables = _tables([("2026-12-13", "usm", "ada-jaen", 2, 0, None, None)], 1)
    (tmp_path / "movimientos_clubes.csv").write_text("club_id\n1\n", encoding="utf-8")  # columnas que faltan: el cruce avisa, no rompe

    gaps = movement_crosscheck_gaps(tables, tmp_path)

    assert len(gaps) == 1 and "no se pudo" in gaps[0]["reason"]
    assert movement_crosscheck_gaps(tables, tmp_path / "sin-archivos") == []  # sin CSV de movimientos no hay nada que cruzar


def test_the_identity_map_gives_the_unified_club_id() -> None:
    tables = _tables([("2026-12-13", "usm", "ada-jaen", 2, 0, None, None)], 1)
    identity = pd.DataFrame({"club_key": ["usm"], "club_id": ["usm-historico"], "nota": ["prueba"]})

    assert series_winners(tables, identity)["winner_id"].tolist() == ["usm-historico"]


def test_the_competitions_manifest_hashes_every_csv_the_crosscheck_reads(tmp_path) -> None:
    """`known_gaps` depende de los movimientos, la identidad, las excepciones y el registro: el manifiesto guarda su hash para saber con qué se construyó."""
    from gronestats.web_bundle import competitions_build as cb
    from tests.fixtures.competitions_inputs import SEASON, make_competition_inputs

    inputs = make_competition_inputs(tmp_path)
    names = ("movimientos_clubes.csv", "club_identidad.csv", "movimientos_excepciones.csv", "clubes_registro.csv")
    for name in names:
        (inputs.support_dir / name).write_bytes(b"\xef\xbb\xbfclub_id\r\n")

    assembly = cb.assemble_competitions(inputs.data_root, inputs.support_dir, seasons={"liga-2": (SEASON,)})

    assert set(names) <= set(cb.SUPPORT_FILES)
    assert all(len(assembly.inputs[name]) == 8 for name in names)
    assert cb.SUPPORT_FILES[:6] == ("competiciones_estructura.csv", "competiciones_partidos.csv", "competiciones_ajustes_tabla.csv", "competiciones_huecos.csv", "dechalaca_alias_clubes.csv", "competiciones_escudos.csv")  # los de antes, en su orden

