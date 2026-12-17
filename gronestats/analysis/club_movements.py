"""Ascensos, descensos, retiros, expulsiones y reposiciones de clubes entre Liga 1, 2 y 3: plantilla por temporada, validación de los movimientos y estado de cada partido en el calendario.

Convención de ``temporada`` y ``momento`` en ``movimientos_clubes.csv`` (la usan el validador y los grupos de la web). ``E`` es la edición que dice la columna ``temporada``:

- ``fin_de_temporada`` y ``a_mitad_de_torneo``: ``E`` es la edición en la que el club estuvo y de la que sale (``desde_liga``). Si no figura en ``E + 1``, esa fila explica la salida;
  si el destino es una liga, el club debe figurar en ella en ``E + 1``.
- ``antes_del_torneo``: ``E`` es la edición que el club NO juega. La fila explica su salida de ``desde_liga`` entre ``E - 1`` y ``E``; si el destino es una liga, el club debe
  figurar en ella en esa misma ``E`` (no en ``E + 1``). Ejemplo: Juan Aurich, ``descenso_administrativo``, ``antes_del_torneo``, 2024, de liga-2 a liga-3.
- ``reposicion`` e ``ingreso``: ``E`` es la primera edición del club en ``hacia_liga``. Explican esa entrada y, si ``desde_liga`` es una liga, también su salida de ella entre ``E - 1`` y ``E``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from numbers import Integral
from pathlib import Path

import pandas as pd

LIGAS = ("liga-1", "liga-2", "liga-3")
DESTINOS = (*LIGAS, "fuera")
LEVEL_TYPES = ("ascenso", "descenso", "descenso_administrativo")  # cambian de liga al terminar la temporada
ENTRY_TYPES = ("reposicion", "ingreso")  # entran a una liga que no ganaron en la cancha, o desde fuera de las tres
MID_TOURNAMENT = ("retiro", "expulsion", "descalificacion", "licencia_revocada")  # salen con el torneo en marcha
EXIT_TYPES = LEVEL_TYPES + MID_TOURNAMENT
MOVEMENT_TYPES = LEVEL_TYPES + ENTRY_TYPES + MID_TOURNAMENT
MOMENTS = ("antes_del_torneo", "a_mitad_de_torneo", "fin_de_temporada")
CONFIDENCE = ("alta", "media", "baja")
PUBLIC_CONFIDENCE = ("alta", "media")  # la web no muestra `baja`
CALENDAR_STATUSES = ("played", "awarded", "annulled", "postponed", "pending")  # pending: sin marcador y sin un estado que lo explique (aún sin jugar o sin dato); la web no muestra nada
CANCELED = ("canceled", "cancelled")
CSV_COLUMNS = ("club_id", "liga", "temporada", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "fuentes", "confianza")
MOVEMENT_TABLE_COLUMNS = ("club_id", "liga", "season", "tipo", "momento", "fecha", "desde_liga", "hacia_liga", "motivo", "partidos_afectados", "confianza")
SEASON_COLUMNS = ("liga", "season", "club_id", "club_key", "team_id", "name", "n_matches", "first_date", "last_date")
SEASON_DTYPES = {"liga": "object", "season": "int64", "club_id": "object", "club_key": "object", "team_id": "Int64", "name": "object", "n_matches": "int64", "first_date": "object", "last_date": "object"}
IDENTITY_COLUMNS = ("club_key", "club_id")
MIN_SEASON = 1900
SOURCE_NAMES = ("sofascore", "dechalaca")  # el motivo se publica en la web, que no nombra la fuente de los datos


def normalize_calendar_status(status: object, home_score: object, away_score: object, walkover: bool = False) -> str:
    """Una sola palabra por partido para todas las ligas: jugado, adjudicado (W.O. o resultado administrativo), anulado, aplazado (el estado dice aplazado, cancelado o suspendido y no hay marcador)
    o ``pending`` (sin marcador y con cualquier otro estado, o sin estado: aún sin jugar o sin dato)."""
    text = "" if status is None or (not isinstance(status, str) and pd.isna(status)) else str(status).strip().lower()
    has_score = not (pd.isna(home_score) or pd.isna(away_score))
    if text == "annulled":
        return "annulled"
    if walkover or text == "awarded" or (text in ("postponed", *CANCELED) and has_score):
        return "awarded"
    if not has_score:
        return "postponed" if text in ("postponed", *CANCELED, "suspended") else "pending"
    return "played"


def _iso(value: object) -> str | None:
    return None if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _liga1_rows(matches: pd.DataFrame, teams: pd.DataFrame) -> pd.DataFrame:
    if matches.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    sides = pd.concat(
        [
            matches[["season", "home_id", "date"]].rename(columns={"home_id": "team_id"}),
            matches[["season", "away_id", "date"]].rename(columns={"away_id": "team_id"}),
        ],
        ignore_index=True,
    )
    sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
    grouped = sides.groupby(["season", "team_id"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
    names = dict(zip(teams["team_id"], teams["name"]))
    grouped["liga"] = "liga-1"
    grouped["club_key"] = None
    grouped["club_id"] = grouped["team_id"].astype(int).astype(str)
    grouped["name"] = grouped["team_id"].map(names)
    grouped["first_date"] = grouped["first_date"].map(_iso)
    grouped["last_date"] = grouped["last_date"].map(_iso)
    return grouped[list(SEASON_COLUMNS)]


def _competition_rows(matches: pd.DataFrame | None, teams: pd.DataFrame, group_teams: pd.DataFrame | None) -> pd.DataFrame:
    if group_teams is None or group_teams.empty:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    members = group_teams[["liga", "season", "club_key"]].drop_duplicates()
    if matches is not None and not matches.empty:
        sides = pd.concat(
            [
                matches[["liga", "season", "home_key", "date"]].rename(columns={"home_key": "club_key"}),
                matches[["liga", "season", "away_key", "date"]].rename(columns={"away_key": "club_key"}),
            ],
            ignore_index=True,
        )
        sides["date"] = pd.to_datetime(sides["date"], errors="coerce")
        stats = sides.groupby(["liga", "season", "club_key"]).agg(n_matches=("date", "size"), first_date=("date", "min"), last_date=("date", "max")).reset_index()
        members = members.merge(stats, how="left", on=["liga", "season", "club_key"])
    else:
        members = members.assign(n_matches=0, first_date=pd.NaT, last_date=pd.NaT)
    members = members.merge(teams[["club_key", "name", "team_id"]], how="left", on="club_key")
    members["n_matches"] = members["n_matches"].fillna(0).astype(int)
    members["team_id"] = members["team_id"].astype("Int64")
    members["club_id"] = [str(int(team)) if pd.notna(team) else key for team, key in zip(members["team_id"], members["club_key"])]
    members["first_date"] = members["first_date"].map(_iso)
    members["last_date"] = members["last_date"].map(_iso)
    return members[list(SEASON_COLUMNS)]


def load_identity(path: Path) -> pd.DataFrame:
    """El mapa a mano de identidad de clubes (``club_key``, ``club_id``, ``nota``): todo texto, con o sin BOM."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in IDENTITY_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    return frame


