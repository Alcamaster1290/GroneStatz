"""Pestañas «Clubes» y «Jugadores» de Liga 2 y Liga 3 (``GET /v1/competiciones/{liga}/{temporada}/clubes``, ``/jugadores`` y ``/jugadores/{club}/{player_key}``).

Vistas puras ``(release, ...)`` que levantan ``queries.NotFound`` (404) o ``queries.Invalid`` (422), como las de ``competitions``. Las cifras de jugadores salen del MISMO marco que
Estadísticas de Torneo (``player_tables.competition_frames``, con su memoria por release); aquí solo se añaden el dorsal, la foto, la nota media y los puntos con el jugador en cancha, que ese marco no
trae. El balance y los grupos de cada club siguen las reglas de ``competitions.club_view``.

La foto sale de ``release.photo_of`` (tabla ``player_ids`` del paquete 1.7.0, solo ids de confianza ``alta`` con archivo en disco): un diccionario armado al abrir el release, así que la lista
no hace una consulta por fila. Siempre va el campo ``photo``: cadena ``/assets/players/<id>.<ext>`` o ``null``.
"""

from __future__ import annotations

import threading
import weakref
from typing import Any

import pandas as pd

from gronestats.api import competitions
from gronestats.api.competitions import LIGA_NAMES, _folded, _py, _require_season
from gronestats.api.queries import Invalid, NotFound

ORDERS = {
    "minutos": "minutes", "partidos": "matches", "titularidades": "starts", "goles": "goals", "amarillas": "yellow", "rojas": "red", "nota": "rating_avg", "nombre": "_fold",
}
DEFAULT_ORDER = "minutos"
DIRECTIONS = ("asc", "desc")
MAX_QUERY = 40
MAX_MIN_MINUTES = 5000
DEFAULT_LIMIT = 50
MAX_LIMIT = 100
MAX_PAGE = 100000   # la web ya lo limita así; una página mayor que la última devuelve la lista vacía, pero un número absurdo no se acepta
SAME_NAME_MAX = 10
SCALE = "nota de la ficha (0-20)"   # la misma escala que ``competitions.SCALE``, sin nombrar la fuente

RATING_NOTE = "La nota media promedia solo los partidos que traen nota; entre paréntesis, cuántos. Nunca se rellena una nota que falta."
SAME_NAME_NOTE = ("Mismo nombre en otros clubes: no hay documento de identidad en las fichas, así que pueden ser la misma persona que cambió de club o jugadores distintos con el "
                  "mismo nombre (homónimos).")
POINTS_NOTE = "Los puntos con él en cancha son los de su club en los partidos que jugó, con el resultado que cuenta la tabla."


def _unlisted_note(summary: dict[str, Any], matches: list[dict[str, Any]]) -> str | None:
    """Aviso si el resumen trae goles o tarjetas que no salen en «Partido a partido»: el resumen es el de Estadísticas de Torneo y la lista solo trae los partidos en que figura en la alineación
    (un gol o una tarjeta de alguien que ese día no está en la lista de su club, como una tarjeta en el banco, suma al resumen pero no tiene fila)."""
    listed = {
        "goles": sum(1 for m in matches for g in m["goals"] if not g["own_goal"]),
        "amarillas": sum(1 for m in matches for c in m["cards"] if c["kind"] == "amarilla"),
        "rojas": sum(1 for m in matches for c in m["cards"] if c["kind"] == "roja"),
    }
    total = {"goles": summary["goals"], "amarillas": summary["yellow"], "rojas": summary["red"]}
    names = {"goles": ("gol", "goles"), "amarillas": ("amarilla", "amarillas"), "rojas": ("roja", "rojas")}
    counts = [(k, n) for k in total if (n := total[k] - listed[k]) > 0]
    if not counts:
        return None
    missing = [f"{n} {names[k][0 if n == 1 else 1]}" for k, n in counts]
    verb = "aparece" if len(counts) == 1 and counts[0][1] == 1 else "aparecen"   # «1 gol que no aparece», «2 goles que no aparecen», «1 gol y 1 amarilla que no aparecen»
    return f"El resumen incluye {' y '.join(missing)} que no {verb} en «Partido a partido»: la ficha de ese partido no trae a este jugador en la alineación (por ejemplo, una tarjeta en el banco)."


