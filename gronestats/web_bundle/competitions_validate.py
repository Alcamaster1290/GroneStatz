"""Comprobación de un release del bundle de competiciones contra el esquema 1.x y contra sí mismo.

Dos clases de comprobación (``Report.errors`` y ``Report.warnings``):

* Estructurales (siempre errores): manifest y versión mayor, tablas, columnas, claves únicas, unicidad de ``slug`` y ``match_key``, referencias entre
  tablas, coherencia de ``n_clubs`` y ``n_matches``, ``standings``, parejas repetidas más veces de las que prevé el formato y los ids de jugador (``player_ids``: ``player_id`` entero
  positivo, ``confidence`` ``alta`` o ``media`` y una alineación en ``lineups`` para cada fila).
* De contenido (error en modo estricto, aviso en ``--draft``): goles por club contra el marcador, nota entre 0 y 20, minuto de entrada anterior al de salida,
  tanda de penales (``home_pens``, ``away_pens``) de un solo lado, negativa o empatada, huecos ``sin_explicar`` y filas de estructura o ajustes ``sin verificar``.

No se reutiliza ``validate.py`` (Liga 1 no se toca).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

from .competitions_schema import COMPETITION_TABLES, COMPETITIONS_SCHEMA_VERSION, PLAYER_ID_CONFIDENCES
from .match_notes import override_problems
from .schema import major

GROUP = ["liga", "season", "phase", "group_key"]
CHILDREN = ("goals", "lineups", "cards", "coach_matches")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _outside(left: pd.DataFrame, right: pd.DataFrame, columns: list[str], right_columns: list[str] | None = None) -> pd.DataFrame:
    """Filas de `left` cuya combinación de `columns` no existe en `right`."""
    right_columns = right_columns or columns
    keys = right[right_columns].drop_duplicates().rename(columns=dict(zip(right_columns, columns)))
    merged = left.merge(keys.assign(_found=True), on=columns, how="left")
    return merged[merged["_found"].isna()]


def _structure(path: Path, report: Report) -> dict[str, pd.DataFrame] | None:
    manifest_path = path / "manifest.json"
    if not manifest_path.exists():
        report.errors.append("manifest.json: no existe")
    else:
        version = json.loads(manifest_path.read_text(encoding="utf-8")).get("schema_version")
        if version is None or major(version) != major(COMPETITIONS_SCHEMA_VERSION):
            report.errors.append(f"manifest.json: schema_version {version!r} incompatible con {COMPETITIONS_SCHEMA_VERSION} (otra versión mayor)")
    frames: dict[str, pd.DataFrame] = {}
    for name, spec in COMPETITION_TABLES.items():
        file = path / f"{name}.parquet"
        if not file.exists():
            report.errors.append(f"{name}: falta la tabla")
            continue
        missing = [column for column in spec.columns if column not in set(pq.read_schema(file).names)]
        if missing:
            report.errors.append(f"{name}: faltan columnas {missing}")
            continue
        frame = pd.read_parquet(file)
        frames[name] = frame
        if spec.key:
            repeated = int(frame[list(spec.key)].duplicated().sum())
            if repeated:
                report.errors.append(f"{name}: {repeated} filas repiten la clave {list(spec.key)}")
    return frames if len(frames) == len(COMPETITION_TABLES) else None


def _references(t: dict[str, pd.DataFrame], errors: list[str]) -> None:
    matches, groups, phases, competitions, group_teams, teams = (t[n] for n in ("matches", "groups", "phases", "competitions", "group_teams", "teams"))
    for columns, label in ((["liga", "season", "slug"], "slug"), (["liga", "season", "match_key"], "match_key")):
        repeated = int(matches[columns].duplicated().sum())
        if repeated:
            errors.append(f"matches: {repeated} {label} repetido en (liga, temporada)")
    same = int((matches["home_key"] == matches["away_key"]).sum())
    if same:
        errors.append(f"matches: {same} partidos con local y visitante iguales")
    if len(_outside(matches, groups, GROUP)):
        errors.append(f"matches: {len(_outside(matches, groups, GROUP))} partidos en un grupo que no existe")
    if len(_outside(groups, phases, GROUP[:3])):
        errors.append(f"groups: {len(_outside(groups, phases, GROUP[:3]))} grupos de una fase que no existe")
    if len(_outside(phases, competitions, ["liga", "season"])):
        errors.append(f"phases: {len(_outside(phases, competitions, ['liga', 'season']))} fases de una competición que no existe")
    if len(_outside(group_teams, groups, GROUP)):
        errors.append(f"group_teams: {len(_outside(group_teams, groups, GROUP))} filas de un grupo que no existe")
    unknown = sorted(set(group_teams["club_key"]) - set(teams["club_key"]))
    if unknown:
        errors.append(f"group_teams: clubes sin ficha en teams: {unknown}")
    unknown = sorted((set(matches["home_key"]) | set(matches["away_key"])) - set(teams["club_key"]))
    if unknown:
        errors.append(f"matches: clubes sin ficha en teams: {unknown}")
    for side in ("home_key", "away_key"):
        stray = _outside(matches, group_teams, GROUP + [side], GROUP + ["club_key"])
        # el partido ya señalado por estar fuera de grupo no se repite aquí
        stray = stray[stray[GROUP].apply(tuple, axis=1).isin(set(map(tuple, groups[GROUP].to_numpy())))] if len(stray) else stray
        if len(stray):
            errors.append(f"matches: {len(stray)} partidos cuyo {'local' if side == 'home_key' else 'visitante'} no es de su grupo")
    ids = matches[["match_id", "home_key", "away_key"]]
    for name in CHILDREN:
        child = t[name]
        if len(_outside(child, matches, ["match_id"])):
            errors.append(f"{name}: {len(_outside(child, matches, ['match_id']))} filas de un partido que no existe")
        joined = child.merge(ids, on="match_id", how="inner")
        stray = joined[(joined["club_key"] != joined["home_key"]) & (joined["club_key"] != joined["away_key"])]
        if len(stray):
            errors.append(f"{name}: {len(stray)} filas de un club que no juega ese partido")
    if len(_outside(t["coach_matches"], t["coaches"], ["coach_key"])):
        errors.append(f"coach_matches: {len(_outside(t['coach_matches'], t['coaches'], ['coach_key']))} filas con un técnico que no existe")
    gaps = t["known_gaps"].dropna(subset=["match_id"])
    if len(_outside(gaps, matches, ["match_id"])):
        errors.append(f"known_gaps: {len(_outside(gaps, matches, ['match_id']))} filas de un partido que no existe")


def _list_places(lineups: pd.DataFrame, errors: list[str]) -> None:
    """``lineups.seq`` (esquema 1.6.0) es el lugar de cada jugador en la lista de su club en la ficha: no nulo, un entero no negativo y único por (partido, club). Un hueco es válido: es una fila repetida
    que ``dedupe_lineups`` quitó. De esto depende el XI estimado (``xi_estimate``): con un ``seq`` repetido o nulo se dibujaría mal o no se dibujaría; es un fallo del constructor, nunca un hueco de datos."""
    seq = pd.to_numeric(lineups["seq"], errors="coerce")
    missing = int(seq.isna().sum())
    if missing:
        errors.append(f"lineups: {missing} filas sin `seq` (el lugar del jugador en la lista de su club en la ficha)")
    known = seq.dropna()
    fractional = int((known % 1 != 0).sum())
    if fractional:
        errors.append(f"lineups: {fractional} filas con `seq` que no es un entero")
    negative = int((known < 0).sum())
    if negative:
        errors.append(f"lineups: {negative} filas con `seq` negativo")
    repeated = int(lineups.loc[known.index, ["match_id", "club_key"]].assign(seq=known).duplicated().sum())
    if repeated:
        errors.append(f"lineups: {repeated} filas repiten su `seq` dentro del mismo club y partido")


def _player_ids(t: dict[str, pd.DataFrame], errors: list[str]) -> None:
    """``player_ids`` (esquema 1.7.0), cada fila con su alineación y un id y una confianza válidos. La clave única la comprueba ``_structure`` con las demás tablas.

    Son errores siempre: el constructor deja fuera las filas sin alineación (``build_player_ids``) y rechaza el resto desde el CSV (``load_player_ids``), así que una fila así en un release
    es un fallo del constructor o un archivo escrito a mano, no un hueco de datos. «Alineación» es una fila de ``lineups`` de esa liga, temporada, club y jugador, jugara o no."""
    ids = t["player_ids"]
    if ids.empty:
        return
    player_id = pd.to_numeric(ids["player_id"], errors="coerce")
    missing = int(player_id.isna().sum())
    if missing:
        errors.append(f"player_ids: {missing} filas sin `player_id` (el id del jugador)")
    known = player_id.dropna()
    fractional = int((known % 1 != 0).sum())
    if fractional:
        errors.append(f"player_ids: {fractional} filas con `player_id` que no es un entero")
    not_positive = int((known <= 0).sum())
    if not_positive:
        errors.append(f"player_ids: {not_positive} filas con `player_id` que no es positivo")
    unknown = int((~ids["confidence"].isin(PLAYER_ID_CONFIDENCES)).sum())
    if unknown:
        errors.append(f"player_ids: {unknown} filas con `confidence` fuera de {{{', '.join(PLAYER_ID_CONFIDENCES)}}}")
    key = ["liga", "season", "club_key", "player_key"]
    owner = t["lineups"][["match_id", "club_key", "player_key"]].merge(t["matches"][["match_id", "liga", "season"]], on="match_id")[key].drop_duplicates()
    stray = len(_outside(ids, owner, key))
    if stray:
        errors.append(f"player_ids: {stray} filas sin alineación en lineups (liga, temporada, club y jugador)")


def _coherence(t: dict[str, pd.DataFrame], errors: list[str]) -> None:
    groups, group_teams, matches, standings = t["groups"], t["group_teams"], t["matches"], t["standings"]
    _list_places(t["lineups"], errors)
    _player_ids(t, errors)
    clubs = group_teams.groupby(GROUP).size().rename("clubs")
    played = matches.groupby(GROUP).size().rename("played")
    joined = groups.join(clubs, on=GROUP).join(played, on=GROUP).fillna({"clubs": 0, "played": 0})
    bad = joined[joined["n_clubs"] != joined["clubs"]]
    if len(bad):
        errors.append(f"groups: n_clubs no coincide con group_teams en {len(bad)} grupos")
    bad = joined[joined["n_matches"] != joined["played"]]
    if len(bad):
        errors.append(f"groups: n_matches no coincide con matches en {len(bad)} grupos")
    kinds = groups[GROUP + ["kind", "legs"]]
    tables = kinds[kinds["kind"] == "tabla"]
    expected = group_teams.merge(tables[GROUP], on=GROUP)[GROUP + ["club_key"]]
    in_series = standings.merge(kinds[kinds["kind"] != "tabla"][GROUP], on=GROUP)
    if len(in_series):
        errors.append(f"standings: {len(in_series)} filas de grupos serie")
    own = standings.merge(tables[GROUP], on=GROUP)
    if len(_outside(expected, own, GROUP + ["club_key"])):
        errors.append(f"standings: faltan {len(_outside(expected, own, GROUP + ['club_key']))} clubes de grupos de tabla")
    if len(_outside(own, expected, GROUP + ["club_key"])):
        errors.append(f"standings: {len(_outside(own, expected, GROUP + ['club_key']))} filas de clubes que no están en el grupo")
    with_legs = matches.merge(kinds[GROUP + ["legs"]], on=GROUP)
    if len(with_legs):
        ordered = with_legs["legs"] == 2
        pair = with_legs.assign(
            first=with_legs["home_key"].where(ordered, with_legs[["home_key", "away_key"]].min(axis=1)), second=with_legs["away_key"].where(ordered, with_legs[["home_key", "away_key"]].max(axis=1)),
        )
        repeated = int((pair.groupby(GROUP + ["first", "second"]).size() > 1).sum())
        if repeated:
            errors.append(f"matches: {repeated} pareja repetida más veces de las que prevé el formato (un duplicado no es un hueco)")


def _content(t: dict[str, pd.DataFrame], manifest: dict, out: list[str]) -> None:
    matches, goals, lineups = t["matches"], t["goals"], t["lineups"]
    # Un partido cuyo error de calidad ya está EXPLICADO en known_gaps (no `sin_explicar`) es un defecto conocido de la hoja de origen: no bloquea el modo estricto por sus goles ni por sus minutos.
    gaps = t["known_gaps"]
    known = gaps[(gaps["kind"] == "error_calidad") & (gaps["category"] != "sin_explicar") & gaps["match_id"].notna()]
    excused = set(known["match_id"].astype("int64"))
    sheet = matches[matches["has_sheet"].astype(bool) & ~matches["walkover"].astype(bool) & matches["home_score"].notna() & matches["away_score"].notna() & ~matches["match_id"].isin(excused)]
    count = goals.groupby(["match_id", "club_key"]).size()
    home = sheet.apply(lambda r: int(count.get((r["match_id"], r["home_key"]), 0)) != int(r["home_score"]), axis=1) if len(sheet) else pd.Series(dtype=bool)
    away = sheet.apply(lambda r: int(count.get((r["match_id"], r["away_key"]), 0)) != int(r["away_score"]), axis=1) if len(sheet) else pd.Series(dtype=bool)
    wrong = int((home | away).sum()) if len(sheet) else 0
    if wrong:
        out.append(f"{wrong} partidos con hoja tienen goles por club distintos del marcador")
    rating = lineups["rating"].dropna()
    outside = int(((rating < 0) | (rating > 20)).sum())
    if outside:
        out.append(f"{outside} notas fuera de la escala 0-20 de DeChalaca")
    both = lineups[~lineups["match_id"].isin(excused)].dropna(subset=["minute_in", "minute_out"])
    inverted = int((both["minute_in"] > both["minute_out"]).sum())
    if inverted:
        out.append(f"{inverted} alineaciones con el minuto de entrada posterior al de salida")
    # La tanda de penales va de a pares (los dos lados con dato o los dos nulos), sin negativos y sin empate: una tanda siempre tiene ganador. Cada regla cuenta por partido.
    home, away = matches["home_pens"], matches["away_pens"]
    half = int((home.isna() != away.isna()).sum())
    if half:
        out.append(f"{half} partidos con la tanda de penales de un solo lado (home_pens y away_pens van juntos o ambos nulos)")
    negative = int(((home < 0) | (away < 0)).sum())
    if negative:
        out.append(f"{negative} partidos con penales negativos")
    tied = int((home == away).fillna(False).sum())
    if tied:
        out.append(f"{tied} partidos con la tanda de penales empatada")
    out.extend(override_problems(matches))   # el resultado oficial de un partido: las cuatro columnas juntas, sin negativos y distintas entre sí
    unexplained = int((t["known_gaps"]["category"] == "sin_explicar").sum())
    if unexplained:
        out.append(f"{unexplained} partidos o errores de calidad sin explicar (falta su motivo en el CSV de huecos)")
    unverified = manifest.get("unverified") or {}
    if unverified.get("structure"):
        out.append(f"{unverified['structure']} filas de la estructura de grupos sin verificar")
    if unverified.get("adjustments"):
        out.append(f"{unverified['adjustments']} filas de ajustes de tabla sin verificar")


def check_competitions(path: Path, *, strict: bool = True) -> Report:
    """Errores y avisos de un release. En modo estricto lo de contenido es error; con `strict=False` (borrador) es aviso."""
    path = Path(path)
    report = Report()
    frames = _structure(path, report)
    if frames is None:
        return report
    _references(frames, report.errors)
    _coherence(frames, report.errors)
    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    _content(frames, manifest, report.errors if strict else report.warnings)
    return report


def validate_competitions(path: Path, *, strict: bool = True) -> list[str]:
    """Solo los errores (lista vacía si el release cumple)."""
    return check_competitions(path, strict=strict).errors