def _apply_identity(rows: pd.DataFrame, identity: pd.DataFrame | None) -> pd.DataFrame:
    """Un ``club_key`` que está en el mapa toma el ``club_id`` del mapa, aunque ya tuviera ``team_id``; ``club_key`` y ``name`` de cada temporada se conservan."""
    if identity is None or identity.empty or rows.empty:
        return rows
    mapping = {str(key).strip(): str(club).strip() for key, club in zip(identity["club_key"], identity["club_id"]) if str(key).strip() and str(club).strip()}
    mapped = rows["club_key"].map(mapping)
    return rows.assign(club_id=mapped.where(mapped.notna(), rows["club_id"]))


def _with_season_dtypes(frame: pd.DataFrame) -> pd.DataFrame:
    """Los mismos tipos en las dos fuentes: concatenar columnas vacías o todas nulas con tipos distintos cambia el resultado según la versión de pandas."""
    return frame[list(SEASON_COLUMNS)].astype(SEASON_DTYPES)


def build_club_seasons(
    liga1_matches: pd.DataFrame, liga1_teams: pd.DataFrame, comp_matches: pd.DataFrame | None = None, comp_teams: pd.DataFrame | None = None, comp_group_teams: pd.DataFrame | None = None,
    identity: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Una fila por club, liga y temporada. El club se identifica por su ``team_id`` (el mismo en las tres ligas) y, si no lo tiene, por su ``club_key``.
    ``identity`` (``club_key``, ``club_id``) une bajo un mismo ``club_id`` a los clubes de Liga 2 y 3 que cambiaron de nombre y de identificador entre años."""
    frames = [_liga1_rows(liga1_matches, liga1_teams)]
    if comp_teams is not None:
        frames.append(_apply_identity(_competition_rows(comp_matches, comp_teams, comp_group_teams), identity))
    frames = [_with_season_dtypes(frame) for frame in frames if len(frame)]
    if not frames:
        return pd.DataFrame(columns=SEASON_COLUMNS)
    result = frames[0] if len(frames) == 1 else pd.concat(frames, ignore_index=True)
    return result.sort_values(["liga", "season", "club_id"]).reset_index(drop=True)


MOVEMENT_GROUPS = ("ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos")


@dataclass(frozen=True)
class Findings:
    errors: list[str]  # bloquean la publicación del release
    gaps: list[dict[str, object]]  # filas de ``known_gaps``: avisan, no bloquean


def _normalize_refs(text: str) -> str:
    """``"10 ;; 11 ;"`` -> ``"10; 11"``; un ``;`` suelto no cita ningún partido."""
    return "; ".join(part.strip() for part in str(text).split(";") if part.strip())


def _valid_season(value: object) -> bool:
    return isinstance(value, Integral) and not isinstance(value, bool) and int(value) >= MIN_SEASON


def load_movements(path: Path) -> pd.DataFrame:
    """El CSV a mano, todo como texto salvo la temporada (año entero desde 1900); ``partidos_afectados`` sale normalizado (``"10; 11"``)."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in CSV_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    frame = frame[list(CSV_COLUMNS)].copy()
    bad = [
        f"línea {number}: temporada «{row['temporada']}» no es un año entero desde {MIN_SEASON} (club {row['club_id']} · {row['liga']} · {row['tipo']})"
        for number, (_, row) in enumerate(frame.iterrows(), start=2)  # la línea 1 es el encabezado
        if not (re.fullmatch(r"\d{1,6}", str(row["temporada"]).strip()) and int(str(row["temporada"]).strip()) >= MIN_SEASON)
    ]
    if bad:
        raise ValueError(f"{Path(path).name}: temporada inválida:\n" + "\n".join(bad))
    frame["temporada"] = frame["temporada"].str.strip().astype(int)
    frame["partidos_afectados"] = frame["partidos_afectados"].map(_normalize_refs)
    return frame


def empty_movements_table() -> pd.DataFrame:
    return pd.DataFrame(columns=MOVEMENT_TABLE_COLUMNS)


def public_movements(movements: pd.DataFrame) -> pd.DataFrame:
    """Lo que publica el bundle: solo confianza alta o media, con ``season`` y sin las fuentes (viven en el CSV)."""
    shown = movements[movements["confianza"].isin(PUBLIC_CONFIDENCE)].rename(columns={"temporada": "season"})
    return shown[list(MOVEMENT_TABLE_COLUMNS)].reset_index(drop=True)


def _edition_after(tipo: str, momento: str, season: int) -> int:
    """La primera edición en la que la fila ya cuenta al club fuera de ``desde_liga`` y dentro de ``hacia_liga``: ``temporada`` si es ``antes_del_torneo`` o una entrada, ``temporada + 1`` si no."""
    return season if momento == "antes_del_torneo" or tipo in ENTRY_TYPES else season + 1


def movement_group(tipo: str, row_liga: str, row_season: int, hacia_liga: str, liga: str, season: int, momento: str = "fin_de_temporada") -> str | None:
    """En qué grupo de la página de ``liga`` y ``season`` cae un movimiento (``None`` si no la toca). Las llegadas por ascenso o descenso caen en la edición en que el club ya está
    en ``hacia_liga`` (``temporada + 1``, o ``temporada`` si el movimiento es ``antes_del_torneo``)."""
    if row_liga == liga and row_season == season:
        if tipo == "ascenso":
            return "ascendieron"
        if tipo in ("descenso", "descenso_administrativo"):
            return "descendieron"
        if tipo in MID_TOURNAMENT:
            return "salieron_en_torneo"
    if hacia_liga == liga:
        if tipo in ENTRY_TYPES and row_season == season:
            return "repuestos"
        if tipo in EXIT_TYPES and _edition_after(tipo, momento, row_season) == season:  # incluye al que sale con el torneo en marcha hacia otra liga (licencia revocada, expulsión...)
            rises = tipo == "ascenso" or (tipo in MID_TOURNAMENT and row_liga in LIGAS and LIGAS.index(hacia_liga) < LIGAS.index(row_liga))  # en los demás, el destino de número menor que el origen
            return "llegaron_por_ascenso" if rises else "llegaron_por_descenso"
    return None


def _where(row: pd.Series) -> str:
    return f"{row['club_id']} · {row['liga']} {row['temporada']} · {row['tipo']}"


def _presence(seasons: pd.DataFrame) -> dict[tuple[str, int], set[str]]:
    """Quién está en cada liga y edición. Si la edición ya tiene partidos, los clubes con al menos uno (un club que figura en un grupo con 0 partidos no jugó ese torneo); si aún no tiene ninguno, los inscritos."""
    present: dict[tuple[str, int], set[str]] = {}
    for (liga, season), group in seasons.groupby(["liga", "season"]):
        played = group[group["n_matches"].fillna(0) > 0]
        present[(liga, int(season))] = set((played if len(played) else group)["club_id"])
    return present


def _enrolled(seasons: pd.DataFrame) -> dict[tuple[str, int], set[str]]:
    """Quién está inscrito en cada liga y edición: todas las filas de ``club_seasons``, también las de 0 partidos. Es lo que vale para comprobar una LLEGADA: en las primeras fechas de un torneo
    con grupos que empiezan en días distintos, un club ya inscrito todavía no jugó y no por eso deja de estar."""
    return {(liga, int(season)): set(group["club_id"]) for (liga, season), group in seasons.groupby(["liga", "season"])}


def _valid_date(text: object) -> bool:
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _row_errors(movements: pd.DataFrame, club_ids: set[str]) -> list[str]:
    errors: list[str] = []
    allowed = {"tipo": MOVEMENT_TYPES, "liga": LIGAS, "momento": MOMENTS, "desde_liga": DESTINOS, "hacia_liga": DESTINOS, "confianza": CONFIDENCE}
    for _, row in movements.iterrows():
        for column, values in allowed.items():
            if row[column] not in values:
                errors.append(f"{_where(row)}: {column} «{row[column]}» no es válido ({', '.join(values)})")
        for column in ("motivo", "fuentes"):
            if not str(row[column]).strip():
                errors.append(f"{_where(row)}: falta {column}")
        squashed = re.sub(r"[\s.\-]", "", str(row["motivo"]).lower())  # «Sofa Score», «sofa-score» y «de Chalaca» también nombran la fuente
        named = [name for name in SOURCE_NAMES if name in squashed]
        if named:
            errors.append(f"{_where(row)}: el motivo nombra la fuente de los datos («{named[0]}»); la web lo publica")
        if str(row["fuentes"]).strip() and not re.search(r"https?://\S+", str(row["fuentes"])):
            errors.append(f"{_where(row)}: fuentes debe incluir al menos una URL (http:// o https://)")
        if row["fecha"] != "" and not _valid_date(row["fecha"]):
            errors.append(f"{_where(row)}: la fecha «{row['fecha']}» no es AAAA-MM-DD ni está vacía")
        if not _valid_season(row["temporada"]):
            errors.append(f"{_where(row)}: temporada «{row['temporada']}» no es un año entero desde {MIN_SEASON}")
        elif _valid_date(row["fecha"]) and not int(row["temporada"]) - 1 <= int(row["fecha"][:4]) <= int(row["temporada"]) + 1:
            errors.append(f"{_where(row)}: la fecha {row['fecha']} está a más de un año de la temporada {int(row['temporada'])}")
        if row["club_id"] not in club_ids:
            errors.append(f"{_where(row)}: el club no existe en club_seasons")
    for _, row in movements[movements.duplicated(["club_id", "liga", "temporada", "tipo"], keep="first")].iterrows():
        errors.append(f"{_where(row)}: fila repetida")
    return errors


def _destination_errors(movements: pd.DataFrame, enrolled: dict[tuple[str, int], set[str]]) -> list[str]:
    """V2: un ascenso o descenso hacia una liga se ve en ella (inscrito, haya jugado o no todavía) en la edición en que el club ya está allí."""
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(LEVEL_TYPES) & movements["hacia_liga"].isin(LIGAS)].iterrows():
        edition = _edition_after(row["tipo"], row["momento"], int(row["temporada"]))
        target = enrolled.get((row["hacia_liga"], edition))
        if target is not None and row["club_id"] not in target:
            errors.append(f"{_where(row)}: no aparece en {row['hacia_liga']} {edition}")
    return errors


