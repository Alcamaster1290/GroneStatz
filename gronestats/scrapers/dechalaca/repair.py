"""Correcciones de defectos conocidos de la hoja, aplicadas a lo que acaba de leer `parse_ficha_sheet`.

Cada una arregla algo que el reporte de calidad señalaba como error y solo actúa cuando la evidencia es unívoca; lo dudoso se deja como
estaba para revisarlo a mano. Cada cambio devuelve un aviso que acaba en `parse_notes` (y en `review_manual.csv`), así que nada se corrige en silencio.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import Match
from .normalize import person_key

MAX_NOTA = 20


def repair_sheet(goals: list[dict], lineups: list[dict], match: Match) -> list[str]:
    """Corrige `goals` y `lineups` en el sitio y devuelve un aviso por cada cambio. Aplicar dos veces no cambia nada más."""
    return [
        *_drop_impossible_ratings(lineups),
        *_merge_repeated_players(lineups),
        *_fix_goals_of_the_other_team(goals, lineups, match),
    ]


def _drop_impossible_ratings(lineups: list[dict]) -> list[str]:
    """Una nota fuera de 0-20 es una errata de la hoja (133, 21): no se adivina la que quiso poner, se deja vacía."""
    notes = []
    for row in lineups:
        nota = row.get("nota")
        if nota is not None and not 0 <= nota <= MAX_NOTA:
            notes.append(f"alineación de {row['equipo']}: la nota {nota:g} de «{row['jugador']}» está fuera de 0-{MAX_NOTA} y se dejó vacía")
            row["nota"] = None
    return notes


def _took_part(row: dict) -> bool:
    """Hay señal de que jugó: titular, un cambio o una nota (a quien no jugó la hoja no le pone nota)."""
    return bool(row["es_titular"]) or any(row.get(k) is not None for k in ("min_entra", "min_sale", "nota"))


def _merge_repeated_players(lineups: list[dict]) -> list[str]:
    """Une al mismo jugador listado dos veces en su club (el titular y otra vez en el banco, o la fila copiada).

    Se conserva la fila que más cuenta de su partido (titular o con cambios, luego con nota). Otra fila del mismo nombre se descarta si lleva el mismo dorsal
    o si no jugó (banca sin cambios ni nota). Dos que jugaron con dorsales distintos NO se unen: en Cantolao 2021 `Sánchez, Christián` con el 3 era Arón Sánchez."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in lineups:
        groups[(row["equipo"], person_key(row["jugador"]))].append(row)
    dropped: set[int] = set()
    notes = []
    for rows in groups.values():
        if len(rows) < 2:
            continue
        # sorted es estable: a igual valor manda el orden de la hoja
        ranked = sorted(rows, key=lambda r: (not _took_part(r), r.get("min_entra") is None and r.get("min_sale") is None, r.get("nota") is None))
        kept = [ranked[0]]
        for row in ranked[1:]:
            same_dorsal = row.get("dorsal") is not None and any(row.get("dorsal") == k.get("dorsal") for k in kept)
            if same_dorsal or not _took_part(row):
                dropped.add(id(row))
                dorsals = _dorsal(ranked[0]) if _dorsal(row) == _dorsal(ranked[0]) else f"{_dorsal(ranked[0])} y {_dorsal(row)}"
                notes.append(f"alineación de {row['equipo']}: «{row['jugador']}» estaba repetido (dorsal {dorsals}); se conserva la fila de dorsal {_dorsal(ranked[0])}")
            else:
                kept.append(row)
    lineups[:] = [row for row in lineups if id(row) not in dropped]
    return notes


def _dorsal(row: dict) -> str:
    return "sin dorsal" if row.get("dorsal") is None else str(row["dorsal"])


def _fix_goals_of_the_other_team(goals: list[dict], lineups: list[dict], match: Match) -> list[str]:
    """Un gol acreditado a un equipo cuyo goleador juega en el rival es o un autogol sin marcar o un gol anotado en la columna equivocada.

    El marcador decide: si con los goles como están (autogoles) cuadra y pasándolos al equipo del goleador no, es un autogol; al revés, es de columna.
    Si cuadra con las dos lecturas o con ninguna, no se toca: el control de calidad lo seguirá señalando."""
    teams = (match.local, match.visitante)
    roster = {t: {person_key(r["jugador"]) for r in lineups if r["equipo"] == t} for t in teams}
    other = {teams[0]: teams[1], teams[1]: teams[0]}
    foreign = [
        g for g in goals
        if g.get("equipo") in roster and not g.get("es_autogol")
        and person_key(g["jugador"]) not in roster[g["equipo"]] and person_key(g["jugador"]) in roster[other[g["equipo"]]]
    ]
    if not foreign:
        return []
    expected = {match.local: match.goles_local, match.visitante: match.goles_visitante}
    as_listed = Counter(g["equipo"] for g in goals)
    as_moved = Counter(as_listed)
    for g in foreign:
        as_moved[g["equipo"]] -= 1
        as_moved[other[g["equipo"]]] += 1
    listed_fits, moved_fits = (all(count[t] == expected[t] for t in teams) for count in (as_listed, as_moved))
    if listed_fits == moved_fits:
        return []
    score = f"{match.goles_local}-{match.goles_visitante}"
    notes = []
    for g in foreign:
        club, rival = g["equipo"], other[g["equipo"]]
        if listed_fits:
            notes.append(f"gol de {club}: «{g['jugador']}» juega en {rival} y el marcador {score} cuadra si es un autogol: se marcó como autogol")
            g["es_autogol"] = True
        else:
            notes.append(f"gol de {club}: «{g['jugador']}» juega en {rival} y el marcador {score} solo cuadra si el gol es de {rival}: se pasó de columna")
            g["equipo"] = rival
    return notes