def _notes(*extra: str) -> list[str]:
    from gronestats.api.player_tables import COMP_MINUTES_NOTE, COMP_NOTES   # aquí: ese módulo importa ``competitions``

    return [COMP_NOTES[0], COMP_NOTES[1], COMP_MINUTES_NOTE, *extra]


def _frames(release: Any, liga: str, season: int) -> dict[str, Any]:
    from gronestats.api.player_tables import competition_frames

    return competition_frames(release, liga, season)


def _season_clubs(release: Any, liga: str, season: int) -> list[str]:
    keys = release.q("SELECT DISTINCT club_key FROM group_teams WHERE liga = ? AND season = ?", [liga, season])["club_key"].tolist()
    return sorted(keys, key=lambda key: (_folded((release.club(key) or {}).get("name") or key), key))


def _require_club(release: Any, liga: str, season: int, club: str) -> None:
    if release.q("SELECT 1 FROM group_teams WHERE liga = ? AND season = ? AND club_key = ?", [liga, season, club]).empty:
        raise NotFound(f"el club {club!r} no juega en {LIGA_NAMES[liga]} {season}")


def _int(value: Any) -> int | None:
    value = _py(value)
    return None if value is None else int(value)


# ---------------------------------------------------------------- datos de la temporada (una vez por release)

_MEMO: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()   # release -> {(liga, temporada): datos}
_LOCK = threading.Lock()


def _season_data(release: Any, liga: str, season: int) -> dict[str, Any]:
    """Filas de la lista y lo que la ficha necesita de una temporada, una vez por release (el paquete es inmutable). Quien las recibe no las modifica."""
    with _LOCK:
        cached = _MEMO.get(release, {}).get((liga, season))
    if cached is not None:
        return cached
    built = _build_season(release, liga, season)
    with _LOCK:
        _MEMO.setdefault(release, {})[(liga, season)] = built
    return built


def _points(lineups: pd.DataFrame) -> pd.Series:
    """Puntos del club en cada partido de la alineación, con el marcador guardado (el que cuenta la tabla, como ``competitions._squad``); nulo si no hay marcador."""
    home = lineups["home_key"] == lineups["club_key"]
    gf = lineups["home_score"].where(home, lineups["away_score"])
    gc = lineups["away_score"].where(home, lineups["home_score"])
    return (3 * (gf > gc) + 1 * (gf == gc)).where(gf.notna() & gc.notna())


def _shirts(lineups: pd.DataFrame) -> dict[tuple[str, str], int]:
    """El dorsal más usado de cada pareja en la temporada; a igualdad de usos, el del partido más reciente (fecha y luego ``match_id``)."""
    worn = lineups[lineups["shirt"].notna()]
    if worn.empty:
        return {}
    worn = worn.assign(_date=worn["date"].fillna(""), _mid=worn["match_id"].astype(int))
    stats = worn.groupby(["player_key", "club_key", "shirt"]).agg(uses=("match_id", "size"), last_date=("_date", "max"))
    last_mid = worn.sort_values(["_date", "_mid"]).groupby(["player_key", "club_key", "shirt"])["_mid"].last()
    stats = stats.join(last_mid.rename("last_mid")).reset_index()
    stats = stats.sort_values(["player_key", "club_key", "uses", "last_date", "last_mid"], ascending=[True, True, False, False, False])
    best = stats.drop_duplicates(["player_key", "club_key"])
    return {(p, c): int(s) for p, c, s in zip(best["player_key"], best["club_key"], best["shirt"])}


