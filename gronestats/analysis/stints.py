"""Minutos de entrada y salida de cada jugador en un partido: exactos (fichas de DeChalaca) o estimados con los minutos de SofaScore.

Módulo puro (sin lectura de archivos), igual que ``managers.py``: recibe, para un equipo y un partido, los jugadores de SofaScore con minutos y las filas de la
alineación de DeChalaca, y devuelve una fila por jugador que jugó (``STINT_COLUMNS``).

* SofaScore no da los cambios con minuto (los incidentes no están autorizados): solo trae quién fue titular y cuántos minutos jugó cada uno.
* DeChalaca trae ``min_entra`` y ``min_sale`` de cada cambio y el minuto de cada tarjeta. Un expulsado no figura con ``min_sale``: su salida es el minuto de la roja.
* Un jugador de la ficha se empareja con uno de SofaScore por **dorsal**. Si el dorsal se repite, decide el nombre; si el nombre tampoco decide, **no se adivina**:
  ese jugador va a la lista de sin pareja y el de SofaScore queda con su estimado.
* Los dorsales de las dos fuentes no siempre coinciden (en 2022-2026, 1.202 jugadores de la ficha no tenían dorsal pareja). Una segunda pasada empareja por **nombre** a los que quedaron
  sin pareja, pero solo con dos palabras en común, un único mejor candidato y minutos que cuadren: 1.036 de esos casos cumplen; con una sola palabra en común hay errores reales.
* Estimar es restar: el titular que no completa el partido salió al cumplir sus minutos y el suplente entró ``90 − minutos``. Acierta las salidas (94 % a menos de un
  minuto) pero peor las entradas (80 %), porque SofaScore cuenta distinto el tiempo añadido; por eso se rotula ``estimado``.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd

MATCH_MINUTES = 90
MINUTES_TOLERANCE = 5  # diferencia admitida entre el tiempo que dice la ficha y los minutos de SofaScore; más que eso se marca para revisar
LATEST_END = 105  # un partido con descuento no pasa de aquí; sirve para no marcar como dudoso a quien entró al final y jugó el tiempo añadido
MIN_NAME_WORDS = 2  # palabras en común para emparejar por nombre: con una sola (el apellido) se confunden personas distintas («Oliva, Yamir» y «Edhu Oliva»)

STINT_COLUMNS = ["player_id", "shirt_number", "is_starter", "minute_in", "minute_out", "minutes", "exit_reason", "source", "review", "yellows"]
_DTYPES = {
    "player_id": "Int64", "shirt_number": "Int64", "is_starter": "boolean", "minute_in": "Int64", "minute_out": "Int64", "minutes": "Int64",
    "exit_reason": "string", "source": "string", "review": "bool", "yellows": "Int64",
}


def _frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=STINT_COLUMNS)
    return frame.astype({column: dtype for column, dtype in _DTYPES.items() if column in frame.columns})


def _int(value: Any) -> int | None:
    return None if value is None or pd.isna(value) else int(value)


def _tokens(name: Any) -> set[str]:
    """Las palabras de un nombre sin tildes ni mayúsculas, de tres letras o más (las iniciales no sirven para decidir)."""
    base = unicodedata.normalize("NFKD", str(name or ""))
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    return {token for token in re.split(r"[^a-z0-9]+", base) if len(token) >= 3}


def _consistent(minute_in: int | None, minute_out: int | None, minutes: int) -> bool:
    """¿El tiempo en cancha que dice la ficha cuadra con los minutos de SofaScore? Quien no salió pudo jugar el descuento: basta que acabe entre 85 y ``LATEST_END``."""
    if minute_in is None:
        return True
    if minute_out is not None:
        return abs((minute_out - minute_in) - minutes) <= MINUTES_TOLERANCE
    return MATCH_MINUTES - MINUTES_TOLERANCE <= minute_in + minutes <= LATEST_END


def estimate_from_minutes(sofa: pd.DataFrame) -> pd.DataFrame:
    """Entradas y salidas deducidas de los minutos: ``sofa`` trae ``player_id, shirt_number, is_starter, minutesplayed`` (quien no jugó no entra)."""
    rows = []
    for row in sofa.itertuples(index=False):
        minutes = _int(row.minutesplayed)
        if not minutes or minutes <= 0:
            continue
        starter = None if pd.isna(row.is_starter) else bool(row.is_starter)
        if starter is None and minutes >= MATCH_MINUTES:
            starter = True  # solo un titular juega los 90
        minute_in = minute_out = None
        if starter is True:
            minute_in = 0
            minute_out = minutes if minutes < MATCH_MINUTES else None
        elif starter is False:
            minute_in = max(1, MATCH_MINUTES - minutes)
        rows.append({
            "player_id": int(row.player_id), "shirt_number": _int(row.shirt_number), "is_starter": starter, "minute_in": minute_in, "minute_out": minute_out,
            "minutes": minutes, "exit_reason": None, "source": "estimado", "review": False,
        })
    return _frame(rows)


def _stint_row(match: Any, item: Any, red_minutes: dict[str, int | None], yellow_counts: dict[str, int] | None = None) -> dict[str, Any]:
    """La fila exacta de un jugador de la ficha emparejado con uno de SofaScore."""
    sheet_starter = bool(item.es_titular)
    starter = sheet_starter if pd.isna(match.is_starter) else bool(match.is_starter)  # quién fue titular lo decide SofaScore (como los minutos); si la ficha discrepa, la fila queda para revisar
    minute_in = 0 if starter else _int(item.min_entra)
    red = red_minutes.get(_tokens_key(item.jugador))
    minute_out = red if red is not None else _int(item.min_sale)
    reason = "expulsion" if red is not None else "cambio" if minute_out is not None else None
    minutes = int(match.minutesplayed)
    disagrees = starter != sheet_starter
    other_person = not (_tokens(item.jugador) & _tokens(match.name))  # el dorsal los junta pero los nombres no comparten una palabra: puede ser otra persona (dorsales desfasados)
    return {
        "player_id": int(match.player_id), "shirt_number": _int(match.shirt_number), "is_starter": starter, "minute_in": minute_in, "minute_out": minute_out, "minutes": minutes,
        "exit_reason": reason, "source": "dechalaca", "review": disagrees or other_person or not _consistent(minute_in, minute_out, minutes),
        "yellows": None if other_person or yellow_counts is None else yellow_counts.get(_tokens_key(item.jugador), 0),  # la ficha lista todas las tarjetas: sin ninguna son 0; con otra persona dudosa, no se sabe
    }


def from_dechalaca(sofa: pd.DataFrame, dech: pd.DataFrame, reds: pd.DataFrame | None, yellows: pd.DataFrame | None = None) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Los minutos exactos de la ficha para los jugadores que se emparejan con uno de SofaScore, y la lista de los que no (con su motivo).

    ``dech``: ``jugador, dorsal, es_titular, min_entra, min_sale`` (la banca que no jugó se ignora); ``reds``: ``jugador, minuto`` de las rojas; ``yellows``: lo mismo de las amarillas (se cuentan por jugador; sin la tabla, ``yellows`` queda nulo).
    Cada fila lleva ``review`` si la ficha contradice a SofaScore: otro titular o un tiempo en cancha que no cuadra con sus minutos (se muestra lo de la ficha, marcado)."""
    playing = sofa[sofa["minutesplayed"].fillna(0) > 0]
    by_shirt: dict[int, list[Any]] = {}
    for row in playing.itertuples(index=False):
        shirt = _int(row.shirt_number)
        if shirt is not None:
            by_shirt.setdefault(shirt, []).append(row)
    red_minutes = {} if reds is None or reds.empty else {_tokens_key(item.jugador): _int(item.minuto) for item in reds.itertuples(index=False)}
    yellow_counts: dict[str, int] | None = None
    if yellows is not None:
        yellow_counts = {}
        for item in yellows.itertuples(index=False):
            key = _tokens_key(item.jugador)
            yellow_counts[key] = yellow_counts.get(key, 0) + 1

    rows: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    retry: list[tuple[Any, dict[str, Any]]] = []  # los que el dorsal no emparejó: la segunda pasada lo intenta por nombre
    used: set[int] = set()
    sheet = dech[dech["es_titular"].astype(bool) | dech["min_entra"].notna()]
    for item in sheet.itertuples(index=False):
        shirt = _int(item.dorsal)
        candidates = [row for row in by_shirt.get(shirt, []) if int(row.player_id) not in used] if shirt is not None else []
        if shirt is None:
            entry = {"jugador": item.jugador, "dorsal": None, "motivo": "ficha sin dorsal"}
            unmatched.append(entry)
            retry.append((item, entry))
            continue
        if not candidates:
            entry = {"jugador": item.jugador, "dorsal": shirt, "motivo": "dorsal sin jugador en SofaScore"}
            unmatched.append(entry)
            retry.append((item, entry))
            continue
        if len(candidates) > 1:
            scores = [(len(_tokens(item.jugador) & _tokens(row.name)), row) for row in candidates]
            best = max(score for score, _ in scores)
            winners = [row for score, row in scores if score == best]
            if best == 0 or len(winners) != 1:
                unmatched.append({"jugador": item.jugador, "dorsal": shirt, "motivo": "dorsal repetido y nombre sin pareja"})
                continue
            candidates = winners
        match = candidates[0]
        used.add(int(match.player_id))
        rows.append(_stint_row(match, item, red_minutes, yellow_counts))
        continue

    # segunda pasada: por nombre, a quienes el dorsal no emparejó
    for item, entry in retry:
        free = [row for row in playing.itertuples(index=False) if int(row.player_id) not in used]
        scored = [(len(_tokens(item.jugador) & _tokens(row.name)), row) for row in free]
        scored = [(score, row) for score, row in scored if score >= MIN_NAME_WORDS]
        if not scored:
            continue
        best = max(score for score, _ in scored)
        winners = [row for score, row in scored if score == best]
        if len(winners) != 1:
            continue
        row = _stint_row(winners[0], item, red_minutes, yellow_counts)
        if row["review"]:
            continue  # el nombre coincide pero la ficha contradice a SofaScore: no se fía
        used.add(int(winners[0].player_id))
        rows.append(row)
        unmatched.remove(entry)
    return _frame(rows), unmatched


