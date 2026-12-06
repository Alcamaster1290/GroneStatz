"""Los alias de jugador se aplican en un solo paso: si el canónico de una fila es a su vez la variante de otra del mismo club, la persona queda con dos nombres."""

from __future__ import annotations

import csv
from pathlib import Path

from gronestats.scrapers.dechalaca.normalize import person_key

ALIASES = Path(__file__).resolve().parents[1] / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "dechalaca_alias_jugadores.csv"


def _rows() -> list[dict]:
    with ALIASES.open(encoding="utf-8-sig", newline="") as fh:
        return [row for row in csv.DictReader(fh) if row.get("canonico")]


def test_no_alias_points_to_a_name_that_is_itself_an_alias_in_the_same_club() -> None:
    variants: dict[tuple[str, str], str] = {}
    for row in _rows():
        if person_key(row["variante"]) != person_key(row["canonico"]):  # una fila que no cambia la clave no hace nada
            variants[(row["club"], person_key(row["variante"]))] = person_key(row["canonico"])
    chains = [(club, key, target) for (club, key), target in variants.items() if (club, target) in variants]
    assert chains == [], f"cadenas de alias (apuntar a un nombre que a su vez es variante): {chains}"


def test_the_union_santo_domingo_player_with_shirt_99_has_one_identity() -> None:
    mapping = {(row["club"], person_key(row["variante"])): person_key(row["canonico"]) for row in _rows()}
    club = "Unión Santo Domingo"
    finals = {mapping.get((club, key), key) for key in ("alexcander", "alecxander", "alexcander almeida", "alecxander almeida")}
    assert len(finals) == 1
