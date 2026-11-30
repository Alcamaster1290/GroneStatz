"""Las llaves eliminatorias de fin de año de la Liga 1 (los partidos «Grand Final» de la fuente): quién clasifica, cómo se cruzan y quién pasa cada llave.

Las reglas salen de las bases de cada año (ver ``docs/recursos-dashboard/definicion-del-campeonato.md``). En todos los años el campeón es quien gana el Apertura y el Clausura; si
son equipos distintos, una fase final de llaves a doble partido lo decide:

- Clasifican el ganador de cada torneo corto, solo si terminó entre los ``winner_top`` primeros de la tabla acumulada, y los dos mejores de la acumulada.
- Un ganador de torneo que además es uno de los dos mejores de la acumulada pasa directo a la final; si lo son los dos, no hay semifinales.
- Cada llave se juega a ida y vuelta: gana quien suma más puntos en los dos partidos, luego la diferencia de gol y, si sigue igual, los penales (sin alargue; hasta 2022 se
  habría jugado un tercer partido, pero no hizo falta). La final de 2022 se decidió por diferencia de gol y la fase 1 de 2025, por penales. El mejor ubicado en la acumulada
  juega la vuelta en casa: así fue en las seis llaves que hay en los datos.
- Si un mismo equipo gana los dos torneos es campeón sin jugar. Desde 2025 el resto de la fase final se juega igual, pero para el subcampeón y los cupos a la Libertadores:
  tercero contra cuarto de la acumulada y el ganador contra el segundo.

Es lo único que este módulo sabe de las reglas: no mira partidos ni ratings (eso lo hace ``final_simulation``).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rules:
    winner_top: int  # un ganador de torneo clasifica solo si terminó entre los N primeros de la acumulada
    runner_up_playoff: bool  # si un equipo gana los dos torneos, ¿se juega igual la llave por el subcampeonato?
    note: str = ""


#: Reglas por temporada. 2023 y 2024 comparten reglas (la nota de prensa de 2024 dice «mismo sistema que 2023»); 2025 no dice el tope en ninguna fuente y se asume el de 2024.
#: Para 2026 las fuentes no coinciden en el tope (siete en la prensa, ocho en la enciclopedia): solo importa si un ganador de torneo termina octavo.
RULES: dict[int, Rules] = {
    2022: Rules(8, False, "tope de ocho según la enciclopedia"),
    2023: Rules(7, False),
    2024: Rules(7, False),
    2025: Rules(7, True, "el tope no aparece en las fuentes: se asume el de 2024; ese año los dos torneos los ganó el mismo equipo"),
    2026: Rules(7, True, "las fuentes dan siete (prensa) u ocho (enciclopedia)"),
}
LATEST = max(RULES)


def rules_for(season: int) -> Rules:
    """Las reglas del año; una temporada futura se rige por las de la última conocida."""
    return RULES.get(season, RULES[LATEST])


@dataclass(frozen=True)
class Slot:
    """Quién ocupa un lugar de una llave: un equipo ya conocido o el ganador de otra llave."""

    team: int | None = None
    winner_of: str | None = None


@dataclass(frozen=True)
class TieSpec:
    tie_id: str  # semi1, semi2, final (por el título) o fase1, fase2 (por el subcampeonato)
    stage: str  # «Semifinal», «Final», «Fase 1», «Fase 2»
    purpose: str  # «title» o «runner_up»
    a: Slot
    b: Slot


@dataclass(frozen=True)
class Plan:
    season: int
    outcome: str  # «same_winner» (campeón directo) o «playoffs» (lo decide la final)
    direct_champion: int | None
    qualified: list[tuple[int, str]]  # (equipo, motivo): «Ganador del Apertura», «Ganador del Clausura», «Acumulada, 1.º»…
    ties: list[TieSpec]


def _reasons(team: int, apertura: int, clausura: int, top2: list[int], rank: dict[int, int]) -> str:
    parts = []
    if team == apertura:
        parts.append("Ganador del Apertura")
    if team == clausura:
        parts.append("Ganador del Clausura")
    if team in top2:
        parts.append(f"{rank[team]}.º de la acumulada")
    return " y ".join(parts) if parts else f"{rank[team]}.º de la acumulada"


def plan_final_stage(season: int, apertura_winner: int, clausura_winner: int, aggregate_order: list[int]) -> Plan:
    """Quién juega y contra quién, a partir de los ganadores de los torneos y la tabla acumulada (``aggregate_order``: equipos del primero al último)."""
    rules = rules_for(season)
    rank = {team: place + 1 for place, team in enumerate(aggregate_order)}
    if apertura_winner == clausura_winner:
        ties: list[TieSpec] = []
        if rules.runner_up_playoff and len(aggregate_order) >= 4:
            second, third, fourth = aggregate_order[1], aggregate_order[2], aggregate_order[3]
            ties = [
                TieSpec("fase1", "Fase 1", "runner_up", Slot(team=third), Slot(team=fourth)),
                TieSpec("fase2", "Fase 2", "runner_up", Slot(winner_of="fase1"), Slot(team=second)),
            ]
        return Plan(season, "same_winner", apertura_winner, [(apertura_winner, "Ganador del Apertura y del Clausura")], ties)

    top2 = aggregate_order[:2]
    winners = [team for team in dict.fromkeys((apertura_winner, clausura_winner)) if rank.get(team, 10**6) <= rules.winner_top]
    field = list(dict.fromkeys([*winners, *top2]))
    byes = [team for team in field if team in winners and team in top2]
    playing = sorted((team for team in field if team not in byes), key=lambda team: rank[team])
    qualified = [(team, _reasons(team, apertura_winner, clausura_winner, top2, rank)) for team in sorted(field, key=lambda team: rank[team])]

    ties = []
    if len(playing) == 4:  # sin ganadores entre los dos mejores: el mejor sembrado contra el peor y los dos del medio
        ties = [TieSpec("semi1", "Semifinal", "title", Slot(team=playing[0]), Slot(team=playing[3])), TieSpec("semi2", "Semifinal", "title", Slot(team=playing[1]), Slot(team=playing[2]))]
        final = TieSpec("final", "Final", "title", Slot(winner_of="semi1"), Slot(winner_of="semi2"))
    elif len(playing) == 2 and len(byes) == 1:  # una semifinal y el que tenía pase directo
        ties = [TieSpec("semi1", "Semifinal", "title", Slot(team=playing[0]), Slot(team=playing[1]))]
        final = TieSpec("final", "Final", "title", Slot(team=byes[0]), Slot(winner_of="semi1"))
    elif len(playing) == 1 and len(byes) == 1:  # solo dos equipos con derecho a la final (el otro ganador no llegó al tope)
        final = TieSpec("final", "Final", "title", Slot(team=byes[0]), Slot(team=playing[0]))
    elif len(byes) == 2 and not playing:  # los dos ganadores son los dos mejores de la acumulada
        final = TieSpec("final", "Final", "title", Slot(team=byes[0]), Slot(team=byes[1]))
    else:  # tres que juegan sin pase directo o cualquier otra combinación que las bases no describen
        raise ValueError(f"combinación de clasificados sin regla: {len(playing)} juegan y {len(byes)} pasan directo")
    return Plan(season, "playoffs", None, qualified, [*ties, final])


def hosts_second_leg(rank_a: int, rank_b: int) -> bool:
    """¿Juega la vuelta en casa el equipo A? Sí si está mejor ubicado en la acumulada (el rango menor); es lo que muestran las seis llaves de los datos."""
    return rank_a < rank_b


@dataclass(frozen=True)
class Leg:
    """Un partido de una llave: el marcador es el del tiempo reglamentario y los penales solo existen si se jugó la tanda."""

    home: int
    away: int
    home_goals: int | None = None
    away_goals: int | None = None
    pens_home: int | None = None
    pens_away: int | None = None


def tie_winner(team_a: int, team_b: int, legs: list[Leg], shootout_a_wins: bool | None = None) -> tuple[int | None, str | None]:
    """Quién pasa tras los dos partidos y por qué razón («puntos», «diferencia de gol» o «penales»); ``(None, None)`` si falta algún marcador.

    ``shootout_a_wins`` decide el empate total cuando no hay penales en los datos (la simulación); con penales jugados, mandan ellos."""
    if len(legs) < 2 or any(leg.home_goals is None or leg.away_goals is None for leg in legs):
        return None, None
    points = {team_a: 0, team_b: 0}
    goal_diff = {team_a: 0, team_b: 0}
    for leg in legs:
        diff = int(leg.home_goals) - int(leg.away_goals)  # type: ignore[arg-type]
        goal_diff[leg.home] += diff
        goal_diff[leg.away] -= diff
        if diff > 0:
            points[leg.home] += 3
        elif diff < 0:
            points[leg.away] += 3
        else:
            points[leg.home] += 1
            points[leg.away] += 1
    if points[team_a] != points[team_b]:
        return (team_a if points[team_a] > points[team_b] else team_b), "puntos"
    if goal_diff[team_a] != goal_diff[team_b]:
        return (team_a if goal_diff[team_a] > goal_diff[team_b] else team_b), "diferencia de gol"
    last = legs[-1]
    if last.pens_home is not None and last.pens_away is not None and last.pens_home != last.pens_away:
        return (last.home if last.pens_home > last.pens_away else last.away), "penales"
    if shootout_a_wins is not None:
        return (team_a if shootout_a_wins else team_b), "penales"
    return None, None