def _tokens_key(name: Any) -> str:
    """Clave de un nombre para encontrar su tarjeta: las palabras ordenadas (da igual `Ruiz, Pedro` que `Pedro Ruiz`)."""
    return " ".join(sorted(_tokens(name)))


def reconcile(sofa: pd.DataFrame, dech: pd.DataFrame | None, reds: pd.DataFrame | None, yellows: pd.DataFrame | None = None) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Una fila por jugador que jugó: exacta donde la ficha se empareja y estimada donde no hay ficha o el jugador no cruzó. Devuelve también los de la ficha sin pareja."""
    if dech is None or dech.empty:
        return estimate_from_minutes(sofa), []
    exact, unmatched = from_dechalaca(sofa, dech, reds, yellows)
    paired = set(exact["player_id"].dropna().astype(int))
    rest = sofa[~sofa["player_id"].isin(paired)]
    frame = pd.concat([exact, estimate_from_minutes(rest)], ignore_index=True)
    order = frame.assign(_in=frame["minute_in"].fillna(999).astype(int), _shirt=frame["shirt_number"].fillna(999).astype(int)).sort_values(["_in", "_shirt"], kind="stable")
    return _frame(order[STINT_COLUMNS].to_dict("records")), unmatched


SEVERE = 30  # desfase (minutos) a partir del cual una fila exacta contradice demasiado a SofaScore para publicarse tal cual
RED_TOLERANCE = 10  # una roja cuyo minuto se aleja más que esto de los minutos de SofaScore no es de ese jugador
LATE_EXIT = 87  # quien jugó menos que esto y no tiene salida en la ficha salió antes del final


def _gap(row: dict[str, Any]) -> int:
    """Cuánto se aleja el tiempo en cancha que dice la fila de los minutos de SofaScore (positivo: la ficha lo hace jugar de más)."""
    if row["minute_in"] is None or pd.isna(row["minute_in"]) or row["minutes"] is None or pd.isna(row["minutes"]):
        return 0
    if row["minute_out"] is not None and not pd.isna(row["minute_out"]):
        return int((row["minute_out"] - row["minute_in"]) - row["minutes"])
    return int((row["minute_in"] + row["minutes"]) - MATCH_MINUTES)


def _has(value: Any) -> bool:
    return value is not None and not pd.isna(value)


def _estimate(row: dict[str, Any]) -> None:
    """Pasa una fila a estimada con la regla de restar a 90 (la ficha queda descartada para esa fila)."""
    minutes = int(row["minutes"])
    row.update(source="estimado", review=False, exit_reason=None, yellows=None)  # sin la ficha, tampoco sus tarjetas: la pareja de esta fila no es de fiar
    if row["is_starter"] is True:
        row.update(minute_in=0, minute_out=minutes if minutes < MATCH_MINUTES else None)
    else:
        row.update(minute_in=max(1, MATCH_MINUTES - minutes), minute_out=None)


def repair(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Corrige las filas de un equipo y partido que la ficha contradice por más de ``SEVERE`` minutos, con tres patrones y un resto. Devuelve ``(filas, correcciones)``.

    1. **Intercambio:** la ficha pone la salida a un jugador y SofaScore dice que salió otro (el titular sin salida cuyos minutos coinciden, ±3): la salida pasa a quien salió.
       Solo entre una pareja única: si dos titulares caben en la misma salida, o dos salidas en el mismo titular, no se toca.
    2. **Salida omitida:** titular sin ``min_sale`` y con menos de ``LATE_EXIT`` minutos: salió al cumplirlos (estimado).
    3. **Roja inconsistente:** su minuto no cuadra con los minutos del jugador (es de otro con el mismo nombre): no se usa y la salida se estima. Una roja en el
       descuento (90' o más) a quien jugó hasta el final sí cuadra: SofaScore no cuenta el tiempo añadido en los minutos.
    4. **Resto:** una fila exacta que sigue más de ``SEVERE`` minutos desfasada se degrada a estimada; nunca se publica un tramo que contradice así a SofaScore.
    Los desfases menores no se tocan (siguen marcados ``review``)."""
    rows = frame.to_dict("records")
    fixes: list[dict[str, Any]] = []

    def note(row: dict[str, Any], motivo: str) -> None:
        fixes.append({"player_id": int(row["player_id"]), "motivo": motivo})

    exact = lambda r: r["source"] == "dechalaca" and r["review"]  # noqa: E731
    def red_in_added_time(row: dict[str, Any]) -> bool:  # roja del 90' en adelante (90+x) a quien SofaScore deja en cancha hasta el final: cuadra aunque los minutos no lleguen al descuento
        return row["minute_out"] >= MATCH_MINUTES and row["minute_in"] + row["minutes"] >= MATCH_MINUTES - MINUTES_TOLERANCE

    for row in rows:  # 3. rojas que no cuadran
        if exact(row) and row["exit_reason"] == "expulsion" and abs(_gap(row)) > RED_TOLERANCE and not red_in_added_time(row):
            _estimate(row)
            note(row, "roja inconsistente")
    # 1. intercambio: las parejas se buscan antes de tocar nada y solo se corrige la que no tiene competidores por ningún lado (dos titulares para una salida, o dos salidas para un titular, no se adivinan)
    targets = [row for row in rows if exact(row) and row["is_starter"] is True and not _has(row["minute_out"]) and row["minutes"] < LATE_EXIT]
    donors_of = {
        id(target): [
            other for other in rows
            if other is not target and exact(other) and _has(other["minute_out"]) and other["exit_reason"] != "expulsion"
            and abs(other["minute_out"] - target["minutes"]) <= 3 and abs(_gap(other)) > MINUTES_TOLERANCE
        ]
        for target in targets
    }
    claims: dict[int, int] = {}
    for donors in donors_of.values():
        for donor in donors:
            claims[id(donor)] = claims.get(id(donor), 0) + 1
    for target in targets:
        donors = donors_of[id(target)]
        if len(donors) != 1 or claims[id(donors[0])] != 1:
            continue
        donor = donors[0]
        target.update(minute_out=donor["minute_out"], exit_reason="cambio")
        donor.update(minute_out=None, exit_reason=None)
        for item in (target, donor):
            item["review"] = not _consistent(_int(item["minute_in"]), _int(item["minute_out"]), int(item["minutes"]))
        note(target, "intercambio")
    for row in rows:  # 2. salida omitida
        if exact(row) and row["is_starter"] is True and not _has(row["minute_out"]) and row["minutes"] < LATE_EXIT:
            _estimate(row)
            note(row, "salida omitida")
    for row in rows:  # 4. resto
        if exact(row) and abs(_gap(row)) > SEVERE:
            _estimate(row)
            note(row, "degradada")
    return _frame(rows), fixes
