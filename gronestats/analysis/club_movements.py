"""Ascensos, descensos, retiros, expulsiones y reposiciones de clubes entre Liga 1, 2 y 3: plantilla por temporada, validación de los movimientos y estado de cada partido en el calendario.

Convención de ``temporada`` y ``momento`` en ``movimientos_clubes.csv`` (la usan el validador y los grupos de la web). ``E`` es la edición que dice la columna ``temporada``:

- ``fin_de_temporada`` y ``a_mitad_de_torneo``: ``E`` es la edición en la que el club estuvo y de la que sale (``desde_liga``). Si no figura en ``E + 1``, esa fila explica la salida;
  si el destino es una liga, el club debe figurar en ella en ``E + 1``.
- ``antes_del_torneo``: ``E`` es la edición que el club NO juega. La fila explica su salida de ``desde_liga`` entre ``E - 1`` y ``E``; si el destino es una liga, el club debe
  figurar en ella en esa misma ``E`` (no en ``E + 1``). Ejemplo: Juan Aurich, ``descenso_administrativo``, ``antes_del_torneo``, 2024, de liga-2 a liga-3.
- ``reposicion`` e ``ingreso``: ``E`` es la primera edición del club en ``hacia_liga``. Explican esa entrada y, si ``desde_liga`` es una liga, también su salida de ella entre ``E - 1`` y ``E``.
  Quien sube desde la Copa Perú es un ``ingreso`` con ``desde_liga`` ``copa-peru`` (no un ``ascenso``: la llave ``(club_id, liga, temporada, tipo)`` chocaría con un ascenso de esa liga el mismo año,
  como FC Cajamarca en 2025); la web lo pone en «Llegaron por ascenso». ``fuera`` queda para quien llega sin ganarlo en la cancha (filiales, reposiciones, cupos regionales).
- ``suspendido``: la plaza de ``hacia_liga`` en ``E`` está en disputa (licencia negada y apelada, una orden judicial que la federación no acata). ``liga`` es ``hacia_liga``, el momento es
  ``antes_del_torneo`` y ``desde_liga`` es la liga que el club jugó antes. No explica ninguna entrada ni salida: cuando se resuelva, otra fila dirá qué pasó.

Un club que todavía no tiene ningún partido en los datos (recién llegado de la Copa Perú) no tiene fila en ``club_seasons``: su ``club_id`` y su nombre viven en ``clubes_registro.csv``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from numbers import Integral
from pathlib import Path

import pandas as pd

LIGAS = ("liga-1", "liga-2", "liga-3")
DESTINOS = (*LIGAS, "fuera")
COPA_PERU = "copa-peru"
ORIGINS = (*DESTINOS, COPA_PERU)  # la Copa Perú solo es origen: quien baja a ella sale «fuera»
LEVEL_TYPES = ("ascenso", "descenso", "descenso_administrativo")  # cambian de liga al terminar la temporada
ENTRY_TYPES = ("reposicion", "ingreso")  # entran a una liga que no ganaron en la cancha, o desde fuera de las tres (la Copa Perú incluida)
MID_TOURNAMENT = ("retiro", "expulsion", "descalificacion", "licencia_revocada")  # salen con el torneo en marcha
SUSPENDED = ("suspendido",)  # plaza en disputa: no mueve al club de ninguna liga
REGISTRY_TYPES = ENTRY_TYPES + SUSPENDED  # los únicos que admite un club que solo está en clubes_registro.csv: no suponen haber jugado antes una edición
EXIT_TYPES = LEVEL_TYPES + MID_TOURNAMENT
MOVEMENT_TYPES = LEVEL_TYPES + ENTRY_TYPES + MID_TOURNAMENT + SUSPENDED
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
REGISTRY_COLUMNS = ("club_id", "nombre", "crest_id", "fuente", "consultado")
REGISTRY_TABLE_COLUMNS = ("club_id", "nombre", "crest_id")  # la fuente y la fecha de consulta viven en el CSV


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


MOVEMENT_GROUPS = ("ascendieron", "descendieron", "llegaron_por_ascenso", "llegaron_por_descenso", "salieron_en_torneo", "repuestos", "suspendidos")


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


def load_registry(path: Path) -> pd.DataFrame:
    """``clubes_registro.csv``: los clubes que el validador acepta sin plantilla (todavía no tienen partidos en los datos). Todo texto, con o sin BOM; una fila rota detiene la carga
    con su línea: falta ``club_id`` o ``nombre``, ``crest_id`` que no es un id numérico, ``fuente`` sin URL, ``consultado`` que no es AAAA-MM-DD o un ``club_id`` repetido."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in REGISTRY_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    frame = frame[list(REGISTRY_COLUMNS)].apply(lambda column: column.str.strip())
    errors: list[str] = []
    for number, (_, row) in enumerate(frame.iterrows(), start=2):  # la línea 1 es el encabezado
        where = f"línea {number} ({row['club_id'] or 'sin id'})"
        for column in ("club_id", "nombre"):
            if not row[column]:
                errors.append(f"{where}: falta {column}")
        if row["crest_id"] and not row["crest_id"].isdigit():
            errors.append(f"{where}: crest_id «{row['crest_id']}» debe ser el id numérico del escudo o quedar vacío")
        if not re.search(r"https?://\S+", row["fuente"]):
            errors.append(f"{where}: la fuente debe incluir al menos una URL (http:// o https://)")
        if not _valid_date(row["consultado"]):
            errors.append(f"{where}: consultado «{row['consultado']}» no es AAAA-MM-DD")
    for club in sorted(set(frame.loc[frame["club_id"].duplicated() & (frame["club_id"] != ""), "club_id"])):
        errors.append(f"club_id «{club}» repetido")
    if errors:
        raise ValueError(f"{Path(path).name} no cumple las reglas:\n" + "\n".join(errors))
    return frame.reset_index(drop=True)


