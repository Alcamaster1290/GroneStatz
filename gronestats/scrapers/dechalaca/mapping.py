from __future__ import annotations

import csv
import difflib
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .normalize import parse_fecha, person_key  # noqa: F401  (parse_fecha se reexporta)

OUTPUT_COLUMNS = ["season", "match_id", "team_id", "team", "manager", "manager_key", "manager_display", "source_slug"]


def norm_team(name: str | None) -> str:
    base = unicodedata.normalize("NFKD", name or "")
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", base).strip()


def display_name(manager: str | None) -> str | None:
    """`Aparicio, Kenji` -> `Kenji Aparicio`; el nombre original se conserva aparte."""
    if not manager or not manager.strip():
        return None
    if "," in manager:
        last, first = (part.strip() for part in manager.split(",", 1))
        return f"{first} {last}".strip()
    return manager.strip()


def load_aliases(path: Path | None) -> dict[str, int]:
    """Tabla `dechalaca_nombre,team_id` revisada a mano (puede no existir todavía)."""
    if path is None or not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {norm_team(r["dechalaca_nombre"]): int(r["team_id"]) for r in csv.DictReader(fh) if r.get("team_id")}


def bundle_aliases(teams: pd.DataFrame) -> dict[str, int]:
    """Los nombres del propio bundle valen como alias: un club que se llama igual no necesita fila manual."""
    out: dict[str, int] = {}
    for row in teams.to_dict("records"):
        for col in ("name", "full_name"):
            key = norm_team(row.get(col))
            if key:
                out.setdefault(key, int(row["team_id"]))
    return out


def suggest_aliases(unknown: list[str], teams: pd.DataFrame, *, top: int = 3) -> list[dict]:
    """Para cada nombre sin alias, los clubes del bundle más parecidos (solo una sugerencia, nunca se aplica sola)."""
    names = {int(r["team_id"]): r["name"] for r in teams.to_dict("records")}
    keys = {tid: norm_team(n) for tid, n in names.items()}
    rows = []
    for raw in sorted(set(unknown)):
        ranked = sorted(keys.items(), key=lambda kv: difflib.SequenceMatcher(None, norm_team(raw), kv[1]).ratio(), reverse=True)[:top]
        rows.append({"dechalaca_nombre": raw, "sugerencias": " | ".join(f"{names[tid]} ({tid})" for tid, _ in ranked)})
    return rows


def match_to_bundle(
    ficha: pd.DataFrame,
    bundle: pd.DataFrame,
    aliases: dict[str, int],
    *,
    tolerance_days: int = 1,
) -> tuple[list[dict], list[dict]]:
    """Une cada ficha con un partido del bundle por (local, visitante) y fecha ±`tolerance_days`.

    `ficha` trae `slug, fecha, local, visitante, dt_local, dt_visitante`; `bundle`, `match_id, date, home_id, away_id`.
    Devuelve (filas `match_id, team_id, manager, slug`, fichas sin pareja o ambiguas con su motivo).
    """
    games = bundle.assign(day=pd.to_datetime(bundle["date"]).dt.date)
    rows: list[dict] = []
    unmatched: list[dict] = []
    for f in ficha.to_dict("records"):
        day = parse_fecha(f.get("fecha"))
        home, away = aliases.get(norm_team(f["local"])), aliases.get(norm_team(f["visitante"]))
        if day is None:
            unmatched.append({**f, "motivo": "sin fecha"})
            continue
        if home is None or away is None:
            faltan = [n for n, t in ((f["local"], home), (f["visitante"], away)) if t is None]
            unmatched.append({**f, "motivo": "club sin alias: " + ", ".join(faltan)})
            continue
        hits = games[
            (games["home_id"] == home)
            & (games["away_id"] == away)
            & games["day"].between(day - timedelta(days=tolerance_days), day + timedelta(days=tolerance_days))
        ]
        if len(hits) != 1:
            unmatched.append({**f, "motivo": f"{len(hits)} partidos en el bundle"})
            continue
        match_id = int(hits.iloc[0]["match_id"])
        for team_id, side in ((home, "dt_local"), (away, "dt_visitante")):
            rows.append(
                {
                    "match_id": match_id,
                    "team_id": team_id,
                    "manager": f.get(side),
                    # claves y nombre canónico de la normalización de las fichas, si la ficha curada las trae
                    "manager_key": f.get(f"{side}_key"),
                    "manager_display": f.get(f"{side}_display"),
                    "slug": f["slug"],
                }
            )
    return rows, unmatched


def manager_table(rows: list[dict], teams: pd.DataFrame, season: int) -> tuple[pd.DataFrame, list[dict]]:
    """Filas finales (`OUTPUT_COLUMNS`) y las descartadas por técnico vacío o por emparejarse dos veces."""
    names = {int(r["team_id"]): r["name"] for r in teams.to_dict("records")}
    kept, dropped, seen = [], [], set()
    for r in rows:
        key = (r["match_id"], r["team_id"])
        manager = (r["manager"] or "").strip()
        if not manager:
            dropped.append({**r, "motivo": "técnico vacío"})
        elif key in seen:
            dropped.append({**r, "motivo": "partido emparejado con dos fichas"})
        else:
            seen.add(key)
            kept.append(
                {
                    "season": season,
                    "match_id": r["match_id"],
                    "team_id": r["team_id"],
                    "team": names.get(r["team_id"]),
                    "manager": manager,
                    "manager_key": r.get("manager_key") or person_key(manager),
                    "manager_display": r.get("manager_display") or display_name(manager),
                    "source_slug": r["slug"],
                }
            )
    return pd.DataFrame(kept, columns=OUTPUT_COLUMNS), dropped
