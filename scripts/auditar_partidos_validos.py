"""Auditoría de solo lectura: «¿cuál fue el partido válido?» en Liga 1, 2 y 3.

No escribe nada. Lista, con su evidencia, los candidatos que la validación del paquete de competiciones NO detecta ya
(``competitions_validate``: pareja repetida más veces de las que prevé el formato DENTRO de un grupo, goles de la hoja ≠ marcador, tanda a medias):

1. Liga 1 (paquete web): una pareja que se cruza más de una vez en el mismo torneo corto (Apertura o Clausura son a una vuelta).
2. Liga 1: la ficha de DeChalaca (curated) y el partido del paquete web tienen marcadores distintos (cruce por el alias del club y la fecha ±1 día).
3. Liga 1 (fichas): la misma pareja dos veces en la misma fase de DeChalaca.
4. Liga 2 y 3 (paquete de competiciones): la misma pareja en dos grupos distintos de la misma fase, o dos partidos de la misma pareja el mismo día.
5. Lo anulado, adjudicado, cancelado o aplazado (Liga 1) y los W.O. (Liga 2 y 3): no son errores, pero hay que saber qué partido cuenta.

Uso: ``py -3.11 scripts/auditar_partidos_validos.py [--solo-candidatos]``. Lee ``gronestats/data`` y ``docs/recursos-dashboard/datos-de-apoyo``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "gronestats" / "data"
SUPPORT = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo"
LIGA1_WEB = DATA / "Liga 1 Peru" / "web" / "current"
COMPETITIONS = DATA / "competiciones" / "web" / "current"
TOURNAMENT_OF_PHASE = {"apertura": "Apertura", "clausura": "Clausura"}


def _pair(a: object, b: object) -> tuple[str, str]:
    return tuple(sorted((str(a), str(b))))  # type: ignore[return-value]


def liga1_repeated_pairs(matches: pd.DataFrame, names: dict[int, str]) -> list[str]:
    out = []
    frame = matches.assign(pair=[_pair(h, a) for h, a in zip(matches["home_id"], matches["away_id"])])
    for (season, tournament, pair), group in frame.groupby(["season", "tournament", "pair"]):
        if len(group) > 1:
            rows = "; ".join(f"{r.match_id} {r.date} {names.get(int(r.home_id), r.home_id)} {r.home_score}-{r.away_score} {names.get(int(r.away_id), r.away_id)} [{r.status}]" for r in group.itertuples())
            out.append(f"Liga 1 {season} {tournament}: la pareja se cruza {len(group)} veces en un torneo a una vuelta: {rows}")
    return out


def liga1_unusual(matches: pd.DataFrame, names: dict[int, str]) -> list[str]:
    odd = matches[matches["status"].notna() & ~matches["status"].isin(["finished"])]  # sin estado: partido normal de temporadas viejas
    return [f"Liga 1 {r.season} {r.tournament} {r.match_id} {r.date} {names.get(int(r.home_id), r.home_id)} {r.home_score}-{r.away_score} {names.get(int(r.away_id), r.away_id)}: estado «{r.status}»"
            for r in odd.sort_values(["season", "date"]).itertuples()]


def liga1_sheets_vs_bundle(matches: pd.DataFrame, names: dict[int, str]) -> tuple[list[str], list[str]]:
    """Marcadores distintos entre la ficha y el paquete, y parejas repetidas en una misma fase de las fichas."""
    alias_path = SUPPORT / "dechalaca_alias_equipos.csv"
    aliases = pd.read_csv(alias_path, dtype=str, keep_default_na=False, encoding="utf-8-sig") if alias_path.exists() else pd.DataFrame(columns=["dechalaca_nombre", "team_id"])
    to_id = {row.dechalaca_nombre: int(row.team_id) for row in aliases.itertuples() if row.team_id.isdigit()}
    by_name = {name: team for team, name in names.items()}
    contradictions, repeated = [], []
    for path in sorted((DATA / "Liga 1 Peru").glob("*/dechalaca/curated/matches.parquet")):
        season = int(path.parts[-4])
        sheets = pd.read_parquet(path)
        sheets = sheets.assign(pair=[_pair(h, a) for h, a in zip(sheets["local"], sheets["visitante"])])
        for (fase, pair), group in sheets.groupby(["fase", "pair"]):
            if fase in TOURNAMENT_OF_PHASE and len(group) > 1:
                repeated.append(f"Liga 1 {season} {fase} (fichas): {' / '.join(pair)} aparece {len(group)} veces: " + "; ".join(f"{r.match_uid} {r.fecha_iso} {r.goles_local}-{r.goles_visitante}" for r in group.itertuples()))
        mine = matches[matches["season"] == season]
        for sheet in sheets.itertuples():
            home, away = to_id.get(sheet.local, by_name.get(sheet.local)), to_id.get(sheet.visitante, by_name.get(sheet.visitante))
            if home is None or away is None or pd.isna(sheet.fecha_iso) or pd.isna(sheet.goles_local) or bool(sheet.walkover):
                continue
            day = pd.Timestamp(sheet.fecha_iso)
            near = mine[(mine["home_id"] == home) & (mine["away_id"] == away) & ((pd.to_datetime(mine["date"]) - day).abs() <= pd.Timedelta(days=1))]
            for game in near.itertuples():
                if pd.notna(game.home_score) and (int(game.home_score), int(game.away_score)) != (int(sheet.goles_local), int(sheet.goles_visitante)):
                    contradictions.append(f"Liga 1 {season}: ficha {sheet.match_uid} ({sheet.fecha_iso}) dice {sheet.goles_local}-{sheet.goles_visitante}; el paquete, partido {game.match_id} "
                                          f"{names.get(home, home)} {game.home_score}-{game.away_score} {names.get(away, away)} [{game.status}]")
    return contradictions, repeated


def competitions_candidates(matches: pd.DataFrame) -> tuple[list[str], list[str]]:
    frame = matches.assign(pair=[_pair(h, a) for h, a in zip(matches["home_key"], matches["away_key"])])
    cross, same_day = [], []
    for (liga, season, phase, pair), group in frame.groupby(["liga", "season", "phase", "pair"]):
        if group["group_key"].nunique() > 1:
            cross.append(f"{liga} {season} {phase}: {' / '.join(pair)} en {group['group_key'].nunique()} grupos: " + "; ".join(f"{r.slug} [{r.group_key}] {r.home_score}-{r.away_score}" for r in group.itertuples()))
    for (liga, season, date, pair), group in frame.dropna(subset=["date"]).groupby(["liga", "season", "date", "pair"]):
        if len(group) > 1:
            same_day.append(f"{liga} {season} {date}: {' / '.join(pair)} {len(group)} partidos el mismo día: " + "; ".join(f"{r.slug} [{r.phase}/{r.group_key}] {r.home_score}-{r.away_score}" for r in group.itertuples()))
    return cross, same_day


def competitions_walkovers(matches: pd.DataFrame) -> list[str]:
    wo = matches[matches["walkover"].astype(bool)]
    return [f"{liga} {season}: {n} partidos W.O." for (liga, season), n in wo.groupby(["liga", "season"]).size().items()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--solo-candidatos", action="store_true", help="No lista lo anulado, adjudicado ni los W.O.")
    args = parser.parse_args(argv)
    sections: list[tuple[str, list[str]]] = []
    if (LIGA1_WEB / "matches.parquet").exists():
        matches = pd.read_parquet(LIGA1_WEB / "matches.parquet")
        teams = pd.read_parquet(LIGA1_WEB / "teams.parquet")
        names = {int(t): str(n) for t, n in zip(teams["team_id"], teams["name"])}
        sections.append(("1. Liga 1: pareja repetida en un torneo a una vuelta", liga1_repeated_pairs(matches, names)))
        contradictions, repeated = liga1_sheets_vs_bundle(matches, names)
        sections.append(("2. Liga 1: marcador de la ficha distinto del paquete", contradictions))
        sections.append(("3. Liga 1: pareja repetida en una fase de las fichas", repeated))
        if not args.solo_candidatos:
            sections.append(("5a. Liga 1: partidos no jugados con normalidad (referencia)", liga1_unusual(matches, names)))
    else:
        print(f"AVISO: no existe {LIGA1_WEB}", file=sys.stderr)
    if (COMPETITIONS / "matches.parquet").exists():
        comp = pd.read_parquet(COMPETITIONS / "matches.parquet")
        cross, same_day = competitions_candidates(comp)
        sections.append(("4a. Liga 2/3: la misma pareja en dos grupos de una fase", cross))
        sections.append(("4b. Liga 2/3: la misma pareja dos veces el mismo día", same_day))
        if not args.solo_candidatos:
            sections.append(("5b. Liga 2/3: W.O. por liga y temporada (referencia)", competitions_walkovers(comp)))
    else:
        print(f"AVISO: no existe {COMPETITIONS}", file=sys.stderr)
    for title, lines in sections:
        print(f"\n== {title}: {len(lines)}")
        for line in lines:
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
