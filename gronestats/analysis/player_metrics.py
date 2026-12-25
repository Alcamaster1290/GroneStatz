"""Catálogo de métricas de scouting: qué se mide, cómo se llama y qué perfil usa cada rol.

Lo comparten el cálculo (``player_scouting``) y la API (para las etiquetas). No depende de pandas.

Decisiones (2026-11-28):
- Rol = la posición que SofaScore declara con más minutos en la temporada (G, D, M o F). No hay una posición más fina en todas las temporadas.
- Un percentil compara a un jugador con los de su mismo rol y temporada que jugaron al menos ``MIN_POOL_MINUTES``.
- El percentil va orientado: más alto siempre es mejor (en las métricas donde menos es mejor se invierte); el valor que se muestra no se invierte.
- Una métrica solo existe en una temporada si su fuente se registró: SofaScore no trae, por ejemplo, el xA ni las conducciones progresivas antes de 2026.
"""

from __future__ import annotations

from dataclasses import dataclass

ROLES = {"G": "Arquero", "D": "Defensa", "M": "Mediocampista", "F": "Delantero"}
MIN_POOL_MINUTES = 450  # unos cinco partidos completos
MIN_POOL_SIZE = 4  # con menos jugadores en el grupo el percentil no dice nada
MIN_FILL = 0.15  # una estadística cuenta como registrada si al menos esta fracción de las filas de quien jugó la trae
NEIGHBOURS = 5

# columna del esquema web -> columna de «Player Stats» (staging). SofaScore omite las estadísticas en cero.
SOURCE = {
    "goals": "goals", "assists": "goalAssist", "xa": "expectedAssists", "big_chances_created": "bigChanceCreated", "big_chances_missed": "bigChanceMissed", "key_passes": "keyPass",
    "crosses": "totalCross", "crosses_accurate": "accurateCross", "dribbles": "totalContest", "dribbles_won": "wonContest", "dispossessed": "dispossessed", "fouled": "wasFouled",
    "passes": "totalPass", "passes_accurate": "accuratePass", "long_balls": "totalLongBalls", "long_balls_accurate": "accurateLongBalls", "touches": "touches",
    "carries": "ballCarriesCount", "progressive_carries": "progressiveBallCarriesCount", "carry_distance": "totalBallCarriesDistance",
    "tackles": "totalTackle", "tackles_won": "wonTackle", "interceptions": "interceptionWon", "clearances": "totalClearance", "blocks": "outfielderBlock", "recoveries": "ballRecovery",
    "duels_won": "duelWon", "duels_lost": "duelLost", "aerials_won": "aerialWon", "aerials_lost": "aerialLost", "fouls": "fouls",
    "saves": "saves", "goals_conceded": "goalsConceded", "saves_inside_box": "savedShotsFromInsideTheBox", "punches": "punches", "high_claims": "goodHighClaim", "sweeper": "totalKeeperSweeper",
}
KEEPER_ONLY = frozenset({"saves", "goals_conceded", "saves_inside_box", "punches", "high_claims", "sweeper"})  # se evalúan solo entre arqueros
SHOT_COLUMNS = ("shots", "shots_on_target", "xg", "npxg")  # salen de los tiros (con xG propio), no de «Player Stats»
TIMED_COLUMNS = ("goals_timed", "assists_timed")  # goles y asistencias solo de partidos con minutos registrados (los que sirven para el por 90)
TOTAL_COLUMNS = (*SOURCE, *TIMED_COLUMNS, *SHOT_COLUMNS)
NO_DETAIL_BASIS = frozenset({"goals", "assists"})  # van en todo partido jugado: se dividen por todos los minutos, no solo por los que traen detalle


def per90_parts(column: str) -> tuple[str, str]:
    """Para un total que se pasa a «por 90»: la columna que se suma y la de minutos que lo divide.

    Hay filas con goles o asistencias pero sin minutos (SofaScore no los trae en algunos partidos de 2022 y 2023): cuentan en el total y no
    en el por 90. Los tiros y el xG no cuentan los minutos de partidos sin mapa de tiros, ni el resto los de partidos sin detalle."""
    if column in NO_DETAIL_BASIS:
        return f"{column}_timed", "minutes"
    if column in SHOT_COLUMNS:
        return column, "minutes_shots"
    return column, "minutes_detail"


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    group: str
    kind: str  # "per90" (suma / minutos × 90) o "pct" (suma / suma × 100)
    num: tuple[str, ...]
    den: tuple[str, ...] = ()
    min_den: float = 0.0  # con menos denominador que esto el valor no se calcula
    lower_is_better: bool = False

    @property
    def numerators(self) -> tuple[str, ...]:
        """Columnas de ``player_season`` que se suman en el numerador."""
        return tuple(per90_parts(column)[0] for column in self.num) if self.kind == "per90" else self.num

    @property
    def columns(self) -> tuple[str, ...]:
        return (*self.numerators, *self.den)

    @property
    def unit(self) -> str:
        return "por 90" if self.kind == "per90" else "%"

    @property
    def basis(self) -> str:
        """Columna de minutos que divide a un ``per90`` (la misma para todas sus columnas)."""
        bases = {per90_parts(column)[1] for column in self.num}
        assert len(bases) == 1, f"{self.key} mezcla bases de minutos: {bases}"
        return bases.pop()


