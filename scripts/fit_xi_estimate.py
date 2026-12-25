"""Recalcula `XI_TABLE` (`gronestats/analysis/xi_estimate.py`) desde Liga 1 y mide cuánto acierta. Solo lee: no escribe nada ni descarga nada.

Qué se ajusta. Las fichas de DeChalaca de Liga 2 y 3 no traen posición ni formación, pero el orden de la lista de cada club sigue la cancha (arquero, defensas, medios, delanteros). En Liga 1
sí hay verdad: SofaScore da la posición media de cada jugador en el partido (`average_positions.average_x/average_y`, 0-100, perspectiva del propio equipo: x de 0 en el arco propio a 100 en
el rival). La tabla es la media de esa posición por lugar entre los titulares de la lista (índice 0 = el primero de la lista = el arquero; 1 a 10, los de campo). No se estima ninguna formación.

Cruce. Igual que los guiones de medición: cada ficha de Liga 1 (`curated/matches` y `curated/lineups`) se une con el partido del bundle por `match_to_bundle` (club y fecha ±1 día) y cada
titular con su fila de `average_positions` por el dorsal (solo si ese dorsal es único en el club y el partido). Entra un club-partido solo si la lista trae exactamente 11 titulares y los 11
cruzan con posición media: es la misma regla con la que `estimate_positions` decide si dibuja. El lugar es el del titular entre los titulares (0 a 10), por el orden de las filas de la ficha.
Ese orden se cuenta aquí por `equipo` tal como viene en la fuente (titulares y suplentes juntos) y sin quitar filas repetidas; el paquete de competiciones (`seq` de `lineups`) cuenta por club
canónico y quita las repetidas con `dedupe_lineups`. En Liga 1 2022-2026 no hay diferencia: de 3.252 club-partidos, ninguno tiene dos grafías del club, un jugador repetido ni un lugar distinto
con un método u otro (medido con la misma regla de 11 titulares), así que la tabla ajustada aquí es la que el estimador aplica a `seq`.

Qué se mide. Cada titular se coloca en el par de su lugar y se compara con su posición media real. Se informan dos cosas, que no son lo mismo: la DISTANCIA al sitio real (euclídea, en metros:
1 unidad de x son 1,05 m y 1 de y son 0,68 m) y el error POR EJE (a lo largo y a lo ancho por separado, que parece menor porque cada eje mide solo una parte del desvío). «Acierta» es estar a
menos de 10 m: por distancia, algo más de la mitad de los jugadores de campo; por eje, tres de cada cuatro o más.

    py -3.11 scripts/fit_xi_estimate.py           # imprime la tabla (2022-2026) y la validación (entrena 2022-24, prueba 2025-26)
    py -3.11 scripts/fit_xi_estimate.py --check   # además sale con código 1 si la tabla impresa no es XI_TABLE
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:   # el script vive en scripts/: el paquete gronestats está un nivel arriba
    sys.path.insert(0, str(ROOT))

DATA = ROOT / "gronestats" / "data"
LIGA1 = DATA / "Liga 1 Peru"
ALIASES = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "dechalaca_alias_equipos.csv"

SEASONS = (2022, 2023, 2024, 2025, 2026)
TRAIN_SEASONS, TEST_SEASONS = (2022, 2023, 2024), (2025, 2026)
PLACES = 11
# Una unidad de 0-100 son 105 m a lo largo (x) y 68 m a lo ancho (y): metros aproximados de una cancha reglamentaria
METERS_X, METERS_Y = 1.05, 0.68
WITHIN = 10.0   # el umbral de «acierta»: a menos de 10 m


def load_starters(seasons: tuple[int, ...] | list[int] = SEASONS) -> pd.DataFrame:
    """Un titular por fila: `season, match_id, team_id, rank, position, average_x, average_y`.

    `rank` es su lugar entre los titulares de la lista de su club en la ficha (0 a 10). Solo entran los club-partido de 11 titulares que cruzan los 11 con su posición media."""
    from gronestats.api.store import Store
    from gronestats.scrapers.dechalaca.mapping import bundle_aliases, load_aliases, match_to_bundle, norm_team

    release = Store(LIGA1 / "web", None).release
    matches = release.q("SELECT * FROM matches")
    teams = release.q("SELECT * FROM teams")
    truth = release.q("SELECT season, match_id, team_id, shirt_number, position, average_x, average_y FROM average_positions WHERE is_starter")
    aliases = {**bundle_aliases(teams), **load_aliases(ALIASES)}
    truth = truth[~truth.duplicated(["season", "match_id", "team_id", "shirt_number"], keep=False)].dropna(subset=["average_x", "average_y"])   # un dorsal repetido no identifica a nadie

    pieces = []
    for season in seasons:
        folder = LIGA1 / str(season) / "dechalaca" / "curated"
        if not (folder / "lineups.parquet").exists() or not (matches["season"] == season).any():
            continue
        sheet_matches, lineups = pd.read_parquet(folder / "matches.parquet"), pd.read_parquet(folder / "lineups.parquet")
        ficha = sheet_matches.rename(columns={"match_uid": "slug"})[["slug", "fecha", "local", "visitante", "dt_local", "dt_visitante"]]
        rows, _ = match_to_bundle(ficha, matches[matches["season"] == season], aliases)
        slug_to_match = {row["slug"]: row["match_id"] for row in rows}
        lineups = lineups.copy()
        lineups["seq"] = lineups.groupby(["match_uid", "equipo"]).cumcount()    # el lugar en la lista del club, titulares y suplentes juntos: el `seq` del bundle de competiciones
        lineups = lineups[lineups["es_titular"].fillna(False).astype(bool)]
        lineups["match_id"] = lineups["match_uid"].map(slug_to_match)
        lineups["team_id"] = lineups["equipo"].map(lambda name: aliases.get(norm_team(name)))
        lineups = lineups.dropna(subset=["match_id", "team_id"]).astype({"match_id": int, "team_id": int})
        lineups = lineups.groupby(["match_uid", "equipo"]).filter(lambda starters: len(starters) == PLACES)   # exactamente 11 titulares en la lista, como exige el estimador
        lineups["rank"] = lineups.groupby(["match_uid", "equipo"])["seq"].rank(method="first").astype(int) - 1
        lineups["season"] = season
        pieces.append(lineups[["season", "match_id", "team_id", "rank", "dorsal"]])
    starters = pd.concat(pieces, ignore_index=True)
    joined = starters.merge(truth, left_on=["season", "match_id", "team_id", "dorsal"], right_on=["season", "match_id", "team_id", "shirt_number"], how="inner")
    joined = joined.groupby(["season", "match_id", "team_id"]).filter(lambda team: len(team) == PLACES and team["rank"].nunique() == PLACES)
    return joined[["season", "match_id", "team_id", "rank", "position", "average_x", "average_y"]].reset_index(drop=True)


def fit_table(frame: pd.DataFrame, ranks: int = PLACES) -> tuple[tuple[float, float], ...]:
    """La media de `average_x` y `average_y` por lugar (0 a `ranks - 1`), con un decimal. Falla si falta algún lugar."""
    means = frame.groupby("rank")[["average_x", "average_y"]].mean()
    missing = [place for place in range(ranks) if place not in means.index]
    if missing:
        raise ValueError(f"faltan datos de los lugares {missing}: no se puede ajustar la tabla")
    return tuple((round(float(means.loc[place, "average_x"]), 1), round(float(means.loc[place, "average_y"]), 1)) for place in range(ranks))


def _metrics(error_m: np.ndarray) -> dict[str, float]:
    """Error absoluto en metros (columnas: a lo largo, a lo ancho) → la DISTANCIA al sitio real (`dist_*`: media, mediana, percentil 75 y fracción a menos de 10 m) y el error POR EJE
    (`mean_x`, `median_x`, `within_x` y los `_y`: cada eje por separado)."""
    distance = np.hypot(error_m[:, 0], error_m[:, 1])
    return {
        "n": float(len(error_m)),
        "dist_mean": float(distance.mean()), "dist_median": float(np.median(distance)), "dist_p75": float(np.percentile(distance, 75)), "dist_within": float((distance <= WITHIN).mean()),
        "mean_x": float(error_m[:, 0].mean()), "mean_y": float(error_m[:, 1].mean()),
        "median_x": float(np.median(error_m[:, 0])), "median_y": float(np.median(error_m[:, 1])),
        "within_x": float((error_m[:, 0] <= WITHIN).mean()), "within_y": float((error_m[:, 1] <= WITHIN).mean()),
    }


def evaluate(frame: pd.DataFrame, train_seasons: tuple[int, ...] = TRAIN_SEASONS, test_seasons: tuple[int, ...] = TEST_SEASONS) -> dict[str, dict[str, float]]:
    """Entrena la tabla con `train_seasons` y mide el error de ubicar a cada titular de `test_seasons` en la posición de su lugar.

    Devuelve cuatro bloques: `field` (los 10 de campo con la tabla), `field_baseline` (los 10 de campo sin usar el orden: todos en el centro medio de la zona de campo del entrenamiento),
    `goalkeeper` (el lugar 0) y `all` (los 11), más `sizes` con los club-partido de cada tramo."""
    train, test = frame[frame["season"].isin(train_seasons)], frame[frame["season"].isin(test_seasons)]
    table = np.array(fit_table(train))
    scale = np.array([METERS_X, METERS_Y])
    truth = test[["average_x", "average_y"]].to_numpy()
    error = np.abs(table[test["rank"].to_numpy()] - truth) * scale
    outfield = (test["rank"] > 0).to_numpy()
    centre = train.loc[train["rank"] > 0, ["average_x", "average_y"]].mean().to_numpy()
    baseline = np.abs(centre - truth[outfield]) * scale
    teams = lambda part: float(part.groupby(["season", "match_id", "team_id"]).ngroups)   # noqa: E731
    return {
        "field": _metrics(error[outfield]), "field_baseline": _metrics(baseline), "goalkeeper": _metrics(error[~outfield]), "all": _metrics(error),
        "sizes": {"train_teams": teams(train), "test_teams": teams(test)},
    }


def format_metrics(label: str, m: dict[str, float]) -> str:
    """Dos líneas por grupo: la distancia al sitio real y, debajo, el error por eje."""
    return (f"  {label}: distancia al sitio real: media {m['dist_mean']:.1f} m · mediana {m['dist_median']:.1f} m · p75 {m['dist_p75']:.1f} m · a menos de 10 m: {m['dist_within']:.0%}  (n={int(m['n'])})\n"
            f"  {' ' * len(label)}  por eje (a lo largo / a lo ancho): error medio {m['mean_x']:.1f} / {m['mean_y']:.1f} m · mediana {m['median_x']:.1f} / {m['median_y']:.1f} m · "
            f"a menos de 10 m: {m['within_x']:.0%} / {m['within_y']:.0%}")


def render_table(table: tuple[tuple[float, float], ...]) -> str:
    """La tabla como el literal que va en `xi_estimate.py`."""
    lines = ["XI_TABLE: tuple[tuple[float, float], ...] = ("]
    for place, (x, y) in enumerate(table):
        lines.append(f"    ({x:.1f}, {y:.1f}),   # {place}: " + ("arquero" if place == 0 else f"de campo, lugar {place} de la lista"))
    lines.append(")")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="sale con código 1 si la tabla ajustada no es XI_TABLE")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")   # type: ignore[attr-defined]

    frame = load_starters(SEASONS)
    teams = frame.groupby(["season", "match_id", "team_id"]).ngroups
    print(f"Liga 1 {SEASONS[0]}-{SEASONS[-1]}: {teams} club-partidos con 11 titulares cruzados con su posición media ({len(frame)} titulares)")
    print("por temporada:", {int(s): int(g.groupby(['match_id', 'team_id']).ngroups) for s, g in frame.groupby("season")})

    table = fit_table(frame)
    print("\nTabla ajustada con todas las temporadas (la constante del módulo):\n")
    print(render_table(table))

    result = evaluate(frame)
    print(f"\nValidación: entrena con {list(TRAIN_SEASONS)} ({int(result['sizes']['train_teams'])} club-partidos) y prueba con {list(TEST_SEASONS)} ({int(result['sizes']['test_teams'])}).")
    print("Qué tan lejos queda cada titular de su posición media real al ubicarlo en el par de su lugar de la lista (x a lo largo, 105 m; y a lo ancho, 68 m):")
    for label, key in (("de campo, con el orden", "field"), ("de campo, sin el orden (referencia)", "field_baseline"), ("arquero (lugar 0)", "goalkeeper"), ("los 11 titulares", "all")):
        print(format_metrics(label, result[key]))

    if args.check:
        from gronestats.analysis.xi_estimate import XI_TABLE

        if tuple(table) != tuple(XI_TABLE):
            print("\nXI_TABLE del módulo NO coincide con la tabla ajustada: actualizarla con el literal de arriba.")
            return 1
        print("\nXI_TABLE del módulo coincide con la tabla ajustada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
