"""Minutos de entrada y salida de cada jugador con los incidentes de SofaScore (``/event/{id}/incidents``): exactos y emparejados por ``player_id``.

Módulo puro, hermano de ``stints.py``. Recibe, para un equipo y un partido, los jugadores con minutos de SofaScore (``player_id, shirt_number, is_starter, minutesplayed``) y los
incidentes de ese equipo, y devuelve las filas de ``player_stints`` con ``source = "sofascore"``. Es la fuente que manda donde existe (decisión del usuario: SofaScore manda).

Medido con datos reales (ver ``docs/recursos-dashboard/plan-datos-faltantes.md``, sección 13):

* El minuto efectivo es ``minute + added_time`` (45'+8 es el 53'), como lo escribe la ficha de DeChalaca.
* Un cambio trae solo ``player_in_id`` y ``player_out_id``, sin nombre: todo se empareja por id, nunca por dorsal ni por nombre.
* Una tarjeta sin ``player_id`` es del DT o del cuerpo técnico: no es de ningún jugador. El minuto negativo (siempre −5) es un centinela de «minuto desconocido»: la tarjeta SÍ cuenta
  (con ella las tarjetas por jugador cuadran con ``team_cards`` en el 99,8 % de los equipo-partido), pero nunca se usa como minuto de salida: la roja de un jugador que jugó con minuto
  desconocido estima su salida con sus minutos y deja la fila en ``review`` (si un cambio ya lo había sacado, la roja fue en el banquillo y manda el cambio). Quien no jugó y tiene tarjeta no tiene fila (no hay minutos).
* ``yellowRed`` (segunda amarilla) cuenta una amarilla y la roja. Los penales, autogoles y tandas no se han visto aún en datos reales y no intervienen en los minutos.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from gronestats.analysis.stints import _DTYPES, LATEST_END, MATCH_MINUTES, MINUTES_TOLERANCE, STINT_COLUMNS, _int, estimate_from_minutes

RED_CLASSES = ("red", "yellowRed")
YELLOW_CLASSES = ("yellow", "yellowRed")


def effective_minute(incident: dict[str, Any]) -> int | None:
    """Minuto en que ocurrió: el reglamentario más el descuento. Nulo si el incidente no trae minuto o trae uno negativo (−5 es el centinela de «minuto desconocido»: no es un minuto)."""
    minute = _int(incident.get("minute"))
    if minute is None or minute < 0:
        return None
    added = _int(incident.get("added_time"))
    return minute + (added or 0)


def team_incidents(incidents: list[dict[str, Any]], is_home: bool) -> list[dict[str, Any]]:
    """Los incidentes de un lado (``is_home``); los que no dicen de qué lado son se descartan."""
    return [item for item in incidents if item.get("is_home") is is_home]


def _fits(minute_in: int, minute_out: int | None, minutes: int, latest: int) -> bool:
    """¿El tiempo en cancha deducido cuadra con los minutos de SofaScore (tolerancia de ``stints``)? SofaScore a veces corta sus minutos en 90 aunque el jugador siguiera en el descuento
    (salida al 97' con 90 minutos) y otras veces los cuenta completos (entró al 87' y jugó 21): vale cualquiera de las dos lecturas. Quien no salió debe acabar entre 85 y el final del partido (``latest``)."""
    if minute_out is not None:
        return abs((minute_out - minute_in) - minutes) <= MINUTES_TOLERANCE or abs((min(minute_out, MATCH_MINUTES) - min(minute_in, MATCH_MINUTES)) - minutes) <= MINUTES_TOLERANCE
    return MATCH_MINUTES - MINUTES_TOLERANCE <= minute_in + minutes <= latest


def _count_cards(incidents: list[dict[str, Any]], classes: tuple[str, ...]) -> dict[int, int]:
    """Tarjetas de esas clases por jugador. El minuto no importa: una tarjeta es del jugador aunque su minuto sea desconocido (−5) o ya hubiera salido en un cambio (así cuadra con ``team_cards``)."""
    counts: dict[int, int] = {}
    for item in incidents:
        player = _int(item.get("player_id"))
        if item.get("type") == "card" and item.get("class") in classes and player is not None:
            counts[player] = counts.get(player, 0) + 1
    return counts


def from_incidents(sofa: pd.DataFrame, incidents: list[dict[str, Any]]) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Una fila por jugador que jugó. Devuelve ``(filas, notas)``; cada nota es ``{"player_id", "motivo"}`` de algo que los incidentes y los minutos no resuelven.

    * Titular: ``minute_in`` 0. Quien entra de cambio: ``minute_in`` es el minuto efectivo del cambio. Quien sale: ``minute_out`` es el del cambio (``exit_reason`` «cambio») o el de la roja («expulsion»).
    * Si SofaScore no dice quién fue titular, lo es quien jugó los 90 o sale en un cambio sin haber entrado; quien entra en un cambio no lo es.
    * ``review`` cuando el tiempo en cancha deducido no cuadra con ``minutesplayed`` (tolerancia de ``stints``), cuando un titular figura entrando, o cuando un jugador del cambio no tiene
      minutos en SofaScore (se marca a su compañero de cambio).
    * Quien jugó menos de 85 minutos de lo que dura su tramo y ningún incidente lo saca conserva su entrada exacta, pero su salida se estima con sus minutos (``source`` «estimado») y se anota.
    * Quien jugó, no es titular y ningún cambio lo trae no se inventa: se estima con ``estimate_from_minutes`` (``source`` «estimado») y se anota. Sus amarillas sí se cuentan (salen por id).
    * Una roja con minuto desconocido (−5) deja ``exit_reason`` «expulsion», la salida estimada (``minute_in + minutes``, nula si llegó al final) y ``review``.
    * ``yellows`` y ``reds`` cuentan las amarillas y las rojas de cada jugador por ``player_id`` (cero si hay incidentes y no tiene). Una ``yellowRed`` cuenta una de cada una. La roja de minuto desconocido (−5)
      o de quien ya había salido en un cambio SÍ cuenta en ``reds``, pero no cambia cómo salió (``exit_reason`` sigue diciendo «cambio»)."""

    playing = sofa[sofa["minutesplayed"].fillna(0) > 0]
    known = {int(row.player_id): row for row in playing.itertuples(index=False)}
    notes: list[dict[str, Any]] = []
    entered: dict[int, int] = {}  # jugador -> minuto efectivo en que entró
    left: dict[int, tuple[int, str]] = {}  # jugador -> (minuto, motivo)
    flagged: set[int] = set()
    unknown_noted: set[tuple[int, str]] = set()

    def note_unknown(player: int, kind: str) -> None:
        if (player, kind) not in unknown_noted:
            unknown_noted.add((player, kind))
            notes.append({"player_id": player, "motivo": f"jugador de {kind} sin minutos en SofaScore"})

    orphan_out: list[int] = []  # minutos de los cambios cuyo jugador que sale no tiene minutos (en 2025 SofaScore repite a veces a un jugador con dos ids)
    orphan_in: list[int] = []
    unknown_red: set[int] = set()  # expulsados cuya roja trae minuto desconocido (nulo o negativo)
    for item in incidents:
        kind = item.get("type")
        minute = effective_minute(item)
        unknown = minute is None  # nulo o −5: minuto desconocido
        if unknown and not (kind == "card" and item.get("class") in RED_CLASSES):
            continue  # un cambio sin minuto no sirve; una tarjeta amarilla sin minuto ya cuenta aparte
        if kind == "substitution":
            player_in, player_out = _int(item.get("player_in_id")), _int(item.get("player_out_id"))
            missing = [player for player in (player_in, player_out) if player is not None and player not in known]
            for player in missing:
                note_unknown(player, "un cambio")
            if player_out is not None and player_out not in known:
                orphan_out.append(minute)
            if player_in is not None and player_in not in known:
                orphan_in.append(minute)
            if player_in is not None and player_in in known:
                entered[player_in] = minute
            if player_out is not None and player_out in known:
                left[player_out] = (minute, "cambio")
            if missing:
                flagged.update(player for player in (player_in, player_out) if player is not None and player in known)
        elif kind == "card" and item.get("class") in RED_CLASSES:
            player = _int(item.get("player_id"))
            if player is None:
                continue
            if player in known and unknown:
                unknown_red.add(player)  # cuenta en ``reds``; si además un cambio lo saca, la salida es la del cambio (más abajo)
            elif player in known:
                left[player] = (minute, "expulsion")
            else:
                note_unknown(player, "una tarjeta")
        elif kind == "card":
            player = _int(item.get("player_id"))
            if player is not None and player not in known:
                note_unknown(player, "una tarjeta")

    yellows = _count_cards(incidents, YELLOW_CLASSES)
    reds = _count_cards(incidents, RED_CLASSES)
    ends = [minute for minute in (effective_minute(item) for item in incidents) if minute is not None]
    latest = max(LATEST_END, max(ends, default=0) + MINUTES_TOLERANCE)  # un partido con mucho descuento acaba más tarde que el 105 habitual

    def listed_starter(player: int) -> bool | None:
        value = known[player].is_starter
        return None if pd.isna(value) else bool(value)

    # Un cambio con un id sin minutos se empareja con un jugador sin explicar SOLO si es el único que cuadra con sus minutos (y la fila queda en ``review``): no es por dorsal ni nombre.
    for minute in orphan_out:
        fits = [p for p in known if p not in left and (listed_starter(p) is True or p in entered) and abs((entered.get(p, 0) + int(known[p].minutesplayed)) - minute) <= 1]
        if len(fits) == 1:
            left[fits[0]] = (minute, "cambio")
            flagged.add(fits[0])
            notes.append({"player_id": fits[0], "motivo": "salida de un cambio con id sin minutos, emparejada por minutos"})
    for minute in orphan_in:
        fits = [p for p in known if p not in entered and listed_starter(p) is not True and MATCH_MINUTES - MINUTES_TOLERANCE <= minute + int(known[p].minutesplayed) <= latest]
        if len(fits) == 1:
            entered[fits[0]] = minute
            flagged.add(fits[0])
            notes.append({"player_id": fits[0], "motivo": "entrada de un cambio con id sin minutos, emparejada por minutos"})
    rows: list[dict[str, Any]] = []
    fallback: list[int] = []
    for player, row in known.items():
        minutes = int(row.minutesplayed)
        flag = player in flagged
        listed = None if pd.isna(row.is_starter) else bool(row.is_starter)
        if listed is None:
            if player in entered:
                starter = False
            elif minutes >= MATCH_MINUTES or player in left:
                starter = True
            else:
                starter = None
        else:
            starter = listed
        if starter is True:
            if player in entered:
                flag = True  # SofaScore lo da titular y un cambio lo hace entrar
            minute_in = 0
        elif player in entered:
            minute_in = entered[player]
        else:
            fallback.append(player)
            continue
        minute_out, reason = left.get(player, (None, None))
        if player in unknown_red and reason is None:  # roja sin minuto: la salida se estima con sus minutos y la fila se revisa
            flag = True
            reason = "expulsion"
            minute_out = minute_in + minutes if minute_in + minutes < MATCH_MINUTES else None
        if minute_out is not None and minute_out < minute_in:
            flag = True  # sale antes de entrar: los incidentes se contradicen
        source = "sofascore"
        if minute_out is None and reason is None and minute_in + minutes < MATCH_MINUTES - MINUTES_TOLERANCE:
            # jugó menos de lo que le falta al partido y ningún incidente lo saca (en 2025 hay cambios cuyo ``player_out_id`` no es de ningún jugador con minutos): la salida no es de los
            # incidentes, se estima con sus minutos y se rotula así; si no, seguiría «en cancha» hasta el final y habría más de 11
            minute_out, source = minute_in + minutes, "estimado"
            notes.append({"player_id": player, "motivo": "salió sin cambio en los incidentes"})
            flag = False
        rows.append({
            "player_id": player, "shirt_number": _int(row.shirt_number), "is_starter": starter if starter is not None else (False if player in entered else None),
            "minute_in": minute_in, "minute_out": minute_out, "minutes": minutes, "exit_reason": reason, "source": source,
            "review": flag or not _fits(minute_in, minute_out, minutes, latest), "yellows": yellows.get(player, 0), "reds": reds.get(player, 0),
        })
    if fallback:
        estimated = estimate_from_minutes(playing[playing["player_id"].isin(fallback)])
        estimated["yellows"] = estimated["player_id"].map(lambda player: yellows.get(int(player), 0)).astype("Int64")
        estimated["reds"] = estimated["player_id"].map(lambda player: reds.get(int(player), 0)).astype("Int64")
        rows.extend(estimated.to_dict("records"))
        notes.extend({"player_id": player, "motivo": "jugó sin cambio en los incidentes"} for player in fallback)
    columns = STINT_COLUMNS + ["reds"]
    frame = pd.DataFrame(rows, columns=columns).astype({**_DTYPES, "reds": "Int64"})
    order = frame.assign(_in=frame["minute_in"].fillna(999).astype(int), _shirt=frame["shirt_number"].fillna(999).astype(int)).sort_values(["_in", "_shirt"], kind="stable")
    return pd.DataFrame(order[columns].to_dict("records"), columns=columns).astype({**_DTYPES, "reds": "Int64"}), notes