def _build_season(release: Any, liga: str, season: int) -> dict[str, Any]:
    from gronestats.api.player_tables import played_match_ids

    args = [liga, season]
    matches = release.q("SELECT * FROM matches WHERE liga = ? AND season = ?", args)
    played = played_match_ids(matches)
    lineups = release.q(
        "SELECT l.*, m.date, m.home_key, m.home_score, m.away_score FROM lineups l JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ?", args
    )
    lineups = lineups[lineups["match_id"].isin(played) & lineups["played"].fillna(False).astype(bool) & lineups["player_key"].notna()].copy()   # el mismo filtro que el marco compartido
    lineups["points"] = _points(lineups)
    shirts = _shirts(lineups)
    rated = lineups[lineups["rating"].notna()].groupby(["player_key", "club_key"])["rating"].agg(["mean", "size"])
    rating = {pair: (round(float(row["mean"]), 2), int(row["size"])) for pair, row in rated.iterrows()}
    won = lineups[lineups["points"].notna()].groupby(["player_key", "club_key"])["points"].agg(["sum", "mean"])
    points = {pair: (int(row["sum"]), round(float(row["mean"]), 2)) for pair, row in won.iterrows()}

    frame = _frames(release, liga, season)["players"]
    rows = []
    for item in frame[frame["matches"] > 0].itertuples():
        pair = (item.player_key, item.club_key)
        avg, n = rating.get(pair, (None, 0))
        rows.append({
            "key": item.player_key, "name": item.name, "club": item.club, "shirt": shirts.get(pair), "photo": release.photo_of(liga, season, item.club_key, item.player_key),
            "matches": int(item.matches), "starts": int(item.starts), "minutes": _int(item.minutes), "goals": int(item.goals), "own_goals": int(item.own_goals),
            "yellow": int(item.yellow), "red": int(item.red), "rating_avg": avg, "rating_n": n,
            "_fold": _folded(item.name or item.player_key), "_club": item.club_key, "_goal_matches": int(item.goal_matches), "_points": points.get(pair),
        })
    return {"rows": rows, "by_pair": {(row["key"], row["_club"]): row for row in rows}, "matches": matches, "lineups": lineups, "played": played}


def _public(row: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in row.items() if not key.startswith("_")}


# ---------------------------------------------------------------- Clubes


def clubs_view(release: Any, liga: str, season: int) -> dict[str, Any]:
    """Los clubes de una temporada con sus grupos y su balance (las reglas de ``club_view``, calculadas en bloque), jugadores usados, goleador y tarjetas (del marco de Estadísticas)."""
    _require_season(release, liga, season)
    args = [liga, season]
    keys = _season_clubs(release, liga, season)
    groups = release.q(
        "SELECT t.club_key, g.*, p.name AS phase_name, p.ordinal AS phase_ordinal FROM group_teams t JOIN groups g USING (liga, season, phase, group_key) "
        "JOIN phases p USING (liga, season, phase) WHERE t.liga = ? AND t.season = ? ORDER BY p.ordinal, g.ordinal", args
    )
    standings = release.q("SELECT * FROM standings WHERE liga = ? AND season = ?", args)
    standing = {(r["club_key"], r["phase"], r["group_key"]): r for r in standings.to_dict("records")}
    out_groups: dict[str, list[dict[str, Any]]] = {key: [] for key in keys}
    for g in groups.itertuples():
        row = standing.get((g.club_key, g.phase, g.group_key))
        stat = {k: (_py(row[k]) if row is not None else None) for k in ("pos", "pj", "pg", "pe", "pp", "gf", "gc", "dg", "pts", "adj_pts", "adj_note")}
        out_groups.setdefault(g.club_key, []).append({"phase": g.phase, "phase_name": g.phase_name, "group": g.group_key, "name": g.name, "kind": g.kind, **stat})
    record = {key: {"g": 0, "e": 0, "p": 0, "gf": 0, "gc": 0} for key in keys}
    for m in release.q("SELECT home_key, away_key, home_score, away_score FROM matches WHERE liga = ? AND season = ?", args).itertuples():
        if pd.isna(m.home_score) or pd.isna(m.away_score):
            continue
        for club, gf, gc in ((m.home_key, m.home_score, m.away_score), (m.away_key, m.away_score, m.home_score)):   # lo guardado, como el balance de club_view
            if club not in record:
                continue
            tally = record[club]
            tally["g" if gf > gc else "e" if gf == gc else "p"] += 1
            tally["gf"] += int(gf)
            tally["gc"] += int(gc)
    club_frame = _frames(release, liga, season)["clubs"]
    club_stats = {row["club_key"]: row for row in club_frame.to_dict("records")}
    best: dict[str, dict[str, Any]] = {}
    for row in sorted(_season_data(release, liga, season)["rows"], key=lambda r: (-r["goals"], r["_goal_matches"], r["_fold"], r["key"])):
        if row["goals"] > 0 and row["_club"] not in best:
            best[row["_club"]] = {"player_key": row["key"], "player": row["name"], "goals": row["goals"]}
    clubs = []
    for key in keys:
        tally, stats = record[key], club_stats.get(key, {})
        clubs.append({
            "club": release.club(key), "groups": out_groups.get(key, []),
            "record": {"pj": tally["g"] + tally["e"] + tally["p"], "g": tally["g"], "e": tally["e"], "p": tally["p"], "gf": tally["gf"], "gc": tally["gc"], "pts": 3 * tally["g"] + tally["e"]},
            "players_used": int(stats.get("players_used") or 0), "top_scorer": best.get(key),
            "yellow": int(stats.get("yellow") or 0), "red": int(stats.get("red") or 0),
        })
    return {"liga": liga, "season": season, "nota_escala": SCALE, "clubs": clubs}


