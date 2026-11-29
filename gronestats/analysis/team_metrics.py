"""Catálogo de estadísticas de equipo para comparar clubes: qué se mide, cómo se llama y cómo se agrega.

Lo comparten el constructor del bundle (``team_stat_values``) y la API. Parte de «Team Stats» de SofaScore (periodo ALL, hasta 50 claves
en 7 grupos en 2026) y del xG propio. No depende de pandas.

Reglas (2026-11-28):
- Hay partidos con estadísticas básicas (córners, tarjetas, tiros) y otros con detalle (hay ``passes``). SofaScore omite las estadísticas de
  evento en cero: en un partido con detalle, una clave de evento que la temporada sí registra y que falta vale 0. En uno sin detalle falta el
  dato. Las rojas se omiten siempre que no hubo ninguna.
- Un porcentaje, un promedio de SofaScore o una medida de seguimiento ausentes son un dato ausente, nunca un 0.
- Una clave existe en una temporada si al menos el 15 % de los partidos con detalle la trae; un evento poco frecuente (``rare``: penal atajado,
  error que termina en gol) basta que aparezca una vez. Sin esto, su promedio sería solo el de los partidos donde ocurrió.
- Los porcentajes con «aciertos/intentos» (``ratio``) se agregan sumando: aciertos totales sobre intentos totales, no el promedio de porcentajes.
"""

from __future__ import annotations

from dataclasses import dataclass

DETAIL_KEY = "passes"  # presente solo en los partidos con estadísticas detalladas
ALWAYS_ZERO = frozenset({"redCards"})  # se omite siempre que no hubo ninguna, también en partidos sin detalle
OWN_XG_KEY = "xgOwn"  # xG propio del equipo en el partido (suma de sus tiros); no viene de «Team Stats»
MIN_PRESENCE = 0.15

GROUPS = ("Resumen", "Tiros", "Ataque", "Pases", "Defensa", "Duelos", "Portería")


@dataclass(frozen=True)
class TeamMetric:
    key: str
    label: str
    group: str
    kind: str  # "count" (promedio de un conteo por partido), "pct" (promedio de un porcentaje), "ratio" (aciertos/intentos), "derived" (cociente de dos conteos)
    lower_is_better: bool = False  # a favor del club; en «en contra» se invierte
    omitted_zero: bool = False  # SofaScore omite el cero: ausente en un partido con detalle = 0
    rare: bool = False  # un evento poco frecuente (penal atajado): basta que aparezca una vez en la temporada para que sea cero en los demás partidos con detalle
    num: str | None = None  # solo «derived»
    den: str | None = None
    digits: int = 1

    @property
    def unit(self) -> str:
        return "%" if self.kind in ("pct", "ratio", "derived") else "por partido"


def _count(key: str, label: str, group: str, *, lower: bool = False, zero: bool = True, rare: bool = False, digits: int = 1) -> TeamMetric:
    return TeamMetric(key, label, group, "count", lower, zero, rare, digits=digits)


def _ratio(key: str, label: str, group: str) -> TeamMetric:
    return TeamMetric(key, label, group, "ratio")


METRICS: tuple[TeamMetric, ...] = (
    TeamMetric("ballPossession", "Posesión", "Resumen", "pct"),
    _count(OWN_XG_KEY, "xG (modelo propio)", "Resumen", zero=False, digits=2),
    _count("expectedGoals", "xG (de la fuente)", "Resumen", zero=False, digits=2),
    _count("totalShotsOnGoal", "Tiros", "Resumen"),
    _count("bigChanceCreated", "Ocasiones claras", "Resumen"),
    _count("cornerKicks", "Córners", "Resumen"),
    _count("passes", "Pases", "Resumen", zero=False, digits=0),
    _count("fouls", "Faltas", "Resumen", lower=True),
    _count("freeKicks", "Tiros libres", "Resumen"),
    _count("yellowCards", "Tarjetas amarillas", "Resumen", lower=True, digits=2),
    _count("redCards", "Tarjetas rojas", "Resumen", lower=True, digits=2),
    _count("avgRating", "Valoración media", "Resumen", zero=False, digits=2),
    _count("kilometersCovered", "Distancia recorrida (km)", "Resumen", zero=False),
    _count("numberOfSprints", "Sprints", "Resumen", zero=False, digits=0),
    _count("shotsOnGoal", "Tiros al arco", "Tiros"),
    _count("shotsOffGoal", "Tiros desviados", "Tiros", lower=True),
    _count("blockedScoringAttempt", "Tiros bloqueados", "Tiros", lower=True),
    _count("hitWoodwork", "Tiros al palo", "Tiros", lower=True),
    _count("totalShotsInsideBox", "Tiros dentro del área", "Tiros"),
    _count("totalShotsOutsideBox", "Tiros fuera del área", "Tiros"),
    _count("bigChanceScored", "Ocasiones claras convertidas", "Ataque"),
    _count("bigChanceMissed", "Ocasiones claras falladas", "Ataque", lower=True),
    _count("touchesInOppBox", "Toques en el área rival", "Ataque"),
    _count("fouledFinalThird", "Faltas recibidas en el último tercio", "Ataque"),
    _count("offsides", "Fueras de juego", "Ataque", lower=True),
    _count("accurateThroughBall", "Pases filtrados precisos", "Ataque"),
    _count("accuratePasses", "Pases precisos", "Pases", zero=False, digits=0),
    TeamMetric("passAccuracy", "Precisión de pases", "Pases", "derived", num="accuratePasses", den="passes"),
    _ratio("accurateLongBalls", "Pases largos precisos", "Pases"),
    _ratio("accurateCross", "Centros precisos", "Pases"),
    _count("finalThirdEntries", "Entradas al último tercio", "Pases"),
    _ratio("finalThirdPhaseStatistic", "Pases precisos en el último tercio", "Pases"),
    _count("throwIns", "Saques de banda", "Pases"),
    _count("totalTackle", "Entradas", "Defensa"),
    _ratio("wonTacklePercent", "Entradas ganadas", "Defensa"),
    _count("interceptionWon", "Intercepciones", "Defensa"),
    _count("totalClearance", "Despejes", "Defensa"),
    _count("ballRecovery", "Recuperaciones", "Defensa"),
    _count("errorsLeadToShot", "Errores que terminan en tiro", "Defensa", lower=True, digits=2),
    _count("errorsLeadToGoal", "Errores que terminan en gol", "Defensa", lower=True, rare=True, digits=2),
    TeamMetric("duelWonPercent", "Duelos ganados", "Duelos", "pct"),
    _ratio("groundDuelsPercentage", "Duelos terrestres ganados", "Duelos"),
    _ratio("aerialDuelsPercentage", "Duelos aéreos ganados", "Duelos"),
    _ratio("dribblesPercentage", "Regates exitosos", "Duelos"),
    _count("dispossessed", "Veces despojado", "Duelos", lower=True),
    _count("goalkeeperSaves", "Atajadas", "Portería"),
    _count("highClaims", "Centros atrapados", "Portería"),
    _count("punches", "Despejes de puños", "Portería"),
    _count("diveSaves", "Atajadas espectaculares", "Portería", digits=2),
    _count("penaltySaves", "Penales atajados", "Portería", rare=True, digits=2),
    _count("goalKicks", "Saques de arco", "Portería"),
)

BY_KEY: dict[str, TeamMetric] = {metric.key: metric for metric in METRICS}
SOURCE_KEYS = tuple(metric.key for metric in METRICS if metric.kind != "derived" and metric.key != OWN_XG_KEY)  # claves que se leen de «Team Stats»