def _direction_errors(movements: pd.DataFrame, present: dict[tuple[str, int], set[str]], enrolled: dict[tuple[str, int], set[str]]) -> list[str]:
    """Coherencia de cada fila con las plantillas y con la dirección del movimiento.

    - Los tipos que salen (ascenso, descensos, retiro, expulsión, descalificación, licencia revocada): ``liga`` es ``desde_liga`` y el club estaba en ella en la edición que deja
      (cuando esa edición tiene datos). Un ascenso va a una liga de número menor; un descenso, un retiro, una expulsión, una descalificación o una licencia revocada, a «fuera» o a una de número mayor.
    - Los tipos que entran (reposición, ingreso): ``liga`` es ``hacia_liga`` y el club está inscrito en ella en ``temporada`` (cuando esa edición tiene datos).
    ``present`` (quien jugó) vale para lo que el club deja; ``enrolled`` (los inscritos), para a lo que llega."""
    number = {liga: position for position, liga in enumerate(LIGAS, start=1)}
    errors: list[str] = []
    for _, row in movements.iterrows():
        tipo, origin, target = row["tipo"], row["desde_liga"], row["hacia_liga"]
        if tipo in ENTRY_TYPES:
            if row["liga"] != target:
                errors.append(f"{_where(row)}: liga «{row['liga']}» y hacia_liga «{target}» deben ser la misma en una {tipo}")
            arrived = enrolled.get((target, int(row["temporada"])))
            if target in LIGAS and arrived is not None and row["club_id"] not in arrived:
                errors.append(f"{_where(row)}: no aparece en {target} {int(row['temporada'])}")
        if tipo not in EXIT_TYPES:
            continue
        if row["liga"] != origin:
            errors.append(f"{_where(row)}: liga «{row['liga']}» y desde_liga «{origin}» deben ser la misma en un {tipo}")
        if tipo in LEVEL_TYPES and target == origin:
            errors.append(f"{_where(row)}: hacia_liga debe ser distinta de desde_liga («{origin}»)")
        elif origin in number and target in DESTINOS:
            if tipo == "ascenso" and not (target in number and number[target] < number[origin]):
                errors.append(f"{_where(row)}: un ascenso va a una liga de número menor que {origin}, no a «{target}»")
            if tipo in LEVEL_TYPES and tipo != "ascenso" and not (target == "fuera" or number[target] > number[origin]):
                errors.append(f"{_where(row)}: un descenso va a una liga de número mayor o a «fuera», no a «{target}»")
            if tipo in MID_TOURNAMENT and not (target == "fuera" or number[target] > number[origin]):
                errors.append(f"{_where(row)}: un {tipo} va a «fuera» o a una liga de número mayor que {origin}, no a «{target}»")
        edition = int(row["temporada"]) - (1 if row["momento"] == "antes_del_torneo" else 0)  # la edición que el club deja
        here = present.get((origin, edition))
        if here is not None and row["club_id"] not in here:
            errors.append(f"{_where(row)}: no estaba en {origin} {edition}")
    return errors


