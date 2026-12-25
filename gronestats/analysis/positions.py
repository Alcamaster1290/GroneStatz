"""Posición estándar de un jugador en un partido, estimada con su posición media.

SofaScore solo dice la letra del puesto en cada partido (G, D, M o F). Para hablar de «DFC» o «LI» se mira dónde tocó el balón de promedio
(`average_positions`): el carril (`average_y`) separa laterales y extremos de los centrales, y la profundidad (`average_x`) separa al mediocentro
defensivo del ofensivo. Entre los defensas, un titular es lateral si es de los dos más externos de la línea de su equipo en ese partido (así un central
abierto no pasa por lateral); un suplente, que no tiene línea con la que compararse, se juzga por el carril. Es una estimación, no un dato de la
fuente, y la web la presenta así.

Orientación (la del código de Streamlit, ver `docs/recursos-dashboard/coordenadas-y-orientacion.md`): `x` va de 0 en el arco propio a 100 en el rival
y `y` = 0 es el lado derecho del que ataca. Si algún día se comprobara lo contrario, basta con cambiar `RIGHT_IS_LOW_Y`.
"""

from __future__ import annotations

from collections.abc import Sequence

RIGHT_IS_LOW_Y = True
LOW_SIDE, HIGH_SIDE = ("right", "left") if RIGHT_IS_LOW_Y else ("left", "right")  # el lado de las `y` bajas y el de las altas

#: minutos mínimos para contar un partido: con menos, la posición media dice poco del puesto.
MIN_MINUTES = 20

LABELS: dict[str, str] = {
    "POR": "Portero",
    "LD": "Lateral derecho",
    "DFC": "Defensa central",
    "LI": "Lateral izquierdo",
    "MCD": "Mediocentro defensivo",
    "MC": "Mediocentro",
    "MCO": "Mediocentro ofensivo",
    "MD": "Interior derecho",
    "MI": "Interior izquierdo",
    "ED": "Extremo derecho",
    "EI": "Extremo izquierdo",
    "DC": "Delantero centro",
}

#: carril ancho (en unidades Opta de 0 a 100): desde aquí hacia la banda el jugador es lateral, interior o extremo.
WIDE = 32.0
SUBSTITUTE_WIDE = 26.0  # un suplente sin línea con la que compararse: solo el que juega muy abierto cuenta como lateral
DEPTH_DEFENSIVE = 48.0  # un mediocentro por debajo de esta profundidad es defensivo
DEPTH_OFFENSIVE = 60.0  # y por encima de esta, ofensivo


def _side(y: float, wide: float) -> str | None:
    """`right`, `left` o `None` si va por el centro."""
    if y < wide:
        return LOW_SIDE
    if y > 100.0 - wide:
        return HIGH_SIDE
    return None


def standard_position(letter: str | None, x: float | None, y: float | None, line: Sequence[float] | None = None) -> str | None:
    """El código de posición (`LABELS`) de un jugador en un partido, o `None` si falta la letra o las coordenadas.

    `line` son los carriles (`average_y`) de los defensas titulares de su equipo en ese partido, incluido él, y solo se pasa si el jugador fue titular.
    """
    if letter == "G":
        return "POR"
    if letter not in ("D", "M", "F") or x is None or y is None:
        return None
    if letter == "D":
        if line is not None and len(line) >= 3:
            if len(line) == 3:
                return "DFC"  # en una línea de tres los laterales juegan de medios
            side = LOW_SIDE if y == min(line) else HIGH_SIDE if y == max(line) else None
        else:
            side = _side(y, SUBSTITUTE_WIDE)
        return {"right": "LD", "left": "LI"}.get(side or "", "DFC")
    side = _side(y, WIDE)
    if letter == "F":
        return {"right": "ED", "left": "EI"}.get(side or "", "DC")
    if side:
        return "MD" if side == "right" else "MI"
    if x < DEPTH_DEFENSIVE:
        return "MCD"
    return "MCO" if x >= DEPTH_OFFENSIVE else "MC"
