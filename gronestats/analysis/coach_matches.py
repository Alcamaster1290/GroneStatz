"""Tabla ``coach_matches`` de Liga 1: el entrenador de cada equipo en cada partido del release, desde las fichas curadas de DeChalaca.

Existe para contestar «¿con qué entrenador jugó el equipo X?» sin cruzar fichas a mano. Liga 2 y 3 ya la publican con ``(match_id, club_key, coach_key)``;
aquí el club es ``team_id`` (la clave de Liga 1) y se añade el nombre que se muestra y cómo se cruzó.

Reglas:
- El cruce ficha → partido es el de siempre (``scrapers.dechalaca.mapping.match_to_bundle``: local, visitante y fecha ±1 día) y la tabla final la arma ``manager_table``
  (descarta técnicos vacíos y la segunda ficha de un mismo partido). Solo se añade una segunda pasada para fichas cuya fecha quedó corrida (la de la programación
  original): mismo local y visitante a ``RESCHEDULE_DAYS`` días o menos, entre los partidos que no cruzaron, y **con el mismo marcador** (``match_rule = fecha_corrida``);
  y una tercera para fichas con la fecha errada o sin fecha: misma pareja, marcador y torneo, con un único candidato libre (``match_rule = pareja_marcador``).
- Las variantes ortográficas del entrenador se unen con ``COACH_ALIASES`` (clave de persona → clave canónica), revisadas a mano: solo erratas evidentes del mismo
  técnico en el mismo club. Dos personas distintas con apellido común (Ángel y Franco Comizzo) no se unen.
- Un partido jugado sin entrenador cruzado no se rellena nunca: va a ``known_gaps`` con su motivo. Las fichas que no encuentran partido también se declaran.
"""

from __future__ import annotations

from typing import Mapping

import pandas as pd

from gronestats.analysis.match_status import is_administrative, is_annulled
from gronestats.scrapers.dechalaca.mapping import bundle_aliases, manager_table, match_to_bundle, norm_team
from gronestats.scrapers.dechalaca.normalize import display_name, person_key

COACH_MATCH_COLUMNS = ("season", "match_id", "team_id", "coach_key", "coach_name", "match_rule", "source_slug")
COACH_GAP_COLUMNS = ("season", "kind", "scope", "reason", "source")
COACHES_COLUMNS = ("coach_key", "name")
GAP_KIND = "coach"
RESCHEDULE_DAYS = 7  # una ficha con la fecha de la programación original: el partido se jugó hasta una semana después
SOURCE = "DeChalaca: fichas curadas ({season}/dechalaca/curated/matches.parquet)"

# Clave de persona (``person_key``) de la variante → clave canónica. Revisadas a mano con club, temporada y fechas de cada grafía (2020-2026).
COACH_ALIASES: dict[str, str] = {
    "fosatti jorge": "fossati jorge",  # Universitario 2023
    "fossatti jorge": "fossati jorge",  # Universitario 2023
    "campagnucci carlos": "carlos compagnucci",  # Universitario 2022
    "gregorio perez": "elso gregorio perez",  # Universitario 2020-2021
    "angel comizzo david": "angel comizzo",  # Universitario 2020
    "abreu sabastian": "abreu sebastian",  # Vallejo 2023
    "bermudez niflin": "bermudez mifflin",  # Huancayo 2022
    "carlos ramaccioti": "carlos ramacciotti",  # Cusco 2020
    "castillo lazon rafael": "castillo rafael",  # Municipal 2023
    "del guillermo jose solar": "del jose solar",  # Vallejo 2021: José Guillermo Del Solar
    "del guillermo solar": "del jose solar",  # Vallejo 2020-2021
    "eduardo rabanal": "javier rabanal",  # Cusco 2026: una sola ficha (01/08, Cusco–UTC) entre los partidos de Javier Rabanal
    "edgar ospina": "edgard ospina",  # Ayacucho 2022
    "guilllermo salas": "guillermo salas",  # Alianza Lima 2023
    "hernan lissi": "hernan lisi",  # Cantolao 2020
    "marcos valencia": "marco valencia",  # Melgar 2020
    "mosquera robeto": "mosquera roberto",  # Cristal 2022
    "nuness tiago": "nunes tiago",  # Cristal 2023
    "revollar rony": "revollar ronny",  # Alianza Universidad 2021
    "valencia wilmer": "valencia wilmar",  # Huancayo 2021
}