def _cited(row: pd.Series) -> list[str]:
    return [part.strip() for part in str(row["partidos_afectados"]).split(";") if part.strip()]


def _mid_tournament_errors(movements: pd.DataFrame, seasons: pd.DataFrame) -> list[str]:
    bounds: dict[tuple[str, int], tuple[str | None, str | None]] = {}
    for (liga, season), group in seasons.groupby(["liga", "season"]):
        firsts = [value for value in group["first_date"] if isinstance(value, str)]
        lasts = [value for value in group["last_date"] if isinstance(value, str)]
        bounds[(liga, int(season))] = (min(firsts) if firsts else None, max(lasts) if lasts else None)
    errors: list[str] = []
    for _, row in movements[movements["tipo"].isin(MID_TOURNAMENT)].iterrows():
        if row["momento"] == "fin_de_temporada":
            errors.append(f"{_where(row)}: un {row['tipo']} no ocurre al fin de la temporada")
        if row["momento"] == "a_mitad_de_torneo" and not _cited(row):
            errors.append(f"{_where(row)}: a mitad de torneo debe citar los partidos afectados")
        first, last = bounds.get((row["liga"], int(row["temporada"])), (None, None))
        if row["momento"] == "a_mitad_de_torneo" and _valid_date(row["fecha"]) and ((first and row["fecha"] < first) or (last and row["fecha"] > last)):  # antes del torneo la fecha cae antes del primer partido
            errors.append(f"{_where(row)}: la fecha {row['fecha']} cae fuera de la temporada ({first} a {last})")
    return errors


