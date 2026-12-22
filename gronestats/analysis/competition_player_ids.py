"""Ids de jugador de SofaScore para Liga 2 y 3, deducidos de lo que ya está en local (sin red).

Las fichas de Liga 2 y 3 no traen ids numéricos (el jugador es su nombre normalizado), pero los incidentes de SofaScore de la temporada (``sofascore/incidents.jsonl``) sí: goles y tarjetas
con ``player_id`` y un nombre abreviado («B. Goluz»), y cambios con ``player_in_id``/``player_out_id`` sin nombre. Cada incidente trae el partido, el lado (``is_home``) y el minuto. Se alinea con
nuestras fichas así:

1. el evento de SofaScore se une a UN partido nuestro por los dos clubes (``teams.team_id``) y la fecha local (±1 día); si no hay un único partido, se descarta;
2. dentro de ese partido y de ese club, el incidente se une a UNA fila nuestra con el mismo minuto (o el minuto más el tiempo añadido): el gol con ``goals``, la tarjeta con ``cards`` y su clase, el
   cambio con ``lineups.minute_in``/``minute_out``; con dos candidatos o ninguno, no se une;
3. un gol o una tarjeta con nombre solo vale si el nombre abreviado es compatible con el jugador de nuestra fila (inicial y apellido): si no, es una alineación equivocada y se descarta;
4. si el minuto no alinea, un gol o una tarjeta con nombre se une por nombre con los jugadores de ESE partido y ESE club, solo si hay un único compatible.

Un id se acepta por votos (``resolve``): ``alta`` solo con un gol o una tarjeta alineados por minuto Y con nombre compatible (contra Liga 1 acierta el 98 %); ``media`` con cambios o con el nombre dentro del partido (los
muy repetidos son fiables, pero los de solo cambios acertaron el 91 % en el contraste con Liga 1: una foto equivocada es peor que ninguna). Un id disputado entre dos jugadores del mismo club, o un jugador con dos ids sin una mayoría clara, no se publica. ``liga1_agreement`` mide el acierto contra un conjunto independiente: los
ids que Liga 1 ya tiene para quien aparece en las dos ligas con el mismo nombre.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import Any, Iterable

import pandas as pd

LIMA_OFFSET = pd.Timedelta(hours=5)   # kickoff_utc → hora de Lima (sin horario de verano)
CARD_KIND = {"yellow": "amarilla", "red": "roja", "yellowRed": "roja"}
OWN_GOAL = "ownGoal"


def fold_tokens(text: Any) -> list[str]:
    """Las palabras del texto en minúsculas, sin tildes ni signos."""
    plain = unicodedata.normalize("NFD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plain)


def name_compatible(short_name: Any, full_name: Any) -> bool:
    """¿«B. Goluz» puede ser «Breidy Goluz»? El último término del nombre abreviado tiene que ser una palabra del nombre completo y la inicial, la de alguna otra palabra. Con una sola palabra, esa palabra."""
    short, full = fold_tokens(short_name), fold_tokens(full_name)
    if not short or not full:
        return False
    if len(short) == 1:
        return short[0] in full
    first, surname = short[0], short[-1]
    if surname not in full:
        return False
    others = [word for word in full if word != surname] or full
    return any(word.startswith(first[0]) for word in others) if len(first) == 1 else first in full


def map_events(events: pd.DataFrame, matches: pd.DataFrame, club_of_team: dict[int, str]) -> dict[int, dict[str, Any]]:
    """``source_match_id`` de SofaScore → ``{"match_id", "home", "away"}`` nuestro, solo si los dos clubes y la fecha (±1 día, hora de Lima) dan UN partido."""
    days = pd.to_datetime(matches["date"], errors="coerce").dt.normalize()
    games = matches.assign(_day=days)
    by_pair = {pair: group for pair, group in games.groupby(["home_key", "away_key"])}
    mapped: dict[int, dict[str, Any]] = {}
    for event in events.itertuples():
        home, away = club_of_team.get(int(event.home_id)), club_of_team.get(int(event.away_id))
        group = by_pair.get((home, away))
        if group is None:
            continue
        day = (pd.Timestamp(event.kickoff_utc).tz_convert(None) - LIMA_OFFSET).normalize()
        near = group[(group["_day"] - day).abs() <= pd.Timedelta(days=1)]
        if len(near) == 1:
            mapped[int(event.source_match_id)] = {"match_id": int(near["match_id"].iloc[0]), "home": home, "away": away}
    return mapped


def _minutes(incident: dict[str, Any]) -> set[int]:
    minute = incident.get("minute")
    if minute is None:
        return set()
    added = int(incident.get("added_time") or 0)
    return {int(minute), int(minute) + added}


def _only(frame: pd.DataFrame) -> pd.Series | None:
    return frame.iloc[0] if len(frame) == 1 else None


def collect_evidence(
    event_map: dict[int, dict[str, Any]], incidents: Iterable[dict[str, Any]], goals: pd.DataFrame, cards: pd.DataFrame, lineups: pd.DataFrame,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Las evidencias ``{club, player_key, player, id, method, ref, name_ok}`` y un resumen de lo descartado (``stats``). ``incidents`` son las líneas de ``incidents.jsonl``."""
    stats: dict[str, int] = defaultdict(int)
    goals = goals[~goals["own_goal"].fillna(False).astype(bool)]
    played = lineups[lineups["played"].fillna(False).astype(bool)]
    evidence: list[dict[str, Any]] = []

    def add(ref: tuple, club: str, row: pd.Series, sofa_id: Any, method: str, name_ok: bool | None) -> None:
        evidence.append({"club": club, "player_key": row["player_key"], "player": row["player"], "id": int(sofa_id), "method": method, "ref": ref, "name_ok": name_ok})
        stats[method] += 1

    for entry in incidents:
        info = event_map.get(int(entry["match_id"]))
        if info is None:
            stats["evento sin partido"] += 1
            continue
        mid = info["match_id"]
        subs: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
        for index, incident in enumerate(entry["incidents"]):
            club = info["home"] if incident.get("is_home") else info["away"]
            ref = (int(entry["match_id"]), index)
            minutes = _minutes(incident)
            kind = incident.get("type")
            if kind == "substitution":
                for minute in minutes:
                    subs[(club, minute)].append(incident)
                continue
            sofa_id, short = incident.get("player_id"), incident.get("player_name")
            if sofa_id is None or not minutes or incident.get("class") == OWN_GOAL:
                continue
            if kind == "goal":
                pool = goals[(goals["match_id"] == mid) & (goals["scorer_club_key"] == club) & goals["minute"].isin(minutes)]
            elif kind == "card" and incident.get("class") in CARD_KIND:
                pool = cards[(cards["match_id"] == mid) & (cards["club_key"] == club) & (cards["kind"] == CARD_KIND[incident["class"]]) & cards["minute"].isin(minutes)]
            else:
                continue
            row = _only(pool.drop_duplicates(["player_key"]))   # dos goles del mismo jugador en el mismo minuto siguen siendo un solo jugador
            method = "gol" if kind == "goal" else "tarjeta"
            if row is not None:
                if short and not name_compatible(short, row["player"]):
                    stats["alineación con nombre distinto (descartada)"] += 1
                    continue
                add(ref, club, row, sofa_id, method, True if short else None)
                continue
            if short is None:
                continue
            roster = played[(played["match_id"] == mid) & (played["club_key"] == club)]
            fits = roster[[name_compatible(short, name) for name in roster["player"]]]
            row = _only(fits.drop_duplicates(["player_key"]))
            if row is not None:
                add(ref, club, row, sofa_id, "nombre", True)
        # cambios: solo si en ese minuto y de ese lado hay UN cambio y UNA fila nuestra que entra (o sale)
        for (club, minute), group in subs.items():
            roster = played[(played["match_id"] == mid) & (played["club_key"] == club)]
            entering = roster[(~roster["starter"].fillna(False).astype(bool)) & (roster["minute_in"] == minute)]
            leaving = roster[roster["minute_out"] == minute]
            if len(group) != 1:
                stats["cambios simultáneos (ambiguos)"] += 1
                continue
            incident = group[0]
            ref = (int(entry["match_id"]), "cambio", club, minute)
            for column, pool in (("player_in_id", entering), ("player_out_id", leaving)):
                row = _only(pool.drop_duplicates(["player_key"]))
                if incident.get(column) is not None and row is not None:
                    add(ref + (column,), club, row, incident[column], "cambio", None)
    return evidence, dict(stats)