def coach_key(name: object, aliases: Mapping[str, str] | None = None) -> str | None:
    """Clave canónica de un entrenador: ``person_key`` (tildes, mayúsculas y orden de palabras no importan) y luego la tabla de alias. Vacío → ``None``."""
    if name is None or (not isinstance(name, str) and pd.isna(name)):
        return None
    key = person_key(name)
    if not key:
        return None
    table = COACH_ALIASES if aliases is None else aliases
    return table.get(key, key)


def _played(matches: pd.DataFrame) -> pd.DataFrame:
    """Los partidos que piden entrenador: con marcador, no anulados y jugados (un 3-0 de escritorio no tiene técnico que buscar)."""
    status = matches["status"] if "status" in matches.columns else pd.Series(pd.NA, index=matches.index)
    keep = matches["home_score"].notna() & matches["away_score"].notna() & ~is_annulled(status) & ~is_administrative(status)
    return matches[keep]


def _score(value: object) -> int | None:
    number = pd.to_numeric(value, errors="coerce")
    return None if pd.isna(number) else int(number)


def _rescheduled(ficha: pd.DataFrame, unmatched: list[dict], bundle: pd.DataFrame, taken: set[int], aliases: dict[str, int]) -> tuple[list[dict], list[dict]]:
    """Segunda pasada: las fichas sin partido a ±1 día, contra los partidos que nadie cruzó, a ``RESCHEDULE_DAYS`` días y con el mismo marcador."""
    retry = [item for item in unmatched if str(item.get("motivo", "")).startswith("0 partidos")]
    if not retry:
        return [], unmatched
    free = bundle[~bundle["match_id"].isin(taken)]
    rows, _ = match_to_bundle(ficha[ficha["slug"].isin({item["slug"] for item in retry})], free, aliases, tolerance_days=RESCHEDULE_DAYS)
    scores = {row.slug: (_score(row.goles_local), _score(row.goles_visitante)) for row in ficha.itertuples()}
    played = {int(row.match_id): (_score(row.home_score), _score(row.away_score)) for row in free.itertuples()}
    accepted = [row for row in rows if scores.get(row["slug"]) == played.get(row["match_id"]) and None not in scores.get(row["slug"], (None,))]
    recovered = {row["slug"] for row in accepted}
    return [{**row, "match_rule": "fecha_corrida"} for row in accepted], [item for item in unmatched if item["slug"] not in recovered]


def _by_pair_and_score(ficha: pd.DataFrame, unmatched: list[dict], bundle: pd.DataFrame, taken: set[int], aliases: dict[str, int]) -> tuple[list[dict], list[dict]]:
    """Tercera pasada, para fichas con la fecha errada (mes cambiado, día y mes invertidos) o sin fecha: mismo local, visitante y marcador, y mismo torneo si la ficha
    lo dice, entre los partidos que nadie cruzó. Solo vale si hay **un único** candidato y ninguna otra ficha lo reclama; si no, sigue sin pareja."""
    retry = [item for item in unmatched if str(item.get("motivo", "")).startswith("0 partidos") or item.get("motivo") == "sin fecha"]
    if not retry:
        return [], unmatched
    free = bundle[~bundle["match_id"].isin(taken)]
    by_slug = {row["slug"]: row for row in ficha.to_dict("records")}
    claims: dict[str, int] = {}
    for item in retry:
        f = by_slug[item["slug"]]
        home, away = aliases.get(norm_team(f["local"])), aliases.get(norm_team(f["visitante"]))
        goals = (_score(f.get("goles_local")), _score(f.get("goles_visitante")))
        if home is None or away is None or None in goals:
            continue
        hits = free[(free["home_id"] == home) & (free["away_id"] == away) & (free["home_score"] == goals[0]) & (free["away_score"] == goals[1])]
        phase = str(f.get("fase") or "").strip().lower()
        if phase in ("apertura", "clausura") and "tournament" in hits.columns:
            hits = hits[hits["tournament"].astype("string").str.lower() == phase]
        if len(hits) == 1:
            claims[item["slug"]] = int(hits.iloc[0]["match_id"])
    owners = pd.Series(claims).value_counts() if claims else pd.Series(dtype=int)
    rows: list[dict] = []
    for slug, match_id in claims.items():
        if owners[match_id] > 1:
            continue
        f = by_slug[slug]
        for team, side in ((f["local"], "dt_local"), (f["visitante"], "dt_visitante")):
            rows.append({
                "match_id": match_id, "team_id": aliases[norm_team(team)], "manager": f.get(side), "manager_key": f.get(f"{side}_key"),
                "manager_display": f.get(f"{side}_display"), "slug": slug, "match_rule": "pareja_marcador",
            })
    recovered = {row["slug"] for row in rows}
    return rows, [item for item in unmatched if item["slug"] not in recovered]


