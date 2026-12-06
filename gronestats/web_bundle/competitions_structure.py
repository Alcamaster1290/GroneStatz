"""Estructura de las competiciones: qué grupos tiene cada fase, a cuál pertenece cada partido y los CSV revisados a mano que lo deciden.

dechalaca no dice en qué grupo juega cada club: solo trae la fase de cada partido. La estructura la decide un CSV versionado,
``competiciones_estructura.csv`` (``liga, temporada, fase, grupo, vueltas, club, evidencia``), sembrado con la estructura oficial de Wikipedia.
El calendario (los clubes que se enfrentan entre sí) solo sirve de contraste: nunca decide.

* Un grupo de 3 o más clubes es una ``tabla``; uno de 2 es una ``serie`` (ida y vuelta, o partido único).
* Un club solo puede estar en un grupo ``tabla`` por fase, pero sí en varias series (cuartos, semifinal y final).
* Una ``evidencia`` que empieza por «sin verificar» marca una fila sembrada desde un resumen: el modo estricto del constructor la rechaza.
* ``competiciones_partidos.csv`` mueve un partido a otra fase y grupo cuando dechalaca lo etiquetó mal, lo pasa a otra liga o temporada si lo archivó
  en la competición equivocada (``accion=mover`` con ``liga_destino``) o lo excluye si no es de ninguna (``accion=excluir``); ver ``load_match_actions``.

Los cargadores no fallan si el archivo no existe (devuelven vacío) y leen ``utf-8-sig``, como el resto de CSV de apoyo.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Iterable

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import canonical_club, fold, load_club_aliases

from .competitions_schema import LIGA_NAMES, LIGAS, PHASE_NAMES

UNVERIFIED = "sin verificar"
ADJUSTMENT_COLUMNS = ["liga", "season", "phase", "group_key", "club", "pj", "pg", "pe", "pp", "gf", "gc", "puntos", "motivo", "fuente"]
_COUNTERS = ("pj", "pg", "pe", "pp", "gf", "gc", "puntos")


_MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def spanish_date(iso: object) -> str:
    """`2025-10-12` -> `12 oct 2025`; lo que no sea una fecha ISO (o falte) -> `sin fecha`."""
    parts = str(iso or "").split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts) and 1 <= int(parts[1]) <= 12:
        return f"{int(parts[2])} {_MONTHS[int(parts[1]) - 1]} {parts[0]}"
    return "sin fecha"


def where(liga: object, season: object, phase: str | None = None, group: str | None = None) -> str:
    """`Liga 2 2025, Play-offs, «Cuartos 3»`: dónde ocurre un aviso, en palabras y no con identificadores internos."""
    parts = [f"{LIGA_NAMES.get(str(liga), liga)} {season}"]
    if phase:
        parts.append(PHASE_NAMES.get(phase, phase.replace("-", " ")))
    if group:
        parts.append(f"«{group}»")
    return ", ".join(parts)


def slugify(text: object) -> str:
    """Nombre plegado con guiones: `Épsilon FC` -> `epsilon-fc`. Sirve de clave de club y de grupo."""
    return fold(text).replace(" ", "-")


@dataclass(frozen=True)
class Group:
    liga: str                      # slug público: `liga-2`
    season: int
    phase: str                     # fase del bundle (por defecto, la de dechalaca)
    name: str                      # nombre visible: `Grupo 1`, `Campeonato A`, `Final`
    legs: int                      # 1 = una rueda o partido único; 2 = ida y vuelta
    clubs: tuple[str, ...]         # nombres de club ya resueltos con la tabla de alias
    unverified: int = 0            # filas cuya evidencia empieza por «sin verificar»

    @property
    def key(self) -> str:
        return slugify(self.name)

    @property
    def kind(self) -> str:
        return "tabla" if len(self.clubs) >= 3 else "serie"

    @property
    def club_keys(self) -> frozenset[str]:
        return frozenset(slugify(club) for club in self.clubs)

    @property
    def n_expected(self) -> int:
        """Partidos que prevé el formato: todas las parejas por las vueltas, o las vueltas de la serie."""
        n = len(self.clubs)
        return n * (n - 1) // 2 * self.legs if self.kind == "tabla" else self.legs


@dataclass(frozen=True)
class Structure:
    groups: tuple[Group, ...]
    errors: tuple[str, ...]


@dataclass(frozen=True)
class GapRule:
    liga: str
    season: int
    tipo: str            # `pareja` (por club, rival, fase o grupo) o `partido` (por match_key)
    phase: str
    group_key: str
    club: str
    rival: str
    match_key: str
    category: str
    reason: str
    evidence: str


@dataclass(frozen=True)
class Assignment:
    matches: pd.DataFrame   # los partidos con `phase` y `group_key` (nulos si no se pudo asignar)
    errors: tuple[str, ...]


def _rows(path: Path | None) -> list[dict]:
    if path is None or not Path(path).exists():
        return []
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _aliases(alias_path: Path | None, liga: str, cache: dict[str, dict[str, str]]) -> dict[str, str]:
    if liga not in cache:
        cache[liga] = load_club_aliases(alias_path, LIGAS[liga]) if liga in LIGAS else {}
    return cache[liga]


def _club(name: str, liga: str, alias_path: Path | None, cache: dict[str, dict[str, str]]) -> str:
    name = (name or "").strip()
    return str(canonical_club(name, _aliases(alias_path, liga, cache))) if name else ""


def load_structure(path: Path | None, alias_path: Path | None = None) -> Structure:
    """Los grupos de `competiciones_estructura.csv` y los errores del propio archivo (el constructor se detiene si hay alguno)."""
    errors: list[str] = []
    cache: dict[str, dict[str, str]] = {}
    grouped: dict[tuple[str, int, str, str], dict] = {}
    for row in _rows(path):
        liga, name = row["liga"].strip(), row["grupo"].strip()
        label = where(liga, row["temporada"], row["fase"].strip(), name)
        if liga not in LIGAS:
            errors.append(f"{label}: liga desconocida")
            continue
        try:
            season, legs = int(row["temporada"]), int(row["vueltas"])
        except ValueError:
            errors.append(f"{label}: temporada o vueltas no son enteros ({row['temporada']!r}, {row['vueltas']!r})")
            continue
        group = grouped.setdefault((liga, season, row["fase"].strip(), name), {"legs": set(), "clubs": [], "unverified": 0})
        group["legs"].add(legs)
        club = _club(row["club"], liga, alias_path, cache)
        if slugify(club) in {slugify(c) for c in group["clubs"]}:
            errors.append(f"{label}: club repetido en el grupo ({club})")
            continue
        group["clubs"].append(club)
        group["unverified"] += int((row.get("evidencia") or "").strip().casefold().startswith(UNVERIFIED))
    groups: list[Group] = []
    for (liga, season, phase, name), data in grouped.items():
        label = where(liga, season, phase, name)
        if len(data["legs"]) > 1:
            errors.append(f"{label}: vueltas inconsistentes en el grupo ({sorted(data['legs'])})")
        if not data["legs"] <= {1, 2}:
            errors.append(f"{label}: las vueltas son 1 o 2 ({sorted(data['legs'])})")
        if len(data["clubs"]) < 2:
            errors.append(f"{label}: un grupo necesita al menos dos clubes")
            continue
        groups.append(Group(liga, season, phase, name, min(data["legs"]), tuple(data["clubs"]), data["unverified"]))
    in_tables: dict[tuple[str, int, str, str], list[str]] = {}
    for group in groups:
        if group.kind == "tabla":
            for club in group.clubs:
                in_tables.setdefault((group.liga, group.season, group.phase, slugify(club)), []).append(group.name)
    for (liga, season, phase, club_key), names in in_tables.items():
        if len(names) > 1:
            club = next(c for g in groups for c in g.clubs if slugify(c) == club_key)
            errors.append(f"{where(liga, season, phase)}: {club} está en más de un grupo de tabla ({', '.join(names)})")
    return Structure(tuple(groups), tuple(errors))


@dataclass(frozen=True)
class MatchAction:
    """Una fila de `competiciones_partidos.csv`: mover un partido (de grupo, o de una liga a otra) o excluirlo del bundle."""
    liga: str            # liga y temporada en que el origen archivó el partido
    season: int
    match_key: str
    action: str          # `mover` o `excluir`
    dest_liga: str       # destino de `mover`; igual al origen si no se indica
    dest_season: int
    phase: str           # fase y grupo destino de `mover` (vacíos: asignación automática)
    group_key: str
    evidence: str
    date: str = ""       # solo `agregar`: el partido que la fuente no trae (fecha ISO, clubes y marcador)
    home: str = ""
    away: str = ""
    home_goals: int | None = None
    away_goals: int | None = None
    walkover: bool = False   # solo `agregar`: el 3-0 administrativo de un partido que no se jugó (no es un hueco: no hay hoja que esperar)


ACTIONS = ("mover", "excluir", "agregar", "fechar")


def load_match_actions(path: Path | None) -> tuple[list[MatchAction], list[str]]:
    """Las acciones de `competiciones_partidos.csv` y los errores del propio archivo.

    Columnas: `liga, temporada, match_key, fase, grupo, accion, liga_destino, temporada_destino, evidencia`. Las tres del medio son opcionales:
    * `accion` vacía o `mover`: el partido va a `fase` y `grupo`. Sin `liga_destino`/`temporada_destino` se queda en su liga y temporada (partido mal etiquetado);
      con ellas pasa a otra liga o temporada (la fuente lo archivó en la competición equivocada). Con `fase` y `grupo` vacíos se asigna solo.
    * `accion=excluir`: el partido no es de ninguna competición del bundle (se descarta con todo lo suyo: goles, alineaciones y tarjetas). Exige `evidencia`.
    * `accion=fechar`: un partido que la fuente trae SIN fecha (su `match_key` empieza por `|`): se le pone la `fecha` (AAAA-MM-DD) y la clave pasa a `fecha|local|visitante`. Exige `match_key`, `fecha` y
      `evidencia`; no cambia el marcador ni pisa una fecha que ya tiene. Una regla de huecos de ese partido debe usar la clave nueva.
    * `accion=agregar`: un partido jugado que la fuente no trae. Columnas extra `fecha` (AAAA-MM-DD), `local`, `visitante`, `goles_local`, `goles_visitante` y, opcional, `walkover`
      (`si` / `1` / `true`: el partido no se jugó y el marcador es un W.O.; sin la columna o vacía, es un partido jugado); exige
      `evidencia`, `fase` y `grupo`. El `match_key` se deriva (`fecha|local|visitante` plegados) y puede dejarse vacío. Entra sin ficha: sin alineaciones ni goles.
    """
    actions: list[MatchAction] = []
    errors: list[str] = []
    for r in _rows(path):
        liga, key = r["liga"].strip(), r["match_key"].strip()
        label = f"acción sobre el partido {key} de {liga} {r['temporada']}"
        action = (r.get("accion") or "mover").strip().casefold() or "mover"
        dest_liga = (r.get("liga_destino") or "").strip() or liga
        dest_text = (r.get("temporada_destino") or "").strip() or r["temporada"]
        try:
            season, dest_season = int(r["temporada"]), int(dest_text)
        except ValueError:
            errors.append(f"{label}: la temporada no es un entero ({r['temporada']!r}, {dest_text!r})")
            continue
        if action not in ACTIONS:
            errors.append(f"{label}: acción desconocida ({action!r}; usar {', '.join(ACTIONS)})")
        elif liga not in LIGAS or dest_liga not in LIGAS:
            errors.append(f"{label}: liga desconocida ({liga!r} o {dest_liga!r})")
        elif action == "excluir" and not (r.get("evidencia") or "").strip():
            errors.append(f"{label}: excluir exige evidencia (el motivo en texto)")
        elif action == "fechar":
            day = (r.get("fecha") or "").strip()
            try:
                date.fromisoformat(day)
            except ValueError:
                errors.append(f"{label}: fechar exige una fecha AAAA-MM-DD")
                continue
            if not (key and (r.get("evidencia") or "").strip()):
                errors.append(f"{label}: fechar exige el match_key del partido y la evidencia")
                continue
            actions.append(MatchAction(liga, season, key, action, dest_liga, dest_season, "", "", (r.get("evidencia") or "").strip(), day))
        elif action == "agregar":
            home, away, day = (r.get("local") or "").strip(), (r.get("visitante") or "").strip(), (r.get("fecha") or "").strip()
            try:
                goals = int(r.get("goles_local") or ""), int(r.get("goles_visitante") or "")
                date.fromisoformat(day)
            except ValueError:
                errors.append(f"{label}: agregar exige fecha AAAA-MM-DD y los dos marcadores enteros")
                continue
            if not (home and away and (r.get("evidencia") or "").strip() and r["fase"].strip() and r["grupo"].strip()):
                errors.append(f"{label}: agregar exige local, visitante, fase, grupo y evidencia")
                continue
            key = key or f"{day}|{fold(home)}|{fold(away)}"
            walkover = (r.get("walkover") or "").strip().casefold() in ("si", "sí", "1", "true", "verdadero")
            actions.append(MatchAction(liga, season, key, action, dest_liga, dest_season, r["fase"].strip(), slugify(r["grupo"]), (r.get("evidencia") or "").strip(), day, home, away, *goals, walkover=walkover))
        else:
            actions.append(MatchAction(liga, season, key, action, dest_liga, dest_season, r["fase"].strip(), slugify(r["grupo"]) if r["grupo"].strip() else "", (r.get("evidencia") or "").strip()))
    return actions, errors


def load_match_exceptions(path: Path | None) -> dict[tuple[str, int, str], tuple[str, str]]:
    """`{(liga, temporada, match_key): (fase, group_key)}` de las filas `mover` con fase y grupo. La clave lleva la liga y la temporada DESTINO,
    que es donde `assign_groups` busca el partido una vez movido."""
    return {(a.dest_liga, a.dest_season, a.match_key): (a.phase, a.group_key) for a in load_match_actions(path)[0] if a.action in ("mover", "agregar") and a.phase and a.group_key}


def load_adjustments(path: Path | None, alias_path: Path | None = None) -> pd.DataFrame:
    """Los ajustes de tabla (bonificaciones y descuentos de puntos) de `competiciones_ajustes_tabla.csv`, con el club ya resuelto."""
    cache: dict[str, dict[str, str]] = {}
    rows = []
    for r in _rows(path):
        liga = r["liga"].strip()
        rows.append({
            "liga": liga, "season": int(r["temporada"]), "phase": r["fase"].strip(), "group_key": slugify(r["grupo"]), "club": _club(r["club"], liga, alias_path, cache),
            **{counter: int(r[counter] or 0) for counter in _COUNTERS}, "motivo": r["motivo"].strip(), "fuente": r["fuente"].strip(),
        })
    return pd.DataFrame(rows, columns=ADJUSTMENT_COLUMNS)


def load_gap_rules(path: Path | None, alias_path: Path | None = None) -> list[GapRule]:
    """Los motivos de los huecos de `competiciones_huecos.csv`."""
    cache: dict[str, dict[str, str]] = {}
    rules = []
    for r in _rows(path):
        liga = r["liga"].strip()
        rules.append(GapRule(
            liga, int(r["temporada"]), r["tipo"].strip(), r["fase"].strip(), slugify(r["grupo"]) if r["grupo"].strip() else "",
            _club(r["club"], liga, alias_path, cache), _club(r["rival"], liga, alias_path, cache), r["match_key"].strip(),
            r["categoria"].strip(), r["motivo"].strip(), r["evidencia"].strip(),
        ))
    return rules


def assign_groups(matches: pd.DataFrame, groups: Iterable[Group], exceptions: dict[tuple[str, int, str], tuple[str, str]]) -> Assignment:
    """`phase` y `group_key` de cada partido (columnas `liga, season, fase, match_key, local, visitante`).

    Primero manda `competiciones_partidos.csv`; si no, el único grupo de la fase del partido que contiene a los dos clubes. Cero candidatos es «fuera de grupo»
    (y «club sin asignar» si un club no está en ningún grupo de esa fase); varios, «ambiguo»."""
    by_phase: dict[tuple[str, int, str], list[Group]] = {}
    by_key: dict[tuple[str, int, str, str], Group] = {}
    for group in groups:
        by_phase.setdefault((group.liga, group.season, group.phase), []).append(group)
        by_key[(group.liga, group.season, group.phase, group.key)] = group
    errors: list[str] = []
    phases: list[str | None] = []
    keys: list[str | None] = []
    for row in matches.itertuples():
        home, away = slugify(row.local), slugify(row.visitante)
        who = f"{where(row.liga, row.season, row.fase)}: partido {row.local} – {row.visitante}, {spanish_date(str(row.match_key).split('|')[0])}"
        target = exceptions.get((row.liga, row.season, row.match_key))
        if target is not None:
            group = by_key.get((row.liga, row.season, *target))
            if group is None:
                errors.append(f"{who}: la excepción del CSV de partidos apunta a un grupo que no existe ({PHASE_NAMES.get(target[0], target[0])}, «{target[1]}»)")
            elif not {home, away} <= group.club_keys:
                errors.append(f"{who}: la excepción del CSV de partidos apunta a un grupo que no contiene a los dos clubes ({PHASE_NAMES.get(target[0], target[0])}, «{target[1]}»)")
            else:
                phases.append(group.phase)
                keys.append(group.key)
                continue
        else:
            candidates = [g for g in by_phase.get((row.liga, row.season, row.fase), []) if {home, away} <= g.club_keys]
            if len(candidates) == 1:
                phases.append(candidates[0].phase)
                keys.append(candidates[0].key)
                continue
            if len(candidates) > 1:
                errors.append(f"{who}: ambiguo, cabe en {', '.join(g.name for g in candidates)}; indicar el grupo en el CSV de partidos")
            else:
                errors.append(f"{who}: partido fuera de su grupo (ningún grupo de la fase tiene a los dos clubes)")
                known = set().union(*(g.club_keys for g in by_phase.get((row.liga, row.season, row.fase), [])), set())
                errors.extend(f"{where(row.liga, row.season, row.fase)}: club sin asignar a ningún grupo ({club})" for club, key in ((row.local, home), (row.visitante, away)) if key not in known)
        phases.append(None)
        keys.append(None)
    out = matches.copy()
    out["phase"], out["group_key"] = pd.Series(phases, index=out.index, dtype="object"), pd.Series(keys, index=out.index, dtype="object")
    return Assignment(out, tuple(dict.fromkeys(errors)))


def infer_components(pairs: Iterable[tuple[str, str]]) -> list[frozenset[str]]:
    """Los grupos de clubes que se enfrentan entre sí (componentes conexos del calendario), del más grande al más chico."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in pairs:
        parent[find(a)] = find(b)
    components: dict[str, set[str]] = {}
    for club in list(parent):
        components.setdefault(find(club), set()).add(club)
    return sorted((frozenset(c) for c in components.values()), key=lambda c: (-len(c), sorted(c)))


