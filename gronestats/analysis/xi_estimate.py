"""XI estimado de un club en un partido de Liga 2 o 3: dónde dibujar a cada titular sin conocer su posición ni la formación.

Las fichas de DeChalaca de esas ligas no traen posición ni formación, pero el orden de la lista de cada club sigue la cancha: el arquero va primero, luego los defensas, los medios y los
delanteros (en Liga 1, donde SofaScore da la verdad, el primero de la lista es el arquero en ~100 % de los casos). Aquí no se adivina ninguna formación ni se publica ninguna cifra de
formación: cada titular se coloca en la posición media de su lugar entre los titulares de la lista (`XI_TABLE`), medida en Liga 1 con `scripts/fit_xi_estimate.py`. Es un sitio aproximado:
medido entrenando con 2022-24 y probando con 2025-26, un jugador de campo queda en promedio a 10,9 m de su posición media real (mediana 9,3 m, percentil 75 de 14,1 m) y solo el 55 % queda a menos
de 10 m; sin usar el orden sería 17,7 m y el 19 %. El arquero acierta (2,3 m de media). Esas son distancias. Por eje el error parece menor (6,2 m a lo largo y 7,6 m a lo ancho; 81 % y 74 % a menos de
10 m en cada eje), pero cada eje mide solo una parte del desvío: no es la distancia al sitio real.

Coordenadas: las de `average_positions.average_x/average_y` de Liga 1, de 0 a 100 y desde el propio equipo (``x`` va de 0 en el arco propio a 100 en el rival; ``y`` = 0 es el lado derecho
del que ataca). La web ya las gira para local y visita (`web/lib/pitch.ts::averagePositionToPitch`). Es una estimación, no un dato de la fuente, y la web la presenta así.
"""

from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral, Real

#: El lugar 0 es el arquero (el primero de la lista) y 1 a 10 los de campo, por su lugar entre los titulares de la lista. Es lo que imprime `scripts/fit_xi_estimate.py` con Liga 1 2022-2026.
XI_TABLE: tuple[tuple[float, float], ...] = (
    (9.2, 49.6),   # 0: arquero
    (43.7, 20.0),   # 1: de campo, lugar 1 de la lista
    (31.7, 40.9),   # 2: de campo, lugar 2 de la lista
    (31.9, 60.6),   # 3: de campo, lugar 3 de la lista
    (44.9, 71.5),   # 4: de campo, lugar 4 de la lista
    (47.2, 48.5),   # 5: de campo, lugar 5 de la lista
    (48.2, 49.0),   # 6: de campo, lugar 6 de la lista
    (56.5, 47.1),   # 7: de campo, lugar 7 de la lista
    (58.9, 51.6),   # 8: de campo, lugar 8 de la lista
    (61.2, 58.2),   # 9: de campo, lugar 9 de la lista
    (64.5, 50.9),   # 10: de campo, lugar 10 de la lista
)
STARTERS = len(XI_TABLE)


def _whole(value: object) -> int | None:
    """El valor como ``int``, o ``None`` si no es un entero: nulo, texto, booleano o decimal con parte fraccionaria. Valen los de numpy y pandas y los decimales enteros (DuckDB
    entrega los enteros con nulos como ``float``: 3.0 es 3)."""
    if isinstance(value, bool) or not isinstance(value, Real):   # `pd.NA`, `None` y los textos no son números; `bool` es un `int` para Python pero no un lugar
        return None
    if isinstance(value, Integral):
        return int(value)
    number = float(value)
    return int(number) if number.is_integer() else None          # `nan` e infinitos no son enteros


def estimate_positions(seqs: Iterable[object] | None) -> dict[int, tuple[float, float]] | None:
    """``{seq: (x, y)}`` de los titulares de un club en un partido, o ``None`` si no se puede dibujar.

    ``seqs`` son los ``seq`` (lugar en la lista del club en la ficha) de sus titulares. Solo se estima con exactamente 11 enteros distintos: con más o menos, repetidos o nulos la lista
    no es fiable (una ficha incompleta o con filas de más) y es mejor no dibujar que dibujar mal. Los titulares se ordenan por ``seq`` y el de menor ``seq`` (el arquero) toma el primer
    par de ``XI_TABLE``: importa el orden relativo, no el número, así que un hueco en ``seq`` (una fila repetida que se quitó) o un suplente intercalado no mueven a nadie. No modifica la entrada."""
    if seqs is None:
        return None
    places = [_whole(seq) for seq in seqs]
    if len(places) != STARTERS or any(place is None for place in places) or len(set(places)) != STARTERS:
        return None
    return {seq: (x, y) for seq, (x, y) in zip(sorted(places), XI_TABLE)}   # type: ignore[type-var]