def empty_registry() -> pd.DataFrame:
    return pd.DataFrame(columns=REGISTRY_COLUMNS)


def public_registry(registry: pd.DataFrame) -> pd.DataFrame:
    """Lo que publica el bundle (``club_registry``): id, nombre y el id del escudo (``None`` si no tiene: la web pinta el monograma)."""
    shown = registry[list(REGISTRY_TABLE_COLUMNS)].copy()
    shown["crest_id"] = [value if isinstance(value, str) and value else None for value in shown["crest_id"]]
    return shown.astype(object).reset_index(drop=True)


def _edition_after(tipo: str, momento: str, season: int) -> int:
    """La primera edición en la que la fila ya cuenta al club fuera de ``desde_liga`` y dentro de ``hacia_liga``: ``temporada`` si es ``antes_del_torneo`` o una entrada, ``temporada + 1`` si no."""
    return season if momento == "antes_del_torneo" or tipo in ENTRY_TYPES else season + 1


def movement_group(
    tipo: str, row_liga: str, row_season: int, hacia_liga: str, liga: str, season: int, momento: str = "fin_de_temporada", desde_liga: str | None = None,
) -> str | None:
    """En qué grupo de la página de ``liga`` y ``season`` cae un movimiento (``None`` si no la toca). Las llegadas por ascenso o descenso caen en la edición en que el club ya está
    en ``hacia_liga`` (``temporada + 1``, o ``temporada`` si el movimiento es ``antes_del_torneo``). Una entrada desde la Copa Perú es una llegada por ascenso; un suspendido solo
    aparece en la liga y la edición de la plaza en disputa."""
    if tipo in SUSPENDED:
        return "suspendidos" if row_liga == liga and row_season == season else None
    if row_liga == liga and row_season == season:
        if tipo == "ascenso":
            return "ascendieron"
        if tipo in ("descenso", "descenso_administrativo"):
            return "descendieron"
        if tipo in MID_TOURNAMENT:
            return "salieron_en_torneo"
    if hacia_liga == liga:
        if tipo in ENTRY_TYPES and row_season == season:
            return "llegaron_por_ascenso" if desde_liga == COPA_PERU else "repuestos"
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