def _incident(item: dict[str, Any]) -> tuple:
    """La identidad del incidente de una evidencia (un gol, una tarjeta o un cambio de un jugador); dos evidencias del mismo no cuentan doble."""
    return item["ref"] if item["method"] == "cambio" else item["ref"][:2]


def resolve(evidence: Iterable[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Los ids aceptados (uno por jugador-club, con su confianza) y lo que se descartó.

    Se vota: para cada id de un club, cada jugador nuestro suma los incidentes DISTINTOS que lo apuntan. El id es del que tiene al menos el doble de votos que el siguiente (un voto suelto, casi
    siempre un cambio mal alineado, no lo mueve). Un empate o una ventaja menor es un id disputado y no se publica. Un jugador que queda con dos ids se queda con el de más votos si le saca el doble;
    si no, tampoco se publica. Lo que pierde la votación se cuenta como ``votos sueltos descartados``."""
    votes: dict[tuple[str, int], dict[str, set]] = defaultdict(lambda: defaultdict(set))
    kept: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    names: dict[tuple[str, str], str] = {}
    for item in evidence:
        votes[(item["club"], item["id"])][item["player_key"]].add(_incident(item))
        kept[(item["club"], item["player_key"], item["id"])].append(item)
        names[(item["club"], item["player_key"])] = item["player"]
    discarded = {"id disputado": [], "jugador con dos ids": [], "votos sueltos descartados": 0}
    owned: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)   # (club, jugador) → [(votos, id)]
    for (club, sofa_id), claimants in votes.items():
        ranked = sorted(((len(refs), key) for key, refs in claimants.items()), reverse=True)
        best, second = ranked[0], (ranked[1] if len(ranked) > 1 else (0, ""))
        if second[0] and best[0] < 2 * second[0]:
            discarded["id disputado"].append(((club, sofa_id), [key for _, key in ranked]))
            continue
        discarded["votos sueltos descartados"] += sum(count for count, _ in ranked[1:])
        owned[(club, best[1])].append((best[0], sofa_id))
    accepted = []
    for (club, key), ids in sorted(owned.items()):
        ids.sort(reverse=True)
        if len(ids) > 1 and ids[0][0] < 2 * ids[1][0]:
            discarded["jugador con dos ids"].append(((club, key), [sofa_id for _, sofa_id in ids]))
            continue
        count, sofa_id = ids[0]
        items = kept[(club, key, sofa_id)]
        strong = any(item["name_ok"] and item["method"] in ("gol", "tarjeta") for item in items)
        accepted.append({
            "club_key": club, "player_key": key, "player": names[(club, key)], "sofascore_player_id": sofa_id,
            "evidence": "|".join(sorted({item["method"] for item in items})), "incidents": count, "confidence": "alta" if strong else "media",
        })
    return accepted, discarded


def liga1_agreement(accepted: pd.DataFrame, liga1_players: pd.DataFrame, key_of) -> dict[str, int]:
    """Contraste independiente: para quien aparece en Liga 1 con el MISMO nombre (clave normalizada única), ¿el id deducido es el de Liga 1? ``liga1_players``: ``player_id`` y ``name``."""
    ids_by_key: dict[str, set[int]] = defaultdict(set)
    for row in liga1_players.itertuples():
        ids_by_key[key_of(row.name)].add(int(row.player_id))
    result = {"comparables": 0, "coinciden": 0, "no coinciden": 0}
    for row in accepted.itertuples():
        known = ids_by_key.get(row.player_key)
        if not known or len(known) != 1:
            continue
        result["comparables"] += 1
        result["coinciden" if int(row.sofascore_player_id) in known else "no coinciden"] += 1
    return result
