"""Partidos programados que la API superpone a las llaves (fecha y hora de lo que aún no se juega).

Los bundles se construyen con partidos jugados; un partido futuro (la vuelta de hoy, la final) no está en ellos. ``sofascore_upcoming`` baja de SofaScore los partidos sin jugar y en
juego de Liga 1, 2 y 3 a ``gronestats/data/upcoming/fixtures.parquet``; este módulo lo lee y responde por par de equipos. No es parte de un release: se refresca bajando de nuevo ese
archivo, sin reconstruir nada, y ``version`` entra en el ETag de las respuestas que lo usan.

La hora se entrega en hora de Lima (UTC-5, sin horario de verano): es la hora que el aficionado conoce.
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

log = logging.getLogger(__name__)

LIMA = timezone(timedelta(hours=-5))
OPEN_STATUSES = ("notstarted", "inprogress", "postponed")   # lo que todavía no terminó: sin jugar, en juego o aplazado (con su nueva fecha, si la hay)
COLUMNS = ("liga", "season", "source_match_id", "kickoff_utc", "status", "home_id", "away_id", "round_name", "venue", "fetched_at")


def _lima(kickoff_utc: Any) -> str | None:
    if kickoff_utc is None or pd.isna(kickoff_utc):
        return None
    moment = datetime.fromisoformat(str(kickoff_utc))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(LIMA).isoformat()


def _opt(value: Any) -> Any:
    return None if value is None or (not isinstance(value, str) and pd.isna(value)) else value


class Upcoming:
    """Los partidos sin jugar de ``fixtures.parquet``; sin archivo (o ilegible) no hay ninguno y la API sigue como antes."""

    def __init__(self, path: Path | None, manual: Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self.manual_path = Path(manual) if manual is not None else (self.path.with_name("manual.csv") if self.path is not None else None)
        self.error: str | None = None
        self._frame = pd.DataFrame(columns=list(COLUMNS))
        self._version = "0"
        self._stamp: float | None = None
        self._load()

    def _load(self) -> None:
        """Lee el archivo; sin él (o ilegible) no hay partidos y la API sigue como antes."""
        self.error, self._frame, self._version = None, pd.DataFrame(columns=list(COLUMNS)), "0"
        self._stamp = self.path.stat().st_mtime if self.path is not None and self.path.exists() else None
        if self._stamp is None:
            return
        try:
            frame = pd.read_parquet(self.path)
            missing = [column for column in COLUMNS if column not in frame.columns]
            if missing:
                raise ValueError(f"faltan columnas {missing}")
        except Exception as exc:   # noqa: BLE001  un archivo roto no tumba la API
            self.error = f"partidos programados ilegibles: {exc}"
            log.warning(self.error)
            return
        fetched = frame["fetched_at"].dropna()
        self._version = str(fetched.max()) if len(fetched) else "0"
        frame = frame[frame["status"].isin(OPEN_STATUSES)].copy()
        frame["season"] = pd.to_numeric(frame["season"], errors="coerce").astype("Int64")
        self._frame = frame

    def _refresh(self) -> None:
        """Si se volvió a bajar el archivo (cambió su fecha de modificación), se lee de nuevo: no hace falta reiniciar la API."""
        stamp = self.path.stat().st_mtime if self.path is not None and self.path.exists() else None
        if stamp != self._stamp:
            self._load()

    def manual_leg(self, liga: str, season: int, tie: str, leg: int) -> dict[str, Any] | None:
        """La fecha de un partido puesta a mano en ``manual.csv`` (``liga,season,tie,leg,kickoff,venue,fuente``), para lo que SofaScore todavía no lista. ``tie`` es el id de la llave
        (`semifinal`, `final`...); ``kickoff`` ya va en hora de Lima. Se lee en cada consulta: un archivo pequeño que cambia a mano."""
        if self.manual_path is None or not self.manual_path.exists():
            return None
        with self.manual_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if (row.get("liga"), row.get("season"), (row.get("tie") or "").strip().lower(), row.get("leg")) == (liga, str(season), tie.strip().lower(), str(leg)) and (row.get("kickoff") or "").strip():
                    return {"kickoff": row["kickoff"].strip(), "venue": (row.get("venue") or "").strip() or None, "fuente": (row.get("fuente") or "").strip() or None}
        return None

    @property
    def version(self) -> str:
        self._refresh()
        return self._version

    def _legs(self, frame: pd.DataFrame) -> list[dict[str, Any]]:
        legs = [
            {
                "source_match_id": int(row.source_match_id), "kickoff": _lima(row.kickoff_utc), "status": row.status, "home_id": int(row.home_id), "away_id": int(row.away_id),
                "round_name": _opt(row.round_name), "venue": _opt(row.venue),
            }
            for row in frame.itertuples()
        ]
        return sorted(legs, key=lambda leg: (leg["kickoff"] is None, leg["kickoff"] or "", leg["source_match_id"]))

    def pair(self, liga: str, season: int, team_a: int, team_b: int) -> list[dict[str, Any]]:
        """Los partidos sin jugar entre dos equipos (en cualquier orden de local), por fecha."""
        self._refresh()
        frame = self._frame
        if frame.empty:
            return []
        mine = frame[(frame["liga"] == liga) & (frame["season"] == season)]
        mine = mine[((mine["home_id"] == team_a) & (mine["away_id"] == team_b)) | ((mine["home_id"] == team_b) & (mine["away_id"] == team_a))]
        return self._legs(mine)

    def with_team(self, liga: str, season: int, team: int, *, round_contains: str) -> list[dict[str, Any]]:
        """Los partidos sin jugar de un equipo cuya fase contiene ``round_contains``: para una llave con un lado por definir (la final cuyo rival sale de la semifinal)."""
        self._refresh()
        frame = self._frame
        if frame.empty:
            return []
        mine = frame[(frame["liga"] == liga) & (frame["season"] == season) & ((frame["home_id"] == team) | (frame["away_id"] == team))]
        names = mine["round_name"].astype("string").str.lower().fillna("")
        return self._legs(mine[names.str.contains(round_contains.lower(), regex=False)])


def _stage_word(stage: str) -> str:
    """La palabra de la fase que busca ``with_team``: `Semifinal` y `Final` son lo que SofaScore pone en el nombre de la ronda."""
    return stage.strip().lower()


def schedule_legs(ties: list[dict[str, Any]], upcoming: Upcoming, liga: str, season: int) -> None:
    """Pone fecha y hora (``kickoff``, ``kickoff_status``, ``venue``) a los partidos sin jugar de cada llave; modifica ``ties`` en el sitio.

    Con los dos equipos conocidos se buscan sus partidos sin jugar; con uno solo (la final cuyo rival sale de la semifinal) se toman los de ese equipo en la fase de la llave. Los partidos
    se reparten en orden entre las vueltas que aún no tienen marcador; un partido jugado nunca se toca, y sin partidos programados la llave queda como estaba."""
    for tie in ties:
        a, b = tie.get("a"), tie.get("b")
        a_id, b_id = (a or {}).get("team_id"), (b or {}).get("team_id")
        if a_id is not None and b_id is not None:
            fixtures = upcoming.pair(liga, season, int(a_id), int(b_id))
        elif a_id is not None or b_id is not None:
            fixtures = upcoming.with_team(liga, season, int(a_id if a_id is not None else b_id), round_contains=_stage_word(tie.get("stage", "")))
        else:
            fixtures = []
        pending = sorted((leg for leg in tie.get("legs", []) if leg.get("score") is None), key=lambda item: item["number"])
        for leg, fixture in zip(pending, fixtures):
            leg["kickoff"], leg["kickoff_status"], leg["venue"] = fixture["kickoff"], fixture["status"], fixture["venue"]
        for leg in pending:   # lo que SofaScore no trae se completa con lo puesto a mano; lo de SofaScore manda
            if leg.get("kickoff") is None:
                manual = upcoming.manual_leg(liga, season, str(tie.get("id", "")), int(leg["number"]))
                if manual:
                    leg["kickoff"], leg["kickoff_status"], leg["venue"], leg["kickoff_source"] = manual["kickoff"], "notstarted", manual["venue"], "manual"
