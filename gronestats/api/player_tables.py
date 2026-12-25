"""Estadísticas de Torneo: tablas de jugadores y de clubes de una temporada (Liga 1, Liga 2 y Liga 3).

Una sola definición por tabla (``Spec``) y un solo motor (``rank_table``) para las tres ligas: filtra (rol, mínimo de minutos, valor positivo), redondea la cifra a los decimales
publicados, ordena y numera. Lo que cambia por liga es de dónde salen las cifras:

- **Liga 1** (``liga1_frames``): ``player_season`` (toda la temporada, la fase final incluida), las porterías a cero de ``analysis.clean_sheets`` (solo Apertura y Clausura, como la categoría
  de vallas de ``player-leaders``), las tarjetas de ``player_stints`` (como la ficha del jugador) y, para las tablas de clubes, ``player_match`` por club. Un jugador es su ``player_id``: quien cambió
  de club suma toda la temporada y figura con el club donde jugó más minutos (el ``team_id`` de ``player_season``); en las tablas de clubes cada club cuenta solo lo que hizo con él.
- **Liga 2 y 3** (``competition_frames``): solo alineaciones, goles y tarjetas de las fichas. Un jugador es la pareja ``(player_key, club)``, como en los goleadores: dos homónimos de clubes
  distintos no se suman y un traspaso a mitad de temporada son dos filas. Sin edad, posición, asistencias ni estadísticas por partido: esas tablas van a ``unavailable`` con su motivo.
  Goleadores y porterías a cero salen de ``competitions.top_scorers`` y ``competitions.top_clean_sheets`` (mismas cifras y mismo orden que el podio).

Orden: la cifra (redondeada como se publica), el desempate de la tabla y luego nombre sin tildes, clave del jugador y clave del club; ``order`` es la posición 1..n y es única. ``rank``
comparte puesto entre cifras iguales (1, 2, 2, 4). ``higher_is_better`` dice la dirección del orden: ``True`` = de mayor a menor. Ningún texto público nombra las fuentes de los datos.
"""

from __future__ import annotations

import math
import threading
import unicodedata
import weakref
from collections import Counter
from dataclasses import dataclass
from typing import Any

import pandas as pd

from gronestats.analysis.clean_sheets import CLEAN_SHEET_MIN_MINUTES, clean_sheets
from gronestats.analysis.match_status import is_annulled, is_official_award
from gronestats.analysis.player_metrics import METRICS
from gronestats.analysis.player_scouting import metric_values
from gronestats.api import competitions
from gronestats.api.queries import PLAYER_MATCHES, Invalid, NotFound
from gronestats.api.store import Release

DEFAULT_LIMIT = 10
MAX_LIMIT = 50
RATE_SHARE = 0.30   # mínimo de las tasas (por 90 y porcentajes): el 30 % de los minutos de un club típico de la temporada (34 partidos en Liga 1 → 900 minutos)
AGE_SHARE = 0.15    # mínimo de las tablas de edad: la mitad del de las tasas (34 partidos → 450 minutos); sin él, quien jugó 5 minutos sería el más joven del torneo
U21_AGE = 21        # «menores de 21»: edad al 1 de julio de la temporada (la que trae ``player_season``)
LATE_MINUTE = 76    # «goles del minuto 76 en adelante»: el último cuarto de hora y el descuento


@dataclass(frozen=True)
class Spec:
    """Una tabla publicada. ``key`` es la columna del marco que se ordena; ``tiebreak`` las columnas que desempatan (``True`` = ascendente) antes del nombre."""
    id: str
    title: str
    key: str
    label: str
    unit: str | None = None
    decimals: int = 0
    descending: bool = True
    extras: tuple[tuple[str, str, int], ...] = ()
    floor: str | None = None          # "rate" o "age": la tabla exige ese mínimo de minutos
    positive: bool = True             # solo filas con cifra > 0 (en un conteo, quien no tiene ninguno no sale)
    tiebreak: tuple[tuple[str, bool], ...] = (("minutes", True),)
    roles: tuple[str, ...] = ()       # Liga 1: solo esos roles (los arqueros en sus tablas)
    kind: str = "player"
    note: str | None = None


def _fold(text: Any) -> str:
    """Sin tildes y en minúsculas, para ordenar «Ángel» donde «Angel»."""
    return unicodedata.normalize("NFD", str(text or "")).encode("ascii", "ignore").decode("ascii").casefold()


def _number(value: Any, decimals: int) -> int | float | None:
    """La cifra como número JSON: entero con 0 decimales, redondeada si no; ``None`` si no hay dato."""
    if value is None or value is pd.NA or (isinstance(value, float) and math.isnan(value)):
        return None
    return int(round(float(value))) if decimals == 0 else round(float(value), decimals)


def floor_minutes(club_matches: pd.Series, share: float) -> int:
    """El mínimo de minutos de una temporada: ``share`` de los partidos de un club típico (la mediana de partidos jugados por club), en partidos completos de 90 y nunca menos de uno."""
    played = pd.to_numeric(club_matches, errors="coerce").dropna()
    typical = float(played.median()) if len(played) else 0.0
    return max(1, math.floor(share * typical)) * 90


def floors_for(club_matches: pd.Series) -> dict[str, int]:
    return {"rate": floor_minutes(club_matches, RATE_SHARE), "age": floor_minutes(club_matches, AGE_SHARE)}


def rank_table(spec: Spec, frame: pd.DataFrame, limit: int, floors: dict[str, int]) -> dict[str, Any]:
    """La tabla ``spec`` sobre ``frame`` (columnas ``player``, ``club``, ``_fold``, ``_key``, ``_club_key``, ``minutes`` y las de la tabla): las ``limit`` primeras filas.

    Quedan fuera las filas sin cifra (nunca se muestran como 0), las de otro rol si la tabla es de un rol, las que no llegan al mínimo de minutos y, si ``positive``, las de cifra 0 o menos.
    El puesto se calcula con la cifra redondeada como se publica: lo que se ve igual comparte puesto."""
    data = frame
    if spec.roles:
        data = data[data["role"].isin(spec.roles)]
    minimum = floors.get(spec.floor) if spec.floor else None
    if minimum is not None:
        data = data[pd.to_numeric(data["minutes"], errors="coerce") >= minimum]
    value = pd.to_numeric(data[spec.key], errors="coerce").astype(float).round(spec.decimals)
    data = data.assign(_value=value)[value.notna()]
    if spec.positive:
        data = data[data["_value"] > 0]
    columns = ["_value", *(column for column, _ in spec.tiebreak), "_fold", "_key", "_club_key"]
    ascending = [not spec.descending, *(up for _, up in spec.tiebreak), True, True, True]
    data = data.sort_values(columns, ascending=ascending, na_position="last", kind="mergesort")
    ranks = data["_value"].rank(method="min", ascending=not spec.descending)
    rows = []
    for order, (index, row) in enumerate(data.head(limit).iterrows(), 1):
        rows.append({
            "rank": int(ranks[index]), "order": order, "player": row["player"] if spec.kind == "player" else None, "club": row["club"], "value": _number(row["_value"], spec.decimals),
            "extras": {key: _number(row.get(key), decimals) for key, _, decimals in spec.extras},
        })
    return {
        "id": spec.id, "title": spec.title, "kind": spec.kind,
        "metric": {"key": spec.key, "label": spec.label, "unit": spec.unit, "decimals": spec.decimals, "higher_is_better": spec.descending},
        "extras": [{"key": key, "label": label, "decimals": decimals} for key, label, decimals in spec.extras],
        "min_required": {"minutes": minimum, "label": f"mín. {minimum} minutos"} if minimum is not None else None,
        "note": spec.note, "rows": rows,
    }