def _reference_errors(movements: pd.DataFrame, known_refs: set[str]) -> list[str]:
    errors: list[str] = []
    for _, row in movements.iterrows():
        for ref in _cited(row):
            if ref not in known_refs:
                errors.append(f"{_where(row)}: el partido «{ref}» no existe")
    return errors


def _gap(season: int, kind: str, scope: str, reason: str) -> dict[str, object]:
    return {"season": season, "kind": kind, "scope": scope, "reason": reason, "source": ""}


def _namer(seasons: pd.DataFrame):
    """``name(club, liga, season)``: el nombre del club en esa edición o, si no figura, el más reciente que se le conozca; ``club`` solo si no tiene ninguno."""
    exact = {(row.liga, int(row.season), row.club_id): row.name for row in seasons.itertuples() if isinstance(row.name, str) and row.name}
    latest = {row.club_id: row.name for row in seasons.sort_values("season").itertuples() if isinstance(row.name, str) and row.name}

    def label(club: str, liga: str, season: int) -> str:
        name = exact.get((liga, season, club)) or latest.get(club)
        return f"{name} ({club})" if name else club

    return label


def _unexplained(present: dict[tuple[str, int], set[str]], movements: pd.DataFrame, label) -> list[dict[str, object]]:
    exits: set[tuple[str, str, int]] = set()  # (club, liga que deja, primera edición ya fuera de ella)
    entries: set[tuple[str, str, int]] = set()  # (club, liga a la que llega, primera edición ya en ella)
    for _, row in movements.iterrows():
        after = _edition_after(row["tipo"], row["momento"], int(row["temporada"]))
        if row["tipo"] in MOVEMENT_TYPES:
            exits.add((row["club_id"], row["desde_liga"], after))
        if row["tipo"] in MOVEMENT_TYPES and row["hacia_liga"] in LIGAS:  # también un retiro o una licencia revocada que lleva a otra liga explican su llegada
            entries.add((row["club_id"], row["hacia_liga"], after))

    gaps: list[dict[str, object]] = []
    for liga in LIGAS:
        years = sorted(season for (name, season) in present if name == liga)
        for before, after in zip(years, years[1:]):
            if after != before + 1:
                continue
            for club in sorted(present[(liga, before)] - present[(liga, after)]):
                if (club, liga, after) not in exits:
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"{label(club, liga, before)} salió de {liga} tras {before} y ningún movimiento lo explica"))
            for club in sorted(present[(liga, after)] - present[(liga, before)]):
                if (club, liga, after) not in entries:
                    gaps.append(_gap(after, "movimiento_sin_explicar", f"{liga}:{club}", f"{label(club, liga, after)} entró a {liga} en {after} y ningún movimiento lo explica"))
    return gaps


