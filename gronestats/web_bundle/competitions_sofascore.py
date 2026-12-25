"""Partidos de SofaScore que DeChalaca aún no publica, agregados a las fuentes del constructor de competiciones.

Lee el contrato de la ingesta (``<liga>/<temporada>/sofascore/``: ``events.parquet``, ``incidents.jsonl``, ``lineups.jsonl``) y convierte cada partido terminado que falta
en DeChalaca a las mismas columnas de los parquets `curated` (partido, goles, alineaciones y tarjetas), para que el resto del constructor lo trate igual. Solo lee archivos
locales: nunca pide páginas de SofaScore.

Un partido de SofaScore entra solo si nada lo contradice y está completo; si no, no entra y se avisa (nunca rompe el modo estricto ni tumba el build):

* DeChalaca manda: no entra si ya existe con el mismo local y visitante a ±1 día (hora de Lima), con la localía invertida a ±1 día, con el mismo cruce y sin fecha en DeChalaca,
  o si `competiciones_partidos.csv` lo excluye (una exclusión sin fecha, `|local|visitante`, no se puede comparar con la fecha de SofaScore: bloquea a todo partido de esa pareja
  de clubes, en cualquier orientación, de su liga y temporada). Si el marcador del que ya existe difiere, se avisa.
* Un club que salió del torneo (regla `pareja` de `competiciones_huecos.csv` de retiro, descalificacion o expulsion para toda la liga y temporada) no tiene partidos en DeChalaca a
  propósito: los de SofaScore no se agregan y dan UNA nota por club (cuántos son y cuántos terminaron 3-0 o 0-3, la derrota por walkover que SofaScore sigue registrando).
* La `fase` sale de ``sofascore_fases.csv`` (``liga,season,tournament_name,round_name,fase``; `round_name` vacío vale para cualquier ronda) y un único grupo de esa fase de la
  estructura debe tener a los dos clubes, y la pareja no debe tener ya todos sus partidos en ese grupo. Los partidos sin fase se avisan agrupados por torneo y ronda.
* El club sale del id de equipo (``sofascore_team_ids.csv`` y, si no está, ``competiciones_escudos.csv``): nunca se inventa un `club_key`.
* Completo: plantilla con exactamente 11 titulares en cada lado y goles de los incidentes que suman el marcador de cada lado (un 0-0 no necesita incidentes), y los minutos de
  entrada y salida conocidos. Si falta algo queda «esperando detalles»: si falta su línea en el ``.jsonl``, hasta que ``sofascore_results`` la baje, salvo que el libro
  ``scrape_ledger.jsonl`` ya la marque `vacio` (SofaScore no trae ese dato: el aviso lo dice y el partido entra cuando DeChalaca lo publique); si la línea está pero viene
  incompleta, hasta que SofaScore la complete (y se vuelva a pedir) o DeChalaca publique el partido. Un 0-0 sin incidentes entra con un aviso (sin cambios ni tarjetas).
* Un archivo dañado (línea truncada, columna que falta, id nulo) se salta con un aviso.
Los partidos agregados no traen técnico ni árbitro: el constructor no los exige, y se avisa. Sin carpeta ``sofascore/`` las fuentes salen tal cual.

La tanda de penales de un partido que entra (``home_pens`` y ``away_pens`` de ``events.parquet``, nulas si no hubo) pasa a ``penales_local`` y ``penales_visitante``, con la orientación del evento.
Solo viaja con el partido que SofaScore agrega: si DeChalaca ya lo tiene, manda DeChalaca entero y la tanda de SofaScore no se mezcla; el contraste de marcadores sigue siendo solo de goles.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import canonical_club, fold, person_key

from .competitions_build import REPO_ROOT, Source, _digest, club_aliases, club_key, with_penalty_columns
from .competitions_schema import LIGAS, PHASE_NAMES
from .competitions_structure import load_gap_rules, load_match_actions, load_structure, where

TEAM_IDS_PATH = REPO_ROOT / "gronestats" / "images" / "sofascore_team_ids.csv"
FASES_FILE = "sofascore_fases.csv"
LIMA = timedelta(hours=-5)            # Perú no cambia de hora: UTC-5 todo el año
FULL_MATCH = 90
STARTERS = 11                          # titulares por lado de una alineación completa
OUT_CATEGORIES = ("retiro", "descalificacion", "expulsion")   # categorías de `competiciones_huecos.csv` de un club que salió del torneo
WALKOVER_SCORES = ((3, 0), (0, 3))     # el marcador de una derrota por walkover, en cualquier orientación
EVENT_COLUMNS = ("source_match_id", "kickoff_utc", "status", "home_id", "away_id", "home_name", "away_name", "home_score", "away_score", "home_pens", "away_pens",
                 "round_name", "tournament_name", "venue")
CARD_KINDS = {"yellow": ("amarilla",), "red": ("roja",), "yellowRed": ("amarilla", "roja")}   # la doble amarilla, como DeChalaca: segunda amarilla y roja al mismo minuto
RED_CLASSES = ("red", "yellowRed")
GOAL_CLASSES = ("regular", "penalty", "ownGoal")
# Qué hacer con un partido incompleto. La ingesta no vuelve a pedir un partido que su libro tiene como `ok` (`--retry-empty` solo repite los `vacio`), así que
# volver a correrla solo sirve si falta su línea en el .jsonl; si la línea está pero viene incompleta, hay que esperar a SofaScore o a DeChalaca.
RETRY = "vuelve a correr sofascore_results; si quedó vacío, con --retry-empty"
# Falta la línea del partido y el libro de la ingesta (`scrape_ledger.jsonl`) ya la marca `vacio` (404 o «la respuesta no trae…»): SofaScore no tiene el dato, y repetir la
# ingesta no lo cambia salvo que lo publique más tarde.
UNAVAILABLE = {
    "lineups": "SofaScore no trae las alineaciones de este partido (el libro de la ingesta lo marca vacío); --retry-empty solo sirve si SofaScore las publica más tarde y, "
               "mientras tanto, el partido entrará cuando DeChalaca lo publique",
    "incidents": "SofaScore no trae los incidentes de este partido (el libro de la ingesta lo marca vacío); --retry-empty solo sirve si SofaScore los publica más tarde y, "
                 "mientras tanto, el partido entrará cuando DeChalaca lo publique",
}
INCOMPLETE = ("SofaScore los trae incompletos; el partido entrará cuando SofaScore los complete o cuando DeChalaca lo publique. Para volver a pedirlos, borra de "
              "scrape_ledger.jsonl la línea de este partido con mode incidents (si los goles no suman el marcador) o con mode lineups (si faltan jugadores o un "
              "cambio no tiene minuto)")


class Waiting(Exception):
    """El partido todavía no está completo: el mensaje dice qué falta y `missing` si es que falta la línea del partido (y no que la línea venga incompleta);
    `mode` es el ``.jsonl`` donde falta (``lineups`` o ``incidents``), para consultar el libro de la ingesta."""

    def __init__(self, reason: str, *, missing: bool = False, mode: str = "") -> None:
        super().__init__(reason)
        self.missing = missing
        self.mode = mode


def sofascore_dir(data_root: Path, liga: str, season: int) -> Path:
    return Path(data_root) / LIGAS[liga] / str(season) / "sofascore"


# --- lectura ---------------------------------------------------------------

def _last_by_match(path: Path, warnings: list[str], here: str) -> dict[int, dict]:
    """Una línea por partido de un ``.jsonl``; si el partido se repite (reintentos), manda la última. Una línea ilegible se salta con aviso. Sin archivo, ninguna."""
    if not path.exists():
        return {}
    out: dict[int, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                out[int(row["match_id"])] = row
            except (ValueError, TypeError, KeyError):
                warnings.append(f"{here}: {path.name}, línea {number} ilegible (¿escritura cortada?): se salta")
    return out


def _ledger_status(path: Path) -> dict[tuple[str, int], str]:
    """``(mode, match_id) -> status`` del último intento de cada partido en ``scrape_ledger.jsonl``. Solo ayuda a explicar un aviso, así que nunca avisa ni rompe: sin libro, o
    con una línea ilegible (escritura cortada), sin `mode` o sin `match_id`, o con un archivo que no se puede leer, esa línea (o el libro) simplemente no cuenta."""
    out: dict[tuple[str, int], str] = {}
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                    out[(str(row["mode"]), int(row["match_id"]))] = str(row.get("status"))
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError):   # `int(inf)` de un match_id corrupto no es un ValueError
                    continue
    except OSError:
        pass
    return out


def _read_events(path: Path, warnings: list[str], here: str) -> pd.DataFrame | None:
    """`events.parquet` con las columnas que se usan, o None (con aviso) si no se puede leer o le falta alguna."""
    try:
        events = pd.read_parquet(path)
    except Exception as error:   # un parquet roto no debe tumbar el build: la carpeta se salta
        warnings.append(f"{here}: no se puede leer {path.name} ({type(error).__name__}): se salta la carpeta sofascore/")
        return None
    missing = [c for c in EVENT_COLUMNS if c not in events.columns]
    if missing:
        warnings.append(f"{here}: a {path.name} le faltan columnas ({', '.join(missing)}): se salta la carpeta sofascore/")
        return None
    nameless = events["source_match_id"].isna()
    if nameless.any():
        warnings.append(f"{here}: {int(nameless.sum())} filas de {path.name} sin source_match_id: se saltan")
    events = events[~nameless & (events["status"].astype("string") == "finished")]
    return events.drop_duplicates("source_match_id", keep="last")


def load_fases(path: Path) -> list[dict[str, str]]:
    if not Path(path).exists():
        return []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]


def fase_of(fases: list[dict[str, str]], liga: str, season: int, tournament: object, round_name: object) -> str | None:
    """La fase de DeChalaca de un torneo y ronda de SofaScore: la fila con ese `round_name` manda sobre la que lo deja vacío."""
    tournament, round_name = _text(tournament), _text(round_name)
    mine = [r for r in fases if r.get("liga") == liga and r.get("season") == str(season) and r.get("tournament_name") == tournament]
    exact = [r for r in mine if r.get("round_name") == round_name]
    any_round = [r for r in mine if not r.get("round_name")]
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
                if key and raw.isdigit() and name:
                    found.setdefault(int(raw), []).append((key, name, (row.get(liga_column) or "").strip() if liga_column else ""))
        for team_id, rows in found.items():
            clubs.setdefault(team_id, rows)
    return clubs


# --- conversión -------------------------------------------------------------

def _text(value: object) -> str:
    return "" if value is None or (not isinstance(value, str) and pd.isna(value)) else str(value).strip()


def _int(value: object) -> int | None:
    if value is None or isinstance(value, bool) or (not isinstance(value, str) and pd.isna(value)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else None


def lima_date(kickoff: object) -> date | None:
    if not _text(kickoff):
        return None
    try:
        stamp = pd.Timestamp(_text(kickoff))
    except ValueError:
        return None
    stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")
    return (stamp + LIMA).date()


def score_problem(home: object, away: object, home_pens: object, away_pens: object) -> str | None:
    """Qué tiene de inválido el marcador (goles nulos o negativos; una tanda con un solo lado, negativa o empatada), o None.

    No se exige que un partido con tanda termine empatado: en una eliminatoria a dos partidos la tanda la decide el global (ida más vuelta), así que la vuelta puede
    acabar 2-1 y seguir con penales si la ida fue 1-2. Solo un partido único con tanda tiene que terminar empatado, y el evento no dice si lo es."""
    goals = (_int(home), _int(away))
    if None in goals or min(goals) < 0:
        return f"goles {_text(home) or '?'}-{_text(away) or '?'}"
    pens = (_int(home_pens), _int(away_pens))
    if pens == (None, None):
        return None
    if None in pens or min(pens) < 0 or pens[0] == pens[1]:
        return f"penales {_text(home_pens) or '?'}-{_text(away_pens) or '?'}"
    return None


def _minute(incident: dict) -> float:
    """Minuto con el añadido sumado (90+3 -> 93), como lo escribe DeChalaca; ``-5`` (o nada) es «minuto desconocido» en SofaScore y queda NaN."""
    minute = _int(incident.get("minute"))
    if minute is None or minute < 0:
        return float("nan")
    return float(minute + (_int(incident.get("added_time")) or 0))


def _players(lineups: dict, side: str) -> list[dict]:
    team = lineups.get(side)
    players = team.get("players") if isinstance(team, dict) else None
    return [p for p in players if isinstance(p, dict) and _int(p.get("player_id")) is not None] if isinstance(players, list) else []


def _lineup_rows(uid: str, sides: dict[str, str], lineups: dict, incidents: list[dict] | None) -> list[dict]:
    """Toda la plantilla, titulares y suplentes (como DeChalaca). Los minutos de entrada y salida salen de los cambios y de la roja; lo que los incidentes no dicen (no hay
    incidentes, o el cambio o la roja traen minuto desconocido) sale de `minutes_played`: un titular con menos de 90 salió en ese minuto y un suplente con minutos entró a los 90
    menos esos minutos. Si ni así se sabe cuándo entró quien entró, el partido queda esperando. `minutes` lo calcula el constructor (`_minutes`)."""
    entry: dict[int, float] = {}
    exit_: dict[int, float] = {}
    entered: set[int] = set()
    for item in incidents or []:
        if item.get("type") == "substitution":
            player_in, player_out = _int(item.get("player_in_id")), _int(item.get("player_out_id"))
            if player_in is not None:
                entered.add(player_in)
                entry[player_in] = _minute(item)
            if player_out is not None:
                exit_[player_out] = _minute(item)
    for item in incidents or []:
        player = _int(item.get("player_id"))
        if item.get("type") == "card" and item.get("class") in RED_CLASSES and player is not None and pd.isna(exit_.get(player, float("nan"))):
            exit_[player] = _minute(item)   # quien ya salió en un cambio vio la roja en el banquillo: manda el cambio
    rows = []
    for side, club in sides.items():
        for player in _players(lineups, side):
            pid, starter, played = _int(player.get("player_id")), not bool(player.get("substitute")), _int(player.get("minutes_played"))
            minute_out = exit_.get(pid, float("nan"))
            if pd.isna(minute_out) and starter and played is not None and played < FULL_MATCH and (incidents is None or pid in exit_):
                minute_out = float(played)
            minute_in = float("nan")
            if not starter:
                minute_in = entry.get(pid, float("nan"))
                if pd.isna(minute_in) and played:
                    minute_in = float(max(FULL_MATCH - played, 0))
                if pd.isna(minute_in) and pid in entered:
                    raise Waiting(f"{player.get('name') or pid} entró en un cambio de minuto desconocido y no tiene minutes_played")
            name = player.get("name") or player.get("short_name")
            shirt = _int(player.get("shirt"))
            rows.append({
                "match_uid": uid, "match_id": uid, "equipo": club, "jugador": name, "dorsal": float(shirt) if shirt is not None else float("nan"),
                "posicion": player.get("position"), "es_titular": starter, "min_entra": minute_in, "min_sale": minute_out, "nota": float("nan"),
                "player_key": person_key(name) if name else None, "jugador_display": name,
            })
    return rows


def _incident_rows(uid: str, home: str, away: str, incidents: list[dict], names: dict[int, str]) -> tuple[list[dict], list[dict]]:
    """Goles y tarjetas con las columnas de DeChalaca. En un autogol `is_home` es el lado al que se acredita y el goleador es del rival (medido con Liga 1 2024); una tarjeta
    sin jugador es del cuerpo técnico y no se guarda (DeChalaca solo registra las de jugadores)."""
    goals, cards = [], []
    for item in incidents:
        if not isinstance(item, dict) or item.get("is_home") not in (True, False):
            continue
        pid = _int(item.get("player_id"))
        name = names.get(pid) or item.get("player_name")
        credited, rival = (home, away) if item["is_home"] else (away, home)
        common = {"match_uid": uid, "match_id": uid, "jugador": name, "minuto": _minute(item), "player_key": person_key(name) if name else None, "jugador_display": name}
        if item.get("type") == "goal" and item.get("class") in GOAL_CLASSES:
            own = item.get("class") == "ownGoal"
            goals.append({**common, "equipo": credited, "es_autogol": own, "equipo_jugador": rival if own else credited})
        elif item.get("type") == "card" and item.get("class") in CARD_KINDS and pid is not None:
            cards.extend({**common, "equipo": credited, "tipo": kind} for kind in CARD_KINDS[item["class"]])
    return goals, cards


def _append(frame: pd.DataFrame, rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return frame
    new = pd.DataFrame(rows).reindex(columns=frame.columns)
    return pd.concat([frame, new.astype(frame.dtypes.to_dict(), errors="ignore")], ignore_index=True) if len(frame) else new


# --- agregado ---------------------------------------------------------------

def _orphan_folders(data_root: Path, sources: list[Source]) -> list[str]:
    """Avisos de las carpetas ``sofascore/`` de temporadas sin `curated` de DeChalaca cargado (no hay dónde agregar sus partidos)."""
    loaded = {(s.liga, s.season) for s in sources}
    notes = []
    for liga, folder in LIGAS.items():
        for events in sorted((Path(data_root) / folder).glob("*/sofascore/events.parquet")):
            season = events.parent.parent.name
            if season.isdigit() and (liga, int(season)) not in loaded:
                notes.append(f"{where(liga, season)}: hay carpeta sofascore/ pero sin datos de DeChalaca cargados para esa temporada: no se usa")
    return notes


def add_sofascore_matches(sources: list[Source], data_root: Path, support_dir: Path) -> tuple[list[Source], list[str], dict[str, str]]:
    """Las fuentes con los partidos terminados y completos de SofaScore que DeChalaca no trae; los avisos; y el hash de cada archivo leído (para `inputs`).

    `sources` son las fuentes ya con las acciones de `competiciones_partidos.csv` aplicadas; lo excluido ahí se vuelve a leer del CSV para no reintroducirlo. Solo actúa sobre
    las temporadas con carpeta ``sofascore/``; sin ninguna, devuelve las mismas fuentes, sin avisos ni archivos. Nunca modifica las fuentes que recibe."""
    warnings = _orphan_folders(data_root, sources)
    folders = {(s.liga, s.season): sofascore_dir(data_root, s.liga, s.season) for s in sources}
    folders = {k: v for k, v in folders.items() if (v / "events.parquet").exists()}
    if not folders:
        return sources, warnings, {}
    support_dir = Path(support_dir)
    alias_path = support_dir / "dechalaca_alias_clubes.csv"
    fases = load_fases(support_dir / FASES_FILE)
    teams = load_team_clubs(TEAM_IDS_PATH, support_dir / "competiciones_escudos.csv")
    aliases = club_aliases(alias_path)
    groups = load_structure(support_dir / "competiciones_estructura.csv", alias_path).groups
    actions, _ = load_match_actions(support_dir / "competiciones_partidos.csv")   # sus errores ya los informa el constructor
    inputs = {FASES_FILE: _digest(support_dir / FASES_FILE)} if (support_dir / FASES_FILE).exists() else {}
    # Los clubes que salieron del torneo (retiro, descalificación o expulsión de TODA la liga y temporada: una regla acotada a una fase o grupo, o a un rival, no lo dice), por liga y
    # temporada y en el orden del archivo: `(liga, temporada) -> {club_key: (club, categoría)}`. Un error del archivo lo informa el constructor al leer las reglas de huecos.
    try:
        gap_rules = load_gap_rules(support_dir / "competiciones_huecos.csv", alias_path)
    except (ValueError, KeyError):
        gap_rules = []
    leavers_by_season: dict[tuple[str, int], dict[str, tuple[str, str]]] = {}
    for rule in gap_rules:
        if rule.tipo == "pareja" and rule.category in OUT_CATEGORIES and rule.club and not (rule.phase or rule.group_key or rule.rival):
            leavers_by_season.setdefault((rule.liga, rule.season), {}).setdefault(club_key(rule.club), (rule.club, rule.category))

    def keys_of(liga: str, home: object, away: object) -> tuple[str, str]:
        alias = aliases.get(liga, {})
        return club_key(canonical_club(home, alias)), club_key(canonical_club(away, alias))

    # Lo que ya existe, en cualquier liga o temporada cargada (un partido movido de liga sigue siendo el mismo): (local, visitante) -> [(fecha, liga, temporada, fase, marcador)].
    present: dict[tuple[str, str], list[tuple[date | None, str, int, str, tuple]]] = {}
    for source in sources:
        for row in source.matches.itertuples():
            day = date.fromisoformat(str(row.fecha_iso)) if _text(row.fecha_iso) else None
            present.setdefault(keys_of(source.liga, row.local, row.visitante), []).append((day, source.liga, source.season, _text(row.fase), (row.goles_local, row.goles_visitante)))
    excluded: dict[tuple[str, str], list[tuple[date, str, int]]] = {}   # la clave de `excluir` es `fecha|local|visitante` plegados, que el alias de la liga resuelve igual
    # Las exclusiones SIN fecha (`|local|visitante`, la forma de un partido de DeChalaca sin fecha) no se pueden comparar con la fecha de SofaScore: fallan cerrado y bloquean a
    # todo partido de esa pareja de clubes, en cualquier orientación, de su misma liga y temporada.
    excluded_undated: set[tuple[str, int, frozenset[str]]] = set()
    for action in actions:
        day, _, rest = action.match_key.partition("|")
        home, _, away = rest.partition("|")
        if action.action != "excluir" or not (home and away):
            continue
        if not day:
            excluded_undated.add((action.liga, action.season, frozenset(keys_of(action.liga, home, away))))
            continue
        try:
            excluded.setdefault(keys_of(action.liga, home, away), []).append((date.fromisoformat(day), action.liga, action.season))
        except ValueError:
            continue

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
        events = _read_events(folder / "events.parquet", warnings, here)
        if events is None:
            out.append(source)
            continue
        incidents_by_match = _last_by_match(folder / "incidents.jsonl", warnings, here)
        lineups_by_match = _last_by_match(folder / "lineups.jsonl", warnings, here)
        ledger = _ledger_status(folder / "scrape_ledger.jsonl")
        mine_groups = [g for g in groups if (g.liga, g.season) == (source.liga, source.season)]
        match_rows, goal_rows, lineup_rows, card_rows = [], [], [], []
        leavers = leavers_by_season.get((source.liga, source.season), {})
        left: dict[str, list[int]] = {}                                            # club_key -> [partidos de SofaScore, de ellos derrotas por walkover]
        no_phase: dict[tuple[str, str], list[tuple[date, str, str]]] = {}          # (torneo, ronda) -> [(fecha, local, visitante)] de los partidos sin fase

        def club_of(team_id: object) -> tuple[str, str] | None:
            """(club_key, nombre del club) de un id de SofaScore, o None si no se conoce o si el nombre no lleva al mismo `club_key` con los alias de la liga."""
            rows = teams.get(_int(team_id)) if _int(team_id) is not None else None
            if not rows:
                return None
            key, name, _ = next((r for r in rows if r[2] == source.liga), rows[0])
            return (key, name) if club_key(canonical_club(name, alias)) == key else None

        for event in events.itertuples():
            sid = int(event.source_match_id)
            day = lima_date(event.kickoff_utc)
            label = f"SofaScore {sid} {_text(event.home_name)} – {_text(event.away_name)} ({day or 'sin fecha'})"
            home, away = club_of(event.home_id), club_of(event.away_id)
            if home is None or away is None:
                missing = [f"{_text(shown)} (id {_text(tid)})" for shown, tid, club in ((event.home_name, event.home_id, home), (event.away_name, event.away_id, away)) if club is None]
                warnings.append(f"{here}: {label} no se agrega: equipo sin club conocido en sofascore_team_ids.csv ni en competiciones_escudos.csv: {', '.join(missing)}")
                continue
            if day is None:
                warnings.append(f"{here}: {label} no se agrega: terminado sin fecha (kickoff_utc vacío o ilegible)")
                continue
            invalid = score_problem(event.home_score, event.away_score, event.home_pens, event.away_pens)
            if invalid:
                warnings.append(f"{here}: {label} no se agrega: marcador inválido en events.parquet ({invalid})")
                continue
            score = (int(event.home_score), int(event.away_score))
            near = lambda found: [p for p in found if p[0] is not None and abs((p[0] - day).days) <= 1]   # noqa: E731
            same, flipped = near(present.get((home[0], away[0]), [])), near(present.get((away[0], home[0]), []))
            undated = [p for p in present.get((home[0], away[0]), []) if p[0] is None and (p[1], p[2]) == (source.liga, source.season)]
            if same:
                seen = same[0]
                if not any(pd.isna(v) for v in seen[4]) and tuple(int(v) for v in seen[4]) != score:
                    warnings.append(f"{where(seen[1], seen[2])}: {label}: el marcador difiere ({int(seen[4][0])}-{int(seen[4][1])} en DeChalaca, "
                                    f"{score[0]}-{score[1]} en SofaScore); manda DeChalaca")
                continue
            if any(abs((d - day).days) <= 1 for d, _, _ in excluded.get((home[0], away[0]), [])):
                warnings.append(f"{here}: {label} no se agrega: competiciones_partidos.csv lo tiene excluido")
                continue
            if (source.liga, source.season, frozenset((home[0], away[0]))) in excluded_undated:
                warnings.append(f"{here}: {label} no se agrega: competiciones_partidos.csv tiene excluido un partido sin fecha de ese cruce; ponle fecha a la exclusión "
                                f"para que se pueda comparar")
                continue
            if flipped:
                warnings.append(f"{where(flipped[0][1], flipped[0][2])}: {label} no se agrega: DeChalaca tiene ese partido con la localía invertida ({flipped[0][0]})")
                continue
            if undated:
                warnings.append(f"{here}: {label} no se agrega: coincide por cruce con un partido sin fecha de DeChalaca (fecharlo en competiciones_partidos.csv)")
                continue
            # Un club que salió del torneo: DeChalaca no trae sus partidos a propósito (el constructor ya cuenta sus W.O.). Una nota por club, no un aviso falso por partido. Un partido
            # de dos clubes así se cuenta una vez, para el primero que aparece en el archivo de reglas.
            leaver = next((key for key in leavers if key in (home[0], away[0])), None)
            if leaver is not None:
                counts = left.setdefault(leaver, [0, 0])
                counts[0] += 1
                counts[1] += score in WALKOVER_SCORES
                continue
            fase = fase_of(fases, source.liga, source.season, event.tournament_name, event.round_name)
            if fase is None:
                no_phase.setdefault((_text(event.tournament_name), _text(event.round_name)), []).append((day, _text(event.home_name), _text(event.away_name)))
                continue
            phase = PHASE_NAMES.get(fase, fase)
            candidates = [g for g in mine_groups if g.phase == fase and {home[0], away[0]} <= g.club_keys]
            if len(candidates) != 1:
                why = "ningún grupo de la fase tiene a los dos clubes" if not candidates else f"cabe en varios grupos ({', '.join(g.name for g in candidates)})"
                warnings.append(f"{here}: {label} ({home[1]} – {away[1]}, {phase}) no se agrega: {why}; declararlo en competiciones_estructura.csv")
                continue
            group = candidates[0]
            played = [p for pair in ((home[0], away[0]), (away[0], home[0])) if group.legs == 1 or pair == (home[0], away[0])
                      for p in present.get(pair, []) if (p[1], p[2], p[3]) == (source.liga, source.season, fase)]
            if played:
                warnings.append(f"{here}: {label} no se agrega: la pareja ya tiene su partido en «{group.name}» ({played[0][0] or 'sin fecha'}) y el formato no admite otro")
                continue
            uid = f"sofascore-{sid}"
            lineups, incidents = lineups_by_match.get(sid), incidents_by_match.get(sid)
            try:
                if lineups is None:
                    raise Waiting("lineups.jsonl no trae las alineaciones", missing=True, mode="lineups")
                if not _players(lineups, "home") or not _players(lineups, "away"):
                    raise Waiting("las alineaciones no traen jugadores de los dos lados")
                for side, (_, club) in (("home", home), ("away", away)):   # la misma regla que rechaza las hojas de DeChalaca con «N titulares en vez de 11»
                    starters = sum(not bool(p.get("substitute")) for p in _players(lineups, side))
                    if starters != STARTERS:
                        raise Waiting(f"la alineación de {club} trae {starters} titulares en vez de {STARTERS}")
                if incidents is None and score != (0, 0):
                    raise Waiting("incidents.jsonl no trae los incidentes (goles y tarjetas)", missing=True, mode="incidents")
                items = [i for i in (incidents or {}).get("incidents") or [] if isinstance(i, dict)]
                names = {_int(p.get("player_id")): p.get("name") or p.get("short_name") for side in ("home", "away") for p in _players(lineups, side)}
                goals, cards = _incident_rows(uid, home[1], away[1], items, names)
                by_club = (sum(g["equipo"] == home[1] for g in goals), sum(g["equipo"] == away[1] for g in goals))
                if by_club != score:
                    raise Waiting(f"los goles de los incidentes ({by_club[0]}-{by_club[1]}) no suman el marcador ({score[0]}-{score[1]})")
                rows = _lineup_rows(uid, {"home": home[1], "away": away[1]}, lineups, None if incidents is None else items)
            except Waiting as reason:
                if not reason.missing:
                    advice = INCOMPLETE
                elif ledger.get((reason.mode, sid)) == "vacio":
                    advice = UNAVAILABLE[reason.mode]
                else:
                    advice = RETRY
                warnings.append(f"{here}: {label}: esperando detalles ({reason}); {advice}")
                continue
            if incidents is None:
                warnings.append(f"{here}: {label}: entra 0-0 sin incidentes (no se conocen cambios ni tarjetas)")
            match_rows.append({
                "match_uid": uid, "match_id": uid, "fase": fase, "fecha": day.isoformat(), "fecha_iso": day.isoformat(), "local": home[1], "visitante": away[1],
                "goles_local": score[0], "goles_visitante": score[1], "penales_local": _int(event.home_pens), "penales_visitante": _int(event.away_pens),
                "arbitro": None, "estadio": _text(event.venue) or None,
                "url": "", "walkover": False, "dia_semana_ok": None, "match_key": f"{day.isoformat()}|{fold(home[1])}|{fold(away[1])}",
                "dt_local_key": "", "dt_visitante_key": "",
            })
            present.setdefault((home[0], away[0]), []).append((day, source.liga, source.season, fase, score))
            lineup_rows.extend(rows)
            goal_rows.extend(goals)
            card_rows.extend(cards)
        for key, (total, walkovers) in left.items():
            club, category = leavers[key]
            result = ("ninguno terminó" if not walkovers else f"{walkovers} {'terminó' if walkovers == 1 else 'terminaron'}") + " 3-0 o 0-3" + (" (derrota por walkover)" if walkovers else "")
            warnings.append(f"{here}: {total} {'partido' if total == 1 else 'partidos'} de SofaScore de {club} {'no se agrega' if total == 1 else 'no se agregan'}: el club salió del torneo "
                            f"({category}) y DeChalaca no {'lo trae' if total == 1 else 'los trae'}; {result}")
        for (tournament, round_name), found in no_phase.items():
            examples = "; ".join(f"{home} – {away} {day.isoformat()}" for day, home, away in sorted(found)[:3])
            warnings.append(f"{here}: {len(found)} {'partido' if len(found) == 1 else 'partidos'} de SofaScore de «{tournament}», «{round_name}» "
                            f"{'no se agrega' if len(found) == 1 else 'no se agregan'}: la pareja no tiene fase en {FASES_FILE} (p. ej. {examples})")
        if match_rows:
            warnings.append(f"{here}: {len(match_rows)} partidos agregados desde SofaScore (DeChalaca aún no los publica), sin técnico ni árbitro")
        out.append(replace(source, matches=_append(with_penalty_columns(source.matches), match_rows), goals=_append(source.goals, goal_rows),
                           lineups=_append(source.lineups, lineup_rows), cards=_append(source.cards, card_rows)))
    return out, warnings, inputs