def _check_limit(limit: int) -> None:
    if not 1 <= limit <= MAX_LIMIT:
        raise Invalid(f"limit debe estar entre 1 y {MAX_LIMIT}")


TIE_TEXT = {
    ("minutes", True): "menos minutos", ("minutes", False): "más minutos", ("matches", True): "menos partidos", ("matches", False): "más partidos", ("goals", False): "más goles",
    ("shot_goals", False): "más goles", ("passes", False): "más pases", ("duels", False): "más duelos disputados", ("aerials", False): "más duelos aéreos disputados",
    ("keeper_matches", True): "menos partidos como arquero", ("pens_faced", True): "menos penales enfrentados", ("red", False): "más rojas",
    ("u21_players", False): "más jugadores menores de 21", ("bench", True): "menos ingresos desde el banco",
}


def with_tie_note(table: dict[str, Any], spec: Spec, general: tuple[tuple[str, bool], ...]) -> dict[str, Any]:
    """Si el desempate de la tabla no es el general de su liga (el que dicen las notas globales; en las de clubes, solo el nombre), lo añade a su nota.
    ``top_order`` (la lista del podio) lo explica su propia nota."""
    rule = tuple(spec.tiebreak)
    if rule == (general if spec.kind == "player" else ()) or not rule or any(column == "top_order" for column, _ in rule):
        return table
    text = f"Desempate: {', luego '.join(TIE_TEXT[item] for item in rule)}."
    table["note"] = f"{table['note']} {text}" if table["note"] else text
    return table


# ---------------------------------------------------------------- Liga 1

_PJ, _MIN, _TIT = ("matches", "PJ", 0), ("minutes", "Min.", 0), ("starts", "Tit.", 0)
SHOT_TABLES = frozenset({"tiros", "tiros_al_arco", "xg", "finalizacion"})
CLEAN_SHEETS_L1_NOTE = (f"Partidos de Apertura y Clausura en que jugó {CLEAN_SHEET_MIN_MINUTES} minutos o más como arquero y su equipo no recibió gol; no cuentan la fase final ni los "
                        "partidos anulados o adjudicados en mesa. PJ son esos partidos como arquero.")