def _names(rows: pd.DataFrame) -> dict[str, str]:
    """Nombre que se muestra de cada clave: el más frecuente entre las grafías de la propia clave canónica (si no hay, entre todas); empate → orden alfabético."""
    own = rows[rows["_raw_key"] == rows["coach_key"]]
    pool = pd.concat([own, rows[~rows["coach_key"].isin(set(own["coach_key"]))]])
    counts = pool.dropna(subset=["_display"]).groupby(["coach_key", "_display"]).size().reset_index(name="n")
    counts = counts.sort_values(["coach_key", "n", "_display"], ascending=[True, False, True])
    return dict(zip(counts.drop_duplicates("coach_key")["coach_key"], counts.drop_duplicates("coach_key")["_display"]))


def _ficha_gaps(season: int, items: list[dict]) -> list[dict]:
    if not items:
        return []
    listed = "; ".join(f"{item.get('local')} - {item.get('visitante')} ({item.get('fecha')}, {item.get('slug')}): {item.get('motivo')}" for item in items)
    return [{"season": season, "kind": GAP_KIND, "scope": f"{len(items)} fichas sin partido en el release: {listed}", "reason": "ficha de DeChalaca sin pareja en el release", "source": SOURCE.format(season=season)}]


def coach_matches_table(
    fichas: Mapping[int, pd.DataFrame],
    matches: pd.DataFrame,
    teams: pd.DataFrame,
    *,
    team_aliases: Mapping[str, int] | None = None,
    coach_aliases: Mapping[str, str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """``(coach_matches, known_gaps)``.

    ``fichas``: temporada → ``matches.parquet`` curado de DeChalaca (``match_uid, fecha, local, visitante, goles_local, goles_visitante, dt_local, dt_visitante``
    y, si los trae, ``dt_*_key`` y ``dt_*_display``). ``matches``: partidos del release (``season, match_id, status, home_id, away_id, home_score, away_score, date``),
    con la fase final si se quiere cubrirla. ``teams``: ``team_id, name, full_name``. ``team_aliases``: cómo escribe DeChalaca a cada club (``load_aliases``).

    ``coach_matches`` tiene una fila por equipo y partido con entrenador cruzado (``COACH_MATCH_COLUMNS``); ``known_gaps`` (``COACH_GAP_COLUMNS``) una fila por
    temporada, equipo y motivo con los partidos sin entrenador, y una por temporada con las fichas que no encontraron partido.
    """
    aliases = {**bundle_aliases(teams), **dict(team_aliases or {})}
    names = {int(row["team_id"]): row["name"] for row in teams.to_dict("records")}
    played = _played(matches)
    pieces: list[pd.DataFrame] = []
    gaps: list[dict] = []
    for season in sorted(int(s) for s in played["season"].unique()):
        bundle = played[played["season"] == season]
        ficha = fichas.get(season)
        sheeted: set[int] = set()
        if ficha is not None and len(ficha):
            ficha = ficha.rename(columns={"match_uid": "slug"})
            ficha = ficha.assign(dt_local=ficha["dt_local"].astype("object").where(ficha["dt_local"].notna(), ""), dt_visitante=ficha["dt_visitante"].astype("object").where(ficha["dt_visitante"].notna(), ""))
            rows, unmatched = match_to_bundle(ficha, bundle, aliases)
            rows = [{**row, "match_rule": "fecha"} for row in rows]
            late, unmatched = _rescheduled(ficha, unmatched, bundle, {row["match_id"] for row in rows}, aliases)
            rows += late
            guessed, unmatched = _by_pair_and_score(ficha, unmatched, bundle, {row["match_id"] for row in rows}, aliases)
            rows += guessed
            rule = {(row["match_id"], row["team_id"]): row["match_rule"] for row in rows}
            table, dropped = manager_table(rows, teams, season)
            table = table.assign(match_rule=[rule[(m, t)] for m, t in zip(table["match_id"], table["team_id"])])
            pieces.append(table)
            sheeted = {row["match_id"] for row in rows}
            unmatched += [
                {"local": names.get(item["team_id"], item["team_id"]), "visitante": f"partido {item['match_id']}", "fecha": "", "slug": item.get("slug"), "motivo": item["motivo"]}
                for item in dropped if item["motivo"] != "técnico vacío"
            ]
            gaps += _ficha_gaps(season, unmatched)
        covered = set(zip(pieces[-1]["match_id"], pieces[-1]["team_id"])) if pieces and ficha is not None and len(ficha) else set()
        missing: dict[tuple[int, str], list[str]] = {}
        for row in bundle.sort_values(["date", "match_id"]).itertuples():
            for team_id in (int(row.home_id), int(row.away_id)):
                if (int(row.match_id), team_id) in covered:
                    continue
                if ficha is None or not len(ficha):
                    reason = "sin ficha: no hay fichas curadas de DeChalaca de la temporada"
                elif int(row.match_id) in sheeted:
                    reason = "ficha sin técnico de este equipo"
                else:
                    reason = "sin ficha de DeChalaca que cruce con el partido"
                day = pd.Timestamp(row.date).date().isoformat() if pd.notna(row.date) else "sin fecha"
                missing.setdefault((team_id, reason), []).append(f"{row.match_id} ({day})")
        for (team_id, reason), listed in sorted(missing.items()):
            scope = f"{names.get(team_id, team_id)} (team_id {team_id}): {len(listed)} partidos, match_id {', '.join(listed)}"
            gaps.append({"season": season, "kind": GAP_KIND, "scope": scope, "reason": reason, "source": SOURCE.format(season=season)})
    if not pieces or all(piece.empty for piece in pieces):
        table = pd.DataFrame(columns=list(COACH_MATCH_COLUMNS))
    else:
        raw = pd.concat([piece for piece in pieces if not piece.empty], ignore_index=True)
        raw["_raw_key"] = raw["manager_key"].map(lambda key: coach_key(key, {}))
        raw["coach_key"] = raw["manager_key"].map(lambda key: coach_key(key, coach_aliases))
        raw["_display"] = [display or display_name(manager) for display, manager in zip(raw["manager_display"], raw["manager"])]
        raw["coach_name"] = raw["coach_key"].map(_names(raw))
        order = played[["season", "match_id", "date"]].drop_duplicates(["season", "match_id"])
        raw = raw.merge(order, on=["season", "match_id"], how="left").sort_values(["season", "date", "match_id", "team_id"], kind="stable")
        table = raw[list(COACH_MATCH_COLUMNS)].reset_index(drop=True)
    table = table.astype({"season": "int64", "match_id": "int64", "team_id": "int64"}) if len(table) else table
    known_gaps = pd.DataFrame(gaps, columns=list(COACH_GAP_COLUMNS))
    return table, known_gaps


def coaches_table(coach_matches: pd.DataFrame) -> pd.DataFrame:
    """La tabla ``coaches`` con el contrato de Liga 2 y 3 (``coach_key, name``): una fila por entrenador de ``coach_matches``."""
    if coach_matches.empty:
        return pd.DataFrame(columns=list(COACHES_COLUMNS))
    out = coach_matches[["coach_key", "coach_name"]].drop_duplicates("coach_key").rename(columns={"coach_name": "name"})
    return out.sort_values("coach_key").reset_index(drop=True)[list(COACHES_COLUMNS)]
