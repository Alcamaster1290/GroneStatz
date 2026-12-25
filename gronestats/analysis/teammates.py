"""Compañeros de equipo: cuánto coinciden en la cancha, qué zona comparten y cómo le va al equipo cuando juegan juntos.

La fuente no trae pases entre jugadores ni el minuto de los cambios, así que lo que aquí se llama «sinergia» es una asociación de resultados, no química de pases:

- **Minutos juntos (estimados).** Un titular ocupa de 0 a sus minutos; un suplente, de (duración del partido − sus minutos) al final. Un suplente que luego salió queda aproximado.
- **Con y sin.** Entre dos jugadores del mismo equipo se miran los partidos del equipo en que ambos estaban en el club (de la primera aparición del segundo en llegar a la última del primero
  en irse): «juntos» si los dos jugaron ``MIN_MINUTES`` o más y «uno solo» si solo uno de los dos lo hizo. No hay datos por minuto, así que la comparación es por partido.
- **Sobre lo esperado.** Los puntos de cada partido se miden contra los que el Elo (con altitud, el mismo del simulador) esperaba antes de jugarlo, para que enfrentar a los mejores
  no castigue a nadie. La sinergia es la diferencia de esos puntos sobre lo esperado entre «juntos» y «uno solo», encogida hacia cero cuando hay pocos partidos
  (``n / (n + SHRINK)`` con n la media armónica de los dos grupos) y con un intervalo del 90 % (t de Welch): si el intervalo cruza el cero no se dice mejor ni peor.
- **Zona.** Distancia entre las posiciones medias en los partidos que jugaron juntos y similitud (coseno) entre sus heatmaps.

Una asociación no es una causa: los dos suelen coincidir porque el entrenador los pone juntos, y lo que cambia cuando falta uno también depende de quién lo reemplaza.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats

from gronestats.analysis.title_race import Elo, EloParams, _edge, chronological

MIN_MINUTES = 20  # minutos para contar un partido como «jugó»
SHRINK = 6.0  # partidos de «peso» del encogimiento de la sinergia hacia cero
INTERVAL_LEVEL = 0.90  # nivel del intervalo de la sinergia (t de Welch); medido en datos reales, ver ``shrunk_difference``
GRID = 20 # la cuadrícula del heatmap (cuadros de 5 unidades de la cancha de 100 × 100)
FIELD_M = (105.0, 68.0)  # metros: largo (x) y ancho (y)
CAREER = 0  # ``season`` de la fila que junta todas las temporadas


def match_length(minutes: Iterable[float]) -> float:
    """Duración estimada del partido: 90 minutos o lo que más jugó alguien (con el descuento)."""
    return max([90.0, *(float(value) for value in minutes)])


def interval(minutes: float, started: bool, length: float) -> tuple[float, float]:
    """Tramo del partido en que estuvo en la cancha: de 0 a sus minutos si fue titular, de (duración − minutos) al final si entró."""
    minutes = min(float(minutes), length)
    return (0.0, minutes) if started else (length - minutes, length)


def overlap_minutes(first: tuple[float, float], second: tuple[float, float]) -> float:
    return max(0.0, min(first[1], second[1]) - max(first[0], second[0]))


def team_results(frame: pd.DataFrame, params: EloParams) -> pd.DataFrame:
    """Una fila por equipo y partido jugado (sin anulados ni adjudicados): puntos, puntos que el Elo esperaba antes de jugarlo y diferencia de gol.

    ``frame`` es el de ``scenario.scenario_frame``. El Elo se recorre en orden cronológico con las mismas reglas que el simulador."""
    elo = Elo(params)
    rows = []
    for row in chronological(frame[frame["home_score"].notna() & frame["away_score"].notna() & ~frame["awarded"]]).itertuples():
        elo.new_season(row.season)
        home, away, edge = int(row.home_id), int(row.away_id), _edge(row)
        win, draw, lose = elo.outcome(home, away, edge)
        diff = int(row.home_score) - int(row.away_score)
        points_home, points_away = (3, 0) if diff > 0 else (1, 1) if diff == 0 else (0, 3)
        rows.append((int(row.season), int(row.match_id), home, row.date, points_home, 3 * win + draw, diff))
        rows.append((int(row.season), int(row.match_id), away, row.date, points_away, 3 * lose + draw, -diff))
        elo.update(home, away, row.home_score, row.away_score, edge)
    return pd.DataFrame(rows, columns=["season", "match_id", "team_id", "date", "points", "expected", "goal_diff"])


def xg_difference(shots: pd.DataFrame) -> pd.DataFrame:
    """xG a favor menos xG en contra de cada equipo en cada partido (``shots`` trae ``season, match_id, team_id, xg``); falta si el partido no tiene xG."""
    made = shots.groupby(["season", "match_id", "team_id"], as_index=False)["xg"].sum()
    total = made.groupby(["season", "match_id"])["xg"].transform("sum")
    made["xg_diff"] = 2 * made["xg"] - total  # propio − rival, con solo dos equipos por partido
    return made[["season", "match_id", "team_id", "xg_diff"]]


def heat_grids(heat: pd.DataFrame) -> dict[tuple[int, int], np.ndarray]:
    """Heatmap de cada jugador y temporada como vector de ``GRID × GRID`` cuadros (``x`` por columna, ``y`` por fila), de ``heat`` con ``season, player_id, x, y``."""
    step = 100 // GRID
    frame = heat.dropna(subset=["x", "y"])
    ix = np.minimum((frame["x"].to_numpy(dtype=float) // step).astype(int), GRID - 1).clip(0)
    iy = np.minimum((frame["y"].to_numpy(dtype=float) // step).astype(int), GRID - 1).clip(0)
    cell = iy * GRID + ix
    grids: dict[tuple[int, int], np.ndarray] = {}
    for (season, player), index in frame.groupby(["season", "player_id"]).indices.items():
        grids[(int(season), int(player))] = np.bincount(cell[index], minlength=GRID * GRID).astype(float)
    return grids


def cosine(first: np.ndarray, second: np.ndarray) -> float | None:
    norm = float(np.linalg.norm(first) * np.linalg.norm(second))
    return None if norm == 0 else float(np.dot(first, second) / norm)


def shrunk_difference(together: np.ndarray, apart: np.ndarray, shrink: float = SHRINK) -> tuple[float, float, float] | None:
    """Media de ``together`` menos media de ``apart``, encogida hacia cero según el tamaño de los dos grupos, con su intervalo del ``INTERVAL_LEVEL`` (t de Welch). Hacen falta dos partidos en cada grupo.

    Medido con los datos reales de Liga 1 (2022-2026; parejas con 5 o más partidos juntos y 3 o más con uno solo): el encogimiento (``SHRINK``) multiplica el centro y los
    dos extremos por el mismo factor positivo, así que no cambia qué parejas salen claras. Lo que decide es el nivel y la forma del intervalo. Con la normal del 95 % salía
    «sin diferencia clara» el 90,7 %, pero al repartir al azar los mismos partidos entre «juntos» y «uno solo» ya salían «claras» el 7,9 %: la normal queda corta con
    pocos partidos. La t de Welch del 90 % deja 88,1 % sin diferencia clara, acierta el signo de la mitad siguiente de la temporada el 57,5 % de las veces (azar: 50 %) y
    su tasa de falsos positivos bajo reparto al azar es 10,4 %, la nominal. La señal real es pequeña: la sinergia verdadera entre parejas ronda 0,16 puntos por
    partido contra un error típico de 0,64, y la correlación entre mitades de temporada es 0,04."""
    n_together, n_apart = len(together), len(apart)
    if n_together < 2 or n_apart < 2:
        return None
    difference = float(np.mean(together) - np.mean(apart))
    var_together, var_apart = float(np.var(together, ddof=1)) / n_together, float(np.var(apart, ddof=1)) / n_apart
    error = math.sqrt(var_together + var_apart)
    weight = 2 * n_together * n_apart / (n_together + n_apart)
    factor = weight / (weight + shrink)
    half = interval_quantile(var_together, var_apart, n_together, n_apart) * error
    return difference * factor, (difference - half) * factor, (difference + half) * factor


def interval_quantile(var_together: float, var_apart: float, n_together: int, n_apart: int, level: float = INTERVAL_LEVEL) -> float:
    """Cuantil de la t de Welch (grados de libertad de Welch-Satterthwaite) para el intervalo bilateral de ``level``. Con pocos partidos la normal queda corta y
    daba «claras» de más: bajo un reparto al azar de los mismos partidos, el intervalo «del 95 %» normal marcaba 7,9 % de las parejas y el de la t, 5,7 %."""
    spread = var_together + var_apart
    if spread == 0:
        return 0.0
    df = spread**2 / (var_together**2 / (n_together - 1) + var_apart**2 / (n_apart - 1))
    return float(stats.t.ppf(0.5 + level / 2, df))


@dataclass
class Piece:
    """Lo que dos jugadores tienen en común en una temporada, en el orden en que se sumarán para la carrera."""

    season: int
    team_id: int
    player: int
    mate: int
    with_points: list[float] = field(default_factory=list)
    with_expected: list[float] = field(default_factory=list)
    with_goal_diff: list[float] = field(default_factory=list)
    with_xg_diff: list[float] = field(default_factory=list)
    one_points: list[float] = field(default_factory=list)
    one_expected: list[float] = field(default_factory=list)
    one_goal_diff: list[float] = field(default_factory=list)
    one_xg_diff: list[float] = field(default_factory=list)
    together_minutes: float = 0.0
    player_minutes: float = 0.0
    mate_minutes: float = 0.0
    starts_together: int = 0
    distance: list[float] = field(default_factory=list)
    lane_gap: list[float] = field(default_factory=list)


def _mean(values: list[float]) -> float | None:
    clean = [value for value in values if not math.isnan(value)]
    return float(np.mean(clean)) if clean else None


def summarize(pieces: list[Piece], grids: dict[tuple[int, int], np.ndarray], reverse: bool = False, season: int | None = None) -> dict:
    """Una fila de la tabla de parejas a partir de una o varias temporadas (la carrera). ``reverse`` mira la pareja desde el otro jugador; ``season`` la rotula (por omisión la de la primera pieza)."""
    first = pieces[0]
    player, mate = (first.mate, first.player) if reverse else (first.player, first.mate)
    together = sum(piece.together_minutes for piece in pieces)
    minutes_player = sum(piece.mate_minutes if reverse else piece.player_minutes for piece in pieces)
    minutes_mate = sum(piece.player_minutes if reverse else piece.mate_minutes for piece in pieces)

    def joined(name: str) -> list[float]:
        return [value for piece in pieces for value in getattr(piece, name)]

    with_points, with_expected = np.array(joined("with_points")), np.array(joined("with_expected"))
    one_points, one_expected = np.array(joined("one_points")), np.array(joined("one_expected"))
    sums = {}
    for key in ("with", "one"):
        sums[key] = {"points": joined(f"{key}_points"), "goal_diff": joined(f"{key}_goal_diff"), "xg_diff": joined(f"{key}_xg_diff")}
    synergy = shrunk_difference(with_points - with_expected, one_points - one_expected)
    grid_player = sum((grids[(piece.season, player)] for piece in pieces if (piece.season, player) in grids), np.zeros(GRID * GRID))
    grid_mate = sum((grids[(piece.season, mate)] for piece in pieces if (piece.season, mate) in grids), np.zeros(GRID * GRID))
    return {
        "season": first.season if season is None else season,
        "player_id": player,
        "mate_id": mate,
        "team_id": pieces[-1].team_id,
        "n_with": len(with_points),
        "n_one": len(one_points),
        "starts_together": sum(piece.starts_together for piece in pieces),
        "minutes_together": round(together, 1),
        "share_of_player": None if minutes_player == 0 else round(together / minutes_player, 4),
        "share_of_mate": None if minutes_mate == 0 else round(together / minutes_mate, 4),
        "pts_with": _mean(sums["with"]["points"]),
        "pts_one": _mean(sums["one"]["points"]),
        "pae_with": _mean(list(with_points - with_expected)),
        "pae_one": _mean(list(one_points - one_expected)),
        "gd_with": _mean(sums["with"]["goal_diff"]),
        "gd_one": _mean(sums["one"]["goal_diff"]),
        "xgd_with": _mean(sums["with"]["xg_diff"]),
        "xgd_one": _mean(sums["one"]["xg_diff"]),
        "distance_m": _mean(joined("distance")),
        "lane_gap_m": _mean(joined("lane_gap")),
        "heat_overlap": cosine(grid_player, grid_mate),
        "synergy": None if synergy is None else synergy[0],
        "synergy_low": None if synergy is None else synergy[1],
        "synergy_high": None if synergy is None else synergy[2],
    }


def pair_pieces(appearances: pd.DataFrame, results: pd.DataFrame, positions: pd.DataFrame | None = None) -> list[Piece]:
    """Para cada pareja de jugadores del mismo equipo y temporada, lo que comparten (``Piece``). ``appearances`` trae ``season, match_id, team_id, player_id, minutes, started``;
    ``results``, lo de ``team_results`` más ``xg_diff`` si se tiene; ``positions``, ``season, match_id, player_id, x, y`` (posición media en el partido)."""
    results = results.sort_values(["season", "team_id", "date", "match_id"]).copy()
    results["order"] = results.groupby(["season", "team_id"]).cumcount()
    if "xg_diff" not in results.columns:
        results["xg_diff"] = np.nan
    played = appearances[appearances["minutes"] > 0].sort_values("minutes").drop_duplicates(["season", "match_id", "team_id", "player_id"], keep="last")
    played = played.merge(results[["season", "match_id", "team_id"]], on=["season", "match_id", "team_id"], how="inner")  # solo partidos con resultado
    if positions is not None and not positions.empty:
        played = played.merge(positions[["season", "match_id", "player_id", "x", "y"]].drop_duplicates(["season", "match_id", "player_id"]), on=["season", "match_id", "player_id"], how="left")
    else:
        played = played.assign(x=np.nan, y=np.nan)
    pieces: list[Piece] = []
    for (season, team), group in results.groupby(["season", "team_id"]):
        matches = group.sort_values("order")
        match_ids = [int(value) for value in matches["match_id"]]
        column = {match_id: index for index, match_id in enumerate(match_ids)}
        points, expected = matches["points"].to_numpy(dtype=float), matches["expected"].to_numpy(dtype=float)
        goal_diff, xg_diff = matches["goal_diff"].to_numpy(dtype=float), matches["xg_diff"].to_numpy(dtype=float)
        squad = played[(played["season"] == season) & (played["team_id"] == team)]
        players = sorted({int(value) for value in squad["player_id"]})
        if len(players) < 2:
            continue
        row_of = {player: index for index, player in enumerate(players)}
        shape = (len(players), len(match_ids))
        minutes, started = np.zeros(shape), np.zeros(shape, dtype=bool)
        x, y = np.full(shape, np.nan), np.full(shape, np.nan)
        for item in squad.itertuples():
            r, c = row_of[int(item.player_id)], column[int(item.match_id)]
            minutes[r, c], started[r, c] = float(item.minutes), bool(item.started)
            x[r, c], y[r, c] = item.x, item.y
        length = np.maximum(90.0, minutes.max(axis=0))
        start = np.where(started, 0.0, length - minutes)
        end = np.where(started, np.minimum(minutes, length), length)
        present = minutes > 0
        first_match = np.array([np.argmax(present[r]) for r in range(len(players))])
        last_match = np.array([len(match_ids) - 1 - np.argmax(present[r][::-1]) for r in range(len(players))])
        for a in range(len(players)):
            for b in range(a + 1, len(players)):
                low, high = max(first_match[a], first_match[b]), min(last_match[a], last_match[b])
                if low > high:
                    continue
                window = slice(low, high + 1)
                in_a, in_b = minutes[a, window] >= MIN_MINUTES, minutes[b, window] >= MIN_MINUTES
                both, one = in_a & in_b, in_a ^ in_b
                share = np.maximum(0.0, np.minimum(end[a, window], end[b, window]) - np.maximum(start[a, window], start[b, window])) * (present[a, window] & present[b, window])
                piece = Piece(int(season), int(team), players[a], players[b])
                piece.together_minutes = float(share.sum())
                piece.player_minutes, piece.mate_minutes = float(minutes[a, window].sum()), float(minutes[b, window].sum())
                piece.starts_together = int((started[a, window] & started[b, window] & present[a, window] & present[b, window]).sum())
                for name, mask in (("with", both), ("one", one)):
                    getattr(piece, f"{name}_points").extend(points[window][mask])
                    getattr(piece, f"{name}_expected").extend(expected[window][mask])
                    getattr(piece, f"{name}_goal_diff").extend(goal_diff[window][mask])
                    getattr(piece, f"{name}_xg_diff").extend(xg_diff[window][mask])
                known = both & ~np.isnan(x[a, window]) & ~np.isnan(x[b, window])
                if known.any():
                    dx = (x[a, window][known] - x[b, window][known]) * FIELD_M[0] / 100
                    dy = (y[a, window][known] - y[b, window][known]) * FIELD_M[1] / 100
                    piece.distance.extend(np.hypot(dx, dy))
                    piece.lane_gap.extend(np.abs(dy))
                if piece.together_minutes > 0 or both.any():
                    pieces.append(piece)
    return pieces


def pair_table(pieces: list[Piece], grids: dict[tuple[int, int], np.ndarray]) -> pd.DataFrame:
    """La tabla de parejas: una fila por jugador, compañero y temporada (las dos direcciones) y otra de carrera (``season`` 0) por cada pareja que coincidió en más de una temporada."""
    rows = []
    seasons: dict[tuple[int, int, int], list[Piece]] = {}
    careers: dict[tuple[int, int], list[Piece]] = {}
    for piece in pieces:
        seasons.setdefault((piece.season, piece.player, piece.mate), []).append(piece)  # dos clubes en la misma temporada se suman
        careers.setdefault((piece.player, piece.mate), []).append(piece)
    for (season, _, _), group in seasons.items():
        rows.append(summarize(group, grids, season=season))
        rows.append(summarize(group, grids, reverse=True, season=season))
    for group in careers.values():
        ordered = sorted(group, key=lambda piece: piece.season)
        rows.append(summarize(ordered, grids, season=CAREER))
        rows.append(summarize(ordered, grids, reverse=True, season=CAREER))
    return pd.DataFrame(rows)