def _row_errors(movements: pd.DataFrame, club_ids: set[str], registry: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    allowed = {"tipo": MOVEMENT_TYPES, "liga": LIGAS, "momento": MOMENTS, "desde_liga": ORIGINS, "hacia_liga": DESTINOS, "confianza": CONFIDENCE}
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
        if row["club_id"] not in club_ids and row["club_id"] not in (registry or set()):
            errors.append(f"{_where(row)}: el club no existe en club_seasons" + (" ni en clubes_registro.csv" if registry is not None else ""))
        elif row["club_id"] not in club_ids and row["tipo"] not in REGISTRY_TYPES:  # solo en el registro: nunca jugó una edición de la que pueda salir
            errors.append(f"{_where(row)}: el club no tiene temporadas en los datos (solo está en clubes_registro.csv); un {row['tipo']} supone haber jugado antes una edición")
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
    known = set().union(*enrolled.values()) if enrolled else set()  # los clubes con alguna temporada en los datos
    errors: list[str] = []
    for _, row in movements.iterrows():
        tipo, origin, target = row["tipo"], row["desde_liga"], row["hacia_liga"]
        if tipo in SUSPENDED:
            if row["liga"] != target or target not in LIGAS:
                errors.append(f"{_where(row)}: un suspendido se registra en la liga de la plaza en disputa: liga «{row['liga']}» y hacia_liga «{target}» deben ser la misma liga")
            if row["momento"] != "antes_del_torneo":
                errors.append(f"{_where(row)}: un suspendido es antes_del_torneo (la plaza en disputa es la de esa edición), no «{row['momento']}»")
            before = present.get((origin, int(row["temporada"]) - 1))
            if origin in LIGAS and before is not None and row["club_id"] in known and row["club_id"] not in before:  # un club solo del registro no tiene con qué contrastarse
                errors.append(f"{_where(row)}: un suspendido viene de la liga que jugó la edición anterior: no estaba en {origin} {int(row['temporada']) - 1}")
            continue
        if origin == COPA_PERU and tipo != "ingreso":
            errors.append(f"{_where(row)}: quien sube desde la Copa Perú se registra como ingreso (liga = hacia_liga, temporada = su primera edición), no como {tipo}")
            continue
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
        if row["tipo"] in SUSPENDED:  # la plaza está en disputa: no explica que el club esté ni que falte
            continue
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


# --- cruce con las series del paquete de competiciones -------------------------------------------------------------------------------------------

DECIDING_SERIES = ("final", "segundo-ascenso", "final-por-el-segundo-ascenso")  # las series cuyo ganador sube de Liga 2 o 3 (``group_key`` del paquete)
CROSSCHECK_KIND = "movimiento_vs_serie"
CROSSCHECK_CATEGORY = "cruce_movimientos"  # no es ``sin_explicar``: avisa en el informe de huecos sin bloquear el modo estricto
EXCEPTION_COLUMNS = ("club_id", "liga", "season", "tipo", "motivo")


def load_movement_exceptions(path: Path) -> pd.DataFrame:
    """``movimientos_excepciones.csv``: desacuerdos aceptados entre un movimiento y su serie (``club_id, liga, season, tipo, motivo``), cada uno con su motivo. Sin archivo, vacío."""
    if not Path(path).exists():
        return pd.DataFrame(columns=EXCEPTION_COLUMNS).astype({"season": "int64"})
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = [column for column in EXCEPTION_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name}: faltan columnas {missing}")
    frame = frame[list(EXCEPTION_COLUMNS)].apply(lambda column: column.str.strip())
    bad = [f"línea {number}: falta {column}" for number, (_, row) in enumerate(frame.iterrows(), start=2) for column in EXCEPTION_COLUMNS if not row[column]]
    bad += [f"línea {number}: season «{row['season']}» no es un año" for number, (_, row) in enumerate(frame.iterrows(), start=2) if row["season"] and not row["season"].isdigit()]
    if bad:
        raise ValueError(f"{Path(path).name} no cumple las reglas (cada excepción dice su motivo):\n" + "\n".join(bad))
    return frame.astype({"season": "int64"}).reset_index(drop=True)


class _Keys:
    """Lo único que ``api.competitions._series`` pide del release: cómo mostrar un club. Aquí, su clave tal cual."""

    @staticmethod
    def club(key: object) -> object:
        return key


def series_winners(tables: dict[str, pd.DataFrame], identity: pd.DataFrame | None = None) -> pd.DataFrame:
    """El ganador de cada serie del paquete de competiciones (``groups`` de ``kind`` «serie»), con la MISMA regla que la API (``gronestats.api.competitions._series``: global de goles y,
    si empata, la tanda de penales; sin ganador si la serie está incompleta o no hay con qué decidir). ``winner_id`` es el ``club_id`` de los movimientos: el de ``club_identidad.csv``
    si la clave está allí, si no el ``team_id`` y si no la clave."""
    from gronestats.api.competitions import _series  # import tardío: la regla vive en la API y no se duplica; la API no importa este módulo de vuelta

    columns = ["liga", "season", "phase", "group_key", "name", "winner_id", "definition"]
    groups = tables["groups"]
    series = groups[groups["kind"] == "serie"] if "kind" in groups.columns else groups.iloc[0:0]
    if series.empty:
        return pd.DataFrame(columns=columns)
    teams = tables.get("teams", pd.DataFrame(columns=["club_key", "team_id"]))
    ids = {str(key): str(int(team)) for key, team in zip(teams["club_key"], teams["team_id"]) if pd.notna(team)}
    if identity is not None and len(identity):
        ids |= {str(key).strip(): str(club).strip() for key, club in zip(identity["club_key"], identity["club_id"]) if str(key).strip() and str(club).strip()}
    matches, members = tables["matches"], tables["group_teams"]
    for column in ("home_pens", "away_pens"):
        if column not in matches.columns:
            matches = matches.assign(**{column: None})
    rows = []
    for group in series.itertuples():
        where = lambda frame: (frame["liga"] == group.liga) & (frame["season"] == group.season) & (frame["phase"] == group.phase) & (frame["group_key"] == group.group_key)  # noqa: E731
        legs = matches[where(matches)].sort_values("date", kind="stable")
        clubs = [str(key) for key in members[where(members)]["club_key"]]
        result = _series(_Keys, group, clubs, list(legs.itertuples()))
        leader = result["leader"]
        rows.append({"liga": group.liga, "season": int(group.season), "phase": group.phase, "group_key": group.group_key, "name": getattr(group, "name", group.group_key),
                     "winner_id": None if leader is None else ids.get(str(leader), str(leader)), "definition": result["definition"]})
    return pd.DataFrame(rows, columns=columns)


def _crosscheck_gap(liga: str, season: int, phase: object, group_key: object, scope: str, reason: str) -> dict[str, object]:
    return {"liga": liga, "season": season, "phase": phase, "group_key": group_key, "kind": CROSSCHECK_KIND, "category": CROSSCHECK_CATEGORY, "home_key": None, "away_key": None,
            "match_id": None, "scope": scope, "reason": reason, "source": None}


def crosscheck_movements(movements: pd.DataFrame, winners: pd.DataFrame, exceptions: pd.DataFrame | None = None) -> list[dict[str, object]]:
    """Contrasta los ascensos públicos de Liga 2 y 3 con el ganador de las series que los deciden (``DECIDING_SERIES``) en cada liga y temporada que el paquete trae. Devuelve huecos
    (filas de ``known_gaps`` del paquete de competiciones; avisan, no bloquean):

    - un ascenso de un club que no ganó ninguna de esas series;
    - el ganador de una de esas series sin un ascenso que lo registre;
    - una de esas series sin ganador (incompleta o empatada sin penales) cuando hay ascensos que dependen de ella.

    Una temporada sin esas series en el paquete no se contrasta. ``exceptions`` (``club_id, liga, season, tipo, motivo``) calla el hueco de ese club, liga, temporada y tipo."""
    accepted = set() if exceptions is None or exceptions.empty else {(str(r.club_id), r.liga, int(r.season), r.tipo) for r in exceptions.itertuples()}
    deciding = winners[winners["group_key"].isin(DECIDING_SERIES) & winners["liga"].isin(LIGAS[1:])] if len(winners) else winners
    public = movements[movements["confianza"].isin(PUBLIC_CONFIDENCE)] if len(movements) else movements
    ascents = public[(public["tipo"] == "ascenso") & public["liga"].isin(LIGAS[1:])] if len(public) else public
    gaps: list[dict[str, object]] = []
    for (liga, season), mine in deciding.groupby(["liga", "season"], sort=True):
        season = int(season)
        rows = ascents[(ascents["liga"] == liga) & (ascents["temporada"].astype(int) == season)]
        promoted = {str(club) for club in rows["club_id"]}
        won = {str(r.winner_id): r for r in mine.itertuples() if r.winner_id is not None and not pd.isna(r.winner_id)}
        first = mine.iloc[0]
        for r in mine.itertuples():
            if (r.winner_id is None or pd.isna(r.winner_id)) and promoted:
                gaps.append(_crosscheck_gap(liga, season, r.phase, r.group_key, "serie", f"la serie «{r.name}» está sin ganador en el paquete ({r.definition or 'incompleta'}): no se pueden contrastar los ascensos de {liga} {season}"))
        for club in sorted(promoted - set(won)):
            if (club, liga, season, "ascenso") not in accepted:
                gaps.append(_crosscheck_gap(liga, season, first["phase"], first["group_key"], "movimiento",
                                            f"{club} ascendió de {liga} {season} según movimientos_clubes.csv pero no ganó ninguna serie decisiva del paquete ({', '.join(mine['name'])})"))
        for club, r in sorted(won.items()):
            if club not in promoted and (club, liga, season, "ascenso") not in accepted:
                gaps.append(_crosscheck_gap(liga, season, r.phase, r.group_key, "movimiento", f"{club} ganó la serie «{r.name}» de {liga} {season} y ningún ascenso de movimientos_clubes.csv lo registra"))
    return gaps


def movement_crosscheck_gaps(tables: dict[str, pd.DataFrame], support_dir: Path) -> list[dict[str, object]]:
    """Lo que llama el constructor de competiciones: lee ``movimientos_clubes.csv``, ``club_identidad.csv`` y ``movimientos_excepciones.csv`` de ``support_dir`` y cruza con las series de
    ``tables`` (``groups``, ``group_teams``, ``matches``, ``teams``). Nunca detiene la publicación: sin CSV de movimientos no hay cruce y un CSV ilegible es un solo hueco que lo dice."""
    support_dir = Path(support_dir)
    path = support_dir / "movimientos_clubes.csv"
    if not path.exists():
        return []
    try:
        identity_path = support_dir / "club_identidad.csv"
        identity = load_identity(identity_path) if identity_path.exists() else None
        return crosscheck_movements(load_movements(path), series_winners(tables, identity), load_movement_exceptions(support_dir / "movimientos_excepciones.csv"))
    except (ValueError, KeyError) as problem:
        season = int(tables["groups"]["season"].max()) if len(tables.get("groups", [])) else 0
        return [_crosscheck_gap("liga-2", season, None, None, "movimiento", f"no se pudo cruzar los movimientos con las series: {problem}")]


def validate_movements(seasons: pd.DataFrame, movements: pd.DataFrame, known_refs: set[str] | None = None, registry: Iterable[str] | None = None) -> Findings:
    """Cruza los movimientos con las plantillas. Errores (bloquean): valores inválidos, destino que no se cumple, retiros sin partidos o fuera de fecha, partidos que no existen.
    Huecos (avisan): entradas y salidas sin movimiento, y movimientos de confianza baja. Lo que significa ``temporada`` según el ``momento`` está en el docstring del módulo.
    ``registry`` son los ``club_id`` de ``clubes_registro.csv``: clubes que existen aunque aún no tengan ninguna fila en ``club_seasons``."""
    present, enrolled = _presence(seasons), _enrolled(seasons)
    errors = _row_errors(movements, set(seasons["club_id"]), None if registry is None else {str(club) for club in registry})
    usable = movements[movements["temporada"].map(_valid_season).astype(bool)]  # una temporada ilegible ya está informada; el resto de las reglas necesita un año
    errors += _destination_errors(usable, enrolled) + _direction_errors(usable, present, enrolled) + _mid_tournament_errors(usable, seasons)
    if known_refs is not None:
        errors += _reference_errors(movements, known_refs)
    label = _namer(seasons)
    gaps = _unexplained(present, usable, label)
    for _, row in usable[usable["confianza"] == "baja"].iterrows():
        gaps.append(_gap(int(row["temporada"]), "movimiento_baja_confianza", f"{row['liga']}:{row['club_id']}", f"{label(row['club_id'], row['liga'], int(row['temporada']))}: {row['tipo']} sin confirmar: {row['motivo']}"))
    return Findings(errors, gaps)
