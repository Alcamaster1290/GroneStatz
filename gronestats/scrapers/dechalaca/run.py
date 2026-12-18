from __future__ import annotations

import argparse
import csv
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import requests

from gronestats.data_layout import repository_root, season_layout

from .build_parquets import build_parquets
from .competitions import BASE, CATALOG_PATH, Competition, select
from .discover import candidate_catalog, parse_menu, write_catalog
from .fetch import Blocked, OfflineSession, Robots, fetch_html
from .ficha_parser import parse_article_score, parse_goals
from .ficha_sheet import extract_sheet_url, foreign_sheet_reason, has_row_headers, has_sheet_table, parse_ficha_sheet
from .index_scraper import page_links, parse_index, parse_other_folders
from .mapping import OUTPUT_COLUMNS, bundle_aliases, load_aliases, manager_table, match_to_bundle, norm_team, suggest_aliases
from .models import Match
from .normalize import canonical_club, fold, load_club_aliases, load_coach_aliases, load_excluded_players, load_score_overrides
from .staging import build_match_record, validate_record, write_record
from .util import match_stem, safe_stem  # noqa: F401  (se reexporta: lo usan las pruebas)

SUPPORT_DIR = repository_root() / "docs" / "recursos-dashboard" / "datos-de-apoyo"
BUNDLE_DIR = repository_root() / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
WORK_DIR = repository_root() / "gronestats" / "data" / "dechalaca"
PLAYER_ALIASES = SUPPORT_DIR / "dechalaca_alias_jugadores.csv"   # variantes de nombre de un mismo jugador, revisadas a mano
SHEET_UNAVAILABLE_STATUS = (401, 404, 410)   # «la hoja no existe o no está publicada»; un 500 puede ser pasajero y sigue siendo un error del partido
SCORE_OVERRIDES = SUPPORT_DIR / "dechalaca_marcadores_corregidos.csv"   # marcadores verificados con otra fuente cuando el titular de la ficha está equivocado
EXCLUDED_PLAYERS = SUPPORT_DIR / "dechalaca_jugadores_excluidos.csv"   # jugadores en duda de identidad con menos de 90 minutos, borrados a mano
UNASSIGNED_DORSALS = SUPPORT_DIR / "dechalaca_dorsales_sin_asignar.csv"   # dorsales que se dejan vacíos a mano (dos personas con el mismo dorsal)
FICHAS_REUBICADAS = SUPPORT_DIR / "dechalaca_fichas_reubicadas.csv"   # partidos que el sitio archivó en otra competición: salen de ella y entran en la suya, con evidencia
CLUB_ALIASES = SUPPORT_DIR / "dechalaca_alias_clubes.csv"   # un mismo club escrito de varias formas por el sitio (Liga 2 y 3), normalizado a mano
COACH_ALIASES = SUPPORT_DIR / "dechalaca_alias_tecnicos.csv"   # un mismo técnico escrito de varias formas dentro de un club, revisado a mano


