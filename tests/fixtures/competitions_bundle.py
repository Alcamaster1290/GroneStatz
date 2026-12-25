"""Bundle de competiciones escrito a mano (sin el constructor), coherente con el contrato de `competitions_schema.TABLES` y con el fixture de entradas.

Es lo que usan las pruebas de la API: `write_competitions_bundle(out_dir)` deja `out_dir/releases/<id>/` y `out_dir/current/`.

Contenido (mismos partidos que `competitions_inputs`):
- Liga 2 2025: fase regional (Grupo 1 de 4 con `Delta FC` retirado; Grupo 2 de 3), fase de grupos (`Campeonato A`, con +2 a `Alfa FC` y -2 a `Beta FC`) y play-offs
  (serie `Final` completa y serie `Semifinal B` con un solo partido).
- Liga 2 2024: una serie `Final` completa y empatada en el global (para «definición no registrada en el origen»), sin hojas.
- Liga 3 2025: fase regional y fase final (el partido `Pegaso FC`-`Sirena FC` ya está en su grupo real).
- Con `penalties=True`, Liga 2 2023 con las series de la tanda de penales (`PENALTY_SERIES` y `PENALTY_ODD_SERIES` de `competitions_inputs`, sin hojas); sin esa opción no existe.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from gronestats.scrapers.dechalaca.normalize import display_name, fold, person_key
from gronestats.web_bundle.competitions_schema import COLUMN_TYPES, COMPETITIONS_SCHEMA_VERSION, LIGA_NAMES, PALETTE, PHASE_NAMES
from tests.fixtures.competitions_inputs import (
    _ALFA_COACHES, _L2, _L3, _roster, _tag, L2_FIRST_DAY, L3_FIRST_DAY, PENALTY_FIRST_DAY, PENALTY_ODD_SERIES, PENALTY_SEASON, PENALTY_SERIES,
)

# (liga, temporada, fase, grupo, vueltas, clubes)
STRUCTURE = (
    ("liga-2", 2025, "fase-regional", "Grupo 1", 2, ("Alfa FC", "Beta FC", "Gamma FC", "Delta FC")),
    ("liga-2", 2025, "fase-regional", "Grupo 2", 1, ("Épsilon FC", "Zeta FC", "Eta FC")),
    ("liga-2", 2025, "fase-grupos", "Campeonato A", 1, ("Alfa FC", "Épsilon FC", "Beta FC")),
    ("liga-2", 2025, "definiciones", "Final", 2, ("Alfa FC", "Épsilon FC")),
    ("liga-2", 2025, "definiciones", "Semifinal B", 2, ("Beta FC", "Zeta FC")),
    ("liga-2", 2024, "definiciones", "Final", 2, ("Alfa FC", "Beta FC")),
    ("liga-3", 2025, "fase-regional", "Grupo 1", 1, ("Pegaso FC", "Quimera FC", "Ranger FC")),
    ("liga-3", 2025, "fase-final", "Grupo A", 1, ("Pegaso FC", "Quimera FC", "Sirena FC")),
)
# (liga, temporada, fase, grupo, vueltas, clubes) de la temporada con tanda de penales, que solo se escribe con `penalties=True`
PENALTY_STRUCTURE = tuple(
    ("liga-2", PENALTY_SEASON, "definiciones", group, legs, tuple(dict.fromkeys(club for leg in matches for club in leg[:2]))) for group, legs, matches in (*PENALTY_SERIES, *PENALTY_ODD_SERIES)
)
ADJUSTMENTS = {("liga-2", 2025, "campeonato-a", "alfa-fc"): (2, "bonificación por ganar su grupo regional"), ("liga-2", 2025, "campeonato-a", "beta-fc"): (-2, "descuento por deuda")}
NO_SHEET_ORIGIN = "no_disponible_en_origen"
# ``matches.result_note`` (motivo y fuente de un walkover) del único partido de oficio con fecha del fixture
RESULT_NOTES = {"2025-05-10-gamma-fc-beta-fc": "Gamma FC perdió por walkover (partido de prueba). Fuente: prueba, 2026-12-19."}
# ``matches.field_*`` y ``official_*`` (el resultado cambiado en mesa) de dos partidos del fixture, ``slug: (cancha, oficial)``, local primero:
# el walkover con fecha, cuyo guardado ya es el oficial 0-3 (se jugó 1-1), y el primer partido de la fase regional, cuyo guardado es el de cancha 2-1 (la resolución lo pasó a 0-3).
# Solo prueban la forma de la API: las tablas y la tabla de posiciones del fixture no descuentan la resolución.
OVERRIDE_WALKOVER = "2025-05-10-gamma-fc-beta-fc"
OVERRIDE_PLAYED = f"{L2_FIRST_DAY.isoformat()}-alfa-fc-beta-fc"
RESULT_OVERRIDES = {OVERRIDE_WALKOVER: ((1, 1), (0, 3)), OVERRIDE_PLAYED: ((2, 1), (0, 3))}


def club_key(name: str) -> str:
    return fold(name).replace(" ", "-")


# ids de SofaScore de dos clubes del fixture: `alfa-fc` tiene escudo en las pruebas de la API (images/teams/1.png) y `beta-fc` no
SOFASCORE_IDS = {"alfa-fc": 1, "beta-fc": 2, "zeta-fc": 3}
# una filial usa el escudo de su club principal: `zeta-fc` juega con el id 3 y muestra el escudo del 1
CREST_IDS = {"zeta-fc": 1}


def _color(key: str) -> str:
    return PALETTE[int(hashlib.sha1(key.encode()).hexdigest(), 16) % len(PALETTE)]


def _frame(name: str, rows: list[dict]) -> pd.DataFrame:
    columns = list(COLUMN_TYPES[name])
    frame = pd.DataFrame(rows, columns=columns)
    return frame.astype({column: kind for column, kind in COLUMN_TYPES[name].items()})


def _override_scores(slug: str) -> dict[str, int | None]:
    (field_home, field_away), (official_home, official_away) = RESULT_OVERRIDES.get(slug, ((None, None), (None, None)))
    return {"field_home_score": field_home, "field_away_score": field_away, "official_home_score": official_home, "official_away_score": official_away}


def _group_of(structure: tuple[tuple, ...], liga: str, season: int, phase: str, home: str, away: str) -> tuple:
    for row in structure:
        if row[:3] == (liga, season, phase) and home in row[5] and away in row[5]:
            return row
    raise LookupError((liga, season, phase, home, away))


def _build(penalties: bool = False) -> dict[str, list[dict]]:
    structure = (*STRUCTURE, *PENALTY_STRUCTURE) if penalties else STRUCTURE
    t: dict[str, list[dict]] = {name: [] for name in COLUMN_TYPES}
    specs: list[tuple] = []   # (match_id, liga, season, phase, home, away, hg, ag, opts, day)
    for index, (phase, home, away, hg, ag, opts) in enumerate(_L2):
        specs.append((100 + index, "liga-2", 2025, phase, home, away, hg, ag, opts, L2_FIRST_DAY + timedelta(days=7 * index)))
    for index, (phase, home, away, hg, ag, opts) in enumerate(_L3):
        real_phase = "fase-final" if away == "Sirena FC" and home == "Pegaso FC" else phase
        specs.append((200 + index, "liga-3", 2025, real_phase, home, away, hg, ag, opts, L3_FIRST_DAY + timedelta(days=7 * index)))
    specs.append((300, "liga-2", 2024, "definiciones", "Alfa FC", "Beta FC", 1, 0, {"sheet": False}, date(2024, 6, 1)))
    specs.append((301, "liga-2", 2024, "definiciones", "Beta FC", "Alfa FC", 1, 0, {"sheet": False}, date(2024, 6, 8)))
    if penalties:
        legs = [leg for _, _, matches in (*PENALTY_SERIES, *PENALTY_ODD_SERIES) for leg in matches]
        for index, (home, away, hg, ag, pens_home, pens_away) in enumerate(legs):
            specs.append((400 + index, "liga-2", PENALTY_SEASON, "definiciones", home, away, hg, ag, {"sheet": False, "pens": (pens_home, pens_away)}, PENALTY_FIRST_DAY + timedelta(days=7 * index)))

    clubs: dict[str, str] = {club_key(n): n for row in structure for n in row[5]}
    alfa_seen = 0
    for match_id, liga, season, phase, home, away, hg, ag, opts, day in specs:
        _, _, _, group, _, _ = _group_of(structure, liga, season, phase, home, away)
        gkey = club_key(group)
        hk, ak = club_key(home), club_key(away)
        clubs[hk], clubs[ak] = home, away
        slug = f"{day.isoformat()}-{hk}-{ak}"
        sheet = bool(opts.get("sheet", True))
        pens_home, pens_away = opts.get("pens", (None, None))
        t["matches"].append({
            "match_id": match_id, "slug": slug, "liga": liga, "season": season, "phase": phase, "group_key": gkey, "match_key": f"{day.isoformat()}|{fold(home)}|{fold(away)}",
            "date": day.isoformat(), "home_key": hk, "away_key": ak, "home_score": hg, "away_score": ag, "home_pens": pens_home, "away_pens": pens_away,
            "walkover": bool(opts.get("walkover")), "has_sheet": sheet, "date_ok": True,
            "venue": f"Estadio {_tag(home).capitalize()}", "referee": "Uno, Árbitro", "source_id": slug, "source_url": f"https://dechalaca.com/fichas/{liga}-{season}-{phase}/{slug}",
            "result_note": RESULT_NOTES.get(slug), **_override_scores(slug),
        })
        coach = {}
        for club in (home, away):
            if club == "Alfa FC" and season == 2025 and liga == "liga-2":
                coach[club] = _ALFA_COACHES[alfa_seen]
                alfa_seen += 1
            else:
                coach[club] = f"Entrenador, {_tag(club).capitalize()}"
            t["coach_matches"].append({"match_id": match_id, "club_key": club_key(club), "coach_key": person_key(coach[club])})
        if not sheet:
            continue
        for club in (home, away):
            for place, (name, shirt, starter, m_in, m_out, rating) in enumerate(_roster(club)):   # `seq`: el lugar en la lista de su club en la ficha
                played = starter or m_in is not None
                minutes = None
                if played:
                    minutes = int((m_out or 90) - (0 if starter else m_in))
                t["lineups"].append({
                    "match_id": match_id, "club_key": club_key(club), "player_key": person_key(name), "player": display_name(name), "shirt": shirt, "starter": starter, "played": played,
                    "minute_in": None if m_in is None else int(m_in), "minute_out": None if m_out is None else int(m_out), "minutes": minutes, "rating": rating, "seq": place,
                })
        seq = 0
        for club, scored, rival in ((home, hg, away), (away, ag, home)):
            for k in range(scored):
                own = bool(opts.get("own_goal")) and club == home and k == 0
                scorer_club = rival if own else club
                name = _roster(scorer_club)[k % 2][0]
                seq += 1
                minute = None if opts.get("nan_minute") and club == home and k == 0 else 10 * (k + 1) + 5
                t["goals"].append({
                    "match_id": match_id, "seq": seq, "club_key": club_key(club), "scorer_club_key": club_key(scorer_club), "player_key": person_key(name),
                    "player": display_name(name), "minute": minute, "own_goal": own,
                })
        cseq = 1
        yellow = _roster(home)[1][0]
        t["cards"].append({"match_id": match_id, "seq": cseq, "club_key": hk, "player_key": person_key(yellow), "player": display_name(yellow), "kind": "amarilla", "minute": 33})
        if opts.get("red"):
            red = _roster(away)[0][0]
            t["cards"].append({"match_id": match_id, "seq": cseq + 1, "club_key": ak, "player_key": person_key(red), "player": display_name(red), "kind": "roja", "minute": 80})

    coach_names = {person_key(n): display_name(n) for n in {c for c in _ALFA_COACHES} | {f"Entrenador, {_tag(c).capitalize()}" for c in clubs.values()}}
    t["coaches"] = [{"coach_key": k, "name": v} for k, v in sorted(coach_names.items())]
    t["teams"] = [{"club_key": k, "name": v, "color": _color(k), "team_id": SOFASCORE_IDS.get(k), "crest_id": CREST_IDS.get(k)} for k, v in sorted(clubs.items())]

    matches = pd.DataFrame(t["matches"])
    for liga, season, phase, group, legs, names in structure:
        gkey = club_key(group)
        mine = matches[(matches.liga == liga) & (matches.season == season) & (matches.phase == phase) & (matches.group_key == gkey)]
        kind = "serie" if len(names) == 2 else "tabla"
        expected = legs if kind == "serie" else (len(names) * (len(names) - 1) // (1 if legs == 2 else 2))
        t["groups"].append({"liga": liga, "season": season, "phase": phase, "group_key": gkey, "name": group, "kind": kind, "legs": legs, "ordinal": 0, "n_clubs": len(names), "n_matches": len(mine), "n_expected": expected})
        for club in names:
            t["group_teams"].append({"liga": liga, "season": season, "phase": phase, "group_key": gkey, "club_key": club_key(club)})
        if kind == "tabla":
            rows = {club_key(n): dict(pj=0, pg=0, pe=0, pp=0, gf=0, gc=0) for n in names}
            for m in mine.itertuples():
                for me, gf, gc in ((m.home_key, m.home_score, m.away_score), (m.away_key, m.away_score, m.home_score)):
                    r = rows[me]
                    r["pj"] += 1
                    r["gf"] += gf
                    r["gc"] += gc
                    r["pg" if gf > gc else "pe" if gf == gc else "pp"] += 1
            table = []
            for ck, r in rows.items():
                adj, note = ADJUSTMENTS.get((liga, season, gkey, ck), (None, None))
                table.append({**r, "club_key": ck, "dg": r["gf"] - r["gc"], "pts": 3 * r["pg"] + r["pe"] + (adj or 0), "adj_pts": adj, "adj_note": note})
            table.sort(key=lambda r: (-r["pts"], -r["dg"], -r["gf"], t_name(clubs, r["club_key"])))
            for pos, r in enumerate(table, 1):
                t["standings"].append({"liga": liga, "season": season, "phase": phase, "group_key": gkey, **r, "pos": pos})

    # fases y ordinal por primera fecha
    for liga, season in sorted({(r[0], r[1]) for r in structure}):
        mine = matches[(matches.liga == liga) & (matches.season == season)]
        phases = mine.groupby("phase")["date"].agg(["min", "max", "size"]).sort_values("min")
        for ordinal, (phase, row) in enumerate(phases.iterrows(), 1):
            t["phases"].append({"liga": liga, "season": season, "phase": phase, "name": PHASE_NAMES[phase], "ordinal": ordinal, "n_matches": int(row["size"]), "first_date": row["min"], "last_date": row["max"]})
        gfor = [g for g in t["groups"] if g["liga"] == liga and g["season"] == season]
        for ordinal, g in enumerate(gfor, 1):
            g["ordinal"] = ordinal
        clubs_in = {g["club_key"] for g in t["group_teams"] if g["liga"] == liga and g["season"] == season}
        t["competitions"].append({
            "liga": liga, "season": season, "name": f"{LIGA_NAMES[liga]} {season}", "n_clubs": len(clubs_in), "n_matches": len(mine), "n_with_sheet": int(mine.has_sheet.sum()),
            "data_as_of": str(mine["date"].max()),
        })

    def gap(liga, season, phase, gkey, kind, category, home, away, match_id, scope, reason, source):
        t["known_gaps"].append({
            "liga": liga, "season": season, "phase": phase, "group_key": gkey, "kind": kind, "category": category, "home_key": home, "away_key": away, "match_id": match_id,
            "scope": scope, "reason": reason, "source": source,
        })

    delta = "delta-fc"
    for other in ("alfa-fc", "beta-fc", "gamma-fc"):
        gap("liga-2", 2025, "fase-regional", "grupo-1", "partido_faltante", "retiro", other, delta, None, "pareja", "se retiró antes de empezar", "fixture")
        gap("liga-2", 2025, "fase-regional", "grupo-1", "partido_faltante", "retiro", delta, other, None, "pareja", "se retiró antes de empezar", "fixture")
    gap("liga-2", 2025, "fase-regional", "grupo-1", "hoja_faltante", NO_SHEET_ORIGIN, "beta-fc", "gamma-fc", 104, "partido", "la ficha no tiene hoja publicada", "fixture")
    gap("liga-2", 2025, "definiciones", "semifinal-b", "partido_faltante", "por_jugar", "zeta-fc", "beta-fc", None, "pareja", "la vuelta se juega después", "fixture")
    gap("liga-2", 2025, "fase-regional", "grupo-2", "error_calidad", None, "zeta-fc", "eta-fc", 107, "partido", "gol de Zeta9, Jugador (Zeta FC)", "quality_report.csv")
    for mid, h, a in ((300, "alfa-fc", "beta-fc"), (301, "beta-fc", "alfa-fc")):
        gap("liga-2", 2024, "definiciones", "final", "hoja_faltante", NO_SHEET_ORIGIN, h, a, mid, "partido", "la ficha no tiene hoja publicada", "fixture")
    for row in t["matches"]:
        if row["season"] == PENALTY_SEASON:
            gap("liga-2", PENALTY_SEASON, "definiciones", row["group_key"], "hoja_faltante", NO_SHEET_ORIGIN, row["home_key"], row["away_key"], row["match_id"], "partido", "la ficha no tiene hoja publicada", "fixture")
    t["release_log"] = []
    return t


def t_name(clubs: dict[str, str], key: str) -> str:
    return fold(clubs[key])


def write_competitions_bundle(
    out_dir: Path, *, release_id: str = "20260101_000000", draft: bool = False, warnings: list[str] | None = None, schema_version: str = COMPETITIONS_SCHEMA_VERSION, penalties: bool = False,
) -> Path:
    """Escribe `out_dir/releases/<id>/` y copia a `out_dir/current/`. Devuelve la carpeta del release. `penalties=True` suma Liga 2 2023 con las series de la tanda de penales."""
    out_dir = Path(out_dir)
    tables = _build(penalties)
    tables["release_log"] = [{"release_id": release_id, "built_at": "2026-01-01T00:00:00", "matches": len(tables["matches"]), "data_as_of": "2025-09-01"}]
    release = out_dir / "releases" / release_id
    release.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        _frame(name, rows).to_parquet(release / f"{name}.parquet", index=False)
    manifest = {
        "release_id": release_id, "schema_version": schema_version, "built_at": "2026-01-01T00:00:00", "data_as_of": "2025-09-01", "draft": draft,
        "seasons": {"liga-2": [*([PENALTY_SEASON] if penalties else []), 2024, 2025], "liga-3": [2025]}, "tables": {name: len(rows) for name, rows in tables.items()}, "inputs": {}, "gaps": {},
        "warnings": list(warnings if warnings is not None else (["estructura sin verificar"] if draft else [])), "source": {"name": "DeChalaca", "url": "https://dechalaca.com"},
    }
    (release / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    current = out_dir / "current"
    if current.exists():
        shutil.rmtree(current)
    shutil.copytree(release, current)
    return release