LIGA1_SECTIONS: tuple[tuple[str, str, tuple[Spec, ...]], ...] = (
    ("participacion", "Participación", (
        Spec("minutos", "Más minutos jugados", "minutes", "Minutos", "min", extras=(_PJ, _TIT), tiebreak=(("matches", True),)),
        # «Más titularidades» no se publica: su top 10 repite el de minutos (8-10 de 10 en 2024-2026); las titularidades van como columna de minutos y de partidos.
        Spec("partidos", "Más partidos jugados", "matches", "Partidos", extras=(_TIT, _MIN), tiebreak=(("minutes", False),)),
        Spec("suplencias", "Más ingresos desde el banco", "bench", "Ingresos", extras=(_PJ, _MIN), tiebreak=(("minutes", False),)),
    )),
    ("edad", "Edad", (
        Spec("veteranos", "Mayor edad", "age", "Edad", "años", 1, extras=(_PJ, _MIN), floor="age", tiebreak=(("minutes", False),), note="Edad al 1 de julio de la temporada."),
        Spec("jovenes", "Más jóvenes", "age", "Edad", "años", 1, descending=False, extras=(_PJ, _MIN), floor="age", tiebreak=(("minutes", False),),
             note="Edad al 1 de julio de la temporada."),
        Spec("sub21_minutos", f"Menores de {U21_AGE} con más minutos", "u21_minutes", "Minutos", "min", extras=(("age", "Edad", 1), _PJ), tiebreak=(("matches", True),),
             note=f"Menores de {U21_AGE} años al 1 de julio de la temporada."),
    )),
    ("ataque", "Ataque", (
        Spec("goleadores", "Goleadores", "goals", "Goles", extras=(_PJ, _MIN)),
        Spec("asistencias", "Asistencias", "assists", "Asistencias", extras=(_PJ, _MIN)),
        Spec("goles_asistencias", "Goles + asistencias", "goal_actions", "G+A", extras=(("goals", "Goles", 0), ("assists", "Asist.", 0), _MIN)),
        Spec("goles_90", "Goles por 90 minutos", "goals_p90", "Goles por 90", "por 90", 2, extras=(("goals", "Goles", 0), _MIN), floor="rate", tiebreak=(("minutes", False),)),
        # «Más tiros» no se publica: su top 10 repite el de tiros al arco (6-9 de 10); los tiros van como columna.
        Spec("tiros_al_arco", "Más tiros al arco", "shots_on_target", "Tiros al arco", extras=(("shots", "Tiros", 0), _MIN)),
        Spec("xg", "Más goles esperados (xG)", "xg", "xG", None, 2, extras=(("shot_goals", "Goles", 0), ("shots", "Tiros", 0))),
        # La definición compara goles y xG de los MISMOS partidos: los goles de partidos sin tiros registrados (44 de 342 en 2022) no tienen xG y la inflarían siempre hacia arriba.
        Spec("finalizacion", "Mejor definición (goles − xG)", "finishing", "Goles − xG", None, 2, positive=False, extras=(("shot_goals", "Goles", 0), ("xg", "xG", 2)),
             tiebreak=(("shot_goals", False),), note="Goles marcados menos los esperados por la calidad de sus tiros: positivo, definió mejor que un tirador promedio."),
        Spec("ocasiones_falladas", "Más ocasiones claras falladas", "big_chances_missed", "Ocasiones falladas", extras=(("goals", "Goles", 0), _MIN)),
    )),
    ("creacion", "Creación", (
        Spec("xa", "Más asistencias esperadas (xA)", "xa", "xA", None, 2, extras=(("assists", "Asist.", 0), ("key_passes", "Pases clave", 0))),
        Spec("pases_clave", "Más pases clave", "key_passes", "Pases clave", extras=(("assists", "Asist.", 0), _MIN)),
        Spec("pases_clave_90", "Pases clave por 90 minutos", "key_passes_p90", "Pases clave por 90", "por 90", 2, extras=(("key_passes", "Pases clave", 0), _MIN), floor="rate",
             tiebreak=(("minutes", False),)),
        Spec("ocasiones_creadas", "Más ocasiones claras creadas", "big_chances_created", "Ocasiones creadas", extras=(("assists", "Asist.", 0), _MIN)),
        Spec("centros", "Más centros precisos", "crosses_accurate", "Centros precisos", extras=(("crosses", "Intentos", 0), _MIN)),
        Spec("regates", "Más regates ganados", "dribbles_won", "Regates ganados", extras=(("dribbles", "Intentos", 0), _MIN)),
    )),
    ("pase", "Pase y conducción", (
        Spec("pases", "Más pases precisos", "passes_accurate", "Pases precisos", extras=(("passes", "Intentos", 0), _MIN)),
        Spec("precision_pase", "Mejor precisión de pase", "pass_pct", "Precisión", "%", 1, extras=(("passes", "Pases", 0), _MIN), floor="rate", tiebreak=(("passes", False),),
             note="Solo jugadores con 100 pases o más."),
        Spec("pases_largos", "Más pases largos precisos", "long_balls_accurate", "Pases largos precisos", extras=(("long_balls", "Intentos", 0), _MIN)),
        Spec("conducciones", "Más conducciones progresivas", "progressive_carries", "Conducciones progresivas", extras=(("carries", "Conducciones", 0), _MIN)),
        Spec("distancia_conduccion", "Más metros en conducción", "carry_distance", "Metros", "m", extras=(("carries", "Conducciones", 0), _MIN)),
    )),
    ("defensa", "Defensa", (
        Spec("entradas", "Más entradas ganadas", "tackles_won", "Entradas ganadas", extras=(("tackles", "Intentos", 0), _MIN)),
        Spec("intercepciones", "Más intercepciones", "interceptions", "Intercepciones", extras=(_PJ, _MIN)),
        Spec("despejes", "Más despejes", "clearances", "Despejes", extras=(_PJ, _MIN)),
        Spec("recuperaciones", "Más recuperaciones", "recoveries", "Recuperaciones", extras=(_PJ, _MIN)),
        Spec("bloqueos", "Más tiros bloqueados", "blocks", "Bloqueos", extras=(_PJ, _MIN)),
        Spec("duelos", "Más duelos ganados", "duels_won", "Duelos ganados", extras=(("duels", "Disputados", 0), _MIN)),
        Spec("porcentaje_duelos", "Mejor porcentaje de duelos ganados", "duel_pct", "Duelos ganados", "%", 1, extras=(("duels", "Disputados", 0), _MIN), floor="rate",
             tiebreak=(("duels", False),), note="Solo jugadores con 30 duelos o más."),
        Spec("aereos", "Más duelos aéreos ganados", "aerials_won", "Aéreos ganados", extras=(("aerials", "Disputados", 0), _MIN)),
        Spec("porcentaje_aereos", "Mejor porcentaje de duelos aéreos", "aerial_pct", "Aéreos ganados", "%", 1, extras=(("aerials", "Disputados", 0), _MIN), floor="rate",
             tiebreak=(("aerials", False),), note="Solo jugadores con 15 duelos aéreos o más."),
    )),
    ("porteros", "Porteros", (
        Spec("porterias_cero", "Arqueros con más porterías a cero", "clean_sheets", "Porterías a cero", extras=(("keeper_matches", "PJ", 0),), tiebreak=(("keeper_matches", True),),
             note=CLEAN_SHEETS_L1_NOTE),
        Spec("atajadas", "Más atajadas", "saves", "Atajadas", extras=(_PJ, _MIN), roles=("G",)),
        Spec("porcentaje_atajadas", "Mejor porcentaje de atajadas", "save_pct", "Atajadas", "%", 1, extras=(("saves", "Atajadas", 0), ("goals_conceded", "Goles recibidos", 0)),
             floor="rate", roles=("G",), tiebreak=(("minutes", False),), note="Atajadas sobre atajadas más goles recibidos; solo arqueros con 15 tiros al arco recibidos o más."),
        Spec("penales_atajados", "Más penales atajados", "pens_saved", "Penales atajados", extras=(("pens_faced", "Enfrentados", 0),), roles=("G",), tiebreak=(("pens_faced", True),),
             note="Solo partidos en que su equipo usó un único arquero."),
        Spec("centros_atrapados", "Más centros atrapados", "high_claims", "Centros atrapados", extras=(_PJ, _MIN), roles=("G",)),
        Spec("salidas", "Más salidas fuera del área", "sweeper", "Salidas", extras=(_PJ, _MIN), roles=("G",)),
    )),
    ("disciplina", "Disciplina", (
        Spec("amarillas", "Más tarjetas amarillas", "yellow", "Amarillas", extras=(("red", "Rojas", 0), _PJ), tiebreak=(("matches", True),)),
        Spec("rojas", "Más tarjetas rojas", "red", "Rojas", extras=(("yellow", "Amarillas", 0), _PJ), tiebreak=(("matches", True),)),
        Spec("faltas", "Más faltas cometidas", "fouls", "Faltas", extras=(_PJ, _MIN)),
        Spec("faltas_recibidas", "Más faltas recibidas", "fouled", "Faltas recibidas", extras=(_PJ, _MIN)),
    )),
    ("clubes", "Clubes", (
        Spec("club_jugadores", "Clubes que usaron más jugadores", "players_used", "Jugadores", extras=(("matches", "PJ", 0),), tiebreak=(), kind="club"),
        Spec("club_goleadores", "Clubes con más goleadores distintos", "scorers", "Goleadores", extras=(("goals", "Goles", 0),), tiebreak=(("goals", False),), kind="club"),
        Spec("club_edad_mayor", "Planteles con más edad (media por minutos)", "age_weighted", "Edad media", "años", 1, extras=(("players_used", "Jugadores", 0),), tiebreak=(), kind="club",
             note="Edad media de los jugadores ponderada por los minutos que jugó cada uno con el club."),
        Spec("club_edad_menor", "Planteles más jóvenes (media por minutos)", "age_weighted", "Edad media", "años", 1, descending=False, extras=(("players_used", "Jugadores", 0),), tiebreak=(),
             kind="club", note="Edad media de los jugadores ponderada por los minutos que jugó cada uno con el club."),
        Spec("club_sub21", f"Clubes que más minutos dieron a menores de {U21_AGE}", "u21_minutes", "Minutos", "min", extras=(("u21_players", "Jugadores", 0),), tiebreak=(("u21_players", False),),
             kind="club", note=f"Menores de {U21_AGE} años al 1 de julio de la temporada."),
        Spec("club_amarillas", "Clubes con más tarjetas amarillas", "yellow", "Amarillas", extras=(("red", "Rojas", 0), ("matches", "PJ", 0)), tiebreak=(("red", False),), kind="club",
             note="Todas las tarjetas del club, la fase final incluida (la tabla de posiciones cuenta solo Apertura y Clausura)."),
    )),
)

