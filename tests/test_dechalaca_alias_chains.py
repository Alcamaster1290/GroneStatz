"""Los alias de jugador se aplican en un solo paso: si el canónico de una fila es a su vez la variante de otra del mismo club, la persona queda con dos nombres."""

from __future__ import annotations

import csv
from pathlib import Path

from gronestats.scrapers.dechalaca.normalize import load_club_aliases, load_player_aliases, person_key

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


def test_no_chain_once_club_aliases_of_each_league_are_applied() -> None:
    """Un alias vale para todas las grafías del club en cada liga (en Liga 3 `Melgar` es FBC Melgar B): dos filas de clubes escritos
    distinto pueden acabar en el mismo club y, si van en sentidos opuestos, intercambian las grafías sin unirlas."""
    clubs_csv = ALIASES.with_name("dechalaca_alias_clubes.csv")
    for league in ("Liga 1 Peru", "Liga 2 Peru", "Liga 3 Peru"):
        mapping = load_player_aliases(ALIASES, load_club_aliases(clubs_csv, league))
        chains = [(c, k, t) for (c, k), t in mapping.items() if t != k and mapping.get((c, t), t) != t]
        assert chains == [], f"{league}: cadenas de alias tras normalizar el club: {chains}"


def test_the_union_santo_domingo_player_with_shirt_99_has_one_identity() -> None:
    mapping = {(row["club"], person_key(row["variante"])): person_key(row["canonico"]) for row in _rows()}
    club = "Unión Santo Domingo"
    finals = {mapping.get((club, key), key) for key in ("alexcander", "alecxander", "alexcander almeida", "alecxander almeida")}
    assert len(finals) == 1
