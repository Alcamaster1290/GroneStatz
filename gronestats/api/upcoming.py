"""Partidos programados que la API superpone a las llaves (fecha y hora de lo que aún no se juega).

Los bundles se construyen con partidos jugados; un partido futuro (la vuelta de hoy, la final) no está en ellos. ``sofascore_upcoming`` baja de SofaScore los partidos sin jugar y en
juego de Liga 1, 2 y 3 a ``gronestats/data/upcoming/fixtures.parquet``; este módulo lo lee y responde por par de equipos. No es parte de un release: se refresca bajando de nuevo ese
archivo, sin reconstruir nada, y ``version`` entra en el ETag de las respuestas que lo usan.

Hay dos fuentes: ``fixtures.parquet`` (SofaScore, Liga 1, 2 y 3) y ``fixtures_espn.parquet`` (ESPN, solo Liga 1, con la final aunque su rival sea «TBD»); un partido en las dos queda con
SofaScore. ESPN marca ``time_valid`` en falso cuando la hora es provisional: ``time_confirmed`` va en falso y la web muestra solo la fecha.

La hora se entrega en hora de Lima (UTC-5, sin horario de verano): es la hora que el aficionado conoce.
"""

from __future__ import annotations

import csv
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from gronestats.web_bundle.parquet_io import read_parquet_frame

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
        self.espn_path = self.path.with_name("fixtures_espn.parquet") if self.path is not None else None
        self.error: str | None = None
        self._frame = pd.DataFrame(columns=list(COLUMNS))
        self._version = "0"
        self._stamp: tuple[float | None, float | None] | None = None
        self._load()

    def _stamps(self) -> tuple[float | None, float | None]:
        return tuple(path.stat().st_mtime if path is not None and path.exists() else None for path in (self.path, self.espn_path))   # type: ignore[return-value]

    def _read(self, path: Path | None, source: str) -> tuple[pd.DataFrame, list[str]]:
        """Un archivo de partidos (sin archivo, vacío); su ``fetched_at`` aparte. Un archivo ilegible no tumba la API: queda el aviso en ``error``."""
        if path is None or not path.exists():
            return pd.DataFrame(columns=list(COLUMNS) + ["time_valid", "source"]), []
        try:
            frame = read_parquet_frame(path)
            missing = [column for column in COLUMNS if column not in frame.columns]
            if missing:
                raise ValueError(f"faltan columnas {missing}")
        except Exception as exc:   # noqa: BLE001
            self.error = f"partidos programados ilegibles ({path.name}): {exc}"
            log.warning(self.error)
            return pd.DataFrame(columns=list(COLUMNS) + ["time_valid", "source"]), []
        fetched = [str(value) for value in frame["fetched_at"].dropna()]
        if "time_valid" not in frame.columns:
            frame["time_valid"] = True
        frame["time_valid"] = frame["time_valid"].astype("boolean").fillna(True)
        frame["source"] = source
        return frame[frame["status"].isin(OPEN_STATUSES)].copy(), fetched

    def _load(self) -> None:
        """Lee las dos fuentes; sin archivos (o ilegibles) no hay partidos y la API sigue como antes. Un partido en las dos queda con SofaScore."""
        self.error, self._frame, self._version = None, pd.DataFrame(columns=list(COLUMNS) + ["time_valid", "source"]), "0"
        self._stamp = self._stamps()
        sofascore, fetched_a = self._read(self.path, "sofascore")
        espn, fetched_b = self._read(self.espn_path, "espn")
        frames = [frame for frame in (sofascore, espn) if len(frame)]
        fetched = fetched_a + fetched_b
        self._version = max(fetched) if fetched else "0"
        if not frames:
            return
        frame = pd.concat(frames, ignore_index=True)
        frame["season"] = pd.to_numeric(frame["season"], errors="coerce").astype("Int64")
        frame["_day"] = frame["kickoff_utc"].astype("string").str[:10]
        frame["_pair"] = [tuple(sorted((int(a), int(b)))) if pd.notna(a) and pd.notna(b) else None for a, b in zip(frame["home_id"], frame["away_id"])]
        known = frame[frame["_pair"].notna()].drop_duplicates(["liga", "season", "_pair", "_day"], keep="first")   # SofaScore va primero: manda
        self._frame = pd.concat([known, frame[frame["_pair"].isna()]], ignore_index=True).drop(columns=["_day", "_pair"])

    def _refresh(self) -> None:
        """Si se volvió a bajar el archivo (cambió su fecha de modificación), se lee de nuevo: no hace falta reiniciar la API."""
        if self._stamps() != self._stamp:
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
                "source_match_id": int(row.source_match_id), "kickoff": _lima(row.kickoff_utc), "status": row.status, "home_id": None if pd.isna(row.home_id) else int(row.home_id), "away_id": None if pd.isna(row.away_id) else int(row.away_id),
                "round_name": _opt(row.round_name), "venue": _opt(row.venue), "time_confirmed": bool(row.time_valid), "source": row.source,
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
        return self._legs(mine[names.str.contains(_stage_pattern(round_contains), regex=True)])


def _stage_pattern(stage: str) -> str:
    """Expresión que reconoce una fase en el nombre de la ronda: `final` no debe coincidir con `semifinal` (ni «Playoff Semifinals») y `final` sí con «Finals»."""
    word = stage.strip().lower()
    if word in ("semifinal", "semifinales", "semifinals"):
        return r"\bsemi-?finals?\b"
    if word in ("final", "finales", "finals"):
        return r"\bfinals?\b"
    return re.escape(word)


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
            leg["kickoff_time_confirmed"] = fixture["time_confirmed"]
        for leg in pending:   # lo puesto a mano completa lo que no hay y corrige una hora provisional; una hora confirmada por la fuente no se toca
            if leg.get("kickoff") is None or leg.get("kickoff_time_confirmed") is False:
                manual = upcoming.manual_leg(liga, season, str(tie.get("id", "")), int(leg["number"]))
                if manual:
                    leg["kickoff"], leg["kickoff_status"], leg["venue"], leg["kickoff_source"], leg["kickoff_time_confirmed"] = manual["kickoff"], "notstarted", manual["venue"], "manual", True