LIGA1_NOTES = (
    "Cuenta toda la temporada, la fase final incluida; las porterías a cero son solo de Apertura y Clausura.",
    "Un jugador que cambió de club en la temporada suma todo lo que jugó y figura con el club en el que jugó más minutos; en las tablas de clubes cada club cuenta solo lo hecho con él.",
    "Las tasas (por 90 minutos y porcentajes) y las tablas de edad exigen un mínimo de minutos, indicado en cada tabla: una parte de lo que juega un club típico de la temporada.",
    "A igual cifra se comparte el puesto. Dentro del empate va primero quien la logró en menos minutos, salvo que la tabla diga otro desempate, y luego el nombre (en las tablas de clubes, el nombre).",
)
LIGA1_TIEBREAK = (("minutes", True),)


def _keeper_games(appearances: pd.DataFrame, matches: pd.DataFrame) -> pd.Series:
    """Partidos jugados de liga (con marcador, ni anulados ni adjudicados) en que el jugador fue arquero ``CLEAN_SHEET_MIN_MINUTES`` o más: el denominador de sus porterías a cero."""
    played = matches[matches["home_score"].notna() & matches["away_score"].notna() & ~is_official_award(matches["status"]) & ~is_annulled(matches["status"])]
    keepers = appearances[(appearances["position"] == "G") & (appearances["minutesplayed"] >= CLEAN_SHEET_MIN_MINUTES) & appearances["match_id"].isin(played["match_id"])]
    return keepers.groupby("player_id").size()


