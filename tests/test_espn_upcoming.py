"""Recolector de partidos programados de Liga 1 desde el API público de ESPN: `gronestats/processing/espn_upcoming.py`."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from gronestats.processing import espn_upcoming as espn

IDS = {"universitario": 2305, "sport huancayo": 33895, "alianza lima": 2311}


def _event(event_id: str, kickoff: str, home: tuple[str, str], away: tuple[str, str], *, state: str = "STATUS_SCHEDULED", time_valid: bool = True, leg: int | None = None,
           series: str | None = None, venue: str | None = "Estadio Monumental de Lima") -> dict[str, Any]:
    competition: dict[str, Any] = {
        "timeValid": time_valid, "status": {"type": {"name": state}}, "venue": {"fullName": venue} if venue else None,
        "competitors": [
            {"homeAway": "home", "team": {"id": home[0], "displayName": home[1]}},
            {"homeAway": "away", "team": {"id": away[0], "displayName": away[1]}},
        ],
    }
    if leg:
        competition["leg"] = {"value": leg}
    if series:
        competition["series"] = {"title": series}
    return {"id": event_id, "date": kickoff, "season": {"year": 2026}, "competitions": [competition]}


class FakeEspn:
    """Responde por día (`...scoreboard?dates=YYYYMMDD`) y guarda las llamadas."""

    def __init__(self, by_day: dict[str, list[dict]]):
        self.by_day, self.calls = by_day, []

    def __call__(self, url: str) -> dict:
        self.calls.append(url)
        day = url.rsplit("dates=", 1)[-1]
        return {"events": self.by_day.get(day, [])}


def test_parse_event_deja_hora_utc_estado_y_marca_de_hora_confirmada() -> None:
    row = espn.parse_event(_event("1", "2026-12-05T01:30Z", ("2685", "Universitario"), ("10318", "Sport Huancayo"), leg=2, series="Playoff Semifinals - 1st Stage"),
                           "liga-1", IDS, fetched_at="2026-12-04T12:00:00+00:00")

    assert row["liga"] == "liga-1" and row["season"] == 2026 and row["source_match_id"] == 1
    assert row["kickoff_utc"] == "2026-12-05T01:30:00+00:00" and row["status"] == "notstarted" and row["time_valid"] is True
    assert (row["home_id"], row["away_id"]) == (2305, 33895)   # ids de SofaScore, que son los del bundle: se cruzan por nombre
    assert row["round"] == 2 and row["round_name"] == "Playoff Semifinals - 1st Stage" and row["venue"] == "Estadio Monumental de Lima" and row["source"] == "espn"


def test_un_equipo_por_definir_queda_sin_id_y_la_hora_sin_confirmar() -> None:
    row = espn.parse_event(_event("2", "2026-12-08T20:00Z", ("131556", "TBD Home"), ("2680", "Alianza Lima"), time_valid=False, leg=1, series="Playoff Finals - 2nd Stage", venue=None),
                           "liga-1", IDS, fetched_at="x")

    assert row["home_id"] is None and row["away_id"] == 2311 and row["time_valid"] is False and row["venue"] is None


def test_los_estados_de_espn_se_traducen_a_los_de_la_api() -> None:
    estado = lambda name: espn.parse_event(_event("3", "2026-12-05T01:30Z", ("1", "A"), ("2", "B"), state=name), "liga-1", {}, fetched_at="x")["status"]   # noqa: E731

    assert [estado(s) for s in ("STATUS_SCHEDULED", "STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_POSTPONED", "STATUS_FULL_TIME", "STATUS_CANCELED")] == [
        "notstarted", "inprogress", "inprogress", "postponed", "finished", "canceled"]


def test_collect_pide_un_dia_por_llamada_y_solo_guarda_lo_que_no_termino() -> None:
    fake = FakeEspn({
        "20261204": [_event("1", "2026-12-05T01:30Z", ("2685", "Universitario"), ("10318", "Sport Huancayo"))],
        "20261205": [_event("2", "2026-12-05T20:00Z", ("1", "A"), ("2", "B"), state="STATUS_FULL_TIME")],
        "20261208": [_event("3", "2026-12-08T20:00Z", ("131556", "TBD Home"), ("2680", "Alianza Lima"), time_valid=False)],
    })

    rows, unresolved = espn.collect(fake, "liga-1", start=date(2026, 12, 4), days=5, name_ids=IDS, fetched_at="x")

    assert [row["source_match_id"] for row in rows] == [1, 3]
    assert len(fake.calls) == 5 and fake.calls[0].endswith("per.1/scoreboard?dates=20261204") and fake.calls[-1].endswith("dates=20261208")
    assert "TBD Home" not in unresolved   # un equipo por definir no es un club sin resolver


def test_collect_informa_los_nombres_que_no_pudo_cruzar() -> None:
    fake = FakeEspn({"20261204": [_event("1", "2026-12-05T01:30Z", ("9", "Club Desconocido"), ("2680", "Alianza Lima"))]})

    _, unresolved = espn.collect(fake, "liga-1", start=date(2026, 12, 4), days=1, name_ids=IDS, fetched_at="x")

    assert unresolved == {"Club Desconocido"}


def test_write_fusiona_por_liga_y_temporada_y_no_deja_temporales(tmp_path: Path) -> None:
    out = tmp_path / "fixtures_espn.parquet"
    old = espn.parse_event(_event("9", "2026-12-01T20:00Z", ("1", "A"), ("2", "B")), "liga-2", {}, fetched_at="viejo")
    espn.write_rows(out, [old], liga="liga-2", season=2026)
    new = espn.parse_event(_event("1", "2026-12-05T01:30Z", ("2685", "Universitario"), ("10318", "Sport Huancayo")), "liga-1", IDS, fetched_at="nuevo")

    espn.write_rows(out, [new], liga="liga-1", season=2026)
    frame = pd.read_parquet(out)

    assert sorted(frame["liga"]) == ["liga-1", "liga-2"] and list(tmp_path.glob("*.tmp")) == []
    espn.write_rows(out, [], liga="liga-1", season=2026)   # una temporada sin partidos pendientes borra los viejos de esa liga, no los de otra
    assert list(pd.read_parquet(out)["liga"]) == ["liga-2"]


def test_main_dry_run_no_hace_llamadas(tmp_path: Path, capsys) -> None:
    fake = FakeEspn({})

    code = espn.main(["--dry-run", "--days", "3", "--out", str(tmp_path / "f.parquet")], get=fake)

    assert code == 0 and fake.calls == [] and not (tmp_path / "f.parquet").exists()
    assert "per.1/scoreboard?dates=" in capsys.readouterr().out