def _p90(key: str, label: str, group: str, *num: str, lower: bool = False) -> Metric:
    return Metric(key, label, group, "per90", num, lower_is_better=lower)


def _pct(key: str, label: str, group: str, num: tuple[str, ...], den: tuple[str, ...], min_den: float) -> Metric:
    return Metric(key, label, group, "pct", num, den, min_den)


METRICS: dict[str, Metric] = {
    metric.key: metric
    for metric in (
        _p90("goals_p90", "Goles", "Ataque", "goals"),
        _p90("npxg_p90", "xG sin penales", "Ataque", "npxg"),
        _p90("shots_p90", "Tiros", "Ataque", "shots"),
        _pct("sot_pct", "Tiros al arco", "Ataque", ("shots_on_target",), ("shots",), 10),
        _p90("assists_p90", "Asistencias", "Creación", "assists"),
        _p90("xa_p90", "xA", "Creación", "xa"),
        _p90("key_passes_p90", "Pases clave", "Creación", "key_passes"),
        _p90("dribbles_won_p90", "Regates ganados", "Posesión", "dribbles_won"),
        _pct("dribble_pct", "Regates ganados", "Posesión", ("dribbles_won",), ("dribbles",), 10),
        _p90("dispossessed_p90", "Veces despojado", "Posesión", "dispossessed", lower=True),
        _p90("fouled_p90", "Faltas recibidas", "Posesión", "fouled"),
        _p90("passes_p90", "Pases", "Posesión", "passes"),
        _pct("pass_pct", "Precisión de pases", "Posesión", ("passes_accurate",), ("passes",), 100),
        _pct("long_ball_pct", "Pases largos precisos", "Posesión", ("long_balls_accurate",), ("long_balls",), 20),
        _p90("prog_carries_p90", "Conducciones progresivas", "Posesión", "progressive_carries"),
        _p90("tackles_p90", "Entradas", "Defensa", "tackles"),
        _p90("interceptions_p90", "Intercepciones", "Defensa", "interceptions"),
        _p90("ti_p90", "Entradas + intercepciones", "Defensa", "tackles", "interceptions"),
        _p90("clearances_p90", "Despejes", "Defensa", "clearances"),
        _p90("blocks_p90", "Bloqueos", "Defensa", "blocks"),
        _p90("recoveries_p90", "Recuperaciones", "Defensa", "recoveries"),
        _p90("aerials_won_p90", "Duelos aéreos ganados", "Defensa", "aerials_won"),
        _pct("aerial_pct", "Duelos aéreos ganados", "Defensa", ("aerials_won",), ("aerials_won", "aerials_lost"), 15),
        _pct("duel_pct", "Duelos ganados", "Defensa", ("duels_won",), ("duels_won", "duels_lost"), 30),
        _p90("fouls_p90", "Faltas cometidas", "Defensa", "fouls", lower=True),
        _p90("saves_p90", "Atajadas", "Portería", "saves"),
        _pct("save_pct", "Porcentaje de atajadas", "Portería", ("saves",), ("saves", "goals_conceded"), 15),
        _p90("goals_conceded_p90", "Goles recibidos", "Portería", "goals_conceded", lower=True),
        _p90("high_claims_p90", "Centros atrapados", "Portería", "high_claims"),
        _p90("sweeper_p90", "Salidas del arquero", "Portería", "sweeper"),
    )
}

PROFILES: dict[str, tuple[str, ...]] = {
    "F": ("goals_p90", "npxg_p90", "shots_p90", "sot_pct", "assists_p90", "xa_p90", "key_passes_p90", "passes_p90", "pass_pct", "dribbles_won_p90", "dribble_pct", "dispossessed_p90",
          "ti_p90", "recoveries_p90", "duel_pct", "aerials_won_p90", "fouled_p90"),
    "M": ("goals_p90", "npxg_p90", "shots_p90", "assists_p90", "xa_p90", "key_passes_p90", "passes_p90", "pass_pct", "prog_carries_p90", "dribbles_won_p90", "ti_p90", "interceptions_p90",
          "recoveries_p90", "duel_pct", "dispossessed_p90"),
    "D": ("goals_p90", "shots_p90", "key_passes_p90", "tackles_p90", "interceptions_p90", "clearances_p90", "blocks_p90", "recoveries_p90", "aerials_won_p90", "aerial_pct", "duel_pct", "passes_p90",
          "pass_pct", "long_ball_pct", "prog_carries_p90", "dribbles_won_p90", "fouls_p90"),
    "G": ("saves_p90", "save_pct", "goals_conceded_p90", "high_claims_p90", "sweeper_p90", "passes_p90", "pass_pct", "long_ball_pct", "clearances_p90", "recoveries_p90", "aerials_won_p90"),
}
