from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class Match:
    match_id: str          # slug del último segmento de la URL, p.ej. "alianza-lima-b-boys-b"
    fase: str              # "fase-regional" | "fase-final" | "definiciones"
    url: str
    local: str
    visitante: str
    goles_local: int
    goles_visitante: int
    walkover: bool = False  # resuelto de oficio («WALK OVER:» en el índice): el marcador es administrativo y no trae goles
    penales_local: int | None = None       # goles de la tanda de penales que el índice escribe entre paréntesis («2(3) - 2(1)»); None si el partido no se definió así
    penales_visitante: int | None = None

    @property
    def stem(self) -> str:
        from .util import match_stem

        return match_stem(self.fase, self.match_id)


@dataclass(frozen=True)
class Goal:
    match_id: str
    equipo: str | None      # None si no se puede atribuir desde HTML estático
    jugador: str
    minuto: int | None


@dataclass(frozen=True)
class LineupEntry:
    match_id: str
    equipo: str
    jugador: str
    dorsal: int | None
    posicion: str | None
    es_titular: bool
    min_entra: int | None   # None si titular
    min_sale: int | None    # None si jugó hasta el final


@dataclass(frozen=True)
class Card:
    match_id: str
    equipo: str
    jugador: str
    tipo: str               # "amarilla" | "roja"
    minuto: int | None


@dataclass(frozen=True)
class MatchMeta:
    match_id: str
    fecha: str | None
    arbitro: str | None
    estadio: str | None
    dt_local: str | None
    dt_visitante: str | None


def to_dict(obj: Any) -> dict:
    return asdict(obj)
