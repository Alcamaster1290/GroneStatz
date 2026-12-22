"""Informe de solo lectura: extranjeros por temporada y club a partir de un release de Liga 1 que trae ``player_nationality`` (esquema 1.27.0).

Por temporada y club: jugadores con minutos, cuántos son extranjeros, cuántos desconocidos (sin fila en ``player_nationality`` o con ``is_foreign`` nulo) y el % extranjero, que es
minutos de extranjeros / minutos del club (todos sus jugadores, también los desconocidos). Un jugador que pasó por dos clubes en la misma temporada cuenta en los dos, con los
minutos de cada uno, y UNA sola vez en la fila «(liga)». Es retroactivo: quien figura como peruano en cualquier temporada cuenta como peruano en todas las suyas. ``is_foreign`` es una ESTIMACIÓN (un país por fila; ``analysis/nationality.py``): un doble nacional sin la peruana registrada cuenta como extranjero.

No escribe nada ni abre la red; solo lee ``player_match``, ``player_nationality`` y ``teams`` del release.

    py -3.11 scripts/extranjeros_por_club.py                                   # release actual (gronestats/data/Liga 1 Peru/web/current)
    py -3.11 scripts/extranjeros_por_club.py --release-dir <carpeta> --season 2026
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RELEASE = ROOT / "gronestats" / "data" / "Liga 1 Peru" / "web" / "current"
COLUMNS = ("season", "team_id", "club", "players", "foreign", "unknown", "minutes", "foreign_minutes", "pct_foreign")


def _flagged(player_match: pd.DataFrame, nationality: pd.DataFrame) -> pd.DataFrame:
    """Las filas con minutos (> 0) con ``minutes`` y ``flag`` (``is_foreign`` del jugador; nulo sin fila en la tabla o sin país)."""
    minutes = pd.to_numeric(player_match["minutesplayed"], errors="coerce")
    rows = player_match.loc[minutes > 0, ["season", "team_id", "player_id"]].assign(minutes=minutes[minutes > 0])
    flags = nationality.drop_duplicates("player_id").set_index("player_id")["is_foreign"]
    return rows.assign(flag=rows["player_id"].map(flags))


def _totals(per_player: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Una fila por ``keys`` con jugadores, extranjeros, desconocidos, minutos y % extranjero (``per_player``: una fila por jugador y clave, con ``minutes`` y ``flag``)."""
    foreign = per_player["flag"].map(lambda value: bool(value) if pd.notna(value) else False)
    per_player = per_player.assign(is_foreign=foreign, is_unknown=per_player["flag"].isna(), foreign_minutes=per_player["minutes"].where(foreign, 0.0))
    out = per_player.groupby(keys, as_index=False).agg(
        players=("player_id", "nunique"), foreign=("is_foreign", "sum"), unknown=("is_unknown", "sum"), minutes=("minutes", "sum"), foreign_minutes=("foreign_minutes", "sum"),
    )
    out["pct_foreign"] = (100 * out["foreign_minutes"] / out["minutes"].where(out["minutes"] > 0)).round(1)
    return out.astype({"players": "int64", "foreign": "int64", "unknown": "int64"})


def foreign_by_club(player_match: pd.DataFrame, nationality: pd.DataFrame, teams: pd.DataFrame | None = None) -> pd.DataFrame:
    """Una fila por temporada y club (``COLUMNS``), ordenada por temporada y % extranjero de mayor a menor. Solo cuentan las filas con minutos (> 0). ``pct_foreign`` va de 0 a
    100 y es nulo si el club no suma minutos. Quien pasó por dos clubes en la temporada cuenta en cada uno."""
    rows = _flagged(player_match, nationality)
    if rows.empty:
        return pd.DataFrame(columns=list(COLUMNS))
    out = _totals(rows.groupby(["season", "team_id", "player_id"], as_index=False).agg(minutes=("minutes", "sum"), flag=("flag", "first")), ["season", "team_id"])
    names = teams.drop_duplicates("team_id").set_index("team_id")["name"] if teams is not None and "name" in teams else pd.Series(dtype="object")
    out["club"] = out["team_id"].map(names).fillna(out["team_id"].astype(str))
    return out.sort_values(["season", "pct_foreign", "club"], ascending=[True, False, True], ignore_index=True)[list(COLUMNS)]


