from __future__ import annotations

import json
from pathlib import Path

from .models import Goal, Match, to_dict
from .util import match_stem


def build_match_record(match: Match, *, static_goals: list[Goal], capa2: dict) -> dict:
    """Une la Capa 1 (Match + goles estáticos) con la Capa 2 (dict de la ficha-sheet)."""
    return {
        "match_id": match.match_id,
        "fase": match.fase,
        "url": match.url,
        "local": match.local,
        "visitante": match.visitante,
        "goles_local": match.goles_local,
        "goles_visitante": match.goles_visitante,
        "walkover": match.walkover,
        # Audit trail Capa-1: goles tal como aparecen en el artículo estático.
        # Conservado para cotejo manual contra `goals` (Capa-2); NO se valida
        # automáticamente porque los formatos de nombre difieren entre fuentes.
        "static_goals": [to_dict(g) for g in static_goals],
        "meta": capa2.get("meta", {}),
        "goals": capa2.get("goals", []),
        "lineups": capa2.get("lineups", []),
        "cards": capa2.get("cards", []),
        # Avisos del parser de la hoja (p. ej. un nombre de la tabla de cambios que solo se asoció por parecido)
        "parse_notes": capa2.get("notes", []),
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