# ---------------------------------------------------------------- Jugadores


def _sorted(rows: list[dict[str, Any]], field: str, descending: bool) -> list[dict[str, Any]]:
    """Orden por ``field`` con los nulos al final en los dos sentidos; a igualdad, nombre sin tildes, club y ``player_key`` (siempre ascendentes: la paginación es estable)."""
    ties = sorted(rows, key=lambda r: (r["_fold"], r["_club"], r["key"]))
    present = [r for r in ties if r[field] is not None]
    missing = [r for r in ties if r[field] is None]
    return sorted(present, key=lambda r: r[field], reverse=descending) + missing   # sorted es estable también con reverse: los empates quedan en el orden de ``ties``


def players_view(
    release: Any, liga: str, season: int, q: str | None = None, club: str | None = None, orden: str = DEFAULT_ORDER, dir: str | None = None, min_minutos: int = 0,
    pagina: int = 1, limite: int = DEFAULT_LIMIT,
) -> dict[str, Any]:
    """Los jugadores (parejas jugador-club) que jugaron al menos un partido en la temporada, con búsqueda, filtro por club, mínimo de minutos, orden y paginación."""
    _require_season(release, liga, season)
    q = (q or "").strip()
    if len(q) > MAX_QUERY:
        raise Invalid(f"q admite hasta {MAX_QUERY} caracteres")
    if orden not in ORDERS:
        raise Invalid(f"orden debe ser uno de {', '.join(ORDERS)}")
    if dir is None:
        dir = "asc" if orden == "nombre" else "desc"
    if dir not in DIRECTIONS:
        raise Invalid("dir debe ser asc o desc")
    if not 0 <= min_minutos <= MAX_MIN_MINUTES:
        raise Invalid(f"min_minutos debe estar entre 0 y {MAX_MIN_MINUTES}")
    if not 1 <= pagina <= MAX_PAGE:
        raise Invalid(f"pagina debe estar entre 1 y {MAX_PAGE}")
    if not 1 <= limite <= MAX_LIMIT:
        raise Invalid(f"limite debe estar entre 1 y {MAX_LIMIT}")
    if club is not None:
        _require_club(release, liga, season, club)
    rows = _season_data(release, liga, season)["rows"]
    needle = _folded(q)
    chosen = [] if q and not needle else [   # una búsqueda solo de símbolos (sin letras ni cifras) no coincide con nadie: no se vuelve «todos»
        r for r in rows
        if (not needle or needle in r["_fold"]) and (club is None or r["_club"] == club) and (min_minutos == 0 or (r["minutes"] or 0) >= min_minutos)
    ]
    ordered = _sorted(chosen, ORDERS[orden], dir == "desc")
    total = len(ordered)
    start = (pagina - 1) * limite
    return {
        "liga": liga, "season": season, "nota_escala": SCALE,
        "filters": {"q": q, "club": club, "orden": orden, "dir": dir, "min_minutos": min_minutos},
        "page": {"page": pagina, "limit": limite, "total": total, "pages": max(1, -(-total // limite))},
        "clubs": [{"key": key, "name": (release.club(key) or {}).get("name") or key} for key in _season_clubs(release, liga, season)],
        "players": [_public(r) for r in ordered[start:start + limite]],
        "notes": _notes(RATING_NOTE),
    }


# ---------------------------------------------------------------- Ficha


def _match_rows(release: Any, data: dict[str, Any], club: str, player_key: str) -> list[dict[str, Any]]:
    lineups = data["lineups"]
    mine = lineups[(lineups["player_key"] == player_key) & (lineups["club_key"] == club)]
    ids = [int(x) for x in mine["match_id"]]
    if not ids:
        return []
    placeholders = ", ".join("?" for _ in ids)
    goals = release.q(
        f"SELECT match_id, seq, minute, own_goal FROM goals WHERE match_id IN ({placeholders}) AND player_key = ? AND scorer_club_key = ? ORDER BY match_id, minute NULLS LAST, seq",
        [*ids, player_key, club],
    )
    cards = release.q(
        f"SELECT match_id, seq, kind, minute FROM cards WHERE match_id IN ({placeholders}) AND player_key = ? AND club_key = ? ORDER BY match_id, minute NULLS LAST, seq",
        [*ids, player_key, club],
    )
    matches = data["matches"].set_index("match_id", drop=False)
    rows = []
    for line in mine.itertuples():
        m = next(matches.loc[[line.match_id]].itertuples())
        home = m.home_key == club
        played_home, played_away, _ = competitions._played(m)   # lo jugado en cancha, como la fila de club_view
        gf, gc = (played_home, played_away) if home else (played_away, played_home)
        result = None if pd.isna(gf) or pd.isna(gc) else "G" if gf > gc else "E" if gf == gc else "P"
        rows.append({
            "slug": m.slug, "date": _py(m.date), "phase": m.phase, "group": m.group_key, "condition": "local" if home else "visita",
            "rival": release.club(m.away_key if home else m.home_key), "gf": _py(gf), "gc": _py(gc), "result": result, "walkover": bool(m.walkover),
            "starter": bool(line.starter) if not pd.isna(line.starter) else False, "minutes": _int(line.minutes), "minute_in": _int(line.minute_in), "minute_out": _int(line.minute_out),
            "rating": None if pd.isna(line.rating) else round(float(line.rating), 2),
            "goals": [{"minute": _int(g.minute), "own_goal": bool(g.own_goal) if not pd.isna(g.own_goal) else False} for g in goals[goals["match_id"] == line.match_id].itertuples()],
            "cards": [{"kind": c.kind, "minute": _int(c.minute)} for c in cards[cards["match_id"] == line.match_id].itertuples()],
        })
    rows.sort(key=lambda r: (r["date"] is None, r["date"] or "", r["slug"]))
    return rows


def player_view(release: Any, liga: str, season: int, club: str, player_key: str) -> dict[str, Any]:
    """La ficha de una pareja jugador-club en una temporada: resumen, partido a partido, sus otras temporadas en la liga y el mismo nombre en otros clubes. 404 si no jugó esa temporada."""
    _require_season(release, liga, season)
    data = _season_data(release, liga, season)
    row = data["by_pair"].get((player_key, club))
    if row is None:
        raise NotFound(f"{player_key!r} no jugó en {club!r} en {LIGA_NAMES[liga]} {season}")
    points = row["_points"]
    summary = {k: row[k] for k in ("matches", "starts", "minutes", "goals", "own_goals", "yellow", "red", "rating_avg", "rating_n")}
    summary.update({"points_on": points[0] if points else None, "ppm": points[1] if points else None})
    seasons, same_name = [], []
    for other in sorted(int(s) for s in release.q("SELECT season FROM competitions WHERE liga = ?", [liga])["season"]):
        other_data = data if other == season else _season_data(release, liga, other)
        mine = other_data["by_pair"].get((player_key, club))
        if mine is not None:
            seasons.append({
                "season": other, "current": other == season,
                **{k: mine[k] for k in ("matches", "starts", "minutes", "goals", "yellow", "red", "rating_avg", "rating_n")},
            })
        for found in other_data["rows"]:
            if found["key"] == player_key and found["_club"] != club:
                same_name.append({"club": found["club"], "season": other, "matches": found["matches"], "minutes": found["minutes"], "_fold": _folded(found["club"]["name"] or found["_club"])})
    same_name.sort(key=lambda item: (-item["season"], item["_fold"]))
    matches = _match_rows(release, data, club, player_key)
    unlisted = _unlisted_note(summary, matches)
    return {
        "liga": liga, "season": season, "nota_escala": SCALE,
        "player": {"key": player_key, "name": row["name"]}, "club": row["club"], "shirt": row["shirt"], "photo": row["photo"], "summary": summary,
        "matches": matches, "seasons": seasons,
        "same_name": [{k: v for k, v in item.items() if k != "_fold"} for item in same_name[:SAME_NAME_MAX]],
        "notes": _notes(RATING_NOTE, POINTS_NOTE, *([unlisted] if unlisted else []), *([SAME_NAME_NOTE] if same_name else [])),
    }
