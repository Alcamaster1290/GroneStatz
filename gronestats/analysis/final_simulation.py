"""Simulación de las llaves finales: probabilidad de pasar cada llave y de ser campeón (o subcampeón), con los partidos ya jugados fijos y los demás simulados con el Elo.

Reutiliza lo del simulador del torneo (``scenario``): el mismo Elo con altitud, la misma incertidumbre de rating σ (una por equipo y simulación, compartida por todos sus partidos de
la fase final) y el mismo reparto de la diferencia de gol (gana por 1, 2 o 3 goles). De cada partido solo importan los puntos y la diferencia de gol, que es lo que decide una llave
(``final_stage.tie_winner``); los penales, cuando hacen falta, son una moneda al aire.

Reglas de este módulo (2026-11-29):
- Una llave con los dos partidos ya fijados (jugados o elegidos) se resuelve con ``tie_winner``; si queda empatada en todo y los datos no traen la tanda, la tanda se sortea.
- El local de la ida es el peor ubicado de la acumulada (``final_stage.hosts_second_leg``) salvo que el partido ya esté en los datos, que manda con su local y su visita.
- Un resultado elegido solo se admite en un partido cuyos dos equipos ya se conocen (las llaves posteriores se abren cuando la anterior queda decidida); si no, se ignora y se informa.
- La altitud de un partido es la sede habitual del local menos la del visitante, como en el torneo.
- El 1X2 de un partido (``odds``) sale de los ratings con que empieza la fase final, esté jugado o no: un partido jugado conserva la predicción que tenía antes de jugarse.
- Cada partido consume siempre los mismos números al azar, jugado o no (números aleatorios comunes): con la misma semilla, fijar un resultado no cambia el azar de los demás
  partidos, y el «antes» y el «después» de un partido se comparan sin ruido de muestreo.
- La predicción previa a un partido jugado (``simulate_before_each_match``) se calcula con solo los partidos estrictamente anteriores (orden por fecha y ``match_id``) fijos:
  los demás conservan su local y su visita de los datos pero pierden el marcador. No mira las hipótesis.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from gronestats.analysis.final_stage import Leg, Plan, TieSpec, tie_winner
from gronestats.analysis.title_race import MARGIN_PROBABILITIES, EloParams, expected_score, outcome_probabilities

DEFAULT_SIMULATIONS = 3000
LEGS = 2


@dataclass(frozen=True)
class RealLeg:
    """Un partido de la llave que ya está en los datos: jugado (con marcador) o solo programado."""

    match_id: int
    home: int
    away: int
    home_goals: int | None = None
    away_goals: int | None = None
    pens_home: int | None = None
    pens_away: int | None = None
    date: str | None = None
    status: str | None = None


@dataclass
class LegResult:
    number: int
    home: int | None  # ``None`` si todavía no se sabe quién es local (la llave depende de otra)
    away: int | None
    match_id: int | None = None
    date: str | None = None
    status: str | None = None
    score: tuple[int, int] | None = None
    pens: tuple[int, int] | None = None
    source: str | None = None  # «real» (de los datos) o «hipotesis» (elegido)
    odds: tuple[float, float, float] | None = None  # local, empate, visita según los ratings previos a la fase final (también en los jugados); solo si se saben local y visita
    pickable: bool = False


@dataclass
class TieResult:
    spec: TieSpec
    team_a: int | None  # los dos equipos solo si ya se conocen
    team_b: int | None
    legs: list[LegResult]
    winner: int | None = None  # el que pasa, si ya está decidido
    reason: str | None = None
    reach: dict[int, float] = field(default_factory=dict)  # probabilidad de jugar esta llave
    advance: dict[int, float] = field(default_factory=dict)  # probabilidad de pasarla


@dataclass
class StageResult:
    ties: list[TieResult]
    champion: dict[int, float]  # probabilidad de ser campeón nacional
    runner_up: dict[int, float]  # probabilidad de ser subcampeón (el perdedor de la final, o el ganador de la llave por el subcampeonato)
    finalist: dict[int, float]  # probabilidad de jugar la final por el título
    ignored: list[tuple[str, int]]


def _leg_points(diff: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return np.where(diff > 0, 3, np.where(diff == 0, 1, 0)), np.where(diff < 0, 3, np.where(diff == 0, 1, 0))


def simulate_final_stage(
    plan: Plan,
    rank: dict[int, int],
    ratings: dict[int, float],
    altitude: dict[int, float],
    params: EloParams,
    sigma: float,
    real_legs: dict[frozenset[int], list[RealLeg]],
    picks: dict[tuple[str, int], tuple[int, int]] | None = None,
    *,
    n_sim: int = DEFAULT_SIMULATIONS,
    seed: int = 7,
) -> StageResult:
    """Simula las llaves de ``plan``. ``ratings`` y ``altitude`` (metros de la sede habitual) son por equipo; ``real_legs`` agrupa los partidos de los datos por pareja de equipos;
    ``picks`` fija el marcador (local, visita) de un partido: ``(llave, número de partido) -> goles``."""
    picks = picks or {}
    teams = sorted({slot.team for tie in plan.ties for slot in (tie.a, tie.b) if slot.team is not None})
    position = {team: index for index, team in enumerate(teams)}
    rng = np.random.default_rng(seed)
    noise = sigma * rng.standard_normal((n_sim, len(teams))) if sigma else np.zeros((n_sim, len(teams)))
    sim_ratings = np.array([ratings.get(team, params.initial) for team in teams]) + noise
    base_ratings = np.array([ratings.get(team, params.initial) for team in teams])
    metres = np.array([altitude.get(team, 0.0) for team in teams])
    ranks = np.array([rank.get(team, 10**6) for team in teams])
    rows = np.arange(n_sim)

    winners: dict[str, np.ndarray] = {}
    losers: dict[str, np.ndarray] = {}
    results: list[TieResult] = []
    ignored: list[tuple[str, int]] = []
    used_picks: set[tuple[str, int]] = set()

    def side(slot) -> np.ndarray:
        return np.full(n_sim, position[slot.team]) if slot.team is not None else winners[slot.winner_of]

    for spec in plan.ties:
        a, b = side(spec.a), side(spec.b)
        known_a, known_b = bool((a == a[0]).all()), bool((b == b[0]).all())
        known = known_a and known_b
        pair = frozenset({teams[a[0]], teams[b[0]]}) if known else None
        real = sorted(real_legs.get(pair, []), key=lambda leg: (leg.date or "", leg.match_id)) if pair else []

        legs: list[LegResult] = []
        host_of: list[np.ndarray] = []
        fixed: list[tuple[int, int] | None] = []
        for number in range(1, LEGS + 1):
            leg_real = real[number - 1] if number <= len(real) else None
            if leg_real is not None:
                host = np.full(n_sim, position[leg_real.home])
            elif number == 1:
                host = np.where(ranks[a] > ranks[b], a, b)  # la ida la juega de local el peor ubicado
            else:
                host = np.where(host_of[0] == a, b, a)
            host_of.append(host)
            visitor = np.where(host == a, b, a)
            constant = bool((host == host[0]).all())
            home_team = teams[host[0]] if constant else None
            away_team = teams[visitor[0]] if bool((visitor == visitor[0]).all()) else None
            score = (leg_real.home_goals, leg_real.away_goals) if leg_real and leg_real.home_goals is not None and leg_real.away_goals is not None else None
            source = "real" if score is not None else None
            pickable = constant and known and score is None  # lo ya jugado es fijo: una hipótesis no lo pisa (se ignora y se informa)
            if (spec.tie_id, number) in picks and pickable:
                score, source = picks[(spec.tie_id, number)], "hipotesis"
                used_picks.add((spec.tie_id, number))
            legs.append(
                LegResult(
                    number, home_team, away_team, match_id=leg_real.match_id if leg_real else None, date=leg_real.date if leg_real else None, status=leg_real.status if leg_real else None,
                    score=score, source=source, pens=(leg_real.pens_home, leg_real.pens_away) if leg_real and score is not None and leg_real.pens_home is not None and leg_real.pens_away is not None else None,
                    pickable=pickable,
                )
            )
            fixed.append(score)

        diff_a = np.zeros(n_sim, dtype=int)
        for number, (host, score) in enumerate(zip(host_of, fixed), start=1):
            visitor = np.where(host == a, b, a)
            roll = rng.random(n_sim)  # se sortea aunque el partido esté fijo: así cada partido usa siempre los mismos números (ver el docstring del módulo)
            margin = rng.choice([1, 2, 3], size=n_sim, p=MARGIN_PROBABILITIES)
            if score is not None:
                diff = np.full(n_sim, score[0] - score[1])
            else:
                edge = np.clip(metres[host] - metres[visitor], 0, None)
                advantage = params.home + params.altitude * edge / 1000
                expected = expected_score(sim_ratings[rows, host], sim_ratings[rows, visitor], advantage)
                draw = params.draw_max * 4 * expected * (1 - expected)
                p_home = expected - draw / 2
                home_win, away_win = roll < p_home, roll >= p_home + draw
                diff = margin * (home_win.astype(int) - away_win.astype(int))
            if bool((host == host[0]).all()) and bool((visitor == visitor[0]).all()):  # el 1X2 previo, también en lo jugado: no depende del marcador
                mean = float(expected_score(base_ratings[host[0]], base_ratings[visitor[0]], params.home + params.altitude * max(0.0, metres[host[0]] - metres[visitor[0]]) / 1000))
                legs[number - 1].odds = tuple(float(value) for value in outcome_probabilities(mean, params.draw_max))  # type: ignore[assignment]
            host_is_a = host == a
            diff_a += np.where(host_is_a, diff, -diff)

        shootout = rng.random(n_sim) < 0.5
        a_wins = (diff_a > 0) | ((diff_a == 0) & shootout)  # por goles; si siguen iguales, penales
        winner, reason = None, None
        if known and all(score is not None for score in fixed):
            decided_legs = [Leg(leg.home, leg.away, leg.score[0], leg.score[1], *(leg.pens or (None, None))) for leg in legs]  # type: ignore[arg-type, index, misc]
            winner, reason = tie_winner(teams[a[0]], teams[b[0]], decided_legs)
            if winner is not None:
                a_wins = np.full(n_sim, winner == teams[a[0]])
        winners[spec.tie_id] = np.where(a_wins, a, b)
        losers[spec.tie_id] = np.where(a_wins, b, a)
        if winner is None and known and (winners[spec.tie_id] == winners[spec.tie_id][0]).all():
            winner = teams[winners[spec.tie_id][0]]
            reason = reason or "goles"
        reach = {teams[t]: float(((a == t) | (b == t)).mean()) for t in range(len(teams)) if ((a == t) | (b == t)).any()}
        advance = {teams[t]: float((winners[spec.tie_id] == t).mean()) for t in range(len(teams)) if (winners[spec.tie_id] == t).any()}
        results.append(
            TieResult(spec, teams[a[0]] if known_a else None, teams[b[0]] if known_b else None, legs, winner=winner if known else None, reason=reason if known else None, reach=reach, advance=advance)
        )

    for key in picks:
        if key not in used_picks:
            ignored.append(key)

    def shares(array: np.ndarray) -> dict[int, float]:
        return {teams[t]: float((array == t).mean()) for t in range(len(teams)) if (array == t).any()}

    champion: dict[int, float] = {}
    runner_up: dict[int, float] = {}
    finalist: dict[int, float] = {}
    if plan.outcome == "same_winner" and plan.direct_champion is not None:
        champion = {plan.direct_champion: 1.0}
        if "fase2" in winners:
            runner_up = shares(winners["fase2"])
    elif "final" in winners:
        champion = shares(winners["final"])
        runner_up = shares(losers["final"])
        final = next(tie for tie in results if tie.spec.tie_id == "final")
        finalist = dict(final.reach)
    return StageResult(results, champion, runner_up, finalist, sorted(ignored))


@dataclass
class BeforeResult:
    """La fase final vista justo antes de cada partido jugado."""

    advance: dict[int, dict[int, float]]  # match_id -> probabilidad de pasar su llave justo antes de ese partido (solo partidos jugados con fecha cuya llave se conocía)
    start: StageResult  # antes del primer partido jugado de toda la fase final
    fixed: dict[int, frozenset[int]] = field(default_factory=dict)  # match_id -> los partidos que estaban fijos en su «antes» (para auditar que son estrictamente anteriores)


def _played(leg: RealLeg) -> bool:
    return leg.home_goals is not None and leg.away_goals is not None


def _order(leg: RealLeg) -> tuple[str, int]:
    return (leg.date or "", leg.match_id)  # solo para recorrer en un orden estable: lo que es «anterior» lo decide la fecha, no el ``match_id``


def simulate_before_each_match(
    plan: Plan,
    rank: dict[int, int],
    ratings: dict[int, float],
    altitude: dict[int, float],
    params: EloParams,
    sigma: float,
    real_legs: dict[frozenset[int], list[RealLeg]],
    *,
    n_sim: int = DEFAULT_SIMULATIONS,
    seed: int = 7,
) -> BeforeResult:
    """Lo que decía la simulación justo antes de cada partido jugado: se vuelve a correr ``simulate_final_stage`` (mismos ratings, ``n_sim`` y semilla) con solo los partidos
    estrictamente anteriores fijos. Los partidos posteriores (y el propio) siguen en los datos con su local y su visita, sin marcador ni penales. Las corridas se memorizan por el
    conjunto de partidos fijos (los simultáneos comparten corrida).

    «Estrictamente anterior» compara la fecha ISO completa (con hora si la hay): dos partidos a la misma hora no se ven, y el ``match_id`` no desempata. Un partido jugado sin
    fecha no es anterior de nadie y no tiene «antes» propio."""
    played = sorted((leg for legs in real_legs.values() for leg in legs if _played(leg)), key=_order)
    runs: dict[frozenset[int], StageResult] = {}

    def run_with(fixed: frozenset[int]) -> StageResult:
        if fixed not in runs:
            truncated = {
                pair: [leg if leg.match_id in fixed else RealLeg(leg.match_id, leg.home, leg.away, date=leg.date, status=leg.status) for leg in legs] for pair, legs in real_legs.items()
            }
            runs[fixed] = simulate_final_stage(plan, rank, ratings, altitude, params, sigma, truncated, None, n_sim=n_sim, seed=seed)
        return runs[fixed]

    advance: dict[int, dict[int, float]] = {}
    fixed_by_match: dict[int, frozenset[int]] = {}
    dated = [leg for leg in played if leg.date]
    for leg in dated:
        fixed = frozenset(item.match_id for item in dated if item.date < leg.date)  # type: ignore[operator]
        fixed_by_match[leg.match_id] = fixed
        result = run_with(fixed)
        pair = frozenset({leg.home, leg.away})
        tie = next((item for item in result.ties if item.team_a is not None and item.team_b is not None and frozenset({item.team_a, item.team_b}) == pair), None)
        if tie is not None:  # un partido que no es de ninguna llave conocida en ese momento (datos raros) no tiene «antes»
            advance[leg.match_id] = dict(tie.advance)
    return BeforeResult(advance, run_with(frozenset()), fixed_by_match)