def foreign_by_season(player_match: pd.DataFrame, nationality: pd.DataFrame) -> pd.DataFrame:
    """Una fila por temporada con los jugadores ÚNICOS de la liga (quien pasó por dos clubes cuenta una sola vez, con la suma de sus minutos): ``season``, ``players``,
    ``foreign``, ``unknown``, ``minutes``, ``foreign_minutes`` y ``pct_foreign``."""
    rows = _flagged(player_match, nationality)
    if rows.empty:
        return pd.DataFrame(columns=["season", "players", "foreign", "unknown", "minutes", "foreign_minutes", "pct_foreign"])
    return _totals(rows.groupby(["season", "player_id"], as_index=False).agg(minutes=("minutes", "sum"), flag=("flag", "first")), ["season"])


def format_report(table: pd.DataFrame, league: pd.DataFrame | None = None) -> str:
    """El informe en texto, un bloque por temporada. Con ``league`` (``foreign_by_season``) cada bloque cierra con la fila «(liga)» de jugadores únicos."""
    lines: list[str] = []
    for season, block in table.groupby("season", sort=True):
        lines.append(f"\nTemporada {season}")
        lines.append(f"  {'club':<28} {'con min.':>8} {'extranj.':>8} {'descon.':>8} {'% extranjero':>13}")
        for row in block.itertuples(index=False):
            pct = "-" if pd.isna(row.pct_foreign) else f"{row.pct_foreign:.1f}"
            lines.append(f"  {str(row.club)[:28]:<28} {row.players:>8} {row.foreign:>8} {row.unknown:>8} {pct:>13}")
        total = None if league is None else league[league["season"] == season]
        if total is not None and not total.empty:
            row = total.iloc[0]
            pct_all = "-" if pd.isna(row["pct_foreign"]) else f"{row['pct_foreign']:.1f}"
            lines.append(f"  {'(liga)':<28} {int(row['players']):>8} {int(row['foreign']):>8} {int(row['unknown']):>8} {pct_all:>13}")
    lines.append("\n% extranjero = minutos de extranjeros / minutos del club. La fila (liga) cuenta una sola vez a quien pasó por dos clubes; la suma de los clubes puede ser mayor.")
    lines.append("«Extranjero» es una estimación: el dato trae un solo país por fila, así que un doble nacional sin la nacionalidad peruana registrada sale como extranjero. Y es retroactiva:")
    lines.append("quien figura como peruano en cualquier temporada cuenta como peruano en todas las suyas.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extranjeros por temporada y club de un release de Liga 1 (solo lectura).")
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--season", type=int, default=None, help="Solo esta temporada.")
    args = parser.parse_args(argv)
    folder = Path(args.release_dir)
    path = folder / "player_nationality.parquet"
    if not path.exists():
        print(f"{folder} no trae player_nationality.parquet (release anterior al esquema 1.27.0 o sin el país en el staging).", file=sys.stderr)
        return 2
    player_match = pd.read_parquet(folder / "player_match.parquet", columns=["season", "team_id", "player_id", "minutesplayed"])
    if args.season is not None:
        player_match = player_match[player_match["season"] == args.season]
    teams_path = folder / "teams.parquet"
    teams = pd.read_parquet(teams_path, columns=["team_id", "name"]) if teams_path.exists() else None
    nationality = pd.read_parquet(path)
    print(format_report(foreign_by_club(player_match, nationality, teams), foreign_by_season(player_match, nationality)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
