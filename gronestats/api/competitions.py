"""Consultas del bundle de competiciones (Liga 2 y Liga 3) y su router ``/v1/competiciones``.

Cada consulta es una función ``(release, ...)`` que levanta ``queries.NotFound`` (404) o ``queries.Invalid`` (422), como las de Liga 1 (``queries.py``,
que no se toca). La nota de DeChalaca es de 0 a 20. Las fechas son solo día (la fuente no trae hora).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date
from enum import Enum
from typing import Any

import pandas as pd

from fastapi import APIRouter, HTTPException, Query

from gronestats.analysis.club_movements import normalize_calendar_status
from gronestats.analysis.managers import stints, without_manager
from gronestats.analysis.xi_estimate import estimate_positions
from gronestats.api.competitions_store import CompetitionRelease, CompetitionStore
from gronestats.api.queries import Invalid, NotFound
from gronestats.web_bundle.competitions_schema import LIGA_NAMES
from gronestats.web_bundle.match_notes import result_override

UNAVAILABLE = "competiciones no disponibles"
TABLE_NOTE = "orden por puntos, diferencia de gol y goles a favor; no incluye sanciones ni desempates oficiales salvo los ajustes marcados"
UNDEFINED_SERIES = "definición no registrada en el origen"


class Liga(str, Enum):
    liga_2 = "liga-2"
    liga_3 = "liga-3"


def _num(value: Any) -> int | None:
    return None if value is None or value != value else int(value)


def _py(value: Any) -> Any:
    """Un valor de pandas como valor JSON: los nulos pasan a ``None`` y los numpy a Python."""
    if value is None or value is pd.NA or (isinstance(value, float) and value != value):
        return None
    value = value.item() if hasattr(value, "item") else value
    return int(value) if isinstance(value, float) and value.is_integer() else value   # DuckDB entrega los enteros con nulos como float: 2.0 pasa a 2


def _pens(value: Any) -> int | None:
    """Los penales de un lado como entero, o ``None`` si ese lado no tiene dato."""
    value = _py(value)
    return None if value is None else int(value)


def _int_or_none(value: Any) -> int | None:
    """Un entero que admite nulos (el lugar ``seq`` de una alineación) como entero de Python, o ``None`` si no tiene dato."""
    value = _py(value)
    return None if value is None else int(value)


def _require_season(release: CompetitionRelease, liga: str, season: int) -> pd.Series:
    found = release.q("SELECT * FROM competitions WHERE liga = ? AND season = ?", [liga, season])
    if found.empty:
        raise NotFound(f"no hay datos de {LIGA_NAMES.get(liga, liga)} {season}")
    return found.iloc[0]


def _played(row: Any) -> tuple[Any, Any, dict[str, dict[str, int]] | None]:
    """El marcador JUGADO en cancha de un partido (local, visitante) y su ``result_override``.

    Si una resolución cambió el resultado en mesa, lo jugado es ``field_*`` y ``result_override`` trae cancha y oficial; si no, es el guardado y el override es ``None``.
    El guardado de un walkover ya es el oficial (el que cuenta la tabla), por eso no sirve para mostrar el marcador cuando hay override. Esto es solo de las listas partido a partido:
    la tabla, los balances del club y las series siguen con el guardado."""
    override = result_override(row.field_home_score, row.field_away_score, row.official_home_score, row.official_away_score)
    if override is None:
        return row.home_score, row.away_score, None
    return override["field"]["home"], override["field"]["away"], override


def _match_row(release: CompetitionRelease, row: Any) -> dict[str, Any]:
    """Un partido como lo lista la API (sin detalle de ficha): con el marcador jugado en cancha y, si una resolución lo cambió, el ``result_override`` (cancha y oficial)."""
    home, away, override = _played(row)
    return {
        "slug": row.slug, "date": _py(row.date), "phase": row.phase, "group": row.group_key, "home": release.club(row.home_key), "away": release.club(row.away_key),
        "home_score": _py(home), "away_score": _py(away), "home_pens": _py(row.home_pens), "away_pens": _py(row.away_pens), "walkover": bool(row.walkover),
        "calendar_status": normalize_calendar_status(None, row.home_score, row.away_score, bool(row.walkover)), "has_sheet": bool(row.has_sheet), "result_override": override,
    }


def _shootout(matches: list[Any]) -> tuple[dict[str, int], bool]:
    """Penales por club de los partidos de la serie que tuvieron tanda (cada lado, según el local y el visitante de ese partido) y si alguna tanda viene a medias (un solo lado con dato)."""
    pens: dict[str, int] = {}
    half = False
    for match in matches:
        home, away = _pens(getattr(match, "home_pens", None)), _pens(getattr(match, "away_pens", None))
        if home is None and away is None:
            continue
        if home is None or away is None:
            half = True
            continue
        pens[match.home_key] = pens.get(match.home_key, 0) + home
        pens[match.away_key] = pens.get(match.away_key, 0) + away
    return pens, half


def _by_shootout(goals: dict[str, int], matches: list[Any]) -> tuple[str | None, str | None]:
    """Quién pasa cuando el global empata en goles y cómo se dice: ``(club, "por penales (A–B)")`` con A los penales del que pasa, o ``(None, None)`` si no hay con qué decidir.

    No se inventa un ganador: sin tanda, con una tanda a medias (un solo lado con dato) o con los penales empatados no se decide nada."""
    pens, half = _shootout(matches)
    best = max(goals.values(), default=0)
    tied = [club for club, total in goals.items() if total == best]
    if half or len(tied) != 2 or any(club not in pens for club in tied):
        return None, None
    winner, other = sorted(tied, key=lambda club: -pens[club])
    if pens[winner] == pens[other]:
        return None, None
    return winner, f"por penales ({pens[winner]}–{pens[other]})"


def _series(release: CompetitionRelease, group: Any, clubs: list[str], matches: list[Any]) -> dict[str, Any]:
    """Global de una serie: goles por club, si está completa y quién lidera.

    El global es solo de goles. Si está completa y un club tiene más, lidera; si empata en goles, decide la tanda de penales (``por penales (A–B)``) cuando algún partido de la serie la trae
    y no empata ni viene a medias; si no, no se inventa un ganador (D9) y la definición es ``UNDEFINED_SERIES``. Con un líder por goles la tanda no cambia nada."""
    goals: dict[str, int] = {}
    for match in matches:   # el orden de aparición manda: en un partido único, local primero; en ida y vuelta, el local de la ida
        goals.setdefault(match.home_key, 0)
        goals.setdefault(match.away_key, 0)
    for club in clubs:
        goals.setdefault(club, 0)
    scored = 0
    for match in matches:
        if pd.isna(match.home_score) or pd.isna(match.away_score):
            continue
        scored += 1
        goals[match.home_key] = goals.get(match.home_key, 0) + int(match.home_score)
        goals[match.away_key] = goals.get(match.away_key, 0) + int(match.away_score)
    complete = len(matches) == int(group.n_expected) and scored == len(matches)
    ranked = sorted(goals.values(), reverse=True)
    leader, definition = None, None
    if complete and len(ranked) >= 2 and ranked[0] != ranked[1]:
        leader = max(goals, key=goals.__getitem__)
    elif complete:
        leader, definition = _by_shootout(goals, matches)
        definition = definition or UNDEFINED_SERIES
    return {
        "aggregate": [{"club": release.club(club), "goals": total} for club, total in goals.items()], "complete": complete,
        "leader": release.club(leader) if leader is not None else None, "definition": definition,
    }


def index(release: CompetitionRelease) -> dict[str, Any]:
    """Ligas y temporadas disponibles, de la más reciente a la más antigua."""
    manifest = release.manifest
    source = manifest.get("source") or {}
    competitions = release.q("SELECT * FROM competitions ORDER BY liga, season DESC")
    phases = release.q("SELECT liga, season, phase, name FROM phases ORDER BY liga, season, ordinal")
    expected = release.q("SELECT liga, season, SUM(n_expected) AS n_expected FROM groups GROUP BY liga, season")
    expected_of = {(row.liga, int(row.season)): _num(row.n_expected) for row in expected.itertuples()}
    ligas = []
    for liga in LIGA_NAMES:
        seasons = []
        for row in competitions[competitions["liga"] == liga].itertuples():
            season = int(row.season)
            mine = phases[(phases["liga"] == liga) & (phases["season"] == season)]
            seasons.append({
                "season": season, "n_matches": _num(row.n_matches), "n_clubs": _num(row.n_clubs), "n_with_sheet": _num(row.n_with_sheet),
                "n_expected": expected_of.get((liga, season)), "data_as_of": row.data_as_of,
                "phases": [{"phase": p.phase, "name": p.name} for p in mine.itertuples()],
            })
        if seasons:
            ligas.append({"liga": liga, "nombre": LIGA_NAMES[liga], "temporadas": seasons})
    return {
        "release_id": release.release_id, "schema_version": manifest.get("schema_version"), "draft": release.draft, "data_as_of": manifest.get("data_as_of"),
        "fuente": {"nombre": source.get("name", "DeChalaca"), "url": source.get("url", "https://dechalaca.com")}, "ligas": ligas,
    }


def _pending(release: CompetitionRelease, upcoming: Any, liga: str, season: int, group: Any, clubs: list[str]) -> list[dict[str, Any]]:
    """Los partidos de una serie que SofaScore ya programó y faltan en los datos (la vuelta de hoy, la final): fecha y hora de Lima, estado y sede.

    Solo para una serie de dos clubes con id de SofaScore en el bundle y con menos partidos que los esperados; tantos como falten."""
    if upcoming is None or len(clubs) != 2 or _py(group.n_expected) is None:
        return []
    missing = int(group.n_expected) - int(group.n_matches)
    ids = {club: release.teams.get(club, {}).get("team_id") for club in clubs}
    if missing <= 0 or any(value is None or pd.isna(value) for value in ids.values()):
        return []
    by_id = {int(value): club for club, value in ids.items()}
    legs = upcoming.pair(liga, season, *by_id)[:missing]
    return [
        {"kickoff": leg["kickoff"], "status": leg["status"], "home": release.club(by_id[leg["home_id"]]), "away": release.club(by_id[leg["away_id"]]), "venue": leg["venue"]}
        for leg in legs
    ]


def season_view(release: CompetitionRelease, liga: str, season: int, upcoming: Any = None) -> dict[str, Any]:
    """Una temporada: sus fases y, en cada una, los grupos con su tabla (``tabla``) o su serie."""
    competition = _require_season(release, liga, season)
    args = [liga, season]
    phases = release.q("SELECT * FROM phases WHERE liga = ? AND season = ? ORDER BY ordinal", args)
    groups = release.q("SELECT * FROM groups WHERE liga = ? AND season = ? ORDER BY ordinal", args)
    standings = release.q("SELECT * FROM standings WHERE liga = ? AND season = ? ORDER BY phase, group_key, pos", args)
    members = release.q("SELECT * FROM group_teams WHERE liga = ? AND season = ? ORDER BY club_key", args)
    matches = release.q("SELECT * FROM matches WHERE liga = ? AND season = ? ORDER BY date NULLS LAST, slug", args)
    gaps = release.q("SELECT phase, group_key, COUNT(*) AS n FROM known_gaps WHERE liga = ? AND season = ? GROUP BY phase, group_key", args)
    gap_count = {(row.phase, row.group_key): int(row.n) for row in gaps.itertuples()}
    out_phases = []
    for phase in phases.itertuples():
        out_groups = []
        for group in groups[groups["phase"] == phase.phase].itertuples():
            base = {
                "group": group.group_key, "name": group.name, "kind": group.kind, "legs": _py(group.legs), "n_expected": _py(group.n_expected), "n_matches": _py(group.n_matches),
                "gaps": gap_count.get((group.phase, group.group_key), 0),
            }
            if group.kind == "tabla":
                table = standings[(standings["phase"] == group.phase) & (standings["group_key"] == group.group_key)]
                base["table"] = [
                    {"pos": _py(r.pos), "club": release.club(r.club_key), "pj": _py(r.pj), "pg": _py(r.pg), "pe": _py(r.pe), "pp": _py(r.pp), "gf": _py(r.gf), "gc": _py(r.gc),
                     "dg": _py(r.dg), "pts": _py(r.pts), "adj_pts": _py(r.adj_pts), "adj_note": _py(r.adj_note)}
                    for r in table.itertuples()
                ]
            else:
                clubs = list(members[(members["phase"] == group.phase) & (members["group_key"] == group.group_key)]["club_key"])
                mine = list(matches[(matches["phase"] == group.phase) & (matches["group_key"] == group.group_key)].itertuples())
                base["clubs"] = [release.club(club) for club in clubs]
                base["matches"] = [_match_row(release, m) for m in mine]
                base.update(_series(release, group, clubs, mine))
                base["pending"] = _pending(release, upcoming, liga, season, group, clubs)
            out_groups.append(base)
        out_phases.append({"phase": phase.phase, "name": phase.name, "ordinal": _py(phase.ordinal), "groups": out_groups})
    return {"liga": liga, "season": season, "name": competition["name"], "data_as_of": _py(competition["data_as_of"]), "note": TABLE_NOTE, "phases": out_phases}


DATE_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_LIMIT = 100
SCALE = "nota DeChalaca (0-20)"


def _iso(value: str | None, name: str) -> str | None:
    if value is None:
        return None
    try:
        if not DATE_FORMAT.match(value):
            raise ValueError(value)
        date.fromisoformat(value)
    except ValueError as exc:
        raise Invalid(f"{name} debe ser una fecha real AAAA-MM-DD") from exc
    return value


def matches_view(
    release: CompetitionRelease, liga: str, season: int, fase: str | None = None, grupo: str | None = None, club: str | None = None, desde: str | None = None,
    hasta: str | None = None, pag: int = 1, limit: int = 40,
) -> dict[str, Any]:
    """Los partidos de una temporada con filtros combinables y paginación: fecha descendente y slug."""
    _require_season(release, liga, season)
    if pag < 1:
        raise Invalid("pag debe ser 1 o más")
    if not 1 <= limit <= MAX_LIMIT:
        raise Invalid(f"limit debe estar entre 1 y {MAX_LIMIT}")
    if grupo is not None and fase is None:
        raise Invalid("grupo exige fase")
    where, params = ["liga = ?", "season = ?"], [liga, season]
    if fase is not None:
        if release.q("SELECT 1 FROM phases WHERE liga = ? AND season = ? AND phase = ?", [liga, season, fase]).empty:
            raise Invalid(f"la fase {fase!r} no existe en {LIGA_NAMES[liga]} {season}")
        where.append("phase = ?")
        params.append(fase)
    if grupo is not None:
        if release.q("SELECT 1 FROM groups WHERE liga = ? AND season = ? AND phase = ? AND group_key = ?", [liga, season, fase, grupo]).empty:
            raise Invalid(f"el grupo {grupo!r} no existe en la fase {fase!r}")
        where.append("group_key = ?")
        params.append(grupo)
    if club is not None:
        if release.q("SELECT 1 FROM group_teams WHERE liga = ? AND season = ? AND club_key = ?", [liga, season, club]).empty:
            raise Invalid(f"el club {club!r} no juega en {LIGA_NAMES[liga]} {season}")
        where.append("(home_key = ? OR away_key = ?)")
        params += [club, club]
    desde, hasta = _iso(desde, "desde"), _iso(hasta, "hasta")
    if desde and hasta and desde > hasta:
        raise Invalid("desde no puede ser posterior a hasta")
    if desde:
        where.append("date >= ?")
        params.append(desde)
    if hasta:
        where.append("date <= ?")
        params.append(hasta)
    clause = " AND ".join(where)
    total = int(release.q(f"SELECT COUNT(*) AS n FROM matches WHERE {clause}", params).iloc[0]["n"])
    rows = release.q(f"SELECT * FROM matches WHERE {clause} ORDER BY date DESC NULLS LAST, slug LIMIT ? OFFSET ?", params + [limit, (pag - 1) * limit])
    return {"total": total, "pag": pag, "paginas": max(1, -(-total // limit)), "limit": limit, "rows": [_match_row(release, m) for m in rows.itertuples()]}


SCORERS_DEFAULT = 5


def _folded(text: str) -> str:
    """Sin tildes y en minúsculas: «Ángel» ordena donde «Angel», no después de la «z»."""
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode("ascii").casefold()


def top_scorers(release: CompetitionRelease, liga: str, season: int, limit: int = SCORERS_DEFAULT) -> dict[str, Any]:
    """Los máximos goleadores de una temporada de Liga 2 o Liga 3 (todas sus fases), de la tabla ``goals``: ``{liga, season, rows: [{rank, player, player_key, club, goals}]}``.

    - Los autogoles no cuentan (ni para quien los marca ni para el club al que se acreditan).
    - Un jugador es la pareja ``(player_key, scorer_club_key)``: dos clubes con un jugador homónimo, o un traspaso a mitad de temporada, son dos filas y sus goles no se suman.
    - Orden: más goles; a igual de goles, **menos partidos con gol** (quien los hizo en menos partidos); luego nombre sin tildes, ``player_key`` y clave del club. Es total, así que el
      corte en el puesto ``limit`` es siempre el mismo aunque haya empate de goles (el que queda fuera es el que pierde ese desempate) y ``rank`` es la posición 1..n de esta lista, sin puestos compartidos.
    - El nombre es la grafía más frecuente de esa pareja en la tabla (a igualdad, la primera por orden alfabético).
    - Un gol sin ``player_key`` no se atribuye a nadie. Sin hojas de partido (o sin goles) no hay filas: ``rows == []``.
    """
    _require_season(release, liga, season)
    if not 1 <= limit <= MAX_LIMIT:
        raise Invalid(f"limit debe estar entre 1 y {MAX_LIMIT}")
    scored = release.q(
        "SELECT g.match_id, g.player_key, g.scorer_club_key, g.player FROM goals g JOIN matches m USING (match_id) "
        "WHERE m.liga = ? AND m.season = ? AND NOT COALESCE(g.own_goal, FALSE) AND g.player_key IS NOT NULL AND g.scorer_club_key IS NOT NULL",
        [liga, season],
    )
    spellings: dict[tuple[str, str], Counter[str]] = {}
    matches: dict[tuple[str, str], set[int]] = {}
    for goal in scored.itertuples():
        pair = (goal.player_key, goal.scorer_club_key)
        spellings.setdefault(pair, Counter())[goal.player if isinstance(goal.player, str) and goal.player else goal.player_key] += 1
        matches.setdefault(pair, set()).add(int(goal.match_id))
    players = []
    for pair, names in spellings.items():
        name = min(names, key=lambda spelling: (-names[spelling], spelling))
        players.append({"player_key": pair[0], "club_key": pair[1], "player": name, "goals": sum(names.values()), "matches": len(matches[pair])})
    players.sort(key=lambda p: (-p["goals"], p["matches"], _folded(p["player"]), p["player_key"], p["club_key"]))
    rows = [
        {"rank": rank, "player": p["player"], "player_key": p["player_key"], "club": release.club(p["club_key"]), "goals": p["goals"]}
        for rank, p in enumerate(players[:limit], 1)
    ]
    return {"liga": liga, "season": season, "rows": rows}


CLEAN_SHEETS_DEFAULT = SCORERS_DEFAULT


def top_clean_sheets(release: CompetitionRelease, liga: str, season: int, limit: int = CLEAN_SHEETS_DEFAULT) -> dict[str, Any]:
    """Los arqueros con más porterías a cero de una temporada de Liga 2 o Liga 3 (todas sus fases): ``{liga, season, rows: [{rank, player, player_key, club, clean_sheets, matches}]}``.

    Estas ligas no registran la posición de nadie, pero el primer titular de la ficha es el arquero (99,9 % en Liga 2 y 100 % en Liga 3 de lo que se puede comprobar con las posiciones de
    Liga 1): el arquero de un club en un partido es su titular de menor ``seq``. Los defensas no se pueden señalar (sin posición, no hay a quién), así que solo hay arqueros.

    - Solo cuentan los partidos jugados, con marcador y sin walkover (como ``tournament_stats``), en los que el club tiene exactamente 11 titulares con ``seq`` distintos y no nulos: con una lista
      incompleta o sin orden fiable no se sabe quién es el arquero y el partido no cuenta, ni siquiera como partido.
    - ``matches`` son los partidos en que fue el arquero titular. Una portería a cero es uno de ellos en que su club no recibió gol (la tanda de penales no suma) y él **jugó todo el partido**
      (``minute_out`` nulo: ni cambio ni expulsión). Si el club no recibe gol pero el arquero sale antes del final, nadie suma esa portería.
    - Un jugador es la pareja ``(player_key, club_key)``, como en los goleadores; el nombre es su grafía más frecuente. Quien no tiene ninguna portería a cero no sale.
    - Orden: más porterías a cero; a igualdad, menos partidos (las logró en menos); luego nombre sin tildes, ``player_key`` y club. Es total, así que el corte en ``limit`` es siempre el mismo y
      ``rank`` es la posición 1..n de esta lista. Sin hojas de partido (o sin porterías a cero) no hay filas: ``rows == []``.
    """
    _require_season(release, liga, season)
    if not 1 <= limit <= MAX_LIMIT:
        raise Invalid(f"limit debe estar entre 1 y {MAX_LIMIT}")
    conceded_by: dict[int, dict[str, int]] = {}   # partido jugado -> goles que recibió cada club
    for game in release.q("SELECT match_id, home_key, away_key, home_score, away_score, walkover FROM matches WHERE liga = ? AND season = ?", [liga, season]).itertuples():
        home, away = _num(game.home_score), _num(game.away_score)
        if not bool(game.walkover) and home is not None and away is not None:
            conceded_by[int(game.match_id)] = {game.home_key: away, game.away_key: home}
    starters = release.q(
        "SELECT l.match_id, l.club_key, l.player_key, l.player, l.seq, l.minute_out FROM lineups l JOIN matches m USING (match_id) "
        "WHERE m.liga = ? AND m.season = ? AND COALESCE(l.starter, FALSE)",
        [liga, season],
    )
    tally: dict[tuple[str, str], dict[str, int]] = {}
    spellings: dict[tuple[str, str], Counter[str]] = {}
    for (match_id, club), side in starters.groupby(["match_id", "club_key"]):
        conceded = conceded_by.get(int(match_id), {}).get(club)
        if conceded is None or len(side) != 11 or side["seq"].isna().any() or side["seq"].nunique() != 11:
            continue
        keeper = side.loc[side["seq"].idxmin()]
        if not isinstance(keeper["player_key"], str):
            continue
        pair = (keeper["player_key"], club)
        row = tally.setdefault(pair, {"clean_sheets": 0, "matches": 0})
        row["matches"] += 1
        row["clean_sheets"] += int(conceded == 0 and pd.isna(keeper["minute_out"]))
        spellings.setdefault(pair, Counter())[keeper["player"] if isinstance(keeper["player"], str) and keeper["player"] else keeper["player_key"]] += 1
    keepers = []
    for pair, row in tally.items():
        if row["clean_sheets"] > 0:
            names = spellings[pair]
            keepers.append({"player_key": pair[0], "club_key": pair[1], "player": min(names, key=lambda spelling: (-names[spelling], spelling)), **row})
    keepers.sort(key=lambda p: (-p["clean_sheets"], p["matches"], _folded(p["player"]), p["player_key"], p["club_key"]))
    rows = [
        {"rank": rank, "player": p["player"], "player_key": p["player_key"], "club": release.club(p["club_key"]), "clean_sheets": p["clean_sheets"], "matches": p["matches"]}
        for rank, p in enumerate(keepers[:limit], 1)
    ]
    return {"liga": liga, "season": season, "rows": rows}


def tournament_stats(release: CompetitionRelease, liga: str, season: int) -> dict[str, Any]:
    """Estadísticas de Torneo por club de una temporada de Liga 2 o Liga 3 (todas sus fases), de la tabla ``matches``:
    ``{liga, season, clubs: [{club, played, gf, ga, clean_sheets, clean_sheet_share, gf_pg, ga_pg}], excluded: {walkovers, sin_marcador}}``.

    - Solo cuentan los partidos jugados: los walkovers (adjudicados de oficio, con su 3-0 de mesa) y los partidos sin marcador quedan fuera y se cuentan en ``excluded``.
    - El marcador es solo de goles (la tanda de penales no suma). Una portería a cero es un partido jugado en que el club no recibió gol.
    - Orden: más porterías a cero; luego menos goles en contra por partido, más partidos jugados y nombre sin tildes. Sin partidos jugados, ``clubs == []``.
    """
    _require_season(release, liga, season)
    games = release.q("SELECT home_key, away_key, home_score, away_score, walkover FROM matches WHERE liga = ? AND season = ?", [liga, season])
    walkovers = sin_marcador = 0
    tally: dict[str, dict[str, int]] = {}
    for game in games.itertuples():
        if bool(game.walkover):
            walkovers += 1
            continue
        home, away = _num(game.home_score), _num(game.away_score)
        if home is None or away is None:
            sin_marcador += 1
            continue
        for club, scored, conceded in ((game.home_key, home, away), (game.away_key, away, home)):
            row = tally.setdefault(club, {"played": 0, "gf": 0, "ga": 0, "clean_sheets": 0})
            row["played"] += 1
            row["gf"] += scored
            row["ga"] += conceded
            row["clean_sheets"] += int(conceded == 0)
    clubs = []
    for key, row in tally.items():
        club = release.club(key)
        clubs.append({
            "club": club, **row, "clean_sheet_share": row["clean_sheets"] / row["played"], "gf_pg": row["gf"] / row["played"], "ga_pg": row["ga"] / row["played"],
        })
    clubs.sort(key=lambda item: (-item["clean_sheets"], item["ga_pg"], -item["played"], _folded(item["club"]["name"]), item["club"]["key"]))
    return {"liga": liga, "season": season, "clubs": clubs, "excluded": {"walkovers": walkovers, "sin_marcador": sin_marcador}}


def _coach(release: CompetitionRelease, match_id: int, club: str) -> dict[str, Any] | None:
    found = release.q(
        "SELECT c.coach_key, c.name FROM coach_matches m JOIN coaches c USING (coach_key) WHERE m.match_id = ? AND m.club_key = ?", [match_id, club]
    )
    return None if found.empty else {"coach_key": found.iloc[0]["coach_key"], "name": found.iloc[0]["name"]}


def match_detail(release: CompetitionRelease, liga: str, season: int, slug: str, upcoming: Any = None) -> dict[str, Any]:
    """La ficha de un partido: goles, alineaciones con minutos y nota, tarjetas, técnicos, huecos y, si es de una serie, su global."""
    _require_season(release, liga, season)
    found = release.q("SELECT * FROM matches WHERE liga = ? AND season = ? AND slug = ?", [liga, season, slug])
    if found.empty:
        raise NotFound(f"no hay un partido {slug!r} en {LIGA_NAMES[liga]} {season}")
    m = next(found.itertuples())
    match_id = int(m.match_id)
    phase = release.q("SELECT phase, name FROM phases WHERE liga = ? AND season = ? AND phase = ?", [liga, season, m.phase]).iloc[0]
    group = release.q("SELECT * FROM groups WHERE liga = ? AND season = ? AND phase = ? AND group_key = ?", [liga, season, m.phase, m.group_key])
    goals = release.q("SELECT * FROM goals WHERE match_id = ? ORDER BY seq", [match_id])
    cards = release.q("SELECT * FROM cards WHERE match_id = ? ORDER BY seq", [match_id])
    lineups = release.q("SELECT * FROM lineups WHERE match_id = ? ORDER BY starter DESC, shirt NULLS LAST, player", [match_id])

    def side(club: str, score: Any) -> dict[str, Any]:
        return {"club": release.club(club), "score": _py(score), "coach": _coach(release, match_id, club)}

    def players(club: str) -> list[dict[str, Any]]:
        out = []
        mine_all = lineups[lineups["club_key"] == club]
        # El XI estimado: el orden de la ficha sigue la cancha, así que cada titular toma la posición media de su lugar entre los titulares (`xi_estimate`). Solo si el club trae
        # exactamente 11 titulares con `seq` distintos; con otra cuenta, repetidos o un nulo no se dibuja a nadie de ese club. Los suplentes llevan su `seq` y nunca posición.
        xi = estimate_positions([_py(seq) for seq in mine_all.loc[mine_all["starter"].astype(bool), "seq"]])
        for p in mine_all.itertuples():
            seq = _int_or_none(p.seq)
            est = xi.get(seq) if xi and bool(p.starter) and seq is not None else None
            scored = goals[(goals["player_key"] == p.player_key) & (goals["scorer_club_key"] == club)]
            mine = cards[(cards["player_key"] == p.player_key) & (cards["club_key"] == club)]
            out.append({
                "player_key": p.player_key, "player": p.player, "shirt": _py(p.shirt), "starter": bool(p.starter), "played": bool(p.played), "minute_in": _py(p.minute_in),
                "minute_out": _py(p.minute_out), "minutes": _py(p.minutes), "rating": None if pd.isna(p.rating) else float(p.rating), "goals": int((~scored["own_goal"].astype(bool)).sum()),
                "own_goals": int(scored["own_goal"].astype(bool).sum()), "yellow": int((mine["kind"] == "amarilla").sum()), "red": int((mine["kind"] == "roja").sum()),
                "seq": seq, "est_x": None if est is None else est[0], "est_y": None if est is None else est[1],
            })
        return out

    gaps = release.q("SELECT kind, category, scope, reason, source FROM known_gaps WHERE match_id = ?", [match_id])
    detail: dict[str, Any] = {
        "slug": m.slug, "liga": liga, "season": season, "phase": {"phase": phase["phase"], "name": phase["name"]},
        "group": None if group.empty else {"group": m.group_key, "name": group.iloc[0]["name"], "kind": group.iloc[0]["kind"]},
        "date": _py(m.date), "date_ok": _py(m.date_ok), "venue": _py(m.venue), "referee": _py(m.referee), "walkover": bool(m.walkover), "calendar_status": normalize_calendar_status(None, m.home_score, m.away_score, bool(m.walkover)), "has_sheet": bool(m.has_sheet),
        "source_url": _py(m.source_url), "home": side(m.home_key, m.home_score), "away": side(m.away_key, m.away_score),
        "home_pens": _py(m.home_pens), "away_pens": _py(m.away_pens), "result_note": _py(m.result_note),   # el motivo y la fuente de un walkover; nulo si el partido no tiene nota
        # el resultado cambiado por una resolución: lo jugado en cancha (anulado) y el oficial; nulo si no cambió. `home.score`/`away.score` siguen siendo `home_score`/`away_score` (los de cancha)
        "result_override": result_override(m.field_home_score, m.field_away_score, m.official_home_score, m.official_away_score),
        "goals": [
            {"seq": _py(g.seq), "club": release.club(g.club_key), "scorer_club": release.club(g.scorer_club_key), "player_key": _py(g.player_key), "player": _py(g.player),
             "minute": _py(g.minute), "own_goal": bool(g.own_goal)}
            for g in goals.itertuples()
        ],
        "lineups": {"home": players(m.home_key), "away": players(m.away_key)},
        "cards": [
            {"seq": _py(c.seq), "club": release.club(c.club_key), "player_key": _py(c.player_key), "player": _py(c.player), "kind": c.kind, "minute": _py(c.minute)}
            for c in cards.itertuples()
        ],
        "series": None, "gaps": [{k: _py(v) for k, v in row.items()} for row in gaps.to_dict("records")], "nota_escala": SCALE,
    }
    if not group.empty and group.iloc[0]["kind"] == "serie":
        g = next(group.itertuples())
        clubs = list(release.q("SELECT club_key FROM group_teams WHERE liga = ? AND season = ? AND phase = ? AND group_key = ? ORDER BY club_key", [liga, season, g.phase, g.group_key])["club_key"])
        legs = release.q("SELECT * FROM matches WHERE liga = ? AND season = ? AND phase = ? AND group_key = ? ORDER BY date NULLS LAST, slug", [liga, season, g.phase, g.group_key])
        detail["series"] = {"matches": [_match_row(release, x) for x in legs.itertuples()], **_series(release, g, clubs, list(legs.itertuples())), "pending": _pending(release, upcoming, liga, season, g, clubs)}
    return detail


FEATURED_SIZE = 3
FEATURED_MIN_SHARE = 0.25   # minutos mínimos para ser destacado: la cuarta parte de lo que jugó el club (y nunca menos de 2 partidos completos)


def featured_players(squad: list[dict[str, Any]], club_matches: int) -> list[dict[str, Any]]:
    """Los tres mejores del plantel por lo que hizo en cancha, sin usar la nota: goles y puntos que sumó el club con él jugando (``ppm``, de 0 a 3 por partido).

    Puntuación de 0 a 1: la mitad son sus goles respecto a los del máximo goleador del plantel y la otra mitad, sus puntos por partido sobre 3. Solo entran quienes jugaron al menos la cuarta parte
    de los minutos del club (los pocos minutos dan puntos por partido engañosos). La ficha de DeChalaca no trae asistencias, así que no cuentan; con ellas se sumaría un tercer componente."""
    floor = max(2 * 90, FEATURED_MIN_SHARE * 90 * club_matches)
    eligible = [row for row in squad if row.get("minutes") is not None and row["minutes"] >= floor and row.get("ppm") is not None]
    top_goals = max((row["goals"] for row in eligible), default=0)
    scored = []
    for row in eligible:
        score = 0.5 * (row["goals"] / top_goals if top_goals else 0.0) + 0.5 * (row["ppm"] / 3)
        if score > 0:
            scored.append({
                "player_key": row["player_key"], "player": row["player"], "score": round(score, 3), "goals": row["goals"], "ppm": row["ppm"], "points_on": row["points_on"],
                "matches": row["matches"], "minutes": row["minutes"],
            })
    scored.sort(key=lambda item: (-item["score"], -(item["minutes"] or 0), item["player"]))
    return scored[:FEATURED_SIZE]


def _squad(release: CompetitionRelease, liga: str, season: int, club: str) -> list[dict[str, Any]]:
    """Plantel del club en la temporada: solo quien jugó. Los goles no incluyen autogoles; cada media de nota lleva su n."""
    args = [liga, season, club]
    played = release.q(
        "SELECT l.*, m.home_key, m.home_score, m.away_score FROM lineups l JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ? AND l.club_key = ? AND l.played", args
    )
    from gronestats.api.player_tables import played_match_ids   # aquí: ese módulo importa este

    games = release.q("SELECT match_id, home_score, away_score, walkover, field_home_score, field_away_score FROM matches WHERE liga = ? AND season = ?", [liga, season])
    in_play = played_match_ids(games)   # un walkover sin marcador de cancha no se jugó aunque traiga lista: no suma partidos, minutos, goles ni tarjetas (como en Estadísticas de Torneo)
    played = played[played["match_id"].isin(in_play)]
    home = played["home_key"] == club
    gf, gc = played["home_score"].where(home, played["away_score"]), played["away_score"].where(home, played["home_score"])
    played["points"] = (3 * (gf > gc) + 1 * (gf == gc)).where(gf.notna() & gc.notna())   # puntos del club en ese partido; nulo si no hay resultado
    goals = release.q("SELECT g.* FROM goals g JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ? AND g.scorer_club_key = ?", args)
    cards = release.q("SELECT c.* FROM cards c JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ? AND c.club_key = ?", args)
    goals, cards = goals[goals["match_id"].isin(in_play)].reset_index(drop=True), cards[cards["match_id"].isin(in_play)].reset_index(drop=True)
    own = goals["own_goal"].astype(bool)
    squad = []
    for key, rows in played.groupby("player_key", sort=False):
        mine_goals, mine_cards = goals[goals["player_key"] == key], cards[cards["player_key"] == key]
        rated = rows["rating"].dropna()
        minutes = rows["minutes"].dropna()
        won = rows["points"].dropna()
        squad.append({
            "points_on": int(won.sum()) if len(won) else None, "ppm": round(float(won.mean()), 2) if len(won) else None,
            "player_key": key, "player": rows["player"].iloc[0], "matches": len(rows), "starts": int(rows["starter"].astype(bool).sum()),
            "minutes": int(minutes.sum()) if len(minutes) else None, "goals": int((~own[mine_goals.index]).sum()), "own_goals": int(own[mine_goals.index].sum()),
            "yellow": int((mine_cards["kind"] == "amarilla").sum()), "red": int((mine_cards["kind"] == "roja").sum()),
            "rating_avg": round(float(rated.mean()), 2) if len(rated) else None, "rating_n": int(len(rated)),
        })
    squad.sort(key=lambda p: (-(p["minutes"] or 0), p["player"]))
    return squad


def _coaches(release: CompetitionRelease, club: str, games: pd.DataFrame, match_ids: list[int]) -> tuple[list[dict[str, Any]], int]:
    """Técnicos del club con sus tramos (``analysis.managers.stints``) y cuántos partidos jugados no tienen técnico."""
    if games.empty:
        return [], 0
    placeholders = ", ".join("?" for _ in match_ids)
    assigned = release.q(f"SELECT match_id AS \"match\", club_key AS team, coach_key AS manager FROM coach_matches WHERE club_key = ? AND match_id IN ({placeholders})", [club] + match_ids)
    names = {row.coach_key: row.name for row in release.q("SELECT * FROM coaches").itertuples()}
    tramos = stints(games, assigned)
    unknown = without_manager(games, assigned)
    coaches = []
    for manager, rows in tramos.groupby("manager", sort=False):
        coaches.append({
            "coach_key": manager, "name": names.get(manager, manager), "partidos": int(rows["partidos"].sum()),
            "stints": [
                {"stint": int(t.stint), "desde": _py(t.desde), "hasta": _py(t.hasta), "partidos": int(t.partidos), "g": int(t.g), "e": int(t.e), "p": int(t.p), "pts": int(t.pts), "pct_pts": int(t.pct_pts)}
                for t in rows.sort_values("stint").itertuples()
            ],
        })
    coaches.sort(key=lambda c: (c["stints"][0]["desde"] or "9999", c["name"]))
    return coaches, int(unknown["partidos_sin_dato"].sum()) if len(unknown) else 0


def club_view(release: CompetitionRelease, liga: str, season: int, club: str) -> dict[str, Any]:
    """Un club en una temporada: sus grupos, partido a partido, plantel y técnicos con sus tramos."""
    _require_season(release, liga, season)
    args = [liga, season, club]
    if release.q("SELECT 1 FROM group_teams WHERE liga = ? AND season = ? AND club_key = ?", args).empty:
        raise NotFound(f"el club {club!r} no juega en {LIGA_NAMES[liga]} {season}")
    groups = release.q(
        "SELECT g.*, p.name AS phase_name, p.ordinal AS phase_ordinal FROM group_teams t JOIN groups g USING (liga, season, phase, group_key) "
        "JOIN phases p USING (liga, season, phase) WHERE t.liga = ? AND t.season = ? AND t.club_key = ? ORDER BY p.ordinal, g.ordinal", args
    )
    standings = release.q("SELECT * FROM standings WHERE liga = ? AND season = ? AND club_key = ?", args)
    out_groups = []
    for g in groups.itertuples():
        row = standings[(standings["phase"] == g.phase) & (standings["group_key"] == g.group_key)]
        stat = {k: (_py(row.iloc[0][k]) if len(row) else None) for k in ("pos", "pj", "pg", "pe", "pp", "gf", "gc", "dg", "pts", "adj_pts", "adj_note")}
        out_groups.append({"phase": g.phase, "phase_name": g.phase_name, "group": g.group_key, "name": g.name, "kind": g.kind, **stat})
    mine = release.q("SELECT * FROM matches WHERE liga = ? AND season = ? AND (home_key = ? OR away_key = ?) ORDER BY date NULLS LAST, slug", [liga, season, club, club])
    rows, games = [], []
    won = drawn = lost = gf_total = gc_total = 0
    for m in mine.itertuples():
        home = m.home_key == club
        gf, gc = (m.home_score, m.away_score) if home else (m.away_score, m.home_score)   # lo guardado: el balance y los tramos de técnico salen de aquí (no llevan los ajustes de competiciones_ajustes_tabla.csv; solo el walkover de Unión Huaral difiere del jugado)
        scored = not (pd.isna(gf) or pd.isna(gc))
        if scored:
            outcome = "G" if gf > gc else "E" if gf == gc else "P"
            won, drawn, lost = won + (outcome == "G"), drawn + (outcome == "E"), lost + (outcome == "P")
            gf_total, gc_total = gf_total + int(gf), gc_total + int(gc)
            games.append({"match": int(m.match_id), "team": club, "date": _py(m.date), "gf": int(gf), "gc": int(gc)})
        # la fila muestra lo jugado en cancha (con result_override si una resolución lo cambió): su marcador y su G/E/P no son los del balance cuando hay override
        played_home, played_away, override = _played(m)
        shown_gf, shown_gc = (played_home, played_away) if home else (played_away, played_home)
        result = None if pd.isna(shown_gf) or pd.isna(shown_gc) else "G" if shown_gf > shown_gc else "E" if shown_gf == shown_gc else "P"
        rows.append({
            "slug": m.slug, "date": _py(m.date), "phase": m.phase, "group": m.group_key, "condition": "local" if home else "visita",
            "rival": release.club(m.away_key if home else m.home_key), "gf": _py(shown_gf), "gc": _py(shown_gc), "home_pens": _py(m.home_pens), "away_pens": _py(m.away_pens), "result": result, "walkover": bool(m.walkover),
            "calendar_status": normalize_calendar_status(None, m.home_score, m.away_score, bool(m.walkover)), "has_sheet": bool(m.has_sheet), "result_override": override,
        })
    squad = _squad(release, liga, season, club)
    coaches, unknown = _coaches(release, club, pd.DataFrame(games, columns=["match", "team", "date", "gf", "gc"]), [int(x) for x in mine["match_id"]])
    return {
        "liga": liga, "season": season, "club": release.club(club), "groups": out_groups, "matches": rows,
        "record": {"pj": won + drawn + lost, "g": won, "e": drawn, "p": lost, "gf": gf_total, "gc": gc_total, "pts": 3 * won + drawn},
        "squad": squad, "featured": featured_players(squad, int(mine["has_sheet"].sum())), "coaches": coaches, "coach_unknown_matches": unknown, "nota_escala": SCALE,
    }


def status_view(release: CompetitionRelease) -> dict[str, Any]:
    """Estado de los datos: cobertura por temporada, huecos por categoría y, en un borrador, los avisos del constructor."""
    competitions = release.q("SELECT * FROM competitions ORDER BY liga, season DESC")
    expected = release.q("SELECT liga, season, SUM(n_expected) AS n FROM groups GROUP BY liga, season")
    expected_of = {(r.liga, int(r.season)): _num(r.n) for r in expected.itertuples()}
    gaps = release.q(
        "SELECT k.*, m.slug FROM known_gaps k LEFT JOIN matches m USING (match_id) ORDER BY k.liga, k.season DESC, k.phase, k.group_key, k.kind, k.home_key, k.away_key"
    )
    seasons = []
    for liga in LIGA_NAMES:
        for c in competitions[competitions["liga"] == liga].itertuples():
            mine = gaps[(gaps["liga"] == liga) & (gaps["season"] == c.season)]
            missing = mine[mine["kind"] == "partido_faltante"]
            seasons.append({
                "liga": liga, "season": int(c.season), "n_matches": _num(c.n_matches), "n_with_sheet": _num(c.n_with_sheet), "n_expected": expected_of.get((liga, int(c.season))),
                "n_missing": len(missing), "missing_by_category": {str(k): int(v) for k, v in missing["category"].fillna("sin_explicar").value_counts().sort_index().items()},
                "open_quality_errors": int((mine["kind"] == "error_calidad").sum()),
            })
    return {
        "release_id": release.release_id, "draft": release.draft, "warnings": [str(w) for w in release.manifest.get("warnings") or []], "seasons": seasons,
        "gaps": [
            {"liga": g.liga, "season": int(g.season), "phase": _py(g.phase), "group": _py(g.group_key), "kind": g.kind, "category": _py(g.category), "home": release.club(_py(g.home_key)),
             "away": release.club(_py(g.away_key)), "slug": _py(g.slug), "scope": _py(g.scope), "reason": _py(g.reason), "source": _py(g.source)}
            for g in gaps.itertuples()
        ],
    }


def router(store: CompetitionStore, upcoming: Any = None) -> APIRouter:
    api = APIRouter(prefix="/v1/competiciones")

    def current() -> CompetitionRelease:
        release = store.release
        if release is None:
            raise HTTPException(status_code=404, detail=UNAVAILABLE)
        return release

    def run(function, *args: Any) -> dict[str, Any]:
        release = current()
        try:
            return function(release, *args)
        except NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Invalid as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @api.get("")
    def competitions_index() -> dict[str, Any]:
        return run(index)

    @api.get("/{liga}/{temporada}")
    def competitions_season(liga: Liga, temporada: int) -> dict[str, Any]:
        return run(season_view, liga.value, temporada, upcoming)

    @api.get("/{liga}/{temporada}/partidos")
    def competitions_matches(
        liga: Liga, temporada: int, fase: str | None = Query(default=None, max_length=60), grupo: str | None = Query(default=None, max_length=60),
        club: str | None = Query(default=None, max_length=80), desde: str | None = Query(default=None, max_length=10), hasta: str | None = Query(default=None, max_length=10),
        pag: int = Query(default=1, ge=1), limit: int = Query(default=40, ge=1, le=MAX_LIMIT),
    ) -> dict[str, Any]:
        return run(matches_view, liga.value, temporada, fase, grupo, club, desde, hasta, pag, limit)

    @api.get("/{liga}/{temporada}/partidos/{slug}")
    def competitions_match(liga: Liga, temporada: int, slug: str) -> dict[str, Any]:
        return run(match_detail, liga.value, temporada, slug, upcoming)

    @api.get("/{liga}/{temporada}/goleadores")
    def competitions_scorers(liga: Liga, temporada: int, limit: int = Query(default=SCORERS_DEFAULT, ge=1, le=MAX_LIMIT)) -> dict[str, Any]:
        return run(top_scorers, liga.value, temporada, limit)

    @api.get("/{liga}/{temporada}/porterias-a-cero")
    def competitions_clean_sheets(liga: Liga, temporada: int, limit: int = Query(default=CLEAN_SHEETS_DEFAULT, ge=1, le=MAX_LIMIT)) -> dict[str, Any]:
        return run(top_clean_sheets, liga.value, temporada, limit)

    @api.get("/{liga}/{temporada}/jugadores-estadisticas")
    def competitions_player_tables(liga: Liga, temporada: int, limit: int = Query(default=10, ge=1, le=50)) -> dict[str, Any]:
        from gronestats.api.player_tables import competition_tables   # aquí: ese módulo importa este

        return run(competition_tables, liga.value, temporada, limit)

    @api.get("/{liga}/{temporada}/estadisticas")
    def competitions_stats(liga: Liga, temporada: int) -> dict[str, Any]:
        return run(tournament_stats, liga.value, temporada)

    @api.get("/{liga}/{temporada}/clubes/{club}")
    def competitions_club(liga: Liga, temporada: int, club: str) -> dict[str, Any]:
        return run(club_view, liga.value, temporada, club)

    from gronestats.api import competition_players as players   # aquí: ese módulo importa este

    @api.get("/{liga}/{temporada}/clubes")
    def competitions_clubs(liga: Liga, temporada: int) -> dict[str, Any]:
        return run(players.clubs_view, liga.value, temporada)

    @api.get("/{liga}/{temporada}/jugadores")
    def competitions_players(
        liga: Liga, temporada: int, q: str | None = None, club: str | None = None, orden: str = players.DEFAULT_ORDER, direction: str | None = Query(default=None, alias="dir"),
        min_minutos: int = 0, pagina: int = 1, limite: int = players.DEFAULT_LIMIT,
    ) -> dict[str, Any]:
        return run(players.players_view, liga.value, temporada, q, club, orden, direction, min_minutos, pagina, limite)   # los rangos los valida la vista (Invalid → 422)

    @api.get("/{liga}/{temporada}/jugadores/{club}/{player_key}")
    def competitions_player(liga: Liga, temporada: int, club: str, player_key: str) -> dict[str, Any]:
        return run(players.player_view, liga.value, temporada, club, player_key)

    @api.get("/estado")
    def competitions_status() -> dict[str, Any]:
        return run(status_view)

    return api