def validate_movements(seasons: pd.DataFrame, movements: pd.DataFrame, known_refs: set[str] | None = None) -> Findings:
    """Cruza los movimientos con las plantillas. Errores (bloquean): valores inválidos, destino que no se cumple, retiros sin partidos o fuera de fecha, partidos que no existen.
    Huecos (avisan): entradas y salidas sin movimiento, y movimientos de confianza baja. Lo que significa ``temporada`` según el ``momento`` está en el docstring del módulo."""
    present, enrolled = _presence(seasons), _enrolled(seasons)
    errors = _row_errors(movements, set(seasons["club_id"]))
    usable = movements[movements["temporada"].map(_valid_season).astype(bool)]  # una temporada ilegible ya está informada; el resto de las reglas necesita un año
    errors += _destination_errors(usable, enrolled) + _direction_errors(usable, present, enrolled) + _mid_tournament_errors(usable, seasons)
    if known_refs is not None:
        errors += _reference_errors(movements, known_refs)
    label = _namer(seasons)
    gaps = _unexplained(present, usable, label)
    for _, row in usable[usable["confianza"] == "baja"].iterrows():
        gaps.append(_gap(int(row["temporada"]), "movimiento_baja_confianza", f"{row['liga']}:{row['club_id']}", f"{label(row['club_id'], row['liga'], int(row['temporada']))}: {row['tipo']} sin confirmar: {row['motivo']}"))
    return Findings(errors, gaps)