def _log_row(path: Path, header: list[str], row: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(header)
        w.writerow(row)


def discover_matches(
    comp: Competition,
    layout,
    *,
    force: bool = False,
    limit: int | None = None,
    session: requests.Session | None = None,
    robots: Robots | None = None,
    club_aliases: dict[str, str] | None = None,
) -> list[Match]:
    """Partidos terminados de cada fase de la competición (con `limit`, solo los primeros N de cada fase).

    Además de las fichas de la carpeta de cada fase, suma las que el índice lista pero que el sitio archivó bajo otra competición (`parse_other_folders`), cuando sus dos
    clubes juegan esta competición (se reconocen con `club_aliases`, que unifica las grafías) y ninguna fase las trae ya en su propia carpeta. Con `limit` no se suman."""
    found_by_phase: dict[str, dict[str, Match]] = {}
    other_folders: list[Match] = []
    for phase in comp.phases:
        found: dict[str, Match] = {}
        pending, seen = [phase.url], set()
        while pending and not (limit and len(found) >= limit):
            url = pending.pop(0)
            if url in seen:
                continue
            seen.add(url)
            name = "" if url == phase.url else "__" + url.rstrip("/").rsplit("/", 1)[-1]
            html = fetch_html(url, layout.raw_dir / "index" / f"{phase.key}{name}.html", force=force, session=session, robots=robots)
            for m in parse_index(html, fase=phase.key, base_url=phase.url, teams=comp.teams):
                found.setdefault(m.match_id, m)
            other_folders.extend(parse_other_folders(html, fase=phase.key, base_url=phase.url, teams=comp.teams))
            # el índice pagina de a 50 y cada página enlaza a las siguientes: se recorren todas (cada una se pide una vez)
            pending.extend(p for p in page_links(html, phase.url) if p not in seen)
        found_by_phase[phase.key] = found
    if not limit:
        aliases = club_aliases or {}
        club = lambda name: fold(canonical_club(name, aliases))  # noqa: E731
        known = {club(n) for found in found_by_phase.values() for m in found.values() for n in (m.local, m.visitante)}
        urls = {m.url for found in found_by_phase.values() for m in found.values()}
        for m in other_folders:
            if m.url in urls or club(m.local) not in known or club(m.visitante) not in known:
                continue
            urls.add(m.url)
            found = found_by_phase[m.fase]
            # el slug puede coincidir con el de otro partido de la fase (mismo local y visitante en otra vuelta): se antepone la carpeta de la ficha
            match_id = m.match_id if m.match_id not in found else f"{m.url.rsplit('/', 2)[1]}-{m.match_id}"
            found[match_id] = replace(m, match_id=match_id)
    matches: list[Match] = []
    for found in found_by_phase.values():
        matches.extend(list(found.values())[:limit] if limit else found.values())
    return matches


def write_manifest(matches: list[Match], layout) -> Path:
    manifest = layout.raw_dir / "matches_manifest.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["match_id", "fase", "local", "visitante", "goles_local", "goles_visitante", "url", "walkover", "penales_local", "penales_visitante"])
        for m in matches:
            w.writerow([m.match_id, m.fase, m.local, m.visitante, m.goles_local, m.goles_visitante, m.url, m.walkover, m.penales_local, m.penales_visitante])
    return manifest


def _report(summary: dict, layout) -> None:
    print(
        f"Curated: {summary['matches']} partidos, {summary['errors']} errores y {summary['warnings']} avisos de calidad, "
        f"{summary['players_to_review']} parejas de jugadores por revisar -> {layout.curated_dir}"
    )


def load_manifest(layout) -> list[Match]:
    """Los partidos de la última descarga, desde `matches_manifest.csv` (para reprocesar sin red)."""
    frame = pd.read_csv(layout.raw_dir / "matches_manifest.csv", encoding="utf-8")
    walkover = frame["walkover"].fillna(False).astype(bool) if "walkover" in frame.columns else pd.Series(False, index=frame.index)   # los manifiestos antiguos no la traen
    # los penales tampoco; y donde faltan la celda llega como NaN, que `int()` no admite
    penales = {col: [None if pd.isna(n) else int(n) for n in frame[col]] if col in frame.columns else [None] * len(frame) for col in ("penales_local", "penales_visitante")}
    return [
        Match(r.match_id, r.fase, r.url, r.local, r.visitante, int(r.goles_local), int(r.goles_visitante), bool(w), pl, pv)
        for r, w, pl, pv in zip(frame.itertuples(), walkover, penales["penales_local"], penales["penales_visitante"])
    ]


def _adopt_legacy_cache(m: Match, layout) -> None:
    """Las descargas de la primera versión se nombraban solo con el slug; se renombran a `<fase>-<slug>` en vez de volver a pedirlas."""
    legacy = safe_stem(m.match_id)
    for sub in ("fichas", "sheets"):
        old, new = layout.raw_dir / sub / f"{legacy}.html", layout.raw_dir / sub / f"{m.stem}.html"
        if old.exists() and not new.exists():
            old.rename(new)


def _drop_legacy_staging(m: Match, layout) -> None:
    """Borra los JSON de versiones anteriores del mismo partido, incluso los que tenían tildes en el nombre."""
    legacy = safe_stem(m.match_id)
    for old in layout.staging_dir.glob("*.json"):
        if old.name != f"{m.stem}.json" and safe_stem(old.stem) == legacy:
            old.unlink()


def apply_relocations(matches: list[Match], league: str, season: int, layout, *, repo_root: Path | None = None, path: Path | None = FICHAS_REUBICADAS) -> list[Match]:
    """Quita de `matches` los partidos que el sitio archivó en esta competición siendo de otra, y suma los que son de esta aunque estén archivados en otra.

    `dechalaca_fichas_reubicadas.csv` (`liga_origen, temporada_origen, fase_origen, match_id, liga_destino, temporada_destino, fase_destino, evidencia`) lo decide a mano con evidencia.
    El partido del destino se lee del manifiesto del origen y su ficha y su hoja se copian a la caché del destino, de modo que se reprocesa sin red. Del origen se borra su JSON de staging.
    Con ``liga_destino`` vacío la ficha se descarta: es de una competición que no es ninguna de las tres ligas (Copa Libertadores, Copa Perú) y no entra en ninguna."""
    if path is None or not Path(path).exists():
        return matches
    rows = pd.read_csv(path, encoding="utf-8-sig").to_dict("records")
    leaving = {match_stem(r["fase_origen"], r["match_id"]) for r in rows if (r["liga_origen"], int(r["temporada_origen"])) == (league, season)}
    for stem in leaving:
        (layout.staging_dir / f"{stem}.json").unlink(missing_ok=True)
    result = [m for m in matches if m.stem not in leaving]
    for r in rows:
        if pd.isna(r["liga_destino"]) or not str(r["liga_destino"]).strip() or (r["liga_destino"], int(r["temporada_destino"])) != (league, season):
            continue
        origin = season_layout(int(r["temporada_origen"]), league=r["liga_origen"], repo_root=repo_root).dechalaca
        stem = match_stem(r["fase_origen"], r["match_id"])
        if not (origin.raw_dir / "matches_manifest.csv").exists():
            continue   # el origen no se ha descargado en este árbol (otra copia de los datos): no hay nada que traer
        found = next((m for m in load_manifest(origin) if m.stem == stem), None)
        if found is None:
            raise ValueError(f"reubicación sin partido: {r['liga_origen']} {r['temporada_origen']} {stem} no está en su manifiesto")
        moved = replace(found, fase=r["fase_destino"])
        if moved.stem in {m.stem for m in result}:
            continue
        for sub in ("fichas", "sheets"):
            src, dst = origin.raw_dir / sub / f"{found.stem}.html", layout.raw_dir / sub / f"{moved.stem}.html"
            if src.exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        result.append(moved)
    return result


_FOREIGN_CLUB_MAX_MATCHES = 2   # un club de otra liga colado en el índice juega 1 o 2 partidos; uno de la liga, decenas


def _club_matches(matches: list[Match]) -> dict[str, int]:
    """Partidos de cada club (nombre plegado) en la lista de la temporada."""
    counts: dict[str, int] = {}
    for m in matches:
        for name in (m.local, m.visitante):
            counts[fold(name)] = counts.get(fold(name), 0) + 1
    return counts


def _competition(league: str, season: int | None) -> tuple[int, int] | None:
    """(nivel, temporada) de una liga como `Liga 2 Peru`, para contrastarla con el título de la hoja."""
    parts = league.split()
    return (int(parts[1]), int(season)) if len(parts) > 1 and parts[1].isdigit() and season else None


def process_match(
    m: Match,
    layout,
    *,
    force: bool = False,
    session: requests.Session | None = None,
    robots: Robots | None = None,
    score_overrides: dict[str, tuple[int, int]] | None = None,
    competition: tuple[int, int] | None = None,
    club_matches: dict[str, int] | None = None,
) -> list[str]:
    """Descarga ficha + sheet, parsea capa1+capa2, valida y escribe staging JSON.

    `competition` (nivel, temporada) permite reconocer la hoja de otra competición: el partido no es de esta liga y no se guarda (queda en `fichas_ajenas.csv`), pero solo si
    además uno de sus clubes casi no juega en la temporada (`club_matches`, partidos por club plegado, <= `_FOREIGN_CLUB_MAX_MATCHES`). Solo en Liga 1: en Liga 2 y 3 los partidos mal archivados los mueven o excluyen
    a mano `competiciones_partidos.csv` y `competiciones_huecos.csv` (con su evidencia), que necesitan el partido en su curado: el título de la hoja lo escribe una persona y
    algunos partidos de Liga 1 dicen `Liga2`. Si la hoja es de otro
    partido de la misma competición (no nombra a ninguno de los dos clubes), se conserva el partido con su marcador y sin alineaciones.

    `score_overrides` ({match_uid: (goles_local, goles_visitante)}) sustituye el marcador del índice cuando se verificó otro con una fuente distinta.
    Devuelve la lista de issues de validación (vacía si todo ok).
    """
    stem = m.stem
    indice = (m.goles_local, m.goles_visitante)
    if score_overrides and stem in score_overrides:
        m = replace(m, goles_local=score_overrides[stem][0], goles_visitante=score_overrides[stem][1])
    _adopt_legacy_cache(m, layout)
    article_html = fetch_html(m.url, layout.raw_dir / "fichas" / f"{stem}.html", force=force, session=session, robots=robots)
    static_goals = parse_goals(article_html, match_id=m.match_id)

    sheet_url = extract_sheet_url(article_html)
    motivo = "sin google sheet embebido"
    capa2 = None
    if sheet_url:
        sheet_cache = layout.raw_dir / "sheets" / f"{stem}.html"
        try:
            sheet_html = fetch_html(sheet_url, sheet_cache, force=force, session=session)
        except requests.HTTPError as err:
            status = getattr(err.response, "status_code", None)
            if status not in SHEET_UNAVAILABLE_STATUS:
                raise
            sheet_html = None   # la hoja no está publicada: el partido se conserva con su marcador y los goles del artículo
            motivo = f"hoja no disponible (HTTP {status})"
        if sheet_html is None:
            pass
        elif has_sheet_table(sheet_html) and (ajena := foreign_sheet_reason(sheet_html, match=m, competition=competition)) is not None and ajena.startswith("la hoja es de")                 and competition is not None and competition[0] == 1 and club_matches is not None and min(club_matches.get(fold(m.local), 0), club_matches.get(fold(m.visitante), 0)) <= _FOREIGN_CLUB_MAX_MATCHES:
            _log_row(layout.raw_dir / "fichas_ajenas.csv", ["match_id", "motivo"], [m.match_id, ajena])
            (layout.staging_dir / f"{stem}.json").unlink(missing_ok=True)   # un partido de otra competición no entra en esta
            return []
        elif has_sheet_table(sheet_html) and ajena == "no nombra a ninguno de los dos clubes":
            motivo = f"hoja de otro partido ({ajena})"   # el partido se conserva con su marcador y los goles del artículo
        elif has_sheet_table(sheet_html):
            capa2 = parse_ficha_sheet(sheet_html, match=m, row_headers=has_row_headers(sheet_html))
        else:
            # lo que devolvió Google no es la hoja: no queda en caché (el próximo intento la pide de nuevo) pero se guarda aparte para inspeccionarla
            rechazada = layout.raw_dir / "sheets_rechazadas" / f"{stem}.html"
            rechazada.parent.mkdir(parents=True, exist_ok=True)
            rechazada.write_text(sheet_html, encoding="utf-8")
            sheet_cache.unlink(missing_ok=True)
            motivo = "hoja sin tabla"
    if capa2 is None:
        capa2 = {"meta": {}, "goals": [], "lineups": [], "cards": []}
        _log_row(layout.raw_dir / "fallback_needed.csv", ["match_id", "motivo"], [m.match_id, motivo])

    if indice != (m.goles_local, m.goles_visitante):
        capa2.setdefault("notes", []).append(f"marcador corregido: el índice decía {indice[0]}-{indice[1]} y se usa {m.goles_local}-{m.goles_visitante} (dechalaca_marcadores_corregidos.csv)")
    rec = build_match_record(m, static_goals=static_goals, capa2=capa2)
    article = parse_article_score(article_html, local=m.local, visitante=m.visitante)
    rec["articulo_goles"] = list(article) if article else None   # segunda fuente del marcador: se contrasta en el reporte de calidad
    write_record(rec, layout.staging_dir)
    _drop_legacy_staging(m, layout)
    return validate_record(rec)


def reparse(league: str, season: int, *, repo_root: Path | None = None, build: bool = True, player_aliases_path: Path | None = PLAYER_ALIASES,
            unassigned_dorsals_path: Path | None = UNASSIGNED_DORSALS, catalog: Path | None = None, rediscover: bool = False,
            score_overrides_path: Path | None = SCORE_OVERRIDES, club_aliases_path: Path | None = CLUB_ALIASES,
            fichas_reubicadas_path: Path | None = FICHAS_REUBICADAS) -> dict:
    """Vuelve a procesar lo ya descargado (ficha y hoja en caché) sin tocar la red: sirve tras corregir un parser.

    Con `rediscover` la lista de partidos se reconstruye antes desde los índices en caché (también sin red), para aplicar a lo ya descargado
    un arreglo de cómo se leen los índices."""
    layout = season_layout(season, league=league, repo_root=repo_root).dechalaca
    session = OfflineSession()
    score_overrides = load_score_overrides(score_overrides_path, league, season)
    club_aliases = load_club_aliases(club_aliases_path, league)
    if rediscover:
        write_manifest(discover_matches(select(league, season, catalog), layout, session=session, robots=None, club_aliases=club_aliases), layout)
    matches = apply_relocations(load_manifest(layout), league, season, layout, repo_root=repo_root, path=fichas_reubicadas_path)
    review = layout.staging_dir / "review_manual.csv"
    review.unlink(missing_ok=True)
    (layout.raw_dir / "errors.csv").unlink(missing_ok=True)
    (layout.raw_dir / "fallback_needed.csv").unlink(missing_ok=True)   # describe el estado de esta corrida, no el de las anteriores
    (layout.raw_dir / "fichas_ajenas.csv").unlink(missing_ok=True)
    club_counts = _club_matches(matches)
    processed = 0
    for m in matches:
        try:
            for issue in process_match(m, layout, session=session, score_overrides=score_overrides, competition=_competition(league, season), club_matches=club_counts):
                _log_row(review, ["match_id", "issue"], [m.match_id, issue])
            processed += 1
        except Exception as err:  # noqa: BLE001
            _log_row(layout.raw_dir / "errors.csv", ["match_id", "stage", "error"], [m.match_id, "reparse", repr(err)])
    print(f"{league} {season}: {processed}/{len(matches)} partidos reprocesados desde la caché")
    if build:
        _report(build_parquets(staging_dir=layout.staging_dir, curated_dir=layout.curated_dir, player_aliases_path=player_aliases_path,
                               unassigned_dorsals_path=unassigned_dorsals_path, season=season,
                               excluded_players=load_excluded_players(EXCLUDED_PLAYERS, league, club_aliases),
                               club_aliases=club_aliases, coach_aliases=load_coach_aliases(COACH_ALIASES, club_aliases)), layout)
    return {"matches": len(matches), "processed": processed}


def scrape(
    comp: Competition,
    *,
    repo_root: Path | None = None,
    layer1_only: bool = False,
    build: bool = True,
    force: bool = False,
    limit: int | None = None,
    session: requests.Session | None = None,
    robots: Robots | None = None,
    score_overrides_path: Path | None = SCORE_OVERRIDES,
    club_aliases_path: Path | None = CLUB_ALIASES,
    fichas_reubicadas_path: Path | None = FICHAS_REUBICADAS,
) -> dict:
    """Corre el flujo completo de una competición. Un `Blocked` (403) lo corta y se propaga."""
    layout = comp.layout(repo_root)
    score_overrides = load_score_overrides(score_overrides_path, comp.league, comp.season)
    club_aliases = load_club_aliases(club_aliases_path, comp.league)
    matches = discover_matches(comp, layout, force=force, limit=limit, session=session, robots=robots, club_aliases=club_aliases)
    manifest = write_manifest(matches, layout)
    print(f"{comp.league} {comp.season}: {len(matches)} partidos descubiertos -> {manifest}")
    if not limit:
        matches = apply_relocations(matches, comp.league, comp.season, layout, repo_root=repo_root, path=fichas_reubicadas_path)

    errors = layout.raw_dir / "errors.csv"
    errors.unlink(missing_ok=True)   # describe la última corrida: un error ya resuelto no debe seguir apareciendo
    if layer1_only:
        for m in matches:
            try:
                fetch_html(m.url, layout.raw_dir / "fichas" / f"{m.stem}.html", force=force, session=session, robots=robots)
            except Blocked:
                raise
            except Exception as err:  # noqa: BLE001
                _log_row(errors, ["match_id", "stage", "error"], [m.match_id, "fetch_ficha", repr(err)])
        print("Fichas estáticas descargadas (cache en raw/fichas/).")
        return {"matches": len(matches), "processed": 0}

    review = layout.staging_dir / "review_manual.csv"
    (layout.raw_dir / "fallback_needed.csv").unlink(missing_ok=True)   # describe el estado de esta corrida, no el de las anteriores
    (layout.raw_dir / "fichas_ajenas.csv").unlink(missing_ok=True)
    club_counts = _club_matches(matches)
    processed = 0
    for m in matches:
        try:
            issues = process_match(m, layout, force=force, session=session, robots=robots, score_overrides=score_overrides, competition=_competition(comp.league, comp.season), club_matches=club_counts)
            processed += 1
            for issue in issues:
                _log_row(review, ["match_id", "issue"], [m.match_id, issue])
        except Blocked:
            raise
        except Exception as err:  # noqa: BLE001
            _log_row(errors, ["match_id", "stage", "error"], [m.match_id, "process", repr(err)])
    print(f"Partidos procesados a staging: {processed}/{len(matches)}")

    if build:
        _report(build_parquets(staging_dir=layout.staging_dir, curated_dir=layout.curated_dir, player_aliases_path=PLAYER_ALIASES,
                               unassigned_dorsals_path=UNASSIGNED_DORSALS, season=comp.season,
                               excluded_players=load_excluded_players(EXCLUDED_PLAYERS, comp.league, club_aliases),
                               club_aliases=club_aliases, coach_aliases=load_coach_aliases(COACH_ALIASES, club_aliases)), layout)
    return {"matches": len(matches), "processed": processed}


def discover(
    url: str,
    out: Path,
    *,
    min_season: int = 2020,
    session: requests.Session | None = None,
    robots: Robots | None = None,
) -> tuple[int, list[dict]]:
    """Lee el menú de una página del sitio y escribe el catálogo candidato (una sola petición)."""
    html = fetch_html(url, out.parent / "raw" / "fichas_menu.html", force=True, session=session, robots=robots)
    keep, review = candidate_catalog(parse_menu(html), min_season=min_season)
    write_catalog(keep, out)
    return len(keep), review



def map_managers(
    league: str,
    season: int,
    *,
    repo_root: Path | None = None,
    bundle_dir: Path = BUNDLE_DIR,
    aliases_path: Path = SUPPORT_DIR / "dechalaca_alias_equipos.csv",
    out_path: Path = SUPPORT_DIR / "tecnicos_por_partido.csv",
    work_dir: Path = WORK_DIR,
) -> dict:
    """Cruza las fichas curadas de una temporada con los partidos del bundle y escribe los técnicos por partido.

    Reemplaza en `out_path` solo las filas de esa temporada. Lo que no cruza (club sin alias, fecha que no
    coincide, técnico vacío) va a `work_dir`, nunca se adivina.
    """
    layout = season_layout(season, league=league, repo_root=repo_root).dechalaca
    curated = pd.read_parquet(layout.curated_dir / "matches.parquet")
    wanted = ["slug", "fecha", "local", "visitante", "dt_local", "dt_visitante", "dt_local_key", "dt_local_display", "dt_visitante_key", "dt_visitante_display"]
    ficha = curated.rename(columns={"match_id": "slug"})
    ficha = ficha[[c for c in wanted if c in ficha.columns]]

    teams = pd.read_parquet(bundle_dir / "teams.parquet")
    games = pd.read_parquet(bundle_dir / "matches.parquet")
    games = games[games["season"] == season]
    aliases = {**bundle_aliases(teams), **load_aliases(aliases_path)}

    rows, unmatched = match_to_bundle(ficha, games, aliases)
    table, dropped = manager_table(rows, teams, season)

    names = pd.concat([ficha["local"], ficha["visitante"]]).dropna().unique()
    unknown = [n for n in names if norm_team(n) not in aliases]
    work_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(suggest_aliases(unknown, teams), columns=["dechalaca_nombre", "sugerencias"]).to_csv(work_dir / "alias_pendientes.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(unmatched).to_csv(work_dir / "tecnicos_sin_pareja.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(dropped).to_csv(work_dir / "tecnicos_descartados.csv", index=False, encoding="utf-8-sig")

    if out_path.exists():
        previous = pd.read_csv(out_path, encoding="utf-8-sig")
        table = pd.concat([previous[previous["season"] != season], table], ignore_index=True)
    table = table.sort_values(["season", "match_id", "team_id"]).reset_index(drop=True)[OUTPUT_COLUMNS]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False, encoding="utf-8-sig")

    finished = games[games["status"] == "finished"] if "status" in games else games
    covered = int(table[table["season"] == season]["match_id"].nunique())
    result = {
        "fichas": len(ficha),
        "cruzadas": len(ficha) - len(unmatched),
        "sin_pareja": len(unmatched),
        "alias_pendientes": len(unknown),
        "partidos_bundle": len(finished),
        "partidos_con_tecnico": covered,
    }
    print(f"{league} {season}: {result['cruzadas']}/{result['fichas']} fichas cruzadas; {covered}/{len(finished)} partidos del bundle con técnico -> {out_path}")
    if unknown:
        print(f"{len(unknown)} clubes sin alias: revisa {work_dir / 'alias_pendientes.csv'} y completa dechalaca_alias_equipos.csv")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Scraper de las fichas de dechalaca (Liga 1, 2 y 3)")
    sub = ap.add_subparsers(dest="command", required=True)

    sc = sub.add_parser("scrape", help="descarga, parsea y cura una competición del catálogo")
    sc.add_argument("--league", required=True, help='p. ej. "Liga 1 Peru"')
    sc.add_argument("--season", type=int, required=True)
    sc.add_argument("--catalog", type=Path, default=None, help="catálogo CSV (por defecto, el versionado en docs/)")
    sc.add_argument("--limit", type=int, default=None, help="solo los primeros N partidos de cada fase (pruebas)")
    sc.add_argument("--layer1-only", action="store_true", help="solo descubrir + fichas estáticas")
    sc.add_argument("--no-build", action="store_true", help="no construir parquets al final")
    sc.add_argument("--force", action="store_true", help="ignora cache y re-descarga")

    di = sub.add_parser("discover", help="lee el menú de competiciones del sitio y escribe un catálogo candidato")
    di.add_argument("--url", default=BASE.rstrip("/"), help="página con el menú (por defecto, el índice general de fichas)")
    di.add_argument("--min-season", type=int, default=2020)
    di.add_argument("--out", type=Path, default=Path("gronestats/data/dechalaca/catalogo_candidato.csv"))

    rp = sub.add_parser("reparse", help="reprocesa lo ya descargado (sin red) y reconstruye los parquets")
    rp.add_argument("--league", required=True)
    rp.add_argument("--season", type=int, required=True)
    rp.add_argument("--rediscover", action="store_true", help="reconstruye antes la lista de partidos desde los índices en caché (sin red)")

    mp = sub.add_parser("map", help="cruza las fichas curadas con el bundle y escribe tecnicos_por_partido.csv")
    mp.add_argument("--league", default="Liga 1 Peru")
    mp.add_argument("--season", type=int, required=True)

    args = ap.parse_args(argv)
    if args.command == "reparse":
        reparse(args.league, args.season, rediscover=args.rediscover)
    if args.command == "map":
        if args.league != "Liga 1 Peru":
            print("El cruce con el bundle solo existe para Liga 1 Peru.", file=sys.stderr)
            return 1
        map_managers(args.league, args.season)
    if args.command == "discover":
        session = requests.Session()
        robots = Robots(BASE, session=session)
        try:
            count, review = discover(args.url, args.out, min_season=args.min_season, session=session, robots=robots)
        except Blocked as err:
            print(f"El sitio respondió 403 en {err}.", file=sys.stderr)
            return 2
        print(f"{count} fases de Liga 1, 2 y 3 desde {args.min_season} -> {args.out}")
        if review:
            print("Sin año en el slug (revisar a mano): " + ", ".join(r["slug"] for r in review))
        print(f"Revisa y copia a {CATALOG_PATH} para usarlo con `scrape`.")
    if args.command == "scrape":
        try:
            comp = select(args.league, args.season, args.catalog)
        except LookupError as err:
            print(err, file=sys.stderr)
            return 1
        session = requests.Session()
        robots = Robots(BASE, session=session)
        try:
            scrape(comp, layer1_only=args.layer1_only, build=not args.no_build, force=args.force, limit=args.limit, session=session, robots=robots)
        except Blocked as err:
            print(f"El sitio respondió 403 en {err}. Se detiene el lote; la cache queda intacta, reintenta más tarde.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
