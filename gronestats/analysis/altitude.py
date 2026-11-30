"""Partidos en altura: qué es «llano» y qué es «altura», y cómo se mide el rendimiento en cada uno.

La altitud de un partido es la de la sede donde se jugó (no la del club local según el fixture): el rendimiento en altura depende del aire que se respira en la cancha.

- **Llano**: sede de menos de ``LLANO_MAX_M`` metros. **Altura**: sede de ``ALTURA_MIN_M`` metros o más. Entre los dos cortes (sin sedes así en 2026) el partido no es ninguno de los dos.
- **Club de altura / de llano**: según su sede habitual, la mediana de la altitud de sus partidos de local, con los mismos cortes.
- Un partido sin altitud de la sede no es llano ni altura; solo entra en «todas».

Los cortes son constantes del módulo y las funciones las leen al llamarse, para poder cambiarlos en las pruebas.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

LLANO_MAX_M = 1500  # exclusivo: menos de esto es llano
ALTURA_MIN_M = 2000  # inclusivo: esto o más es altura
FILTERS = ("todas", "llano", "altura")


def band(meters: Any) -> str | None:
    """«llano», «altura», «media» (entre los cortes) o ``None`` si no hay altitud."""
    if meters is None or pd.isna(meters):
        return None
    value = float(meters)
    if value < LLANO_MAX_M:
        return "llano"
    return "altura" if value >= ALTURA_MIN_M else "media"


def mask(altitudes: pd.Series, selected: str) -> pd.Series:
    """Filas cuyo partido entra en el filtro: todas (incluso sin altitud), solo las de llano o solo las de altura."""
    if selected == "todas":
        return pd.Series(True, index=altitudes.index)
    if selected not in FILTERS:
        raise ValueError(f"altura desconocida: {selected}")
    return altitudes.map(band) == selected


def cut_text(selected: str) -> str:
    """Los metros del corte con punto de millar, para decirlo en pantalla."""
    thousands = lambda value: f"{value:,}".replace(",", ".")  # noqa: E731
    return f"menos de {thousands(LLANO_MAX_M)} m" if selected == "llano" else f"{thousands(ALTURA_MIN_M)} m o más"


def points_pct(wins: int, draws: int, losses: int) -> float | None:
    """Puntos obtenidos sobre los posibles (3 por partido), de 0 a 1; ``None`` sin partidos."""
    games = wins + draws + losses
    return None if games == 0 else (3 * wins + draws) / (3 * games)


def round_pct(value: float) -> int:
    """Porcentaje entero con las mitades hacia arriba (12,5 → 13), no hacia el par como ``round``."""
    return int(math.floor(value * 100 + 0.5))