def liga1_player_frame(
    season_players: pd.DataFrame, keepers: pd.DataFrame, cards: pd.DataFrame, penalties: pd.DataFrame, team: Any = None, shot_goals: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Una fila por jugador con todas las cifras de las tablas de Liga 1. Puro: ``season_players`` es ``player_season`` de la temporada con ``name``, ``short_name`` y ``photo``;
    ``keepers`` (``player_id``, ``clean_sheets``, ``keeper_matches``), ``cards`` (``player_id``, ``yellow``, ``red``) y ``penalties`` (``player_id``, ``pens_saved``, ``pens_faced``) pueden
    no traer a todos: quien falta queda sin dato (nulo), salvo las porterías a cero, que son 0 para el arquero que jugó sin ninguna. ``team`` da el club como lo muestra la API.
    ``shot_goals`` (``player_id``, ``shot_goals``): sus goles en los partidos con tiros registrados, los mismos que suman su xG; sin él se supone que todos los partidos los tienen."""
    frame = season_players.copy()
    for extra in (keepers, cards, penalties):
        frame = frame.merge(extra, on="player_id", how="left")
    frame = frame.merge(shot_goals, on="player_id", how="left") if shot_goals is not None else frame.assign(shot_goals=frame["goals"])
    frame["clean_sheets"] = frame["clean_sheets"].where(frame["keeper_matches"].notna())
    frame["bench"] = frame["matches"] - frame["starts"]
    frame["goal_actions"] = frame["goals"] + frame["assists"]
    frame["u21_minutes"] = frame["minutes"].where(frame["age"] < U21_AGE)
    frame["finishing"] = frame["shot_goals"] - frame["xg"]   # goles y xG de los mismos partidos: sin partidos con tiros registrados no hay cifra
    frame["duels"] = frame["duels_won"] + frame["duels_lost"]
    frame["aerials"] = frame["aerials_won"] + frame["aerials_lost"]
    for column, metric in (("goals_p90", "goals_p90"), ("key_passes_p90", "key_passes_p90"), ("pass_pct", "pass_pct"), ("duel_pct", "duel_pct"), ("aerial_pct", "aerial_pct"),
                           ("save_pct", "save_pct")):
        frame[column] = metric_values(frame, METRICS[metric])   # la misma definición (y el mismo denominador mínimo) que el perfil de scouting
    team = team or (lambda team_id: None)
    frame["player"] = [
        {"key": str(int(row.player_id)), "player_id": int(row.player_id), "name": row.name, "short_name": None if pd.isna(row.short_name) else row.short_name,
         "photo": Release.photo_url(None if pd.isna(row.photo) else row.photo), "role": None if pd.isna(row.role) else row.role, "age": None if pd.isna(row.age) else round(float(row.age), 1)}
        for row in frame.itertuples()
    ]
    frame["club"] = [team(None if pd.isna(value) else int(value)) for value in frame["team_id"]]
    frame["_fold"] = frame["name"].map(_fold)
    frame["_key"] = frame["player_id"].astype("int64").map(lambda value: f"{value:012d}")
    frame["_club_key"] = frame["team_id"].map(lambda value: "" if pd.isna(value) else f"{int(value):012d}")
    return frame


def liga1_club_frame(appearances: pd.DataFrame, ages: pd.Series, cards: pd.DataFrame, team: Any = None) -> pd.DataFrame:
    """Una fila por club: jugadores usados, goleadores distintos, edad media por minutos, minutos de menores de 21 y tarjetas. Puro.

    ``appearances``: ``team_id``, ``player_id``, ``minutes``, ``goals``, ``matches`` (una fila por club y jugador, con lo que hizo en ese club). ``ages``: edad por ``player_id``.
    ``cards``: ``team_id``, ``yellow``, ``red``, ``matches`` (partidos del club). La edad media solo pondera a los jugadores con edad conocida."""
    apps = appearances.assign(age=appearances["player_id"].map(ages))
    apps["minutes"] = pd.to_numeric(apps["minutes"], errors="coerce").fillna(0)
    rows = []
    for team_id, mine in apps.groupby("team_id"):
        on_pitch = mine[mine["minutes"] > 0]
        aged = on_pitch[on_pitch["age"].notna()]
        young = on_pitch[on_pitch["age"] < U21_AGE]
        rows.append({
            "team_id": int(team_id), "players_used": int(len(on_pitch)), "scorers": int((pd.to_numeric(mine["goals"], errors="coerce").fillna(0) > 0).sum()),
            "goals": int(pd.to_numeric(mine["goals"], errors="coerce").fillna(0).sum()),
            "age_weighted": float((aged["age"] * aged["minutes"]).sum() / aged["minutes"].sum()) if aged["minutes"].sum() > 0 else None,
            "u21_minutes": int(young["minutes"].sum()), "u21_players": int(len(young)),
        })
    frame = pd.DataFrame(rows, columns=["team_id", "players_used", "scorers", "goals", "age_weighted", "u21_minutes", "u21_players"])
    frame = frame.merge(cards, on="team_id", how="left")
    team = team or (lambda team_id: None)
    frame["player"] = None
    frame["club"] = [team(int(value)) for value in frame["team_id"]]
    frame["_fold"] = [_fold((club or {}).get("name")) for club in frame["club"]]
    frame["_key"] = frame["team_id"].map(lambda value: f"{int(value):012d}")
    frame["_club_key"] = frame["_key"]
    frame["minutes"] = None
    return frame


def _team_ref(release: Release):
    def ref(team_id: int | None) -> dict[str, Any] | None:
        team = release.team(team_id) if team_id is not None else None
        return {"key": str(team["team_id"]), "team_id": int(team["team_id"]), "name": team.get("name"), "color": team.get("color"), "crest": team.get("crest")} if team else None
    return ref


def liga1_frames(release: Release, season: int) -> dict[str, Any]:
    """Los marcos de jugadores y clubes de una temporada de Liga 1, los mínimos de minutos y la cobertura de tiros. Se calcula una vez por release y temporada (``Release.memo``)."""
    def build() -> dict[str, Any]:
        season_players = release.q("SELECT ps.*, p.name, p.short_name, p.photo FROM player_season ps JOIN players p ON p.player_id = ps.player_id WHERE ps.season = ?", [season])
        if season_players.empty:
            raise NotFound(f"no hay estadísticas de jugadores de {season}")
        appearances = release.q("SELECT match_id, player_id, team_id, position, minutesplayed FROM player_match WHERE season = ?", [season])
        matches = release.q("SELECT match_id, home_id, away_id, home_score, away_score, status FROM matches WHERE season = ?", [season])
        sheets = clean_sheets(appearances, matches)
        keeper_games = _keeper_games(appearances, matches)
        keepers = pd.DataFrame({"keeper_matches": keeper_games, "clean_sheets": sheets.reindex(keeper_games.index).fillna(0)}).rename_axis("player_id").reset_index()
        # Las tarjetas como en la ficha del jugador (``queries.player_profile``): solo las filas con dato de amarillas; las rojas de esas mismas filas.
        cards = release.q("SELECT player_id, SUM(yellows) AS yellow, COALESCE(SUM(reds), 0) AS red FROM player_stints WHERE season = ? AND yellows IS NOT NULL GROUP BY 1", [season])
        penalties = release.q("SELECT player_id, SUM(pens_saved) AS pens_saved, SUM(pens_faced) AS pens_faced FROM goalkeeper_season WHERE season = ? GROUP BY 1", [season])
        shot_goals = release.q(
            f"SELECT pm.player_id, SUM(pm.goals) AS shot_goals FROM player_match pm JOIN {PLAYER_MATCHES} m ON m.match_id = pm.match_id "
            "WHERE pm.season = ? AND pm.match_id IN (SELECT DISTINCT match_id FROM shot_events WHERE season = ?) GROUP BY 1",
            [season, season],
        )
        team = _team_ref(release)
        players = liga1_player_frame(season_players, keepers, cards, penalties, team, shot_goals)
        by_club = release.q(
            f"SELECT pm.team_id, pm.player_id, SUM(pm.minutesplayed) AS minutes, SUM(pm.goals) AS goals FROM player_match pm JOIN {PLAYER_MATCHES} m ON m.match_id = pm.match_id "
            "WHERE pm.season = ? AND (COALESCE(pm.minutesplayed, 0) > 0 OR COALESCE(pm.goals, 0) > 0) GROUP BY 1, 2",
            [season],
        )
        club_matches = release.q(
            f"SELECT pm.team_id, COUNT(DISTINCT pm.match_id) AS matches FROM player_match pm JOIN {PLAYER_MATCHES} m ON m.match_id = pm.match_id WHERE pm.season = ? AND pm.minutesplayed > 0 GROUP BY 1",
            [season],
        )
        # Las tarjetas del club salen de sus estadísticas de equipo (las que suma la tabla de posiciones, también las del banco), de todos sus partidos con la fase final.
        club_cards = release.q(
            f"SELECT c.team_id, SUM(c.yellow) AS yellow, SUM(c.red) AS red FROM team_cards c JOIN {PLAYER_MATCHES} m ON m.match_id = c.match_id WHERE c.season = ? GROUP BY 1", [season],
        )
        club_cards = club_cards.merge(club_matches, on="team_id", how="outer")
        clubs = liga1_club_frame(by_club, season_players.set_index("player_id")["age"], club_cards, team)
        coverage = release.q("SELECT expected, missing FROM data_coverage WHERE season = ? AND kind = 'shots'", [season])
        missing = (int(coverage["missing"].iloc[0]), int(coverage["expected"].iloc[0])) if not coverage.empty and int(coverage["missing"].iloc[0]) else None
        return {"players": players, "clubs": clubs, "floors": floors_for(club_matches["matches"]), "shots_missing": missing, "undone": _undone_note(release, season)}

    return release.memo(("player_tables", season), build)


def _undone_note(release: Release, season: int) -> str | None:
    """Nota pública si la temporada tiene partidos jugados que luego se anularon o se adjudicaron en mesa: cuentan para los jugadores (como en su ficha) y no para las porterías a cero."""
    games = release.q(
        "SELECT match_id, status, home_id, away_id FROM matches WHERE season = ? AND match_id IN (SELECT match_id FROM player_match WHERE season = ? AND minutesplayed > 0)",
        [season, season],
    )
    annulled, awarded = games[is_annulled(games["status"])], games[is_official_award(games["status"])]
    if annulled.empty and awarded.empty:
        return None
    parts = []
    if len(annulled):
        common = set.intersection(*({int(row.home_id), int(row.away_id)} for row in annulled.itertuples()))
        owner = (release.team(next(iter(common))) or {}).get("name") if len(common) == 1 else None
        parts.append(f"{len(annulled)} {'partido' if len(annulled) == 1 else 'partidos'}{' de ' + owner if owner else ''} que luego se {'anuló' if len(annulled) == 1 else 'anularon'}")
    if len(awarded):
        parts.append(f"{len(awarded)} {'partido adjudicado' if len(awarded) == 1 else 'partidos adjudicados'} en mesa después de jugarse")
    return f"En {season} se cuentan {' y '.join(parts)}, como en la ficha de cada jugador; las porterías a cero no los cuentan."


def _unrecorded(frame: pd.DataFrame, spec: Spec) -> bool:
    """La cifra de la tabla no se registró esa temporada (toda la columna es nula entre quienes jugaron)."""
    pool = frame[frame["role"].isin(spec.roles)] if spec.roles else frame
    return spec.key not in pool.columns or pd.to_numeric(pool[spec.key], errors="coerce").isna().all()


def liga1_tables(release: Release, season: int, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """Estadísticas de Torneo de jugadores y clubes de una temporada de Liga 1 (``GET /v1/seasons/{season}/player-tables``)."""
    _check_limit(limit)
    frames = liga1_frames(release, season)
    shots_note = None
    if frames["shots_missing"]:
        missing, expected = frames["shots_missing"]
        shots_note = f"Solo partidos con tiros registrados: {expected - missing} de {expected} en {season}."
    sections, unavailable = [], []
    for section_id, title, specs in LIGA1_SECTIONS:
        tables = []
        for spec in specs:
            frame = frames["clubs"] if spec.kind == "club" else frames["players"]
            if spec.kind == "player" and _unrecorded(frame, spec):
                unavailable.append({"id": spec.id, "title": spec.title, "reason": f"Esta cifra no se registró en {season}."})
                continue
            table = with_tie_note(rank_table(spec, frame, limit, frames["floors"]), spec, LIGA1_TIEBREAK)
            if spec.id in SHOT_TABLES and shots_note:
                table["note"] = f"{table['note']} {shots_note}" if table["note"] else shots_note
            tables.append(table)
        if tables:
            sections.append({"id": section_id, "title": title, "tables": tables})
    notes = [*LIGA1_NOTES, frames["undone"]] if frames["undone"] else list(LIGA1_NOTES)
    return {"league": "liga-1", "season": season, "sections": sections, "unavailable": unavailable, "notes": notes}


# ---------------------------------------------------------------- Liga 2 y Liga 3

COMP_MINUTES_NOTE = ("Minutos estimados con la ficha: 90 por partido, sin el tiempo añadido; el suplente suma desde su minuto de entrada y un expulsado sin minuto de salida "
                     "en la ficha cuenta hasta el final.")
COMP_SECTIONS: tuple[tuple[str, str, tuple[Spec, ...]], ...] = (
    ("participacion", "Participación", (
        Spec("minutos", "Más minutos jugados", "minutes", "Minutos", "min", extras=(_PJ, _TIT), tiebreak=(("matches", True),), note=COMP_MINUTES_NOTE),
        Spec("partidos", "Más partidos jugados", "matches", "Partidos", extras=(_TIT, _MIN), tiebreak=(("minutes", False),)),
        Spec("suplencias", "Más ingresos desde el banco", "bench", "Ingresos", extras=(_PJ, _MIN), tiebreak=(("minutes", False),)),
        Spec("completos", "Más partidos completos", "full", "Partidos completos", extras=(_PJ, _MIN), tiebreak=(("matches", True),),
             note="Titular que no salió, no fue reemplazado ni fue expulsado según la ficha."),
    )),
    ("goles", "Goles", (
        Spec("goleadores", "Goleadores", "goals", "Goles", extras=(_PJ, ("goal_matches", "Con gol", 0), _MIN), tiebreak=(("top_order", True),),
             note="Sin autogoles. A igualdad de goles, primero quien marcó en menos partidos (columna «Con gol», no los partidos jugados) y luego el nombre."),
        Spec("goles_90", "Goles por 90 minutos", "goals_p90", "Goles por 90", "por 90", 2, extras=(("goals", "Goles", 0), _MIN), floor="rate", tiebreak=(("minutes", False),),
             note="Con los minutos estimados de la ficha."),
        Spec("goles_suplente", "Más goles saliendo desde el banco", "sub_goals", "Goles como suplente", extras=(("goals", "Goles", 0), ("bench", "Ingresos", 0)), tiebreak=(("bench", True),)),
        Spec("goles_finales", f"Más goles del minuto {LATE_MINUTE} en adelante", "late_goals", "Goles", extras=(("goals", "Goles", 0), _PJ), tiebreak=(("matches", True),),
             note="El último cuarto de hora y el descuento; los goles sin minuto en la ficha no cuentan."),
        Spec("autogoles", "Más autogoles", "own_goals", "Autogoles", extras=(_PJ,), tiebreak=(("matches", True),)),
    )),
    ("porteros", "Porteros", (
        Spec("porterias_cero", "Arqueros con más porterías a cero", "clean_sheets", "Porterías a cero", extras=(("keeper_matches", "PJ", 0),), tiebreak=(("top_order", True),),
             note=("El arquero es el primer titular de la lista de su club. Cuenta si jugó todo el partido y su club no recibió gol; solo partidos con los 11 titulares en orden y sin "
                   "walkover. PJ son sus partidos como arquero titular. Desempate: menos partidos como arquero.")),
    )),
    ("disciplina", "Disciplina", (
        Spec("amarillas", "Más tarjetas amarillas", "yellow", "Amarillas", extras=(("red", "Rojas", 0), _PJ), tiebreak=(("matches", True),)),
        Spec("rojas", "Más tarjetas rojas", "red", "Rojas", extras=(("yellow", "Amarillas", 0), _PJ), tiebreak=(("matches", True),)),
    )),
    ("clubes", "Clubes", (
        Spec("club_jugadores", "Clubes que usaron más jugadores", "players_used", "Jugadores", extras=(("matches", "PJ", 0),), tiebreak=(), kind="club"),
        Spec("club_goleadores", "Clubes con más goleadores distintos", "scorers", "Goleadores", extras=(("goals", "Goles", 0),), tiebreak=(("goals", False),), kind="club"),
        Spec("club_amarillas", "Clubes con más tarjetas amarillas", "yellow", "Amarillas", extras=(("red", "Rojas", 0), ("matches", "PJ", 0)), tiebreak=(("red", False),), kind="club"),
    )),
)
COMP_UNAVAILABLE = (
    {"id": "edad", "title": "Edad (mayor edad, más jóvenes, menores de 21)", "reason": "Las fichas de esta liga no registran la fecha de nacimiento de los jugadores."},
    {"id": "asistencias", "title": "Asistencias", "reason": "Las fichas de esta liga no registran asistencias."},
    {"id": "tiros", "title": "Tiros y goles esperados (xG)", "reason": "Esta liga no tiene registro de tiros."},
    {"id": "estadisticas_de_juego", "title": "Creación, pase, defensa y faltas", "reason": "Esta liga no tiene estadísticas de juego por jugador (pases, entradas, duelos, faltas): las fichas traen alineaciones con minutos, goles, tarjetas y una nota por jugador."},
    {"id": "atajadas", "title": "Atajadas", "reason": "Esta liga no registra atajadas ni posiciones; de los arqueros solo se pueden contar las porterías a cero."},
)
COMP_NOTES = (
    "Cuenta toda la temporada, todas sus fases. Solo partidos jugados: no cuentan los walkovers que no se jugaron ni los partidos sin ficha.",
    "Un jugador es la pareja jugador-club: quien cambió de club en la temporada aparece una vez por club, y dos jugadores con el mismo nombre en clubes distintos no se suman.",
    "Los minutos son estimados con la ficha (90 por partido, sin el tiempo añadido). Las tasas exigen un mínimo de minutos, indicado en cada tabla.",
    "A igual cifra se comparte el puesto. Dentro del empate va primero quien la logró en menos partidos, salvo que la tabla diga otro desempate, y luego el nombre (en las tablas de clubes, el nombre).",
)
COMP_TIEBREAK = (("matches", True),)


def _spelling(names: pd.Series, fallback: str) -> str:
    """La grafía más frecuente (a igualdad, la primera por orden alfabético), como en los goleadores."""
    counts = Counter(name for name in names if isinstance(name, str) and name)
    return min(counts, key=lambda name: (-counts[name], name)) if counts else fallback


def played_match_ids(matches: pd.DataFrame) -> set[int]:
    """Los partidos que se jugaron en cancha: con marcador y sin walkover, o con un marcador de cancha guardado (se jugó y una resolución cambió el resultado en mesa).
    Un walkover sin marcador de cancha no se jugó aunque tenga lista (el rival no se presentó o el partido se suspendió antes de empezar)."""
    scored = matches["home_score"].notna() & matches["away_score"].notna() & ~matches["walkover"].fillna(False).astype(bool)
    field = matches["field_home_score"].notna() & matches["field_away_score"].notna()
    return {int(value) for value in matches.loc[scored | field, "match_id"]}


def competition_player_frame(lineups: pd.DataFrame, goals: pd.DataFrame, cards: pd.DataFrame, played: set[int], club: Any = None) -> pd.DataFrame:
    """Una fila por pareja ``(player_key, club_key)`` con las cifras de Liga 2/3. Puro: ``lineups``, ``goals`` y ``cards`` son las tablas del paquete de la temporada; solo cuentan los
    partidos de ``played``. ``minutes`` es la columna ``lineups.minutes`` (la convención del paquete: 90 sin tiempo añadido, el suplente desde que entra); nula si nunca tuvo dato."""
    lineups = lineups[lineups["match_id"].isin(played) & lineups["played"].fillna(False).astype(bool) & lineups["player_key"].notna()]
    goals = goals[goals["match_id"].isin(played) & goals["player_key"].notna() & goals["scorer_club_key"].notna()]
    goals = goals.drop(columns="club_key").rename(columns={"scorer_club_key": "club_key"})   # el gol (y el autogol) es del club del jugador, no del club al que se acredita
    cards = cards[cards["match_id"].isin(played) & cards["player_key"].notna()]
    reds = cards[cards["kind"] == "roja"]
    sent_off = set(zip(reds["match_id"], reds["player_key"], reds["club_key"]))
    starters = lineups.assign(starter=lineups["starter"].fillna(False).astype(bool))
    # completo = titular sin minuto de salida y sin roja en ese partido (la ficha casi nunca anota la salida del expulsado)
    expelled = pd.Series([key in sent_off for key in zip(starters["match_id"], starters["player_key"], starters["club_key"])], index=starters.index, dtype=bool)
    starters["complete"] = starters["starter"] & starters["minute_out"].isna() & ~expelled
    base = starters.groupby(["player_key", "club_key"]).agg(
        matches=("match_id", "nunique"), starts=("starter", "sum"), minutes=("minutes", lambda values: values.sum(min_count=1)), full=("complete", "sum"),
    )
    own = goals["own_goal"].fillna(False).astype(bool)
    scored = goals[~own]
    roles = {(m, p, c): bool(s) for m, p, c, s in zip(starters["match_id"], starters["player_key"], starters["club_key"], starters["starter"])}
    scored = scored.assign(starter=[roles.get((m, p, c)) for m, p, c in zip(scored["match_id"], scored["player_key"], scored["club_key"])])
    per_match = scored.groupby(["player_key", "club_key", "match_id"]).size()
    tally = pd.DataFrame({
        "goals": scored.groupby(["player_key", "club_key"]).size(),
        "goal_matches": per_match.groupby(level=[0, 1]).size(),
        "sub_goals": scored[scored["starter"] == False].groupby(["player_key", "club_key"]).size(),   # noqa: E712 - None (sin lista) no es suplente
        "late_goals": scored[pd.to_numeric(scored["minute"], errors="coerce") >= LATE_MINUTE].groupby(["player_key", "club_key"]).size(),
        "own_goals": goals[own].groupby(["player_key", "club_key"]).size(),
        "yellow": cards[cards["kind"] == "amarilla"].groupby(["player_key", "club_key"]).size(),
        "red": cards[cards["kind"] == "roja"].groupby(["player_key", "club_key"]).size(),
    })
    frame = base.join(tally, how="outer")
    counts = ["goals", "goal_matches", "sub_goals", "late_goals", "own_goals", "yellow", "red", "matches", "starts", "full"]
    frame[counts] = frame[counts].fillna(0)
    frame["bench"] = frame["matches"] - frame["starts"]
    frame["goals_p90"] = (frame["goals"] / frame["minutes"].where(frame["minutes"] > 0) * 90)
    frame = frame.reset_index()
    names = pd.concat([lineups[["player_key", "club_key", "player"]], goals[["player_key", "club_key", "player"]],
                       cards[["player_key", "club_key", "player"]]])
    spelled = {pair: _spelling(rows["player"], pair[0]) for pair, rows in names.groupby(["player_key", "club_key"])}
    frame["name"] = [spelled.get((p, c), p) for p, c in zip(frame["player_key"], frame["club_key"])]
    club = club or (lambda key: {"key": key, "name": key})
    frame["player"] = [{"key": p, "name": n, "role": None, "age": None} for p, n in zip(frame["player_key"], frame["name"])]
    frame["club"] = [club(key) for key in frame["club_key"]]
    frame["_fold"] = frame["name"].map(_fold)
    frame["_key"] = frame["player_key"]
    frame["_club_key"] = frame["club_key"]
    frame["role"] = None
    return frame


def competition_club_frame(players: pd.DataFrame, club_matches: pd.Series, club: Any = None) -> pd.DataFrame:
    """Una fila por club con jugadores usados, goleadores distintos y tarjetas, desde el marco de jugadores (``competition_player_frame``). ``club_matches``: partidos jugados por club."""
    on_pitch = players[players["matches"] > 0]
    frame = pd.DataFrame({
        "players_used": on_pitch.groupby("club_key").size(), "scorers": players[players["goals"] > 0].groupby("club_key").size(), "goals": players.groupby("club_key")["goals"].sum(),
        "yellow": players.groupby("club_key")["yellow"].sum(), "red": players.groupby("club_key")["red"].sum(), "matches": club_matches,
    }).fillna({"players_used": 0, "scorers": 0, "goals": 0, "yellow": 0, "red": 0}).rename_axis("club_key").reset_index()
    club = club or (lambda key: {"key": key, "name": key})
    frame["player"] = None
    frame["club"] = [club(key) for key in frame["club_key"]]
    frame["_fold"] = [_fold((item or {}).get("name")) for item in frame["club"]]
    frame["_key"] = frame["club_key"]
    frame["_club_key"] = frame["club_key"]
    frame["minutes"] = None
    return frame


def competition_tables(release: Any, liga: str, season: int, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """Estadísticas de Torneo de jugadores y clubes de una temporada de Liga 2 o Liga 3 (``GET /v1/competiciones/{liga}/{temporada}/jugadores-estadisticas``).

    Goleadores y porterías a cero toman sus cifras y su orden de ``competitions.top_scorers`` y ``competitions.top_clean_sheets`` (lo que muestra el podio): la tabla solo les añade
    partidos y minutos y el puesto con empates."""
    competitions._require_season(release, liga, season)
    _check_limit(limit)
    frames = _competition_frames(release, liga, season)
    sections = []
    for section_id, title, specs in COMP_SECTIONS:
        tables = []
        for spec in specs:
            frame = frames["clubs"] if spec.kind == "club" else frames["leaders"].get(spec.id, frames["players"])
            tables.append(with_tie_note(rank_table(spec, frame, limit, frames["floors"]), spec, COMP_TIEBREAK))
        sections.append({"id": section_id, "title": title, "tables": tables})
    return {"league": liga, "season": season, "sections": sections, "unavailable": [dict(item) for item in COMP_UNAVAILABLE], "notes": list(COMP_NOTES)}


_COMP_MEMO: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()   # release -> {(liga, temporada): marcos}
_COMP_LOCK = threading.Lock()


def _competition_frames(release: Any, liga: str, season: int) -> dict[str, Any]:
    """Los marcos de una temporada de Liga 2/3, una vez por release (el paquete es inmutable y un release nuevo empieza vacío). Quien los recibe no los modifica.
    Dos peticiones simultáneas de la misma temporada pueden calcularlos las dos (la segunda pisa el resultado, que es el mismo)."""
    with _COMP_LOCK:
        cached = _COMP_MEMO.get(release, {}).get((liga, season))
    if cached is not None:
        return cached
    built = _build_competition_frames(release, liga, season)
    with _COMP_LOCK:
        _COMP_MEMO.setdefault(release, {})[(liga, season)] = built
    return built


def competition_frames(release: Any, liga: str, season: int) -> dict[str, Any]:
    """Los marcos compartidos de Estadísticas de Torneo de una temporada de Liga 2/3 (``players``, ``clubs``, ``leaders``, ``floors``), con la misma memoria por release.
    Lo usan también las pestañas Clubes y Jugadores (``competition_players``) para dar las mismas cifras. Quien los recibe no los modifica."""
    return _competition_frames(release, liga, season)


def _build_competition_frames(release: Any, liga: str, season: int) -> dict[str, Any]:
    args = [liga, season]
    matches = release.q("SELECT match_id, home_score, away_score, walkover, field_home_score, field_away_score FROM matches WHERE liga = ? AND season = ?", args)
    lineups = release.q("SELECT l.* FROM lineups l JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ?", args)
    goals = release.q("SELECT g.* FROM goals g JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ?", args)
    cards = release.q("SELECT c.* FROM cards c JOIN matches m USING (match_id) WHERE m.liga = ? AND m.season = ?", args)
    played = played_match_ids(matches)
    players = competition_player_frame(lineups, goals, cards, played, release.club)
    # ``top_scorers`` cuenta los goles de todos los partidos y las demás tablas solo los de partidos jugados: da lo mismo porque un walkover que no se jugó no tiene goles en la ficha
    # (lo vigila ``test_scorers_list_and_played_matches_agree``).
    leaders = {
        "goleadores": leaders_frame(players, [
            {"player_key": row["player_key"], "club_key": row["club"]["key"], "name": row["player"], "goals": row["goals"]}
            for row in competitions.top_scorers(release, liga, season, competitions.MAX_LIMIT)["rows"]
        ], release.club),
        "porterias_cero": leaders_frame(players, [
            {"player_key": row["player_key"], "club_key": row["club"]["key"], "name": row["player"], "clean_sheets": row["clean_sheets"], "keeper_matches": row["matches"]}
            for row in competitions.top_clean_sheets(release, liga, season, competitions.MAX_LIMIT)["rows"]
        ], release.club),
    }
    on_sheet = lineups[lineups["match_id"].isin(played) & lineups["played"].fillna(False).astype(bool)]
    club_matches = on_sheet.groupby("club_key")["match_id"].nunique()
    clubs = competition_club_frame(players, club_matches, release.club)
    return {"players": players, "leaders": leaders, "clubs": clubs, "floors": floors_for(club_matches)}


def leaders_frame(players: pd.DataFrame, rows: list[dict[str, Any]], club: Any = None) -> pd.DataFrame:
    """Una lista ya calculada y ordenada (goleadores, porterías a cero) como marco de ``rank_table``: sus cifras, su nombre y su orden (``top_order``, que desempata), con los partidos
    y minutos del marco de jugadores. El orden de la lista es total, así que la tabla sale en el mismo orden y con las mismas cifras."""
    leaders = pd.DataFrame(rows).assign(top_order=range(len(rows))) if rows else pd.DataFrame(columns=["player_key", "club_key", "name", "top_order"])
    own = [column for column in leaders.columns if column not in ("player_key", "club_key")]
    context = players.drop(columns=[column for column in (*own, "player", "club", "_fold", "_key", "_club_key") if column in players.columns])
    frame = leaders.merge(context, on=["player_key", "club_key"], how="left")
    club = club or (lambda key: {"key": key, "name": key})
    frame["player"] = [{"key": p, "name": n, "role": None, "age": None} for p, n in zip(frame["player_key"], frame["name"])]
    frame["club"] = [club(key) for key in frame["club_key"]]
    frame["_fold"] = frame["name"].map(_fold)
    frame["_key"] = frame["player_key"]
    frame["_club_key"] = frame["club_key"]
    return frame
