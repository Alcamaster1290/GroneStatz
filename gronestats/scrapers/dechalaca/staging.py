from __future__ import annotations

import json
from pathlib import Path

from .ficha_sheet import penalty_totals
from .models import Goal, Match, to_dict
from .util import match_stem


def _penalties(match: Match, penales: dict | None) -> tuple[int | None, int | None, list[dict], list[str]]:
    """Los penales del partido: (local, visitante, tanda, avisos).

    Mandan los totales de la hoja (el número de `Convertido` de cada equipo), que trae además el detalle de cada cobro; si la hoja no trae tanda valen los del índice (`match`) y la tanda
    queda vacía; si no hay ninguno, `None`. Si la hoja y el índice traen los dos y difieren, se queda con la hoja y lo avisa. `tanda` va en el orden en que se patearon."""
    del_indice = (match.penales_local, match.penales_visitante)
    if not penales or not any(penales.get(lado) for lado in ("local", "visitante")):
        return del_indice[0], del_indice[1], [], []
    local, visitante = penalty_totals(penales)
    cobros = [{"equipo": equipo, **cobro} for equipo, lado in ((match.local, "local"), (match.visitante, "visitante")) for cobro in penales.get(lado, [])]
    tanda = sorted(cobros, key=lambda c: (c["orden"] is None, c["orden"] or 0))
    notes = []
    if None not in del_indice and del_indice != (local, visitante):
        # siempre local-visitante, y si el índice trae justo el reverso lo más probable es que la hoja tenga los bloques de los equipos al revés y no se haya podido notar
        reverso = "; el índice trae justo el reverso: ¿los bloques de la hoja van invertidos?" if del_indice == (visitante, local) else ""
        notes.append(f"penales (local {match.local}, visitante {match.visitante}): la hoja da {local}-{visitante} y el índice {del_indice[0]}-{del_indice[1]}{reverso}; se usa el de la hoja")
    return local, visitante, tanda, notes


def build_match_record(match: Match, *, static_goals: list[Goal], capa2: dict) -> dict:
    """Une la Capa 1 (Match + goles estáticos) con la Capa 2 (dict de la ficha-sheet)."""
    penales_local, penales_visitante, tanda, penalty_notes = _penalties(match, capa2.get("penales"))
    return {
        "match_id": match.match_id,
        "fase": match.fase,
        "url": match.url,
        "local": match.local,
        "visitante": match.visitante,
        "goles_local": match.goles_local,
        "goles_visitante": match.goles_visitante,
        "walkover": match.walkover,
        # Tanda de penales de un partido definido así (None / [] si no lo fue): los totales y el detalle de cada cobro (equipo, orden, jugador, resultado)
        "penales_local": penales_local,
        "penales_visitante": penales_visitante,
        "tanda": tanda,
        # Audit trail Capa-1: goles tal como aparecen en el artículo estático.
        # Conservado para cotejo manual contra `goals` (Capa-2); NO se valida
        # automáticamente porque los formatos de nombre difieren entre fuentes.
        "static_goals": [to_dict(g) for g in static_goals],
        "meta": capa2.get("meta", {}),
        "goals": capa2.get("goals", []),
        "lineups": capa2.get("lineups", []),
        "cards": capa2.get("cards", []),
        # Avisos del parser de la hoja (p. ej. un nombre de la tabla de cambios que solo se asoció por parecido)
        "parse_notes": [*capa2.get("notes", []), *penalty_notes],
    }


def validate_record(rec: dict) -> list[str]:
    """Devuelve una lista de problemas (vacía si todo cuadra)."""
    issues: list[str] = []

    gl_marcador = rec["goles_local"] + rec["goles_visitante"]
    if gl_marcador != len(rec["goals"]):
        issues.append(
            f"marcador ({gl_marcador}) != número de goles con equipo ({len(rec['goals'])})"
        )

    for equipo in (rec["local"], rec["visitante"]):
        titulares = [
            x for x in rec["lineups"] if x.get("equipo") == equipo and x.get("es_titular")
        ]
        if not (10 <= len(titulares) <= 11):
            issues.append(f"titulares inesperados para {equipo}: {len(titulares)} (esperado ~11)")

    for equipo in (rec["local"], rec["visitante"]):
        propios = [x for x in rec["lineups"] if x.get("equipo") == equipo]
        entran = sum(1 for x in propios if x.get("min_entra") is not None)
        salen = sum(1 for x in propios if x.get("min_sale") is not None)
        if entran != salen:
            issues.append(f"cambios que no cuadran para {equipo}: {entran} entradas y {salen} salidas")

    issues.extend(rec.get("parse_notes", []))

    penales_local, penales_visitante = rec.get("penales_local"), rec.get("penales_visitante")
    if (penales_local is None) != (penales_visitante is None):
        issues.append(f"penales: solo un equipo tiene valor (local {penales_local}, visitante {penales_visitante})")
    elif penales_local is not None and (penales_local < 0 or penales_visitante < 0):
        issues.append(f"penales negativos: {penales_local}-{penales_visitante}")
    elif penales_local is not None and penales_local == penales_visitante:
        issues.append(f"penales iguales ({penales_local}-{penales_visitante}): una tanda tiene ganador")

    nombres_alineacion = {x.get("jugador") for x in rec["lineups"]}
    for g in rec["goals"]:
        if g.get("jugador") not in nombres_alineacion:
            issues.append(f"goleador fuera de la alineación: {g.get('jugador')}")

    return issues


def write_record(rec: dict, staging_dir: Path) -> Path:
    staging_dir.mkdir(parents=True, exist_ok=True)
    out = staging_dir / f"{match_stem(rec.get('fase', ''), rec['match_id'])}.json"
    out.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return out
