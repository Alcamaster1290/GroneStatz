"""Partidos de SofaScore que DeChalaca aún no publica, agregados a las fuentes del constructor de competiciones.

Lee el contrato de la ingesta (``<liga>/<temporada>/sofascore/``: ``events.parquet``, ``incidents.jsonl``, ``lineups.jsonl``) y convierte cada partido terminado que falta
en DeChalaca a las mismas columnas de los parquets `curated` (partido, goles, alineaciones y tarjetas), para que el resto del constructor lo trate igual. Solo lee archivos
locales: nunca pide páginas de SofaScore.

* DeChalaca manda: un partido con el mismo local, visitante y fecha (en hora de Lima, ±1 día por la zona horaria) en cualquier fuente cargada no se agrega; si el
  marcador difiere, se avisa.
* La `fase` sale de ``sofascore_fases.csv`` (``liga,season,tournament_name,round_name,fase``; `round_name` vacío vale para cualquier ronda). Sin fila, el partido no entra.
* El club sale del id de equipo (``sofascore_team_ids.csv`` y, si no está, ``competiciones_escudos.csv``). Sin club, el partido no entra: nunca se inventa un `club_key`.
* Los partidos agregados no traen técnico ni árbitro: el constructor no los exige, y se avisa.
Sin carpeta ``sofascore/`` las fuentes salen tal cual.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import canonical_club, fold, person_key

from .competitions_build import REPO_ROOT, Source, _digest, club_aliases, club_key
from .competitions_schema import LIGAS
from .competitions_structure import where

TEAM_IDS_PATH = REPO_ROOT / "gronestats" / "images" / "sofascore_team_ids.csv"
FASES_FILE = "sofascore_fases.csv"
LIMA = timedelta(hours=-5)            # Perú no cambia de hora: UTC-5 todo el año
FULL_MATCH = 90
CARD_KINDS = {"yellow": "amarilla", "red": "roja", "yellowRed": "roja"}   # la doble amarilla es la expulsión; la primera amarilla llega como su propia tarjeta
GOAL_CLASSES = ("regular", "penalty", "ownGoal")


def sofascore_dir(data_root: Path, liga: str, season: int) -> Path:
    return Path(data_root) / LIGAS[liga] / str(season) / "sofascore"


# --- lectura ---------------------------------------------------------------

def _last_by_match(path: Path) -> dict[int, dict]:
    """Una línea por partido de un ``.jsonl``; si el partido se repite (reintentos), manda la última. Sin archivo, ninguna."""
    if not path.exists():
        return {}
    out: dict[int, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                out[int(row["match_id"])] = row
    return out


def load_fases(path: Path) -> list[dict[str, str]]:
    if not Path(path).exists():
        return []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(handle)]


def fase_of(fases: list[dict[str, str]], liga: str, season: int, tournament: object, round_name: object) -> str | None:
    """La fase de DeChalaca de un torneo y ronda de SofaScore: la fila con ese `round_name` manda sobre la que lo deja vacío."""
    tournament, round_name = str(tournament or "").strip(), str(round_name or "").strip()
    mine = [r for r in fases if r["liga"] == liga and r["season"] == str(season) and r["tournament_name"] == tournament]
    exact = [r for r in mine if r["round_name"] == round_name]
    any_round = [r for r in mine if not r["round_name"]]
    hit = (exact or any_round or [None])[0]
    return hit["fase"] if hit else None


def load_team_clubs(team_ids_path: Path, crests_path: Path) -> dict[int, list[tuple[str, str, str]]]:
    """``id de SofaScore -> [(club_key, nombre del club, liga)]``: primero ``sofascore_team_ids.csv``; los ids que no están ahí, de ``competiciones_escudos.csv``."""
    clubs: dict[int, list[tuple[str, str, str]]] = {}
    for path, liga_column in ((team_ids_path, "liga"), (crests_path, None)):
        if not Path(path).exists():
            continue
        found: dict[int, list[tuple[str, str, str]]] = {}
        with Path(path).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                key, raw, name = (row.get("club_key") or "").strip(), (row.get("team_id") or "").strip(), (row.get("club") or "").strip()
                if key and raw and name:
                    found.setdefault(int(raw), []).append((key, name, (row.get(liga_column) or "").strip() if liga_column else ""))
        for team_id, rows in found.items():
            clubs.setdefault(team_id, rows)
    return clubs


# --- conversión -------------------------------------------------------------

def lima_date(kickoff: object) -> date | None:
    if kickoff is None or pd.isna(kickoff) or not str(kickoff).strip():
        return None
    stamp = pd.Timestamp(str(kickoff))
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")
    return (stamp + LIMA).date()


def _minute(incident: dict) -> float:
    """Minuto con el añadido sumado (90+3 -> 93), como lo escribe DeChalaca; ``-5`` es «minuto desconocido» en SofaScore."""
    minute = incident.get("minute")
    if minute is None or minute < 0:
        return float("nan")
    return float(minute + (incident.get("added_time") or 0))


def _entries_and_exits(incidents: list[dict]) -> tuple[dict[int, float], dict[int, float]]:
    """Minuto de entrada y de salida por jugador: los cambios y, para quien no salió antes, la roja."""
    entry: dict[int, float] = {}
    exit_: dict[int, float] = {}
    for item in incidents:
        if item.get("type") == "substitution":
            if item.get("player_in_id") is not None:
                entry[int(item["player_in_id"])] = _minute(item)
            if item.get("player_out_id") is not None:
                exit_[int(item["player_out_id"])] = _minute(item)
    for item in incidents:
        if item.get("type") == "card" and item.get("class") in ("red", "yellowRed") and item.get("player_id") is not None:
            exit_.setdefault(int(item["player_id"]), _minute(item))
    return entry, exit_


def _lineup_rows(uid: str, sides: dict[str, str], lineups: dict, incidents: list[dict] | None) -> list[dict]:
    """Toda la plantilla, titulares y suplentes (como DeChalaca). Con incidentes, los minutos de entrada y salida salen de los cambios y las rojas; sin ellos, de
    `minutes_played` (un titular con menos de 90 salió en ese minuto; un suplente con minutos entró a los 90 menos esos minutos). `minutes` lo calcula el constructor (`_minutes`)."""
    entry, exit_ = _entries_and_exits(incidents) if incidents is not None else ({}, {})
    rows = []
    for side, club in sides.items():
        for player in (lineups.get(side) or {}).get("players") or []:
            pid, starter, played = player.get("player_id"), not bool(player.get("substitute")), player.get("minutes_played")
            if incidents is not None:
                minute_in, minute_out = (float("nan") if starter else entry.get(pid, float("nan"))), exit_.get(pid, float("nan"))
            elif starter:
                minute_in, minute_out = float("nan"), (float(played) if played is not None and played < FULL_MATCH else float("nan"))
            else:
                minute_in, minute_out = (float(max(FULL_MATCH - played, 0)) if played else float("nan")), float("nan")
            name = player.get("name") or player.get("short_name")
            rows.append({
                "match_uid": uid, "match_id": uid, "equipo": club, "jugador": name, "dorsal": float(player["shirt"]) if player.get("shirt") is not None else float("nan"),
                "posicion": player.get("position"), "es_titular": starter, "min_entra": minute_in, "min_sale": minute_out, "nota": float("nan"),
                "player_key": person_key(name) if name else None, "jugador_display": name,
            })
    return rows


def _incident_rows(uid: str, home: str, away: str, incidents: list[dict], names: dict[int, str]) -> tuple[list[dict], list[dict]]:
    """Goles y tarjetas con las columnas de DeChalaca. En un autogol `is_home` es el lado al que se acredita y el goleador es del rival; una tarjeta sin jugador es
    del cuerpo técnico y no se guarda (DeChalaca solo registra las de jugadores)."""
    goals, cards = [], []
    for item in incidents:
        name = names.get(item.get("player_id")) or item.get("player_name")
        credited, rival = (home, away) if item.get("is_home") else (away, home)
        if item.get("type") == "goal" and item.get("class") in GOAL_CLASSES:
            own = item.get("class") == "ownGoal"
            goals.append({"match_uid": uid, "match_id": uid, "equipo": credited, "jugador": name, "minuto": _minute(item), "es_autogol": own,
                          "equipo_jugador": rival if own else credited, "player_key": person_key(name) if name else None, "jugador_display": name})
        elif item.get("type") == "card" and item.get("class") in CARD_KINDS and item.get("player_id") is not None:
            cards.append({"match_uid": uid, "match_id": uid, "equipo": credited, "jugador": name, "tipo": CARD_KINDS[item["class"]], "minuto": _minute(item),
                          "player_key": person_key(name) if name else None, "jugador_display": name})
    return goals, cards


def _append(frame: pd.DataFrame, rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return frame
    new = pd.DataFrame(rows).reindex(columns=frame.columns)
    return pd.concat([frame, new.astype(frame.dtypes.to_dict(), errors="ignore")], ignore_index=True) if len(frame) else new


# --- agregado ---------------------------------------------------------------

def add_sofascore_matches(sources: list[Source], data_root: Path, support_dir: Path) -> tuple[list[Source], list[str], dict[str, str]]:
    """Las fuentes con los partidos terminados de SofaScore que DeChalaca no trae; los avisos; y el hash de cada archivo leído (para `inputs`).

    Solo actúa sobre las temporadas con carpeta ``sofascore/``; sin ninguna, devuelve las mismas fuentes, sin avisos ni archivos."""
    folders = {(s.liga, s.season): sofascore_dir(data_root, s.liga, s.season) for s in sources}
    folders = {k: v for k, v in folders.items() if (v / "events.parquet").exists()}
    if not folders:
        return sources, [], {}
    support_dir = Path(support_dir)
    fases = load_fases(support_dir / FASES_FILE)
    teams = load_team_clubs(TEAM_IDS_PATH, support_dir / "competiciones_escudos.csv")
    aliases = club_aliases(support_dir / "dechalaca_alias_clubes.csv")
    inputs = {FASES_FILE: _digest(support_dir / FASES_FILE)} if (support_dir / FASES_FILE).exists() else {}
    warnings: list[str] = []

    # lo que ya trae DeChalaca, en cualquier liga o temporada cargada (un partido movido de liga sigue siendo el mismo): (local, visitante) -> [(fecha, liga, temporada, marcador)]
    present: dict[tuple[str, str], list[tuple[date, str, int, tuple]]] = {}
    for source in sources:
        alias = aliases.get(source.liga, {})
        for row in source.matches.itertuples():
            if pd.isna(row.fecha_iso) or not str(row.fecha_iso).strip():
                continue
            pair = (club_key(canonical_club(row.local, alias)), club_key(canonical_club(row.visitante, alias)))
            present.setdefault(pair, []).append((date.fromisoformat(str(row.fecha_iso)), source.liga, source.season, (row.goles_local, row.goles_visitante)))

    out: list[Source] = []
    for source in sources:
        folder = folders.get((source.liga, source.season))
        if folder is None:
            out.append(source)
            continue
        here = where(source.liga, source.season)
        alias = aliases.get(source.liga, {})
        for name in ("events.parquet", "incidents.jsonl", "lineups.jsonl"):
            if (folder / name).exists():
                inputs[f"{LIGAS[source.liga]}/{source.season}/sofascore/{name}"] = _digest(folder / name)
        events = pd.read_parquet(folder / "events.parquet")
        events = events[events["status"].astype("string") == "finished"].drop_duplicates("source_match_id", keep="last")
        incidents_by_match, lineups_by_match = _last_by_match(folder / "incidents.jsonl"), _last_by_match(folder / "lineups.jsonl")
        match_rows, goal_rows, lineup_rows, card_rows = [], [], [], []

        def club_of(team_id: object, shown: object) -> tuple[str, str] | None:
            """(club_key, nombre del club) de un id de SofaScore, o None si no se conoce o si el nombre no lleva al mismo `club_key` con los alias de la liga."""
            rows = teams.get(int(team_id)) if not pd.isna(team_id) else None
            if not rows:
                return None
            key, name, _ = next((r for r in rows if r[2] == source.liga), rows[0])
            return (key, name) if club_key(canonical_club(name, alias)) == key else None

        for event in events.itertuples():
            sid = int(event.source_match_id)
            label = f"SofaScore {sid} ({event.home_name} – {event.away_name})"
            home, away = club_of(event.home_id, event.home_name), club_of(event.away_id, event.away_name)
            if home is None or away is None:
                missing = [f"{shown} (id {tid})" for shown, tid, club in ((event.home_name, event.home_id, home), (event.away_name, event.away_id, away)) if club is None]
                warnings.append(f"{here}: {label} no se agrega: equipo sin club conocido en sofascore_team_ids.csv ni en competiciones_escudos.csv: {', '.join(missing)}")
                continue
            day = lima_date(event.kickoff_utc)
            score = (event.home_score, event.away_score)
            seen = next((p for p in present.get((home[0], away[0]), []) if day is not None and abs((p[0] - day).days) <= 1), None)
            if seen is not None:
                if not any(pd.isna(v) for v in (*seen[3], *score)) and tuple(int(v) for v in seen[3]) != tuple(int(v) for v in score):
                    warnings.append(f"{where(seen[1], seen[2])}: {label}, {day}: el marcador difiere ({int(seen[3][0])}-{int(seen[3][1])} en DeChalaca, "
                                    f"{int(score[0])}-{int(score[1])} en SofaScore); manda DeChalaca")
                continue
            fase = fase_of(fases, source.liga, source.season, event.tournament_name, event.round_name)
            if fase is None:
                warnings.append(f"{here}: {label} no se agrega: la pareja «{event.tournament_name}», «{event.round_name}» no tiene fase en {FASES_FILE}")
                continue
            if day is None or any(pd.isna(v) for v in score):
                warnings.append(f"{here}: {label} no se agrega: terminado sin fecha o sin marcador")
                continue
            uid = f"sofascore-{sid}"
            match_rows.append({
                "match_uid": uid, "match_id": uid, "fase": fase, "fecha": day.isoformat(), "fecha_iso": day.isoformat(), "local": home[1], "visitante": away[1],
                "goles_local": int(score[0]), "goles_visitante": int(score[1]), "arbitro": None, "estadio": None if pd.isna(event.venue) else event.venue,
                "url": "", "walkover": False, "dia_semana_ok": None, "match_key": f"{day.isoformat()}|{fold(home[1])}|{fold(away[1])}",
                "dt_local_key": "", "dt_visitante_key": "",
            })
            present.setdefault((home[0], away[0]), []).append((day, source.liga, source.season, score))
            lineups, incidents = lineups_by_match.get(sid), incidents_by_match.get(sid)
            if lineups is None:
                warnings.append(f"{here}: {label}, {day}: entra sin alineaciones (lineups.jsonl no lo trae)")
            else:
                lineup_rows.extend(_lineup_rows(uid, {"home": home[1], "away": away[1]}, lineups, None if incidents is None else incidents.get("incidents") or []))
            if incidents is None:
                warnings.append(f"{here}: {label}, {day}: entra sin incidentes (incidents.jsonl no lo trae): sin goles ni tarjetas")
                continue
            names = {p["player_id"]: p.get("name") or p.get("short_name") for side in ("home", "away") for p in ((lineups or {}).get(side) or {}).get("players") or []}
            goals, cards = _incident_rows(uid, home[1], away[1], incidents.get("incidents") or [], names)
            goal_rows.extend(goals)
            card_rows.extend(cards)
            by_club = (sum(g["equipo"] == home[1] for g in goals), sum(g["equipo"] == away[1] for g in goals))
            if by_club != (int(score[0]), int(score[1])):
                warnings.append(f"{here}: {label}, {day}: los goles de los incidentes ({by_club[0]}-{by_club[1]}) no suman el marcador ({int(score[0])}-{int(score[1])})")
        if match_rows:
            warnings.append(f"{here}: {len(match_rows)} partidos agregados desde SofaScore (DeChalaca aún no los publica), sin técnico ni árbitro")
        out.append(replace(source, matches=_append(source.matches, match_rows), goals=_append(source.goals, goal_rows),
                           lineups=_append(source.lineups, lineup_rows), cards=_append(source.cards, card_rows)))
    return out, warnings, inputs
