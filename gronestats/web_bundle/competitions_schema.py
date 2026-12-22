"""Contrato del bundle de competiciones: Liga 2 y Liga 3, con datos de dechalaca.

Es un bundle aparte del de Liga 1 (``schema.py``): dechalaca trae resultados, goles, alineaciones con nota 0-20, tarjetas y técnicos,
pero no ids de SofaScore, xG, tiros ni heatmaps. El constructor (``competitions_build``) lo escribe, ``competitions_validate`` lo
comprueba y la API lo lee. Un cambio de versión mayor rompe a la API: ella rechaza un release con otra versión mayor y sigue sirviendo el anterior.

Reglas del contrato:
- Las fechas son texto ISO ``AAAA-MM-DD``: dechalaca no trae hora de partido.
- ``group_key`` y no ``group``: GROUP es palabra reservada de SQL y DuckDB no deja usarla como columna sin comillas.
- ``match_id`` es un id interno (hash de liga, temporada y ``match_key``) que sirve para unir tablas; la URL pública usa ``slug``.
- Un dato ausente va como nulo (``Int64``, ``string``, ``boolean``); la web lo muestra como «sin dato en origen», nunca como 0.
"""

from __future__ import annotations

from .schema import TableSpec

# 1.0.0: primera versión (Liga 2 2023-2026 y Liga 3 2025-2026).
# 1.1.0: teams gana ``team_id`` (id de SofaScore del club, nulo si no se conoce) para servir su escudo. Cambio compatible: solo añade.
# 1.2.0: teams gana ``crest_id`` (id del escudo cuando no es el del propio club: una filial «B» usa el del club principal; ``team_id`` queda como el id real de sus partidos).
# 1.3.0: matches gana ``home_pens`` y ``away_pens`` (penales de la tanda que decidió el partido, local primero; nulos si no hubo tanda; el marcador sigue siendo solo de goles). Solo añade, pero el código nuevo exige esas columnas: un release 1.2.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.4.0: matches gana ``result_note`` (el motivo y la fuente de un walkover, de «<motivo> Fuente: <fuente>.», hasta 300 caracteres; nulo si el partido no tiene nota). Solo añade, pero el código nuevo exige la columna: un release 1.3.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.5.0: matches gana ``field_home_score``, ``field_away_score`` (el resultado jugado en cancha, anulado por una resolución) y ``official_home_score``, ``official_away_score`` (el resultado oficial), enteros anulables que van siempre juntos y quedan nulos salvo en los partidos cuyo resultado cambió una resolución (columnas ``cancha`` y ``oficial`` de ``partidos_motivos.csv``). ``home_score``/``away_score`` siguen siendo el de cancha: la tabla usa el oficial con ``competiciones_ajustes_tabla.csv``. Solo añade, pero el código nuevo exige las columnas: un release 1.4.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.6.0: lineups gana ``seq`` (Int64, nulable): el lugar de la fila dentro de la lista de su club en la ficha, contando titulares y suplentes (0 = la primera fila de ese club en ese partido), tomado de la fuente en su orden original antes de quitar alineaciones repetidas (un hueco en la secuencia es una fila repetida que se quitó). El orden de la ficha sigue la cancha (arquero, defensas, medios, delanteros): ``gronestats.analysis.xi_estimate`` lo usa para ubicar a los titulares sin posición ni formación. Solo añade, pero el código nuevo exige la columna: un release 1.5.0 ya no se abre (hay que reconstruir antes de reiniciar la API).
# 1.7.0: se añade player_ids (el id de SofaScore de un jugador en una temporada y club, con su confianza ``alta`` o ``media``: las fotos de Liga 2 y 3), de ``competiciones_jugadores_ids.csv``; sin el CSV sale vacía. Solo añade, y es la única tabla OPCIONAL para quien lee (``OPTIONAL_COMPETITION_TABLES``): la API sigue sirviendo un release 1.6.0 sin ella, con todas las fotos en null. El validador sí la exige: el constructor la escribe siempre.
COMPETITIONS_SCHEMA_VERSION = "1.7.0"

PLAYER_ID_CONFIDENCES = ("alta", "media")   # ``alta``: un gol o una tarjeta alineados por minuto con nombre compatible (la foto se muestra); ``media``: cambios o nombre (no se muestra)
OPTIONAL_COMPETITION_TABLES = frozenset({"player_ids"})   # las que un release puede no traer y la API y el empaquetado de Vercel toleran; si el archivo está, se comprueba como las demás

LIGAS = {"liga-2": "Liga 2 Peru", "liga-3": "Liga 3 Peru"}   # slug público -> carpeta de datos
LIGA_NAMES = {"liga-2": "Liga 2", "liga-3": "Liga 3"}
DEFAULT_SEASONS = {"liga-2": (2023, 2024, 2025, 2026), "liga-3": (2025, 2026)}   # Liga 2 2020-2022 tienen otros formatos y finales sin fase confirmada

# Nombre visible de cada fase de dechalaca; un slug que no esté aquí se humaniza y el constructor avisa.
PHASE_NAMES = {
    "general": "Fase regular",
    "fase-1": "Fase 1",
    "fase-2": "Fase 2",
    "apertura": "Torneo Apertura",
    "clausura": "Torneo Clausura",
    "fase-zonal": "Fase regional",
    "fase-regional": "Fase regional",
    "fase-grupos": "Fase de grupos",
    "fase-final": "Fase final",
    "reducido": "Play-offs",
    "definiciones": "Play-offs",
    "liguilla": "Liguilla final",
}

# Colores de club sin escudo: oscuros, para que el texto blanco del monograma se lea.
PALETTE = (
    "#b91c1c", "#9a3412", "#854d0e", "#3f6212", "#166534", "#115e59", "#155e75", "#1d4ed8",
    "#4338ca", "#6d28d9", "#a21caf", "#be185d", "#475569", "#57534e",
)

