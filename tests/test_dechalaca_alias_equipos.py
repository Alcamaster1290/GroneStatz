"""Tabla de alias de clubes de Liga 1 (`dechalaca_alias_equipos.csv`): cómo escribe DeChalaca a cada club frente al nombre del bundle.

La comparten el cruce de técnicos (`map_managers`) y el de minutos por jugador. Un alias solo vale con evidencia; un nombre sin alias no se adivina.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from gronestats.data_layout import repository_root
from gronestats.scrapers.dechalaca.mapping import bundle_aliases, load_aliases, norm_team

ROOT = repository_root()
ALIASES = ROOT / "docs" / "recursos-dashboard" / "datos-de-apoyo" / "dechalaca_alias_equipos.csv"
LEAGUE = ROOT / "gronestats" / "data" / "Liga 1 Peru"
BUNDLE = LEAGUE / "web" / "current"
SEASONS = range(2022, 2027)


def _rows() -> list[dict]:
    with ALIASES.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def test_the_alias_table_exists_with_its_columns_and_a_reason_for_every_row() -> None:
    rows = _rows()
    assert rows, "la tabla de alias está vacía"
    assert set(rows[0]) >= {"dechalaca_nombre", "team_id", "club", "evidencia"}
    assert all(row["evidencia"].strip() for row in rows)  # un alias sin evidencia no vale


def test_each_site_name_appears_once_and_points_to_a_numeric_club() -> None:
    rows = _rows()
    keys = [norm_team(row["dechalaca_nombre"]) for row in rows]
    assert len(keys) == len(set(keys))
    assert all(row["team_id"].isdigit() for row in rows)
    assert load_aliases(ALIASES) == {norm_team(row["dechalaca_nombre"]): int(row["team_id"]) for row in rows}


@pytest.mark.skipif(not (BUNDLE / "teams.parquet").exists(), reason="sin el bundle de Liga 1")
def test_every_alias_points_to_a_club_of_the_bundle_with_the_name_it_declares() -> None:
    teams = pd.read_parquet(BUNDLE / "teams.parquet").set_index("team_id")["name"].to_dict()
    for row in _rows():
        assert int(row["team_id"]) in teams, row["dechalaca_nombre"]
        assert teams[int(row["team_id"])] == row["club"], row["dechalaca_nombre"]


@pytest.mark.skipif(not (BUNDLE / "teams.parquet").exists(), reason="sin el bundle de Liga 1")
def test_no_real_club_of_the_five_seasons_is_left_without_an_alias() -> None:
    """Un nombre de las fichas que no cruza con ningún club y aparece 5 veces o más es un club real sin alias; los de una o dos fichas son rivales que no están en el bundle."""
    teams = pd.read_parquet(BUNDLE / "teams.parquet")
    known = {**bundle_aliases(teams), **load_aliases(ALIASES)}
    unknown: dict[str, int] = {}
    for season in SEASONS:
        path = LEAGUE / str(season) / "dechalaca" / "curated" / "matches.parquet"
        if not path.exists():
            continue
        matches = pd.read_parquet(path)
        for name, count in pd.concat([matches["local"], matches["visitante"]]).dropna().value_counts().items():
            if norm_team(name) not in known:
                unknown[name] = unknown.get(name, 0) + int(count)
    frequent = {name: count for name, count in unknown.items() if count >= 5}
    assert not frequent, f"clubes con fichas y sin alias en dechalaca_alias_equipos.csv: {frequent}"