def contrast(groups: Iterable[Group], assigned: pd.DataFrame) -> list[str]:
    """Avisos al contrastar los grupos del CSV con el calendario ya asignado: un grupo que el calendario parte en componentes sin cruces entre sí (puede ser
    más de un grupo) y un club del grupo sin partidos. No se aplica a las fases con series: sus clubes se repiten en varias."""
    groups = list(groups)
    series_phases = {(g.liga, g.season, g.phase) for g in groups if g.kind == "serie"}
    warnings: list[str] = []
    played = assigned.dropna(subset=["group_key"])
    for group in groups:
        if (group.liga, group.season, group.phase) in series_phases:
            continue
        mine = played[(played["liga"] == group.liga) & (played["season"] == group.season) & (played["phase"] == group.phase) & (played["group_key"] == group.key)]
        label = f"{group.liga} {group.season} {group.phase} «{group.name}»"
        components = infer_components(zip(map(slugify, mine["local"]), map(slugify, mine["visitante"])))
        if len(components) > 1:
            shown = " | ".join("{" + ", ".join(sorted(c)) + "}" for c in components)
            warnings.append(f"{label}: el calendario lo parte en {len(components)} grupos de clubes que no se enfrentan entre sí ({shown})")
        seen = set().union(*components, set())
        warnings.extend(f"{label}: {club} sin partidos" for club in group.clubs if slugify(club) not in seen)
    return warnings