# Columnas que el constructor lee de `gronestats/data/<liga>/<temporada>/dechalaca/curated/`.
SOURCE_COLUMNS = {
    "matches": (
        "match_uid", "match_id", "fase", "fecha", "local", "visitante", "goles_local", "goles_visitante", "arbitro", "estadio", "dt_local", "dt_visitante", "url", "walkover",
        "fecha_iso", "dia_semana_ok", "match_key", "dt_local_key", "dt_local_display", "dt_visitante_key", "dt_visitante_display",
    ),
    "goals": ("match_uid", "equipo", "jugador", "minuto", "es_autogol", "equipo_jugador", "player_key", "jugador_display"),
    "lineups": ("match_uid", "equipo", "jugador", "dorsal", "es_titular", "min_entra", "min_sale", "nota", "player_key", "jugador_display"),
    "cards": ("match_uid", "equipo", "jugador", "tipo", "minuto", "player_key", "jugador_display"),
    "coaches": ("coach_key", "coach_display"),
}
# Columnas que el constructor lee del curado si existen: las temporadas que aún no se reprocesaron no las traen y se tratan como nulas. Van aparte de SOURCE_COLUMNS, que el contrato exige completas.
# Ambas con valor o ambas nulas (Int64), no negativas y nunca iguales: `penales_local` son los del local del partido y `penales_visitante` los del visitante.
OPTIONAL_SOURCE_COLUMNS = {"matches": ("penales_local", "penales_visitante")}

# (tabla, clave única, {columna: tipo}). El orden de las columnas es el del parquet.
_S, _I, _B, _F = "string", "Int64", "boolean", "float64"
_TABLES: tuple[tuple[str, tuple[str, ...], dict[str, str]], ...] = (
    ("competitions", ("liga", "season"), {"liga": _S, "season": _I, "name": _S, "n_clubs": _I, "n_matches": _I, "n_with_sheet": _I, "data_as_of": _S}),
    ("phases", ("liga", "season", "phase"), {"liga": _S, "season": _I, "phase": _S, "name": _S, "ordinal": _I, "n_matches": _I, "first_date": _S, "last_date": _S}),
    (
        "groups", ("liga", "season", "phase", "group_key"),
        {"liga": _S, "season": _I, "phase": _S, "group_key": _S, "name": _S, "kind": _S, "legs": _I, "ordinal": _I, "n_clubs": _I, "n_matches": _I, "n_expected": _I},
    ),
    ("group_teams", ("liga", "season", "phase", "group_key", "club_key"), {"liga": _S, "season": _I, "phase": _S, "group_key": _S, "club_key": _S}),
    ("teams", ("club_key",), {"club_key": _S, "name": _S, "color": _S, "team_id": _I, "crest_id": _I}),
    (
        "matches", ("match_id",),
        {
            "match_id": _I, "slug": _S, "liga": _S, "season": _I, "phase": _S, "group_key": _S, "match_key": _S, "date": _S, "home_key": _S, "away_key": _S,
            "home_score": _I, "away_score": _I, "home_pens": _I, "away_pens": _I, "walkover": _B, "has_sheet": _B, "date_ok": _B, "venue": _S, "referee": _S, "source_id": _S, "source_url": _S,
            "result_note": _S, "field_home_score": _I, "field_away_score": _I, "official_home_score": _I, "official_away_score": _I,
        },
    ),
    (
        "goals", ("match_id", "seq"),
        {"match_id": _I, "seq": _I, "club_key": _S, "scorer_club_key": _S, "player_key": _S, "player": _S, "minute": _I, "own_goal": _B},
    ),
    (
        "lineups", ("match_id", "club_key", "player_key"),
        {
            "match_id": _I, "club_key": _S, "player_key": _S, "player": _S, "shirt": _I, "starter": _B, "played": _B,
            "minute_in": _I, "minute_out": _I, "minutes": _I, "rating": _F, "seq": _I,
        },
    ),
    ("cards", ("match_id", "seq"), {"match_id": _I, "seq": _I, "club_key": _S, "player_key": _S, "player": _S, "kind": _S, "minute": _I}),
    ("coaches", ("coach_key",), {"coach_key": _S, "name": _S}),
    ("coach_matches", ("match_id", "club_key"), {"match_id": _I, "club_key": _S, "coach_key": _S}),
    (
        "standings", ("liga", "season", "phase", "group_key", "club_key"),
        {
            "liga": _S, "season": _I, "phase": _S, "group_key": _S, "club_key": _S, "pos": _I, "pj": _I, "pg": _I, "pe": _I, "pp": _I,
            "gf": _I, "gc": _I, "dg": _I, "pts": _I, "adj_pts": _I, "adj_note": _S,
        },
    ),
    (
        "known_gaps", (),
        {
            "liga": _S, "season": _I, "phase": _S, "group_key": _S, "kind": _S, "category": _S, "home_key": _S, "away_key": _S,
            "match_id": _I, "scope": _S, "reason": _S, "source": _S,
        },
    ),
    ("player_ids", ("liga", "season", "club_key", "player_key"), {"liga": _S, "season": _I, "club_key": _S, "player_key": _S, "player_id": _I, "confidence": _S}),
    ("release_log", ("release_id",), {"release_id": _S, "built_at": _S, "matches": _I, "data_as_of": _S}),
)

COLUMN_TYPES: dict[str, dict[str, str]] = {name: types for name, _, types in _TABLES}
COMPETITION_TABLES: dict[str, TableSpec] = {name: TableSpec(tuple(types), key) for name, key, types in _TABLES}
